import os
import json
import time
import threading

from kivy.app import App
from kivy.lang import Builder
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.properties import StringProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label

from kivy.utils import platform


# ---------------------------------------------------------
# Android imports
# ---------------------------------------------------------

ANDROID = platform == "android"

if ANDROID:
    from android.permissions import (
        request_permissions,
        check_permission,
    )

    from jnius import autoclass


# ---------------------------------------------------------
# Application settings
# ---------------------------------------------------------

DEFAULT_SETTINGS = {
    "running": False,

    "gain": 1.0,
    "left_gain": 1.0,
    "right_gain": 1.0,

    "noise_gate": False,
    "noise_gate_threshold": 0.015,

    "mic_source": "phone",
}


# ---------------------------------------------------------
# Kivy interface
# ---------------------------------------------------------

KV = r"""
<MainScreen>:
    orientation: "vertical"
    padding: dp(20)
    spacing: dp(12)

    canvas.before:
        Color:
            rgba: 0.055, 0.065, 0.085, 1
        Rectangle:
            pos: self.pos
            size: self.size

    Label:
        text: "HEAR ASSIST"
        size_hint_y: None
        height: dp(42)
        font_size: "24sp"
        bold: True
        color: 0.35, 0.85, 0.65, 1

    Label:
        text: "Усилитель окружающего звука"
        size_hint_y: None
        height: dp(28)
        font_size: "14sp"
        color: 0.75, 0.78, 0.82, 1

    Widget:
        size_hint_y: None
        height: dp(4)

    Label:
        text: "Источник микрофона"
        size_hint_y: None
        height: dp(25)
        halign: "left"
        text_size: self.size
        color: 0.9, 0.92, 0.95, 1

    Spinner:
        id: mic_source_spinner
        text: root.mic_source_label
        values: ["Микрофон телефона", "Bluetooth-микрофон"]
        size_hint_y: None
        height: dp(48)
        background_normal: ""
        background_color: 0.14, 0.17, 0.22, 1
        color: 1, 1, 1, 1
        on_text: root.on_mic_source_selected(self.text)

    Label:
        text: "Общее усиление"
        size_hint_y: None
        height: dp(25)
        halign: "left"
        text_size: self.size
        color: 0.9, 0.92, 0.95, 1

    BoxLayout:
        size_hint_y: None
        height: dp(35)
        spacing: dp(10)

        Slider:
            id: gain_slider
            min: 1.0
            max: 5.0
            value: root.gain
            on_value: root.on_gain_changed(self.value)

        Label:
            text: "{:.1f}x".format(gain_slider.value)
            size_hint_x: None
            width: dp(55)
            color: 0.35, 0.85, 0.65, 1

    Label:
        text: "Левый канал"
        size_hint_y: None
        height: dp(25)
        halign: "left"
        text_size: self.size
        color: 0.9, 0.92, 0.95, 1

    BoxLayout:
        size_hint_y: None
        height: dp(35)
        spacing: dp(10)

        Slider:
            id: left_slider
            min: 0.0
            max: 2.5
            value: root.left_gain
            on_value: root.on_left_gain_changed(self.value)

        Label:
            text: "{:.1f}x".format(left_slider.value)
            size_hint_x: None
            width: dp(55)
            color: 0.35, 0.85, 0.65, 1

    Label:
        text: "Правый канал"
        size_hint_y: None
        height: dp(25)
        halign: "left"
        text_size: self.size
        color: 0.9, 0.92, 0.95, 1

    BoxLayout:
        size_hint_y: None
        height: dp(35)
        spacing: dp(10)

        Slider:
            id: right_slider
            min: 0.0
            max: 2.5
            value: root.right_gain
            on_value: root.on_right_gain_changed(self.value)

        Label:
            text: "{:.1f}x".format(right_slider.value)
            size_hint_x: None
            width: dp(55)
            color: 0.35, 0.85, 0.65, 1

    Widget:
        size_hint_y: None
        height: dp(4)

    BoxLayout:
        size_hint_y: None
        height: dp(40)
        spacing: dp(10)

        Label:
            text: "Noise Gate"
            halign: "left"
            text_size: self.size
            color: 0.9, 0.92, 0.95, 1

        Switch:
            id: gate_switch
            active: root.noise_gate
            on_active: root.on_noise_gate_changed(self.active)

    Label:
        text: "Порог Noise Gate"
        size_hint_y: None
        height: dp(25)
        halign: "left"
        text_size: self.size
        color: 0.9, 0.92, 0.95, 1

    BoxLayout:
        size_hint_y: None
        height: dp(35)
        spacing: dp(10)

        Slider:
            id: gate_slider
            min: 0.001
            max: 0.1
            value: root.noise_gate_threshold
            on_value: root.on_gate_threshold_changed(self.value)

        Label:
            text: "{:.3f}".format(gate_slider.value)
            size_hint_x: None
            width: dp(55)
            color: 0.35, 0.85, 0.65, 1

    Widget:

    Label:
        id: status_label
        text: root.status_text
        size_hint_y: None
        height: dp(36)
        color: 0.8, 0.85, 0.9, 1
        halign: "center"
        valign: "middle"
        text_size: self.size

    Button:
        id: start_button
        text: "ВЫКЛЮЧИТЬ УСИЛЕНИЕ" if root.is_running else "ВКЛЮЧИТЬ УСИЛЕНИЕ"
        size_hint_y: None
        height: dp(58)
        background_normal: ""
        background_color: (0.65, 0.2, 0.2, 1) if root.is_running else (0.12, 0.55, 0.38, 1)
        color: 1, 1, 1, 1
        bold: True
        on_release: root.toggle_amplifier()

    Label:
        text: "Не является медицинским устройством или заменой слухового аппарата."
        size_hint_y: None
        height: dp(38)
        font_size: "11sp"
        color: 0.55, 0.58, 0.63, 1
        halign: "center"
        valign: "middle"
        text_size: self.size
"""


# ---------------------------------------------------------
# Main screen
# ---------------------------------------------------------

class MainScreen(BoxLayout):

    status_text = StringProperty("Готово к работе")
    mic_source_label = StringProperty("Микрофон телефона")

    is_running = False

    gain = 1.0
    left_gain = 1.0
    right_gain = 1.0

    noise_gate = False
    noise_gate_threshold = 0.015

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.app = App.get_running_app()

        self.is_running = bool(
            self.app.settings.get("running", False)
        )

        self.gain = float(
            self.app.settings.get("gain", 1.0)
        )

        self.left_gain = float(
            self.app.settings.get("left_gain", 1.0)
        )

        self.right_gain = float(
            self.app.settings.get("right_gain", 1.0)
        )

        self.noise_gate = bool(
            self.app.settings.get("noise_gate", False)
        )

        self.noise_gate_threshold = float(
            self.app.settings.get(
                "noise_gate_threshold",
                0.015
            )
        )

        self.mic_source_label = (
            "Bluetooth-микрофон"
            if self.app.settings.get("mic_source") == "bluetooth"
            else "Микрофон телефона"
        )

        Clock.schedule_interval(
            self.refresh_status,
            1.0
        )

    # -----------------------------------------------------
    # Settings
    # -----------------------------------------------------

    def save_settings(self):
        self.app.save_settings()

    def on_gain_changed(self, value):
        self.gain = float(value)
        self.app.settings["gain"] = self.gain
        self.save_settings()

    def on_left_gain_changed(self, value):
        self.left_gain = float(value)
        self.app.settings["left_gain"] = self.left_gain
        self.save_settings()

    def on_right_gain_changed(self, value):
        self.right_gain = float(value)
        self.app.settings["right_gain"] = self.right_gain
        self.save_settings()

    def on_noise_gate_changed(self, value):
        self.noise_gate = bool(value)
        self.app.settings["noise_gate"] = self.noise_gate
        self.save_settings()

    def on_gate_threshold_changed(self, value):
        self.noise_gate_threshold = float(value)

        self.app.settings[
            "noise_gate_threshold"
        ] = self.noise_gate_threshold

        self.save_settings()

    # -----------------------------------------------------
    # Microphone source selection
    # -----------------------------------------------------

    def on_mic_source_selected(self, value):
        if value == "Bluetooth-микрофон":
            self.select_bluetooth_microphone()

        elif value == "Микрофон телефона":
            self.app.settings["mic_source"] = "phone"
            self.mic_source_label = "Микрофон телефона"
            self.save_settings()

    def select_bluetooth_microphone(self):
        """
        Android 12+ requires BLUETOOTH_CONNECT at runtime
        when accessing Bluetooth device information and APIs.

        The service receives mic_source='bluetooth' after
        permission has been granted.
        """

        if not ANDROID:
            self.app.settings["mic_source"] = "bluetooth"
            self.mic_source_label = "Bluetooth-микрофон"
            self.save_settings()
            return

        if self.app.android_api_level() < 31:
            self.app.settings["mic_source"] = "bluetooth"
            self.mic_source_label = "Bluetooth-микрофон"
            self.save_settings()
            return

        if self.app.has_permission(
            "android.permission.BLUETOOTH_CONNECT"
        ):
            self.app.settings["mic_source"] = "bluetooth"
            self.mic_source_label = "Bluetooth-микрофон"
            self.save_settings()
            self.status_text = "Выбран Bluetooth-микрофон"
            return

        self.status_text = (
            "Требуется разрешение для Bluetooth"
        )

        self.app.request_bluetooth_permission(
            self.on_bluetooth_permission_result
        )

    def on_bluetooth_permission_result(self, granted):
        if granted:
            self.app.settings["mic_source"] = "bluetooth"
            self.mic_source_label = "Bluetooth-микрофон"
            self.save_settings()

            self.status_text = (
                "Выбран Bluetooth-микрофон"
            )

        else:
            self.app.settings["mic_source"] = "phone"
            self.mic_source_label = "Микрофон телефона"
            self.save_settings()

            self.status_text = (
                "Нет разрешения Bluetooth. "
                "Используется микрофон телефона."
            )

    # -----------------------------------------------------
    # Amplifier control
    # -----------------------------------------------------

    def toggle_amplifier(self):
        if self.is_running:
            self.stop_amplifier()
        else:
            self.start_amplifier()

    def start_amplifier(self):
        if ANDROID:
            if not self.app.has_permission(
                "android.permission.RECORD_AUDIO"
            ):
                self.status_text = (
                    "Требуется разрешение на использование микрофона"
                )

                self.app.request_audio_permission(
                    self.on_audio_permission_result
                )
                return

            if (
                self.app.settings.get("mic_source") == "bluetooth"
                and self.app.android_api_level() >= 31
                and not self.app.has_permission(
                    "android.permission.BLUETOOTH_CONNECT"
                )
            ):
                self.status_text = (
                    "Требуется разрешение Bluetooth"
                )

                self.app.request_bluetooth_permission(
                    self.on_bluetooth_permission_result
                )
                return

        self._start_service()

    def on_audio_permission_result(self, granted):
        if granted:
            if (
                self.app.settings.get("mic_source") == "bluetooth"
                and ANDROID
                and self.app.android_api_level() >= 31
                and not self.app.has_permission(
                    "android.permission.BLUETOOTH_CONNECT"
                )
            ):
                self.app.request_bluetooth_permission(
                    self.on_bluetooth_permission_result
                )
                return

            self._start_service()

        else:
            self.status_text = (
                "Нет разрешения на использование микрофона"
            )

    def _start_service(self):
        self.app.settings["running"] = True
        self.app.save_settings()

        if ANDROID:
            try:
                PythonActivity = autoclass(
                    "org.kivy.android.PythonActivity"
                )

                AudioService = autoclass(
                    "org.paaladin.hearassist.ServiceAudio"
                )

                activity = PythonActivity.mActivity

                argument = json.dumps({
                    "data_dir": self.app.user_data_dir
                })

                AudioService.start(
                    activity,
                    "",
                    "Hear Assist",
                    "Усиление окружающего звука активно",
                    argument
                )

            except Exception as error:
                self.app.settings["running"] = False
                self.app.save_settings()

                self.is_running = False
                self.status_text = (
                    "Не удалось запустить аудиослужбу"
                )

                print(
                    "Hear Assist service start error:",
                    error
                )

                return

        self.is_running = True
        self.status_text = "Усиление активно"

    def stop_amplifier(self):
        self.app.settings["running"] = False
        self.app.save_settings()

        self.is_running = False
        self.status_text = "Усиление выключено"

    # -----------------------------------------------------
    # Service status
    # -----------------------------------------------------

    def refresh_status(self, dt):
        if not self.is_running:
            return

        status_path = os.path.join(
            self.app.user_data_dir,
            "audio_status.json"
        )

        if not os.path.exists(status_path):
            return

        try:
            with open(
                status_path,
                "r",
                encoding="utf-8"
            ) as status_file:
                status = json.load(status_file)

            service_running = status.get(
                "running",
                False
            )

            service_error = status.get(
                "error",
                ""
            )

            if service_error:
                self.status_text = (
                    "Ошибка аудиослужбы: " + str(service_error)
                )

            elif service_running:
                self.status_text = "Усиление активно"

            else:
                self.status_text = "Ожидание аудиослужбы"

        except Exception as error:
            print(
                "Hear Assist status read error:",
                error
            )


# ---------------------------------------------------------
# Application
# ---------------------------------------------------------

class HearAssistApp(App):

    title = "Hear Assist"

    def build(self):
        self.settings = DEFAULT_SETTINGS.copy()

        self.settings_path = os.path.join(
            self.user_data_dir,
            "audio_config.json"
        )

        self.load_settings()

        Builder.load_string(KV)

        self.screen = MainScreen()

        return self.screen

    # -----------------------------------------------------
    # Settings storage
    # -----------------------------------------------------

    def load_settings(self):
        if not os.path.exists(self.settings_path):
            self.save_settings()
            return

        try:
            with open(
                self.settings_path,
                "r",
                encoding="utf-8"
            ) as settings_file:
                loaded_settings = json.load(settings_file)

            if isinstance(loaded_settings, dict):
                self.settings.update(loaded_settings)

        except Exception as error:
            print(
                "Hear Assist settings read error:",
                error
            )

    def save_settings(self):
        os.makedirs(
            self.user_data_dir,
            exist_ok=True
        )

        temporary_path = (
            self.settings_path + ".tmp"
        )

        try:
            with open(
                temporary_path,
                "w",
                encoding="utf-8"
            ) as settings_file:
                json.dump(
                    self.settings,
                    settings_file,
                    ensure_ascii=False,
                    indent=2
                )

            os.replace(
                temporary_path,
                self.settings_path
            )

        except Exception as error:
            print(
                "Hear Assist settings write error:",
                error
            )

    # -----------------------------------------------------
    # Android permission helpers
    # -----------------------------------------------------

    def android_api_level(self):
        if not ANDROID:
            return 0

        try:
            BuildVersion = autoclass(
                "android.os.Build$VERSION"
            )

            return int(BuildVersion.SDK_INT)

        except Exception as error:
            print(
                "Hear Assist Android API read error:",
                error
            )

            return 0

    def has_permission(self, permission):
        if not ANDROID:
            return True

        try:
            return bool(
                check_permission(permission)
            )

        except Exception as error:
            print(
                "Hear Assist permission check error:",
                error
            )

            return False

    def request_audio_permission(self, callback):
        if not ANDROID:
            callback(True)
            return

        permission = (
            "android.permission.RECORD_AUDIO"
        )

        if self.has_permission(permission):
            callback(True)
            return

        def permission_callback(
            permissions,
            grant_results
        ):
            granted = (
                len(grant_results) > 0
                and all(bool(result) for result in grant_results)
            )

            Clock.schedule_once(
                lambda dt: callback(granted),
                0
            )

        try:
            request_permissions(
                [permission],
                permission_callback
            )

        except Exception as error:
            print(
                "Hear Assist RECORD_AUDIO request error:",
                error
            )

            callback(False)

    def request_bluetooth_permission(self, callback):
        if not ANDROID:
            callback(True)
            return

        if self.android_api_level() < 31:
            callback(True)
            return

        permission = (
            "android.permission.BLUETOOTH_CONNECT"
        )

        if self.has_permission(permission):
            callback(True)
            return

        def permission_callback(
            permissions,
            grant_results
        ):
            granted = (
                len(grant_results) > 0
                and all(bool(result) for result in grant_results)
            )

            Clock.schedule_once(
                lambda dt: callback(granted),
                0
            )

        try:
            request_permissions(
                [permission],
                permission_callback
            )

        except Exception as error:
            print(
                "Hear Assist BLUETOOTH_CONNECT request error:",
                error
            )

            callback(False)

    # -----------------------------------------------------
    # Application lifecycle
    # -----------------------------------------------------

    def on_start(self):
        if ANDROID:
            if not self.has_permission(
                "android.permission.RECORD_AUDIO"
            ):
                self.request_audio_permission(
                    self.on_initial_audio_permission
                )

    def on_initial_audio_permission(self, granted):
        if granted:
            print(
                "Hear Assist: RECORD_AUDIO permission granted"
            )
        else:
            print(
                "Hear Assist: RECORD_AUDIO permission denied"
            )

    def on_pause(self):
        # Do not stop the foreground audio service when
        # the application is moved to the background.
        return True

    def on_resume(self):
        pass

    def on_stop(self):
        # The foreground audio service is intentionally
        # not stopped when the UI activity is closed.
        pass


# ---------------------------------------------------------
# Entry point
# ---------------------------------------------------------

if __name__ == "__main__":
    HearAssistApp().run()