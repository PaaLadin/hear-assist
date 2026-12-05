[app]

title = Hear Assist
package.name = hearassist
package.domain = org.paaladin

source.dir = .
source.include_exts = py,kv,png,jpg,jpeg,atlas,json
source.exclude_dirs = .git,.venv,venv,bin,__pycache__

version = 1.0.0

orientation = portrait
fullscreen = 0

requirements = python3,kivy,pyjnius

android.api = 34
android.minapi = 24
android.ndk = 25b
android.archs = arm64-v8a,armeabi-v7a

android.permissions = RECORD_AUDIO,MODIFY_AUDIO_SETTINGS,WAKE_LOCK,FOREGROUND_SERVICE,FOREGROUND_SERVICE_MICROPHONE,(name=android.permission.BLUETOOTH;maxSdkVersion=30),BLUETOOTH_CONNECT

android.features = android.hardware.microphone

services = Audio:services/audio_service.py:foreground:foregroundServiceType=microphone

p4a.bootstrap = sdl2
p4a.branch = master

android.allow_backup = False
android.private_storage = True
android.wakelock = True

log_level = 2
warn_on_root = 1


[buildozer]

log_level = 2
warn_on_root = 1