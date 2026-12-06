import os
import json
import time
import math
import array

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
base_dir = service.getFilesDir().getAbsolutePath()
app_dir = os.path.join(base_dir, 'app')
DATA_DIR = app_dir if os.path.exists(app_dir) else base_dir

CONFIG_PATH = os.path.join(DATA_DIR, 'audio_config.json')
STATUS_PATH = os.path.join(DATA_DIR, 'audio_status.json')

def write_status(state, message):
    try:
        tmp = STATUS_PATH + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump({'state': state, 'message': message}, f)
        os.replace(tmp, STATUS_PATH)
    except Exception:
        pass

def load_config():
    for path in (CONFIG_PATH, os.path.join(base_dir, 'audio_config.json')):
        try:
            if os.path.exists(path):
                with open(path, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception:
            pass
    return None

class BiquadFilter:
    def __init__(self):
        self.b0 = 1.0
        self.b1 = 0.0
        self.b2 = 0.0
        self.a1 = 0.0
        self.a2 = 0.0
        self.x1 = 0.0
        self.x2 = 0.0
        self.y1 = 0.0
        self.y2 = 0.0

    def set_highpass(self, fs, f0, q=0.707):
        w0 = 2.0 * math.pi * f0 / fs
        alpha = math.sin(w0) / (2.0 * q)
        cos_w0 = math.cos(w0)
        a0 = 1.0 + alpha
        self.b0 = ((1.0 + cos_w0) / 2.0) / a0
        self.b1 = (-(1.0 + cos_w0)) / a0
        self.b2 = ((1.0 + cos_w0) / 2.0) / a0
        self.a1 = (-2.0 * cos_w0) / a0
        self.a2 = (1.0 - alpha) / a0

    def set_peaking(self, fs, f0, db_gain, q=1.2):
        a = 10.0 ** (db_gain / 40.0)
        w0 = 2.0 * math.pi * f0 / fs
        alpha = math.sin(w0) / (2.0 * q)
        cos_w0 = math.cos(w0)
        a0 = 1.0 + alpha / a
        self.b0 = (1.0 + alpha * a) / a0
        self.b1 = (-2.0 * cos_w0) / a0
        self.b2 = (1.0 - alpha * a) / a0
        self.a1 = (-2.0 * cos_w0) / a0
        self.a2 = (1.0 - alpha / a) / a0

    def process(self, x):
        y = (self.b0 * x + self.b1 * self.x1 + self.b2 * self.x2
             - self.a1 * self.y1 - self.a2 * self.y2)
        self.x2 = self.x1
        self.x1 = x
        self.y2 = self.y1
        self.y1 = y
        return y

class RealtimePitchShifter:
    def __init__(self, window_size=1024):
        self.size = window_size
        self.mask = window_size - 1
        self.buf = [0.0] * window_size
        self.write_pos = 0
        self.phase = 0.0

    def process(self, x, pitch_factor):
        self.buf[self.write_pos] = x
        if pitch_factor >= 0.99:
            self.write_pos = (self.write_pos + 1) & self.mask
            return x

        step = 1.0 - pitch_factor
        self.phase += step
        if self.phase >= self.size:
            self.phase -= self.size

        p1 = self.phase
        p2 = p1 + (self.size * 0.5)
        if p2 >= self.size:
            p2 -= self.size

        w1 = 1.0 - abs((p1 / (self.size * 0.5)) - 1.0)
        w2 = 1.0 - w1

        idx1 = (self.write_pos - int(p1)) & self.mask
        idx2 = (self.write_pos - int(p2)) & self.mask

        out = self.buf[idx1] * w1 + self.buf[idx2] * w2
        self.write_pos = (self.write_pos + 1) & self.mask
        return out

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
            sample_rate = 22050
            source = MediaRecorderAudioSource.VOICE_RECOGNITION

        channel_in = AudioFormat.CHANNEL_IN_MONO
        channel_out = AudioFormat.CHANNEL_OUT_STEREO
        encoding = AudioFormat.ENCODING_PCM_16BIT

        min_in = AudioRecord.getMinBufferSize(sample_rate, channel_in, encoding)
        min_out = AudioTrack.getMinBufferSize(sample_rate, channel_out, encoding)
        buf_size = max(min_in, min_out, 1024)

        recorder = AudioRecord(source, sample_rate, channel_in, encoding, buf_size * 2)
        if recorder.getState() != AudioRecord.STATE_INITIALIZED:
            raise RuntimeError('AudioRecord не запущен (проверьте права микрофона)')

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

        hp_filter = BiquadFilter()
        hp_filter.set_highpass(sample_rate, 220.0, 0.707)

        bone_peak = BiquadFilter()
        bone_peak.set_peaking(sample_rate, 1250.0, 7.5, 1.1)

        hf_extract = BiquadFilter()
        hf_extract.set_highpass(sample_rate, 1800.0, 0.8)

        shifter = RealtimePitchShifter(window_size=1024)

        recorder.startRecording()
        track.play()

        samples_count = buf_size // 2
        in_buf = bytearray(buf_size)
        out_samples = array.array('h', [0] * (samples_count * 2))

        last_cfg_time = 0.0
        master = 1.5
        left_gain = 1.0
        right_gain = 1.0
        bone_eq = True
        pitch = 0.85
        shift_mode = 'full'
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
                    master = float(new_cfg.get('master', 1.5))
                    left_gain = float(new_cfg.get('left', 1.0))
                    right_gain = float(new_cfg.get('right', 1.0))
                    bone_eq = bool(new_cfg.get('bone_eq', True))
                    pitch = float(new_cfg.get('pitch', 0.85))
                    shift_mode = str(new_cfg.get('shift_mode', 'full'))
                    gate_enabled = bool(new_cfg.get('gate_enabled', False))
                    gate_db = float(new_cfg.get('gate_db', -45.0))
                    gate_thresh = (10.0 ** (gate_db / 20.0)) * 32767.0

                    try:
                        max_lr = max(left_gain, right_gain, 0.01)
                        track.setStereoVolume(min(1.0, left_gain / max_lr), min(1.0, right_gain / max_lr))
                    except Exception:
                        pass

                    write_status(
                        'running',
                        f'Активно | Тон: {int(pitch*100)}% | L:{left_gain:.1f} R:{right_gain:.1f}'
                    )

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
                s = float(in_samples[i])

                if bone_eq:
                    s = hp_filter.process(s)
                    s = bone_peak.process(s)

                if shift_mode == 'hf_mix':
                    hf = hf_extract.process(s)
                    shifted_hf = shifter.process(hf, pitch)
                    s = s * 0.75 + shifted_hf * 0.85
                else:
                    s = shifter.process(s, pitch)

                l_val = s * l_mult
                r_val = s * r_mult

                if l_val > 32000.0:
                    l_val = 32000.0
                elif l_val < -32000.0:
                    l_val = -32000.0

                if r_val > 32000.0:
                    r_val = 32000.0
                elif r_val < -32000.0:
                    r_val = -32000.0

                out_samples[i * 2] = int(l_val)
                out_samples[i * 2 + 1] = int(r_val)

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

