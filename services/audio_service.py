import os
import json
import time
import math
import traceback

from jnius import autoclass, cast, jarray


# =========================================================
# Hear Assist — Android foreground audio service
# =========================================================

SAMPLE_RATE = 16000
CHANNEL_IN = 1
CHANNEL_OUT = 2

AUDIO_FORMAT_PCM_16BIT = 2

AUDIO_SOURCE_MIC = 1
AUDIO_SOURCE_VOICE_COMMUNICATION = 7

CHANNEL_IN_MONO = 16
CHANNEL_OUT_STEREO = 12

AUDIO_TRACK_MODE_STREAM = 1

DEFAULT_SETTINGS = {
    "running": False,
    "gain": 1.0,
    "left_gain": 1.0,
    "right_gain": 1.0,
    "noise_gate": False,
    "noise_gate_threshold": 0.015,
    "mic_source": "phone",
}

OUTPUT_LIMIT = 16383

READ_BLOCK_SIZE = 512
SETTINGS_POLL_INTERVAL = 0.1

GATE_ATTACK_TIME = 0.015
GATE_RELEASE_TIME = 0.12

GAIN_SMOOTHING_TIME = 0.025


# =========================================================
# Android classes
# =========================================================

PythonService = autoclass("org.kivy.android.PythonService")

Context = autoclass("android.content.Context")
PowerManager = autoclass("android.os.PowerManager")

AudioManager = autoclass("android.media.AudioManager")
AudioRecord = autoclass("android.media.AudioRecord")
AudioTrack = autoclass("android.media.AudioTrack")
AudioFormat = autoclass("android.media.AudioFormat")

SystemClock = autoclass("android.os.SystemClock")


# =========================================================
# Service state
# =========================================================

service = PythonService.mService

settings = DEFAULT_SETTINGS.copy()

data_dir = None
config_path = None
status_path = None

audio_record = None
audio_track = None

audio_manager = None
wake_lock = None

service_error = None


# =========================================================
# File helpers
# =========================================================

def read_service_argument():
    global data_dir
    global config_path
    global status_path

    argument = os.environ.get(
        "PYTHON_SERVICE_ARGUMENT",
        ""
    )

    try:
        parsed = json.loads(argument)

        data_dir = parsed.get(
            "data_dir",
            service.getFilesDir().getAbsolutePath()
        )

    except Exception:
        data_dir = service.getFilesDir().getAbsolutePath()

    config_path = os.path.join(
        data_dir,
        "audio_config.json"
    )

    status_path = os.path.join(
        data_dir,
        "audio_status.json"
    )


def write_status(state, error=""):
    if not status_path:
        return

    status = {
        "state": state,
        "running": state == "running",
        "error": str(error) if error else "",
        "timestamp": time.time(),
    }

    temporary_path = status_path + ".tmp"

    try:
        os.makedirs(
            data_dir,
            exist_ok=True
        )

        with open(
            temporary_path,
            "w",
            encoding="utf-8"
        ) as status_file:
            json.dump(
                status,
                status_file,
                ensure_ascii=False
            )

        os.replace(
            temporary_path,
            status_path
        )

    except Exception as error:
        print(
            "Hear Assist: status write error:",
            error
        )


def read_settings():
    global settings

    try:
        with open(
            config_path,
            "r",
            encoding="utf-8"
        ) as config_file:
            loaded = json.load(config_file)

        if isinstance(loaded, dict):
            updated = DEFAULT_SETTINGS.copy()
            updated.update(loaded)
            settings = updated

    except FileNotFoundError:
        settings = DEFAULT_SETTINGS.copy()

    except Exception as error:
        print(
            "Hear Assist: settings read error:",
            error
        )

    return settings


# =========================================================
# WakeLock
# =========================================================

def acquire_wake_lock():
    global wake_lock

    try:
        power_manager = cast(
            "android.os.PowerManager",
            service.getSystemService(
                Context.POWER_SERVICE
            )
        )

        wake_lock = power_manager.newWakeLock(
            PowerManager.PARTIAL_WAKE_LOCK,
            "HearAssist::AudioWakeLock"
        )

        wake_lock.acquire()

        print(
            "Hear Assist: WakeLock acquired"
        )

    except Exception as error:
        wake_lock = None

        print(
            "Hear Assist: WakeLock error:",
            error
        )


def release_wake_lock():
    global wake_lock

    if wake_lock is None:
        return

    try:
        if wake_lock.isHeld():
            wake_lock.release()

        print(
            "Hear Assist: WakeLock released"
        )

    except Exception as error:
        print(
            "Hear Assist: WakeLock release error:",
            error
        )

    finally:
        wake_lock = None


# =========================================================
# Bluetooth SCO
# =========================================================

def enable_bluetooth_sco():
    global audio_manager

    try:
        audio_manager = cast(
            "android.media.AudioManager",
            service.getSystemService(
                Context.AUDIO_SERVICE
            )
        )

        audio_manager.setMode(
            AudioManager.MODE_IN_COMMUNICATION
        )

        audio_manager.startBluetoothSco()

        audio_manager.setBluetoothScoOn(True)

        # SCO connection is asynchronous. Give Android
        # time to establish the Bluetooth audio route.
        SystemClock.sleep(1500)

        print(
            "Hear Assist: Bluetooth SCO requested"
        )

        return True

    except Exception as error:
        print(
            "Hear Assist: Bluetooth SCO start error:",
            error
        )

        return False


def disable_bluetooth_sco():
    global audio_manager

    if audio_manager is None:
        return

    try:
        audio_manager.setBluetoothScoOn(False)

    except Exception as error:
        print(
            "Hear Assist: Bluetooth SCO disable error:",
            error
        )

    try:
        audio_manager.stopBluetoothSco()

    except Exception as error:
        print(
            "Hear Assist: Bluetooth SCO stop error:",
            error
        )

    try:
        audio_manager.setMode(
            AudioManager.MODE_NORMAL
        )

    except Exception as error:
        print(
            "Hear Assist: audio mode reset error:",
            error
        )

    audio_manager = None

    print(
        "Hear Assist: Bluetooth SCO stopped"
    )


# =========================================================
# Audio initialization
# =========================================================

def create_audio_record(use_bluetooth=False):
    global audio_record

    min_buffer_size = AudioRecord.getMinBufferSize(
        SAMPLE_RATE,
        CHANNEL_IN_MONO,
        AUDIO_FORMAT_PCM_16BIT
    )

    if min_buffer_size <= 0:
        raise RuntimeError(
            "AudioRecord returned invalid buffer size: "
            + str(min_buffer_size)
        )

    buffer_size = max(
        min_buffer_size * 2,
        READ_BLOCK_SIZE * 2
    )

    audio_source = (
        AUDIO_SOURCE_VOICE_COMMUNICATION
        if use_bluetooth
        else AUDIO_SOURCE_MIC
    )

    audio_record = AudioRecord(
        audio_source,
        SAMPLE_RATE,
        CHANNEL_IN_MONO,
        AUDIO_FORMAT_PCM_16BIT,
        buffer_size
    )

    if audio_record.getState() != AudioRecord.STATE_INITIALIZED:
        audio_record.release()
        audio_record = None

        raise RuntimeError(
            "AudioRecord initialization failed"
        )

    audio_record.startRecording()

    if audio_record.getRecordingState() != AudioRecord.RECORDSTATE_RECORDING:
        raise RuntimeError(
            "AudioRecord did not enter recording state"
        )

    print(
        "Hear Assist: AudioRecord started"
    )

    return buffer_size


def create_audio_track():
    global audio_track

    min_buffer_size = AudioTrack.getMinBufferSize(
        SAMPLE_RATE,
        CHANNEL_OUT_STEREO,
        AUDIO_FORMAT_PCM_16BIT
    )

    if min_buffer_size <= 0:
        raise RuntimeError(
            "AudioTrack returned invalid buffer size: "
            + str(min_buffer_size)
        )

    buffer_size = max(
        min_buffer_size * 2,
        READ_BLOCK_SIZE * 4
    )

    audio_track = AudioTrack(
        AudioManager.STREAM_MUSIC,
        SAMPLE_RATE,
        CHANNEL_OUT_STEREO,
        AUDIO_FORMAT_PCM_16BIT,
        buffer_size,
        AUDIO_TRACK_MODE_STREAM
    )

    if audio_track.getState() != AudioTrack.STATE_INITIALIZED:
        audio_track.release()
        audio_track = None

        raise RuntimeError(
            "AudioTrack initialization failed"
        )

    audio_track.play()

    print(
        "Hear Assist: AudioTrack started"
    )

    return buffer_size


# =========================================================
# Audio cleanup
# =========================================================

def release_audio():
    global audio_record
    global audio_track

    if audio_record is not None:
        try:
            if (
                audio_record.getRecordingState()
                == AudioRecord.RECORDSTATE_RECORDING
            ):
                audio_record.stop()

        except Exception as error:
            print(
                "Hear Assist: AudioRecord stop error:",
                error
            )

        try:
            audio_record.release()

        except Exception as error:
            print(
                "Hear Assist: AudioRecord release error:",
                error
            )

        audio_record = None

    if audio_track is not None:
        try:
            audio_track.pause()

        except Exception:
            pass

        try:
            audio_track.flush()

        except Exception:
            pass

        try:
            audio_track.stop()

        except Exception as error:
            print(
                "Hear Assist: AudioTrack stop error:",
                error
            )

        try:
            audio_track.release()

        except Exception as error:
            print(
                "Hear Assist: AudioTrack release error:",
                error
            )

        audio_track = None


# =========================================================
# Signal processing
# =========================================================

def calculate_rms(samples, count):
    if count <= 0:
        return 0.0

    total = 0.0

    for index in range(count):
        value = float(samples[index])
        total += value * value

    return math.sqrt(
        total / count
    ) / 32768.0


def clamp_sample(value):
    if value > OUTPUT_LIMIT:
        return OUTPUT_LIMIT

    if value < -OUTPUT_LIMIT:
        return -OUTPUT_LIMIT

    return int(value)


def process_audio_block(
    input_buffer,
    output_buffer,
    count,
    current_settings,
    gate_state,
    gain_state
):
    if count <= 0:
        return

    sample_rate = float(SAMPLE_RATE)

    attack_coefficient = math.exp(
        -1.0 / (
            sample_rate * GATE_ATTACK_TIME
        )
    )

    release_coefficient = math.exp(
        -1.0 / (
            sample_rate * GATE_RELEASE_TIME
        )
    )

    gain_coefficient = math.exp(
        -1.0 / (
            sample_rate * GAIN_SMOOTHING_TIME
        )
    )

    gate_enabled = bool(
        current_settings.get(
            "noise_gate",
            False
        )
    )

    gate_threshold = float(
        current_settings.get(
            "noise_gate_threshold",
            0.015
        )
    )

    gate_threshold = max(
        0.0,
        min(gate_threshold, 0.5)
    )

    total_gain = float(
        current_settings.get(
            "gain",
            1.0
        )
    )

    left_gain = float(
        current_settings.get(
            "left_gain",
            1.0
        )
    )

    right_gain = float(
        current_settings.get(
            "right_gain",
            1.0
        )
    )

    total_gain = max(
        0.0,
        min(total_gain, 5.0)
    )

    left_gain = max(
        0.0,
        min(left_gain, 2.5)
    )

    right_gain = max(
        0.0,
        min(right_gain, 2.5)
    )

    rms = calculate_rms(
        input_buffer,
        count
    )

    gate_target = (
        1.0
        if (
            not gate_enabled
            or rms >= gate_threshold
        )
        else 0.0
    )

    gate_envelope = gate_state[0]

    if gate_target > gate_envelope:
        gate_coefficient = attack_coefficient
    else:
        gate_coefficient = release_coefficient

    target_left_gain = (
        total_gain * left_gain
    )

    target_right_gain = (
        total_gain * right_gain
    )

    current_left_gain = gain_state[0]
    current_right_gain = gain_state[1]

    for index in range(count):
        gate_envelope = (
            gate_coefficient * gate_envelope
            + (1.0 - gate_coefficient) * gate_target
        )

        current_left_gain = (
            gain_coefficient * current_left_gain
            + (1.0 - gain_coefficient) * target_left_gain
        )

        current_right_gain = (
            gain_coefficient * current_right_gain
            + (1.0 - gain_coefficient) * target_right_gain
        )

        sample = int(input_buffer[index])

        left_sample = (
            sample
            * current_left_gain
            * gate_envelope
        )

        right_sample = (
            sample
            * current_right_gain
            * gate_envelope
        )

        output_buffer[index * 2] = clamp_sample(
            left_sample
        )

        output_buffer[index * 2 + 1] = clamp_sample(
            right_sample
        )

    gate_state[0] = gate_envelope

    gain_state[0] = current_left_gain
    gain_state[1] = current_right_gain


# =========================================================
# Main audio loop
# =========================================================

def run_audio_loop():
    global service_error

    read_settings()

    use_bluetooth = (
        settings.get("mic_source", "phone")
        == "bluetooth"
    )

    write_status("starting")

    acquire_wake_lock()

    try:
        if use_bluetooth:
            bluetooth_started = enable_bluetooth_sco()

            if not bluetooth_started:
                raise RuntimeError(
                    "Не удалось включить Bluetooth SCO"
                )

        input_buffer_size = create_audio_record(
            use_bluetooth=use_bluetooth
        )

        output_buffer_size = create_audio_track()

        input_buffer = jarray("h")(
            READ_BLOCK_SIZE
        )

        output_buffer = jarray("h")(
            READ_BLOCK_SIZE * 2
        )

        gate_state = [1.0]

        gain_state = [
            1.0,
            1.0,
        ]

        write_status("running")

        last_settings_read = 0.0

        while True:
            current_time = time.time()

            if (
                current_time - last_settings_read
                >= SETTINGS_POLL_INTERVAL
            ):
                read_settings()
                last_settings_read = current_time

            if not settings.get("running", False):
                print(
                    "Hear Assist: stop requested"
                )
                break

            read_count = audio_record.read(
                input_buffer,
                0,
                READ_BLOCK_SIZE
            )

            if read_count < 0:
                raise RuntimeError(
                    "AudioRecord.read failed: "
                    + str(read_count)
                )

            if read_count == 0:
                time.sleep(0.005)
                continue

            process_audio_block(
                input_buffer,
                output_buffer,
                read_count,
                settings,
                gate_state,
                gain_state
            )

            write_count = audio_track.write(
                output_buffer,
                0,
                read_count * 2
            )

            if write_count < 0:
                raise RuntimeError(
                    "AudioTrack.write failed: "
                    + str(write_count)
                )

    except Exception as error:
        service_error = str(error)

        print(
            "Hear Assist: audio service error:",
            error
        )

        traceback.print_exc()

        write_status(
            "error",
            service_error
        )

    finally:
        release_audio()

        disable_bluetooth_sco()

        release_wake_lock()

        try:
            PythonService.mService.stopSelf()

        except Exception as error:
            print(
                "Hear Assist: stopSelf error:",
                error
            )

        write_status("stopped")


# =========================================================
# Service entry point
# =========================================================

def main():
    read_service_argument()

    print(
        "Hear Assist: audio service starting"
    )

    print(
        "Hear Assist: configuration path:",
        config_path
    )

    run_audio_loop()

    print(
        "Hear Assist: audio service finished"
    )


if __name__ == "__main__":
    main()
