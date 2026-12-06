import os
import json
import threading

from kivy.app import App
from kivy.clock import Clock
from kivy.lang import Builder
from kivy.uix.boxlayout import BoxLayout
from kivy.properties import BooleanProperty, StringProperty
from kivy.utils import platform

ANDROID = platform == 'android'

if ANDROID:
    from android.permissions import request_permissions, check_permission, Permission
    from jnius import autoclass
    PythonActivity = autoclass('org.kivy.android.PythonActivity')
    AudioService = autoclass('org.paaladin.hearassist.ServiceAudio')


KV = r'''
<AmplifierUI>:
    orientation: 'vertical'
    padding: '20dp'
    spacing: '10dp'

    canvas.before:
        Color:
            rgba: 0.045, 0.055, 0.075, 1
        Rectangle:
            pos: self.pos
            size: self.size

    Label:
        text: 'HEAR ASSIST'
        font_size: '26sp'
        bold: True
        color: 0.25, 0.9, 0.65, 1
        size_hint_y: None
        height: '40dp'

    BoxLayout:
        size_hint_y: None
        height: '44dp'
        spacing: '8dp'

        Button:
            text: 'Микрофон телефона'
            font_size: '13sp'
            background_normal: ''
            background_color: (0.15, 0.65, 0.45, 1) if root.mic_source == 'phone' else (0.15, 0.2, 0.25, 1)
            on_release: root.set_mic_source('phone')

        Button:
            text: 'Bluetooth-микрофон'
            font_size: '13sp'
            background_normal: ''
            background_color: (0.15, 0.65, 0.45, 1) if root.mic_source == 'bluetooth' else (0.15, 0.2, 0.25, 1)
            on_release: root.set_mic_source('bluetooth')

    Label:
        text: f"ОБЩЕЕ УСИЛЕНИЕ: {master_slider.value:.1f}x"
        font_size: '14sp'
        color: 0.85, 0.9, 0.95, 1
        size_hint_y: None
        height: '24dp'

    Slider:
        id: master_slider
        min: 1.0
        max: 5.0
        value: 1.0
        step: 0.1
        on_value: root.set_master(self.value)

    Label:
        text: f"ЛЕВОЕ УХО: {left_slider.value:.1f}x"
        color: 0.85, 0.9, 0.95, 1
        size_hint_y: None
        height: '24dp'

    Slider:
        id: left_slider
        min: 0.0
        max: 5.0
        value: 1.0
        step: 0.1
        on_value: root.set_left(self.value)

    Label:
        text: f"ПРАВОЕ УХО: {right_slider.value:.1f}x"
        color: 0.85, 0.9, 0.95, 1
        size_hint_y: None
        height: '24dp'

    Slider:
        id: right_slider
        min: 0.0
        max: 5.0
        value: 1.0
        step: 0.1
        on_value: root.set_right(self.value)

    BoxLayout:
        size_hint_y: None
        height: '36dp'
        Label:
            text: f"Noise Gate ({int(gate_slider.value)} dB)"
            color: 0.7, 0.8, 0.9, 1
        Switch:
            id: gate_switch
            active: False
            on_active: root.set_gate_enabled(self.active)

    Slider:
        id: gate_slider
        min: -60
        max: -15
        value: -45
        step: 1
        on_value: root.set_gate(self.value)

    Button:
        text: 'ВЫКЛЮЧИТЬ УСИЛЕНИЕ' if root.is_running else 'ВКЛЮЧИТЬ УСИЛЕНИЕ'
        font_size: '17sp'
        bold: True
        size_hint_y: None
        height: '60dp'
        background_normal: ''
        background_color: (0.75, 0.2, 0.2, 1) if root.is_running else (0.08, 0.65, 0.42, 1)
        on_release: root.toggle_audio()

    Label:
        id: status
        text: 'Ожидание запуска'
        font_size: '12sp'
        text_size: self.width, None
        halign: 'center'
        color: 0.9, 0.85, 0.5, 1
        size_hint_y: None
        height: '65dp'
'''


class AmplifierUI(BoxLayout):
    is_running = BooleanProperty(False)
    mic_source = StringProperty('phone')

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.settings = {
            'master': 1.0,
            'left': 1.0,
            'right': 1.0,
            'gate_enabled': False,
            'gate_db': -45.0,
            'mic_source': 'phone',
            'running': False
        }
        self.config_path = None
        self.status_path = None
        self._write_lock = threading.Lock()
        Clock.schedule_once(self.initialize, 0.3)

    def initialize(self, dt):
        if not ANDROID:
            self.ids.status.text = 'Только для Android'
            return

        perms = [Permission.RECORD_AUDIO]
        for p in ['android.permission.BLUETOOTH_CONNECT', 'android.permission.POST_NOTIFICATIONS']:
            perms.append(p)
        request_permissions(perms)

        app = App.get_running_app()
        data_dir = app.user_data_dir
        self.config_path = os.path.join(data_dir, 'audio_config.json')
        self.status_path = os.path.join(data_dir, 'audio_status.json')
        self.write_settings()
        self.ids.status.text = 'Готово к работе'
        Clock.schedule_interval(self.update_status, 0.5)

    def write_settings(self):
        if not self.config_path:
            return
        with self._write_lock:
            tmp = self.config_path + '.tmp'
            try:
                with open(tmp, 'w', encoding='utf-8') as f:
                    json.dump(self.settings, f)
                os.replace(tmp, self.config_path)
            except Exception as e:
                self.ids.status.text = f'Ошибка записи: {e}'

    def set_mic_source(self, src):
        self.mic_source = src
        self.settings['mic_source'] = src
        self.write_settings()

    def set_master(self, val):
        self.settings['master'] = round(float(val), 2)
        self.write_settings()

    def set_left(self, val):
        self.settings['left'] = round(float(val), 2)
        self.write_settings()

    def set_right(self, val):
        self.settings['right'] = round(float(val), 2)
        self.write_settings()

    def set_gate_enabled(self, active):
        self.settings['gate_enabled'] = bool(active)
        self.write_settings()

    def set_gate(self, val):
        self.settings['gate_db'] = float(val)
        self.write_settings()

    def toggle_audio(self):
        if not ANDROID:
            return
        if not check_permission(Permission.RECORD_AUDIO):
            request_permissions([Permission.RECORD_AUDIO])
            self.ids.status.text = 'Дайте разрешение на микрофон и нажмите снова'
            return

        if not self.is_running:
            self.is_running = True
            self.settings['running'] = True
            self.write_settings()
            try:
                AudioService.start(PythonActivity.mActivity, '')
                self.ids.status.text = 'Запуск службы...'
            except Exception as e:
                self.is_running = False
                self.settings['running'] = False
                self.ids.status.text = f'Ошибка старта службы: {e}'
        else:
            self.is_running = False
            self.settings['running'] = False
            self.write_settings()
            try:
                AudioService.stop(PythonActivity.mActivity)
            except Exception:
                pass
            self.ids.status.text = 'Усиление выключено'

    def update_status(self, dt):
        if not self.status_path or not os.path.exists(self.status_path):
            return
        try:
            with open(self.status_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            msg = data.get('message', '')
            if msg:
                self.ids.status.text = msg
        except Exception:
            pass


class HearAssistApp(App):
    def build(self):
        Builder.load_string(KV)
        return AmplifierUI()


if __name__ == '__main__':
    HearAssistApp().run()
