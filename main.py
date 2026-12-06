import os
import json
import threading

from kivy.app import App
from kivy.clock import Clock
from kivy.lang import Builder
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.popup import Popup
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.properties import BooleanProperty, StringProperty
from kivy.utils import platform

ANDROID = platform == 'android'

if ANDROID:
    from android.permissions import request_permissions, check_permission, Permission
    from jnius import autoclass
    PythonActivity = autoclass('org.kivy.android.PythonActivity')
    AudioService = autoclass('org.paaladin.hearassist.ServiceAudio')

LEGAL_TEXT = (
    "HEAR ASSIST (C) PaaLadin\n\n"
    "Бесплатное некоммерческое приложение для людей "
    "с нарушениями слуха и заложенностью евстахиевой трубы.\n\n"
    "• Автор разрабатывал и тестировал программу лично на себе.\n"
    "• Приложение не является медицинским изделием.\n"
    "• Автор не несёт ответственности за возможные последствия "
    "использования — пользуйтесь аккуратно, начинайте с низкой громкости.\n"
    "• Автор будет рад любым доработкам, форкам и улучшениям.\n"
    "• Автор категорически против платного использования этой идеи и кода."
)

KV = r'''
<AmplifierUI>:
    orientation: 'vertical'
    padding: '16dp'
    spacing: '7dp'

    canvas.before:
        Color:
            rgba: 0.045, 0.055, 0.075, 1
        Rectangle:
            pos: self.pos
            size: self.size

    BoxLayout:
        size_hint_y: None
        height: '38dp'
        spacing: '8dp'

        Label:
            text: 'HEAR ASSIST v2.0'
            font_size: '22sp'
            bold: True
            halign: 'left'
            text_size: self.size
            valign: 'middle'
            color: 0.25, 0.9, 0.65, 1

        Button:
            text: 'О проекте'
            font_size: '12sp'
            size_hint_x: None
            width: '92dp'
            background_normal: ''
            background_color: 0.16, 0.22, 0.28, 1
            on_release: root.show_legal()

    BoxLayout:
        size_hint_y: None
        height: '38dp'
        spacing: '8dp'

        Button:
            text: 'Микрофон телефона'
            font_size: '12sp'
            background_normal: ''
            background_color: (0.15, 0.65, 0.45, 1) if root.mic_source == 'phone' else (0.15, 0.2, 0.25, 1)
            on_release: root.set_mic_source('phone')

        Button:
            text: 'Bluetooth-микрофон'
            font_size: '12sp'
            background_normal: ''
            background_color: (0.15, 0.65, 0.45, 1) if root.mic_source == 'bluetooth' else (0.15, 0.2, 0.25, 1)
            on_release: root.set_mic_source('bluetooth')

    Label:
        text: f"ОБЩЕЕ УСИЛЕНИЕ: {master_slider.value:.1f}x"
        font_size: '13sp'
        color: 0.85, 0.9, 0.95, 1
        size_hint_y: None
        height: '20dp'

    Slider:
        id: master_slider
        min: 1.0
        max: 6.0
        value: 1.5
        step: 0.1
        size_hint_y: None
        height: '32dp'
        on_value: root.set_master(self.value)

    BoxLayout:
        size_hint_y: None
        height: '52dp'
        spacing: '12dp'

        BoxLayout:
            orientation: 'vertical'
            Label:
                text: f"ЛЕВОЕ УХО: {left_slider.value:.1f}x"
                font_size: '12sp'
                color: 0.85, 0.9, 0.95, 1
            Slider:
                id: left_slider
                min: 0.0
                max: 5.0
                value: 1.0
                step: 0.1
                on_value: root.set_left(self.value)

        BoxLayout:
            orientation: 'vertical'
            Label:
                text: f"ПРАВОЕ УХО: {right_slider.value:.1f}x"
                font_size: '12sp'
                color: 0.85, 0.9, 0.95, 1
            Slider:
                id: right_slider
                min: 0.0
                max: 5.0
                value: 1.0
                step: 0.1
                on_value: root.set_right(self.value)

    BoxLayout:
        size_hint_y: None
        height: '32dp'
        Label:
            text: 'Костный резонанс (срез <220 Гц + 1.2 кГц)'
            font_size: '12sp'
            halign: 'left'
            text_size: self.size
            valign: 'middle'
            color: 0.75, 0.88, 0.95, 1
        Switch:
            id: bone_switch
            active: True
            size_hint_x: None
            width: '65dp'
            on_active: root.set_bone_eq(self.active)

    Label:
        text: f"СДВИГ ТОНАЛЬНОСТИ ВНИЗ: {int(pitch_slider.value * 100)}% (100% = без сдвига)"
        font_size: '12sp'
        color: 0.85, 0.9, 0.95, 1
        size_hint_y: None
        height: '20dp'

    Slider:
        id: pitch_slider
        min: 0.55
        max: 1.00
        value: 0.85
        step: 0.05
        size_hint_y: None
        height: '32dp'
        on_value: root.set_pitch(self.value)

    BoxLayout:
        size_hint_y: None
        height: '34dp'
        spacing: '8dp'

        Button:
            text: 'Сдвиг всего голоса'
            font_size: '11sp'
            background_normal: ''
            background_color: (0.18, 0.52, 0.72, 1) if root.shift_mode == 'full' else (0.15, 0.2, 0.25, 1)
            on_release: root.set_shift_mode('full')

        Button:
            text: 'Транспозиция согласных'
            font_size: '11sp'
            background_normal: ''
            background_color: (0.18, 0.52, 0.72, 1) if root.shift_mode == 'hf_mix' else (0.15, 0.2, 0.25, 1)
            on_release: root.set_shift_mode('hf_mix')

    BoxLayout:
        size_hint_y: None
        height: '30dp'
        Label:
            text: f"Noise Gate ({int(gate_slider.value)} dB)"
            font_size: '12sp'
            halign: 'left'
            text_size: self.size
            valign: 'middle'
            color: 0.7, 0.8, 0.9, 1
        Switch:
            id: gate_switch
            active: False
            size_hint_x: None
            width: '65dp'
            on_active: root.set_gate_enabled(self.active)

    Slider:
        id: gate_slider
        min: -60
        max: -15
        value: -45
        step: 1
        size_hint_y: None
        height: '30dp'
        on_value: root.set_gate(self.value)

    Button:
        text: 'ВЫКЛЮЧИТЬ УСИЛЕНИЕ' if root.is_running else 'ВКЛЮЧИТЬ УСИЛЕНИЕ'
        font_size: '16sp'
        bold: True
        size_hint_y: None
        height: '52dp'
        background_normal: ''
        background_color: (0.75, 0.2, 0.2, 1) if root.is_running else (0.08, 0.65, 0.42, 1)
        on_release: root.toggle_audio()

    Label:
        id: status
        text: 'Ожидание запуска'
        font_size: '11sp'
        text_size: self.width, None
        halign: 'center'
        color: 0.9, 0.85, 0.5, 1
        size_hint_y: None
        height: '32dp'

    Label:
        text: '(C) PaaLadin | Freeware. Тестировалось автором на себе, без гарантий.'
        font_size: '10sp'
        halign: 'center'
        color: 0.5, 0.58, 0.66, 1
        size_hint_y: None
        height: '18dp'
'''
class AmplifierUI(BoxLayout):
    is_running = BooleanProperty(False)
    mic_source = StringProperty('phone')
    shift_mode = StringProperty('full')

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.settings = {
            'master': 1.5,
            'left': 1.0,
            'right': 1.0,
            'bone_eq': True,
            'pitch': 0.85,
            'shift_mode': 'full',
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

        perms = [
            Permission.RECORD_AUDIO,
            'android.permission.BLUETOOTH_CONNECT',
            'android.permission.POST_NOTIFICATIONS'
        ]
        request_permissions(perms)

        app = App.get_running_app()
        data_dir = app.user_data_dir
        os.makedirs(data_dir, exist_ok=True)
        self.config_path = os.path.join(data_dir, 'audio_config.json')
        self.status_path = os.path.join(data_dir, 'audio_status.json')
        self.write_settings()
        self.ids.status.text = 'Готово к работе'
        Clock.schedule_interval(self.update_status, 0.4)

    def show_legal(self):
        box = BoxLayout(orientation='vertical', padding='14dp', spacing='10dp')
        lbl = Label(
            text=LEGAL_TEXT,
            font_size='13sp',
            halign='left',
            valign='top',
            color=(0.9, 0.94, 0.98, 1)
        )
        lbl.bind(size=lambda inst, val: setattr(inst, 'text_size', (val[0], None)))
        btn = Button(
            text='Понятно, закрыть',
            size_hint_y=None,
            height='44dp',
            background_normal='',
            background_color=(0.15, 0.65, 0.45, 1)
        )
        box.add_widget(lbl)
        box.add_widget(btn)
        popup = Popup(
            title='Уведомление и отказ от ответственности',
            content=box,
            size_hint=(0.92, 0.72)
        )
        btn.bind(on_release=popup.dismiss)
        popup.open()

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

    def set_shift_mode(self, mode):
        self.shift_mode = mode
        self.settings['shift_mode'] = mode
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

    def set_bone_eq(self, active):
        self.settings['bone_eq'] = bool(active)
        self.write_settings()

    def set_pitch(self, val):
        self.settings['pitch'] = round(float(val), 2)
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
                self.ids.status.text = f'Ошибка старта: {e}'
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
