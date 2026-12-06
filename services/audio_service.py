import os
import json
import time
import math
import array
import traceback

from jnius import autoclass

PythonService = autoclass('org.kivy.android.PythonService')
Context = autoclass('android.content.Context')
AudioRecord = autoclass('android.media.AudioRecord')
AudioTrack = autoclass('android.media.AudioTrack')
AudioManager = autoclass('android.media.AudioManager')
AudioFormat = autoclass('android.media.AudioFormat')
MediaRecorderAudioSource = autoclass('android.media.MediaRecorder$AudioSource')
AudioAttributesBuilder = autoclass('android.media.AudioAttributes$Builder')
AudioFormatBuilder = autoclass('android.media.AudioFormat$Builder')
AudioAttributes = autoclass('android.media.AudioAttributes')
PowerManager = autoclass('android.os.PowerManager')

service = PythonService.mService
data_dir = service.getFilesDir().getAbsolutePath() + '/app'
if not os.path.exists(data_dir):
    data_dir = service.getFilesDir().getAbsolutePath()

CONFIG_PATH = os.path.join(data_dir, 'audio_config.json')
STATUS_PATH = os.path.join(data_dir, 'audio_status.json')


def write_status(state, message):
    try:
        tmp = STATUS_PATH + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump({'state': state, 'message': message}, f)
        os.replace(tmp, STATUS_PATH)
    except Exception:
        pass


def load_config():
    try:
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception:
        pass
    return None


def main():
    write_status('starting', 'Инициализация аудио...')
    audio_manager = service.getSystemService(Context.AUDIO_SERVICE)
    power_manager = service.getSystemService(Context.POWER_SERVICE)
    wake_lock = power_manager.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, 'HearAssist::AudioLock')
    wake_lock.acquire()

    cfg = load_config() or {}
    use_bt = cfg.get('mic_source') == 'bluetooth'

    recorder = None
    track = None

    try:
        if use_bt:
            audio_manager.setMode(AudioManager.MODE_IN_COMMUNICATION)
            audio_manager.startBluetoothSco()
            audio_manager.setBluetoothScoOn(True)
            sample_rate = 16000
            source = MediaRecorderAudioSource.VOICE_COMMUNICATION
        else:
            sample_rate = 44100
            source = MediaRecorderAudioSource.VOICE_RECOGNITION

        channel_in = AudioFormat.CHANNEL_IN_MONO
        channel_out = AudioFormat.CHANNEL_OUT_STEREO
        encoding = AudioFormat.ENCODING_PCM_16BIT

        min_in = AudioRecord.getMinBufferSize(sample_rate, channel_in, encoding)
        min_out = AudioTrack.getMinBufferSize(sample_rate, channel_out, encoding)
        buf_size = max(min_in, min_out, 2048)

        recorder = AudioRecord(source, sample_rate, channel_in, encoding, buf_size * 2)
        if recorder.getState() != AudioRecord.STATE_INITIALIZED:
            raise RuntimeError('AudioRecord не инициализирован (проверьте права микрофона)')

        attrs = (AudioAttributesBuilder()
                 .setUsage(AudioAttributes.USAGE_MEDIA)
                 .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                 .build())
        fmt = (AudioFormatBuilder()
               .setEncoding(encoding)
               .setSampleRate(sample_rate)
               .setChannelMask(channel_out)
               .build())

        track = AudioTrack(
            attrs,
            fmt,
            buf_size * 4,
            AudioTrack.MODE_STREAM,
            AudioManager.AUDIO_SESSION_ID_GENERATE
        )

        recorder.startRecording()
        track.play()
        write_status('running', f'Работает ({sample_rate} Гц, {"BT" if use_bt else "Телефон"})')

        samples_count = buf_size // 2
        in_buf = bytearray(buf_size)
        out_samples = array.array('h', [0] * (samples_count * 2))

        last_cfg_time = 0
        master = 1.0
        left_gain = 1.0
        right_gain = 1.0
        gate_enabled = False
        gate_thresh = 0.0

        while True:
            now = time.monotonic()
            if now - last_cfg_time > 0.25:
                last_cfg_time = now
                new_cfg = load_config()
                if new_cfg is not None:
                    if not new_cfg.get('running', True):
                        break
                    master = float(new_cfg.get('master', 1.0))
                    left_gain = float(new_cfg.get('left', 1.0))
                    right_gain = float(new_cfg.get('right', 1.0))
                    gate_enabled = bool(new_cfg.get('gate_enabled', False))
                    gate_db = float(new_cfg.get('gate_db', -45.0))
                    gate_thresh = (10.0 ** (gate_db / 20.0)) * 32767.0

            read_bytes = recorder.read(in_buf, 0, buf_size)
            if read_bytes <= 0:
                continue

            in_samples = array.array('h')
            in_samples.frombytes(in_buf[:read_bytes])
            n = len(in_samples)

            if gate_enabled:
                peak = max(abs(x) for x in in_samples) if n > 0 else 0
                if peak < gate_thresh:
                    out_bytes = bytes(n * 4)
                    track.write(out_bytes, 0, len(out_bytes))
                    continue

            l_mult = master * left_gain
            r_mult = master * right_gain

            for i in range(n):
                s = in_samples[i]
                l_val = int(s * l_mult)
                r_val = int(s * r_mult)
                if l_val > 32767:
                    l_val = 32767
                elif l_val < -32768:
                    l_val = -32768
                if r_val > 32767:
                    r_val = 32767
                elif r_val < -32768:
                    r_val = -32768
                out_samples[i * 2] = l_val
                out_samples[i * 2 + 1] = r_val

            out_bytes = out_samples[:n * 2].tobytes()
            track.write(out_bytes, 0, len(out_bytes))

    except Exception as e:
        write_status('error', f'Ошибка службы: {e}')
    finally:
        try:
            if recorder:
                recorder.stop()
                recorder.release()
        except Exception:
            pass
        try:
            if track:
                track.stop()
                track.release()
        except Exception:
            pass
        if use_bt:
            try:
                audio_manager.setBluetoothScoOn(False)
                audio_manager.stopBluetoothSco()
                audio_manager.setMode(AudioManager.MODE_NORMAL)
            except Exception:
                pass
        try:
            if wake_lock.isHeld():
                wake_lock.release()
        except Exception:
            pass
        write_status('stopped', 'Усиление остановлено')
        try:
            service.stopSelf()
        except Exception:
            pass


if __name__ == '__main__':
    main()
