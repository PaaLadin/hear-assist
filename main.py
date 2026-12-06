import os
import json
import threading

from kivy.app import App
from kivy.clock import Clock
from kivy.lang import Builder
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.popup import Popup
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.properties import BooleanProperty, StringProperty, DictProperty
from kivy.utils import platform

ANDROID = platform == 'android'

if ANDROID:
    from android.permissions import request_permissions, check_permission, Permission
    from jnius import autoclass
    PythonActivity = autoclass('org.kivy.android.PythonActivity')
    AudioService = autoclass('org.paaladin.hearassist.ServiceAudio')

LANGS = {
    'RU': {
        'about_btn': 'О проекте',
        'more_btn': 'Подробнее',
        'close_btn': 'Понятно, закрыть',
        'legal_title': 'О проекте и отказ от ответственности',
        'guide_title': 'Принцип работы и инструкция',
        'mic_phone': 'Микрофон телефона',
        'mic_bt': 'Bluetooth-микрофон',
        'master': 'ОБЩЕЕ УСИЛЕНИЕ',
        'left': 'ЛЕВОЕ УХО',
        'right': 'ПРАВОЕ УХО',
        'bone_eq': 'Костный резонанс (<220 Гц + 1.2 кГц)',
        'pitch': 'СДВИГ ТОНАЛЬНОСТИ ВНИЗ',
        'pitch_hint': '100% = без сдвига',
        'mode_full': 'Сдвиг всего голоса',
        'mode_hf': 'Транспозиция согласных',
        'start': 'ВКЛЮЧИТЬ УСИЛЕНИЕ',
        'stop': 'ВЫКЛЮЧИТЬ УСИЛЕНИЕ',
        'ready': 'Готово к работе',
        'stopped': 'Усиление выключено',
        'footer': '(C) PaaLadin | Made in Belarus | Freeware',
        'legal_text': (
            "HEAR ASSIST v2.0 — (C) PaaLadin\n"
            "Разработано и сделано в Беларуси.\n\n"
            "Бесплатный программный усилитель речи для людей с тугоухостью, "
            "снижением слуха и затруднённым восприятием высоких частот. "
            "Программа помогает лучше различать речь окружающих с помощью "
            "обычного смартфона и наушников (включая наушники с костной "
            "проводимостью), не требуя покупки дорогостоящих слуховых аппаратов.\n\n"
            "Важная информация:\n"
            "• Автор разрабатывал и тестировал это приложение лично на себе.\n"
            "• Программа не является медицинским изделием и не заменяет "
            "полноценное лечение. В случае проблем со слухом — незамедлительно "
            "проконсультируйтесь у врача, большинство проблем исправимы на ранней стадии.\n"
            "• Автор не несёт ответственности за любые возможные последствия "
            "использования. Пожалуйста, пользуйтесь аккуратно — всегда начиная "
            "с минимальной громкости.\n"
            "• Проект полностью открыт и бесплатен: автор будет рад любым "
            "доработкам, форкам и улучшениям.\n"
            "• Автор категорически против платного или коммерческого "
            "использования этой идеи и исходного кода."
        ),
        'guide_text': (
            "КАК ЭТО РАБОТАЕТ\n\n"
            "При многих видах тугоухости человек в первую очередь перестаёт "
            "различать высокие частоты — именно на них звучат согласные буквы "
            "(с, ш, щ, ф, т, к), от которых зависит разборчивость слов. При этом "
            "внутреннее ухо и слуховой нерв сохраняют способность воспринимать "
            "вибрации через кости черепа.\n\n"
            "Приложение захватывает звук с микрофона, очищает его от лишнего гула, "
            "переносит неуловимые высокие частоты речи в комфортный средне-низкий "
            "диапазон и направляет в наушники.\n\n"
            "ЗА ЧТО ОТВЕЧАЕТ КАЖДЫЙ РЕГУЛЯТОР\n\n"
            "1. Выбор микрофона (Телефон / Bluetooth)\n"
            "• Микрофон телефона: звук берётся с микрофона смартфона. Выше качество "
            "речи и меньше задержка. Удобно положить телефон на стол ближе к собеседнику.\n"
            "• Bluetooth-микрофон: звук берётся с гарнитуры. Телефон можно убрать в карман, "
            "но Bluetooth сужает частотный диапазон и добавляет задержку.\n\n"
            "2. Общее усиление (1.0x – 6.0x)\n"
            "• Вправо (больше): усиливает тихую речь и дальние звуки за счёт цифрового "
            "умножения амплитуды с защитой от перегрузок (лимитером).\n"
            "• Влево (меньше): снижает общую громкость в шумных местах.\n\n"
            "3. Левое ухо / Правое ухо (0.0x – 5.0x)\n"
            "Позволяет компенсировать одностороннюю или асимметричную потерю слуха, "
            "выравнивая громкость отдельно для каждого канала. (В костных наушниках "
            "вибрация частично передаётся по костям черепа на оба уха).\n\n"
            "4. Костный резонанс (Вкл / Выкл)\n"
            "• Срезает гул ниже 220 Гц: убирает шум ветра и бесполезное дребезжание.\n"
            "• Поднимает диапазон ~1250 Гц: усиливает резонансную частоту, на которой "
            "кости черепа лучше всего проводят звук во внутреннее ухо.\n\n"
            "5. Сдвиг тональности вниз (55% – 100%)\n"
            "• 100% (вправо): естественная высота голоса без сдвига.\n"
            "• Влево (85% -> 55%): понижает высоту звучания речи без замедления темпа, "
            "перемещая звук из «глухой» высокочастотной зоны в слышимый диапазон.\n\n"
            "6. Режим сдвига\n"
            "• Сдвиг всего голоса: понижает весь речевой поток целиком.\n"
            "• Транспозиция согласных: основной тон голоса остаётся естественным, "
            "а высокие согласные (>1800 Гц) понижаются и подмешиваются к речи для чёткости.\n\n"
            "7. Noise Gate — шумоподавление (-60 до -15 дБ)\n"
            "Отключает передачу шипения в паузах. Влево (-60 дБ) — пропускает даже шёпот, "
            "вправо (-15 дБ) — пропускает только громкую речь рядом.\n\n"
            "P.S. Проект находится в стадии активной разработки — к сожалению, сейчас "
            "не обеспечивается идеальная realtime-обработка без задержки. Связаться с автором "
            "можно по почте: hearassist@paaladin.ru, а свежие версии забрать на GitHub:\n"
            "https://github.com/PaaLadin/hear-assist"
        )
    },

        'BY': {
        'about_btn': 'Пра праект',
        'more_btn': 'Падрабязней',
        'close_btn': 'Зразумела, закрыць',
        'legal_title': 'Пра праект і адмова ад адказнасці',
        'guide_title': 'Прынцып працы і інструкцыя',
        'mic_phone': 'Мікрафон тэлефона',
        'mic_bt': 'Bluetooth-мікрафон',
        'master': 'АГУЛЬНАЕ ЎЗМАЦНЕННЕ',
        'left': 'ЛЕВАЕ ВУХА',
        'right': 'ПРАВАЕ ВУХА',
        'bone_eq': 'Касцяны рэзананс (<220 Гц + 1.2 кГц)',
        'pitch': 'ЗРУХ ТАНАЛЬНАСЦІ ЎНІЗ',
        'pitch_hint': '100% = без зруху',
        'mode_full': 'Зрух усяго голасу',
        'mode_hf': 'Транспазіцыя зычных',
        'start': 'УКЛЮЧЫЦЬ УЗМАЦНЕННЕ',
        'stop': 'ВЫКЛЮЧЫЦЬ УЗМАЦНЕННЕ',
        'ready': 'Гатова да працы',
        'stopped': 'Узмацненне выключана',
        'footer': '(C) PaaLadin | Made in Belarus | Freeware',
        'legal_text': (
            "HEAR ASSIST v2.0 — (C) PaaLadin\n"
            "Распрацавана і зроблена ў Беларусі.\n\n"
            "Бясплатны праграмны ўзмацняльнік маўлення для людзей з тугавухасцю, "
            "зніжэннем слыху і цяжкасцямі ўспрымання высокіх частот. Праграма "
            "дапамагае лепш адрозніваць гаворку навакольных з дапамогай звычайнага "
            "смартфона і навушнікаў (у тым ліку навушнікаў з касцяной праводнасцю) "
            "без куплі дарагіх слыхавых апаратаў.\n\n"
            "Важная інфармацыя:\n"
            "• Аўтар распрацоўваў і тэставаў гэтую праграму асабіста на сабе.\n"
            "• Праграма не з'яўляецца медыцынскім вырабам і не замяняе паўнавартаснае "
            "лячэнне. У выпадку праблем са слыхам — неадкладна пракансультуйцеся ў лекара, "
            "большасць праблем выпраўляецца на ранняй стадыі.\n"
            "• Аўтар не нясе адказнасці за любыя магчымыя наступствы выкарыстання. "
            "Калі ласка, карыстайцеся акуратна — заўсёды пачынаючы з мінімальнай гучнасці.\n"
            "• Праект цалкам адкрыты і бясплатны: аўтар будзе рады любым дапрацоўкам "
            "і паляпшэнням.\n"
            "• Аўтар катэгарычна супраць платнага або камерцыйнага выкарыстання гэтай ідэі і кода."
        ),
        'guide_text': (
            "ЯК ГЭТА ПРАЦУЕ\n\n"
            "Пры многіх відах тугавухасці чалавек у першую чаргу перастае адрозніваць "
            "высокія частоты — менавіта на іх гучаць зычныя літары (с, ш, щ, ф, т, к), "
            "ад якіх залежыць разборлівасць слоў. Пры гэтым унутранае вуха захоўвае "
            "здольнасць успрымаць вібрацыі праз косці чэрапа.\n\n"
            "Праграма захоплівае гук з мікрафона, ачышчае яго ад лішняга гулу, пераносіць "
            "высокія частоты маўлення ў камфортны сярэдне-нізкі дыяпазон і накіроўвае ў навушнікі.\n\n"
            "ЗА ШТО АДКАЗВАЕ КОЖНЫ РЭГУЛЯТАР\n\n"
            "1. Выбар мікрафона (Тэлефон / Bluetooth)\n"
            "• Мікрафон тэлефона: гук бярэцца са смартфона. Вышэйшая якасць і меншая затрымка.\n"
            "• Bluetooth-мікрафон: гук з гарнітуры. Тэлефон можна пакласці ў кішэню, "
            "але Bluetooth звужае дыяпазон і дадае затрымку.\n\n"
            "2. Агульнае ўзмацненне (1.0x – 6.0x)\n"
            "• Управа (больш): узмацняе ціхую гаворку з абаронай ад перагрузак (лімітэрам).\n"
            "• Улева (менш): зніжае гучнасць у шумных месцах.\n\n"
            "3. Левае вуха / Правае вуха (0.0x – 5.0x)\n"
            "Дазваляе выраўнаваць гучнасць асобна для кожнага вуха пры асіметрычнай страце слыху.\n\n"
            "4. Касцяны рэзананс (Укл / Выкл)\n"
            "• Зразае гул ніжэй за 220 Гц (шум ветру і лішнюю вібрацыю).\n"
            "• Падымае дыяпазон ~1250 Гц: узмацняе рэзанансную частату касцяной праводнасці.\n\n"
            "5. Зрух танальнасці ўніз (55% – 100%)\n"
            "• 100% (управа): натуральная вышыня голасу.\n"
            "• Улева (85% -> 55%): паніжае вышыню голасу без запаволення тэмпу маўлення.\n\n"
            "6. Рэжым зруху\n"
            "• Зрух усяго голасу: паніжае ўвесь маўленчы паток цалкам.\n"
            "• Транспазіцыя зычных: асноўны тон застаецца натуральным, а высокія зычныя "
            "(>1800 Гц) паніжаюцца і падмешваюцца да маўлення для выразнасці.\n\n"
            "7. Noise Gate — шумападаўленне (-60 да -15 дБ)\n"
            "Адключае шыпенне ў паўзах. Улева (-60 дБ) — прапускае нават шэпт, "
            "управа (-15 дБ) — толькі гучную гаворку побач.\n\n"
            "P.S. Праект знаходзіцца ў стадыі распрацоўкі — на жаль, зараз не забяспечваецца "
            "ідэальная realtime-апрацоўка без затрымкі. Звязацца з аўтарам можна па пошце: "
            "hearassist@paaladin.ru, а свежыя версіі забраць на GitHub:\n"
            "https://github.com/PaaLadin/hear-assist"
        )
    },


        'EN': {
        'about_btn': 'About',
        'more_btn': 'Details',
        'close_btn': 'Got it, close',
        'legal_title': 'About & Legal Notice',
        'guide_title': 'How It Works & Controls Guide',
        'mic_phone': 'Phone Mic',
        'mic_bt': 'Bluetooth Mic',
        'master': 'MASTER GAIN',
        'left': 'LEFT EAR',
        'right': 'RIGHT EAR',
        'bone_eq': 'Bone Resonance (<220 Hz + 1.2 kHz)',
        'pitch': 'PITCH SHIFT DOWN',
        'pitch_hint': '100% = original pitch',
        'mode_full': 'Full Voice Shift',
        'mode_hf': 'Consonant Transposition',
        'start': 'START AMPLIFIER',
        'stop': 'STOP AMPLIFIER',
        'ready': 'Ready',
        'stopped': 'Amplifier stopped',
        'footer': '(C) PaaLadin | Made in Belarus | Freeware',
        'legal_text': (
            "HEAR ASSIST v2.0 — (C) PaaLadin\n"
            "Designed and made in Belarus.\n\n"
            "A free software speech amplifier for people with hearing loss and "
            "difficulty perceiving high frequencies. It helps distinguish speech "
            "using a regular smartphone and headphones (including bone conduction "
            "headphones) without expensive hearing aids.\n\n"
            "Important Notice:\n"
            "• The author developed and tested this app personally on himself.\n"
            "• This software is NOT a medical device and does not replace proper "
            "medical treatment. If you experience hearing problems, consult a doctor "
            "immediately — most issues are treatable at an early stage.\n"
            "• The author assumes no responsibility for any consequences of use. "
            "Please use carefully — always starting from the lowest volume.\n"
            "• Open and free project: the author welcomes forks, improvements, and contributions.\n"
            "• The author strictly opposes any paid or commercial use of this idea and code."
        ),
        'guide_text': (
            "HOW IT WORKS\n\n"
            "With many types of hearing loss, high frequencies fade first — this is "
            "where consonants (s, sh, f, t, k) live, which carry speech clarity. "
            "Meanwhile, the inner ear can still perceive vibrations through skull bones.\n\n"
            "The app captures microphone audio, removes low rumble, shifts elusive "
            "high speech frequencies down into an audible range, and sends it to headphones.\n\n"
            "CONTROLS EXPLAINED\n\n"
            "1. Microphone Source (Phone / Bluetooth)\n"
            "• Phone Mic: higher audio quality and lower latency. Best when placing the phone near the speaker.\n"
            "• Bluetooth Mic: uses headset mic so you can keep the phone in your pocket, with narrower bandwidth and extra delay.\n\n"
            "2. Master Gain (1.0x – 6.0x)\n"
            "• Right (higher): amplifies quiet speech with built-in peak limiter protection.\n"
            "• Left (lower): reduces overall volume in noisy environments.\n\n"
            "3. Left Ear / Right Ear (0.0x – 5.0x)\n"
            "Balances volume independently for asymmetric hearing loss. (Note: bone conduction partially transmits vibration to both ears).\n\n"
            "4. Bone Resonance (On / Off)\n"
            "• Cuts rumble below 220 Hz: removes wind noise and useless skin vibration.\n"
            "• Boosts ~1250 Hz: enhances the resonant frequency where skull bones conduct sound best.\n\n"
            "5. Pitch Shift Down (55% – 100%)\n"
            "• 100% (right): natural voice pitch.\n"
            "• Left (85% -> 55%): lowers voice pitch without slowing down speech speed.\n\n"
            "6. Shift Mode\n"
            "• Full Voice Shift: lowers the entire speech signal.\n"
            "• Consonant Transposition: keeps natural voice pitch while shifting high consonants (>1800 Hz) down and mixing them back for clarity.\n\n"
            "7. Noise Gate (-60 to -15 dB)\n"
            "Mutes background hiss during pauses. Left (-60 dB) lets whispers through; right (-15 dB) passes only loud nearby speech.\n\n"
            "P.S. This project is in active development — unfortunately, true zero-latency "
            "realtime processing is not yet achieved. Contact the author at: "
            "hearassist@paaladin.ru | Latest releases on GitHub:\n"
            "https://github.com/PaaLadin/hear-assist"
        )
    }
}

KV = r'''
<AmplifierUI>:
    orientation: 'vertical'
    padding: '15dp'
    spacing: '6dp'

    canvas.before:
        Color:
            rgba: 0.045, 0.055, 0.075, 1
        Rectangle:
            pos: self.pos
            size: self.size

    # Шапка: Название + переключатель BY/RU/EN + кнопка О проекте
    BoxLayout:
        size_hint_y: None
        height: '36dp'
        spacing: '4dp'

        Label:
            text: 'HEAR ASSIST'
            font_size: '18sp'
            bold: True
            halign: 'left'
            text_size: self.size
            valign: 'middle'
            color: 0.25, 0.9, 0.65, 1

        Button:
            text: 'BY'
            font_size: '11sp'
            size_hint_x: None
            width: '34dp'
            background_normal: ''
            background_color: (0.15, 0.65, 0.45, 1) if root.lang == 'BY' else (0.15, 0.2, 0.25, 1)
            on_release: root.set_lang('BY')

        Button:
            text: 'RU'
            font_size: '11sp'
            size_hint_x: None
            width: '34dp'
            background_normal: ''
            background_color: (0.15, 0.65, 0.45, 1) if root.lang == 'RU' else (0.15, 0.2, 0.25, 1)
            on_release: root.set_lang('RU')

        Button:
            text: 'EN'
            font_size: '11sp'
            size_hint_x: None
            width: '34dp'
            background_normal: ''
            background_color: (0.15, 0.65, 0.45, 1) if root.lang == 'EN' else (0.15, 0.2, 0.25, 1)
            on_release: root.set_lang('EN')

        Button:
            text: root.t['about_btn']
            font_size: '11sp'
            size_hint_x: None
            width: '82dp'
            background_normal: ''
            background_color: 0.16, 0.22, 0.28, 1
            on_release: root.show_legal()

    # Выбор микрофона
    BoxLayout:
        size_hint_y: None
        height: '36dp'
        spacing: '8dp'

        Button:
            text: root.t['mic_phone']
            font_size: '12sp'
            background_normal: ''
            background_color: (0.15, 0.65, 0.45, 1) if root.mic_source == 'phone' else (0.15, 0.2, 0.25, 1)
            on_release: root.set_mic_source('phone')

        Button:
            text: root.t['mic_bt']
            font_size: '12sp'
            background_normal: ''
            background_color: (0.15, 0.65, 0.45, 1) if root.mic_source == 'bluetooth' else (0.15, 0.2, 0.25, 1)
            on_release: root.set_mic_source('bluetooth')

    # Общее усиление
    Label:
        text: f"{root.t['master']}: {master_slider.value:.1f}x"
        font_size: '12sp'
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
        height: '30dp'
        on_value: root.set_master(self.value)

    # Лево / Право
    BoxLayout:
        size_hint_y: None
        height: '48dp'
        spacing: '12dp'

        BoxLayout:
            orientation: 'vertical'
            Label:
                text: f"{root.t['left']}: {left_slider.value:.1f}x"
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
                text: f"{root.t['right']}: {right_slider.value:.1f}x"
                font_size: '12sp'
                color: 0.85, 0.9, 0.95, 1
            Slider:
                id: right_slider
                min: 0.0
                max: 5.0
                value: 1.0
                step: 0.1
                on_value: root.set_right(self.value)

    # Костный резонанс
    BoxLayout:
        size_hint_y: None
        height: '30dp'
        Label:
            text: root.t['bone_eq']
            font_size: '12sp'
            halign: 'left'
            text_size: self.size
            valign: 'middle'
            color: 0.75, 0.88, 0.95, 1
        Switch:
            id: bone_switch
            active: True
            size_hint_x: None
            width: '62dp'
            on_active: root.set_bone_eq(self.active)

    # Сдвиг тональности
    Label:
        text: f"{root.t['pitch']}: {int(pitch_slider.value * 100)}% ({root.t['pitch_hint']})"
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
        height: '30dp'
        on_value: root.set_pitch(self.value)

    # Режим сдвига
    BoxLayout:
        size_hint_y: None
        height: '34dp'
        spacing: '8dp'

        Button:
            text: root.t['mode_full']
            font_size: '11sp'
            background_normal: ''
            background_color: (0.18, 0.52, 0.72, 1) if root.shift_mode == 'full' else (0.15, 0.2, 0.25, 1)
            on_release: root.set_shift_mode('full')

        Button:
            text: root.t['mode_hf']
            font_size: '11sp'
            background_normal: ''
            background_color: (0.18, 0.52, 0.72, 1) if root.shift_mode == 'hf_mix' else (0.15, 0.2, 0.25, 1)
            on_release: root.set_shift_mode('hf_mix')

    # Noise Gate
    BoxLayout:
        size_hint_y: None
        height: '28dp'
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
            width: '62dp'
            on_active: root.set_gate_enabled(self.active)

    Slider:
        id: gate_slider
        min: -60
        max: -15
        value: -45
        step: 1
        size_hint_y: None
        height: '28dp'
        on_value: root.set_gate(self.value)

    # Кнопка запуска
    Button:
        text: root.t['stop'] if root.is_running else root.t['start']
        font_size: '15sp'
        bold: True
        size_hint_y: None
        height: '50dp'
        background_normal: ''
        background_color: (0.75, 0.2, 0.2, 1) if root.is_running else (0.08, 0.65, 0.42, 1)
        on_release: root.toggle_audio()

    # Статус и копирайт
    Label:
        id: status
        text: root.t['ready']
        font_size: '11sp'
        text_size: self.width, None
        halign: 'center'
        color: 0.9, 0.85, 0.5, 1
        size_hint_y: None
        height: '30dp'

    Label:
        text: root.t['footer']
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
    lang = StringProperty('RU')
    t = DictProperty(LANGS['RU'])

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

    def set_lang(self, code):
        if code in LANGS:
            self.lang = code
            self.t = LANGS[code]
            if not self.is_running:
                self.ids.status.text = self.t['ready']

    def initialize(self, dt):
        if not ANDROID:
            self.ids.status.text = 'Only for Android'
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
        self.ids.status.text = self.t['ready']
        Clock.schedule_interval(self.update_status, 0.4)

    def show_legal(self):
        box = BoxLayout(orientation='vertical', padding='12dp', spacing='10dp')
        scroll = ScrollView()
        lbl = Label(
            text=self.t['legal_text'],
            font_size='13sp',
            halign='left',
            valign='top',
            size_hint_y=None,
            color=(0.9, 0.94, 0.98, 1)
        )
        lbl.bind(width=lambda inst, w: setattr(inst, 'text_size', (w, None)))
        lbl.bind(texture_size=lambda inst, sz: setattr(inst, 'height', sz[1] + 10))
        scroll.add_widget(lbl)

        btns = BoxLayout(size_hint_y=None, height='44dp', spacing='8dp')
        more_btn = Button(
            text=self.t['more_btn'],
            font_size='13sp',
            background_normal='',
            background_color=(0.18, 0.52, 0.72, 1)
        )
        close_btn = Button(
            text=self.t['close_btn'],
            font_size='13sp',
            background_normal='',
            background_color=(0.15, 0.65, 0.45, 1)
        )
        btns.add_widget(more_btn)
        btns.add_widget(close_btn)

        box.add_widget(scroll)
        box.add_widget(btns)

        popup = Popup(
            title=self.t['legal_title'],
            content=box,
            size_hint=(0.94, 0.80)
        )
        close_btn.bind(on_release=popup.dismiss)
        more_btn.bind(on_release=lambda *args: (popup.dismiss(), self.show_guide()))
        popup.open()

    def show_guide(self):
        box = BoxLayout(orientation='vertical', padding='12dp', spacing='10dp')
        scroll = ScrollView()
        lbl = Label(
            text=self.t['guide_text'],
            font_size='12sp',
            halign='left',
            valign='top',
            size_hint_y=None,
            color=(0.9, 0.94, 0.98, 1)
        )
        lbl.bind(width=lambda inst, w: setattr(inst, 'text_size', (w, None)))
        lbl.bind(texture_size=lambda inst, sz: setattr(inst, 'height', sz[1] + 16))
        scroll.add_widget(lbl)

        close_btn = Button(
            text=self.t['close_btn'],
            font_size='13sp',
            size_hint_y=None,
            height='44dp',
            background_normal='',
            background_color=(0.15, 0.65, 0.45, 1)
        )
        box.add_widget(scroll)
        box.add_widget(close_btn)

        popup = Popup(
            title=self.t['guide_title'],
            content=box,
            size_hint=(0.95, 0.88)
        )
        close_btn.bind(on_release=popup.dismiss)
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
                self.ids.status.text = f'Error: {e}'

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
            self.ids.status.text = 'Allow microphone permission'
            return

        if not self.is_running:
            self.is_running = True
            self.settings['running'] = True
            self.write_settings()
            try:
                AudioService.start(PythonActivity.mActivity, '')
            except Exception as e:
                self.is_running = False
                self.settings['running'] = False
                self.ids.status.text = f'Start error: {e}'
        else:
            self.is_running = False
            self.settings['running'] = False
            self.write_settings()
            try:
                AudioService.stop(PythonActivity.mActivity)
            except Exception:
                pass
            self.ids.status.text = self.t['stopped']

    def update_status(self, dt):
        if not self.status_path or not os.path.exists(self.status_path):
            return
        try:
            with open(self.status_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            msg = data.get('message', '')
            if msg and self.is_running:
                self.ids.status.text = msg
        except Exception:
            pass

class HearAssistApp(App):
    def build(self):
        Builder.load_string(KV)
        return AmplifierUI()

if __name__ == '__main__':
    HearAssistApp().run()


