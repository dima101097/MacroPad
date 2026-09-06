# -*- coding: utf-8 -*-
"""Головне вікно конфігуратора."""

import copy
import os
import time

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import (
    QAction, QColor, QDesktopServices, QIcon, QPainter, QPixmap,
)
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QColorDialog, QComboBox, QDoubleSpinBox,
    QFileDialog, QGridLayout, QGroupBox, QHBoxLayout, QHeaderView,
    QInputDialog, QLabel, QLineEdit, QListWidget, QMainWindow, QMenu,
    QMessageBox, QPushButton, QRadioButton, QSlider, QSpinBox,
    QListWidgetItem, QStackedWidget, QSystemTrayIcon, QTableWidget,
    QTabWidget, QVBoxLayout, QWidget,
)

from . import (
    __version__, autostart, debuglog, profile_presets, protocol, theme,
    updates, winapps,
)
from .debuglog import logger
from .background import (
    ACTION_KINDS, DOUBLE_PRESS_SEC, FREE_KEY_TO_HID, FREE_KEYS, KEYBOARD_OK,
    BackgroundConfig, GlobalListener, execute_action,
)
from .device import MacroPadDevice
from .keycodes import (
    HID_KEYS, HOTKEY_PRESETS, MOD_NAMES, PRESETS, SYSTEM_PRESETS, step_text,
)
from .layouts import LAYOUTS, action_label, layout_for_pid
from .model import Binding, Profile, profiles_dir
from .osd import Osd
from .widgets import HotkeyCaptureEdit, KeyboardView, KeyCaptureEdit

AUTOSAVE = "_autosave.json"
BG_CONFIG = "_background.json"


def _app_icon():
    pm = QPixmap(64, 64)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor("#2f66cc"))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(4, 4, 56, 56, 14, 14)
    p.setPen(QColor("#ffffff"))
    f = p.font()
    f.setPointSize(28)
    f.setBold(True)
    p.setFont(f)
    p.drawText(pm.rect(), Qt.AlignCenter, "M")
    p.end()
    return QIcon(pm)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("МакроПад — конфігуратор")
        self.setWindowIcon(_app_icon())

        self.device = MacroPadDevice()
        self.layout_def = LAYOUTS["6btn_1knob"]
        self.profile = Profile(self.layout_def.id)
        self.current_layer = 1
        self.current_action = None
        self._loading_ui = False
        self._really_quit = False
        self._tray_notified = False

        # фоновий режим
        self.bg = BackgroundConfig.load(self._bg_config_path())
        if self.bg.debug:
            debuglog.enable()
        logger.info("Запуск програми")
        self.listener = GlobalListener(self)
        self.listener.pressed.connect(self._bg_key_pressed)
        self.osd = Osd()
        self._last_press = {}        # {дія: час останнього натискання}
        self._pending_single = None  # токен відкладеної одиночної дії
        self._bg_loading = False
        self._bg_action = None  # вибраний елемент на вкладці фонового режиму
        self._base_active = self.bg.active  # «ручний» профіль для повернення
        self._last_fg_exe = None
        self._device_was_connected = False
        self._last_flashed = None  # ім'я останнього прошитого профілю

        self._build_ui()
        self._apply_theme()
        self._build_tray()
        self._load_autosave()
        self._apply_layout(self.layout_def, keep_profile=True)
        self._refresh_profile_list()

        if self.bg.enabled and KEYBOARD_OK:
            self.chk_bg.setChecked(True)  # запустить слухач через сигнал

        self._reconnect_timer = QTimer(self)
        self._reconnect_timer.timeout.connect(self._try_connect)
        self._reconnect_timer.start(2500)
        self._try_connect()

        # стеження за активним вікном (автоперемикання профілів)
        self._fg_timer = QTimer(self)
        self._fg_timer.timeout.connect(self._fg_tick)
        self._fg_timer.start(700)

    # ----------------------------------------------------------------- UI --

    def _build_ui(self):
        tabs = QTabWidget()
        tabs.addTab(self._build_hw_tab(), "Прошивка клавіатури")
        tabs.addTab(self._build_bg_tab(), "Фоновий режим")
        tabs.addTab(self._build_flash_tab(), "Профільна прошивка")
        tabs.addTab(self._build_settings_tab(), "Налаштування")
        tabs.addTab(self._build_about_tab(), "Про програму")
        self.setCentralWidget(tabs)
        self.statusBar().showMessage("Готово")

    def _build_hw_tab(self):
        central = QWidget()
        root = QHBoxLayout(central)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(14)

        # ---------------- ліва колонка: пристрій, розкладка, макет, LED
        left = QVBoxLayout()
        left.setSpacing(10)

        conn_row = QHBoxLayout()
        self.lbl_status = QLabel("🔌 Пошук клавіатури…")
        self.lbl_status.setObjectName("status")
        btn_refresh = QPushButton("Оновити")
        btn_refresh.setFixedWidth(90)
        btn_refresh.clicked.connect(self._try_connect)
        conn_row.addWidget(self.lbl_status, 1)
        conn_row.addWidget(btn_refresh)
        left.addLayout(conn_row)

        layout_row = QHBoxLayout()
        layout_row.addWidget(QLabel("Клавіатура:"))
        self.cmb_layout = QComboBox()
        for lid, ld in LAYOUTS.items():
            self.cmb_layout.addItem(ld.name, lid)
        self.cmb_layout.currentIndexChanged.connect(self._layout_changed)
        layout_row.addWidget(self.cmb_layout, 1)
        left.addLayout(layout_row)

        self.layer_box = QHBoxLayout()
        self.layer_box.addWidget(QLabel("Шар:"))
        self.layer_group = QButtonGroup(self)
        self.layer_buttons = []
        for i in range(1, 4):
            rb = QRadioButton(f"{i}")
            self.layer_group.addButton(rb, i)
            self.layer_box.addWidget(rb)
            self.layer_buttons.append(rb)
        self.layer_box.addStretch(1)
        self.layer_group.idClicked.connect(self._layer_changed)
        left.addLayout(self.layer_box)

        self.kb_view = KeyboardView()
        self.kb_view.actionSelected.connect(self._action_selected)
        left.addWidget(self.kb_view)

        # LED
        self.led_group = QGroupBox("Підсвітка")
        led_l = QHBoxLayout(self.led_group)
        led_l.addWidget(QLabel("Режим:"))
        self.cmb_led_mode = QComboBox()
        led_l.addWidget(self.cmb_led_mode)
        self.lbl_led_color = QLabel("Колір:")
        led_l.addWidget(self.lbl_led_color)
        self.cmb_led_color = QComboBox()
        for cid, (name, _) in protocol.LED_COLORS.items():
            self.cmb_led_color.addItem(name, cid)
        led_l.addWidget(self.cmb_led_color)
        btn_led = QPushButton("Застосувати")
        btn_led.clicked.connect(self._write_led)
        led_l.addWidget(btn_led)
        led_l.addStretch(1)
        left.addWidget(self.led_group)
        left.addStretch(1)

        # ---------------- права колонка: редактор дії, профілі
        right = QVBoxLayout()
        right.setSpacing(10)

        self.edit_group = QGroupBox("Налаштування")
        eg = QVBoxLayout(self.edit_group)

        type_row = QHBoxLayout()
        type_row.addWidget(QLabel("Тип дії:"))
        self.cmb_kind = QComboBox()
        self.cmb_kind.addItem("Комбінації клавіш", "keys")
        self.cmb_kind.addItem("Медіа", "media")
        self.cmb_kind.addItem("Миша", "mouse")
        self.cmb_kind.currentIndexChanged.connect(self._kind_changed)
        type_row.addWidget(self.cmb_kind, 1)
        eg.addLayout(type_row)

        self.stack = QStackedWidget()

        # --- сторінка "клавіші"
        keys_page = QWidget()
        kp = QVBoxLayout(keys_page)
        kp.setContentsMargins(0, 4, 0, 0)
        self.capture = KeyCaptureEdit()
        self.capture.captured.connect(self._step_captured)
        kp.addWidget(self.capture)

        preset_row = QHBoxLayout()
        preset_row.addWidget(QLabel("Готові:"))
        self.cmb_presets = QComboBox()
        for label, steps in PRESETS:
            self.cmb_presets.addItem(label, steps)
        preset_row.addWidget(self.cmb_presets, 1)
        btn_preset = QPushButton("Додати")
        btn_preset.clicked.connect(self._add_preset)
        preset_row.addWidget(btn_preset)
        kp.addLayout(preset_row)

        manual_row = QHBoxLayout()
        self.cmb_manual_key = QComboBox()
        for name, code in HID_KEYS.items():
            self.cmb_manual_key.addItem(name, code)
        manual_row.addWidget(self.cmb_manual_key, 1)
        self.manual_mod_boxes = []
        for bit, name in MOD_NAMES:
            cb = QCheckBox(name)
            cb.setProperty("bit", bit)
            self.manual_mod_boxes.append(cb)
            manual_row.addWidget(cb)
        btn_add = QPushButton("Додати")
        btn_add.clicked.connect(self._manual_add)
        manual_row.addWidget(btn_add)
        kp.addLayout(manual_row)

        self.steps_list = QListWidget()
        self.steps_list.setMaximumHeight(150)
        kp.addWidget(self.steps_list)

        steps_btns = QHBoxLayout()
        self.lbl_steps = QLabel("")
        steps_btns.addWidget(self.lbl_steps, 1)
        b_del = QPushButton("Видалити крок")
        b_del.clicked.connect(self._delete_step)
        b_clr = QPushButton("Очистити")
        b_clr.clicked.connect(self._clear_steps)
        steps_btns.addWidget(b_del)
        steps_btns.addWidget(b_clr)
        kp.addLayout(steps_btns)

        delay_row = QHBoxLayout()
        self.lbl_delay = QLabel("Затримка між натисканнями (мс):")
        delay_row.addWidget(self.lbl_delay)
        self.spin_delay = QSpinBox()
        self.spin_delay.setRange(0, 65535)
        self.spin_delay.valueChanged.connect(self._binding_edited)
        delay_row.addWidget(self.spin_delay)
        delay_row.addStretch(1)
        kp.addLayout(delay_row)
        self.stack.addWidget(keys_page)

        # --- сторінка "медіа"
        media_page = QWidget()
        mp = QVBoxLayout(media_page)
        mp.setContentsMargins(0, 4, 0, 0)
        self.cmb_media = QComboBox()
        for mid, (name, _) in protocol.MEDIA_KEYS.items():
            self.cmb_media.addItem(name, mid)
        self.cmb_media.currentIndexChanged.connect(self._binding_edited)
        mp.addWidget(self.cmb_media)
        mp.addStretch(1)
        self.stack.addWidget(media_page)

        # --- сторінка "миша"
        mouse_page = QWidget()
        mo = QVBoxLayout(mouse_page)
        mo.setContentsMargins(0, 4, 0, 0)
        self.cmb_mouse = QComboBox()
        for mid, (name, _b, _s) in protocol.MOUSE_BUTTONS.items():
            self.cmb_mouse.addItem(name, mid)
        self.cmb_mouse.currentIndexChanged.connect(self._binding_edited)
        mo.addWidget(self.cmb_mouse)
        mouse_mod_row = QHBoxLayout()
        mouse_mod_row.addWidget(QLabel("Модифікатори:"))
        self.mouse_mod_boxes = []
        for bit, name in MOD_NAMES:
            cb = QCheckBox(name)
            cb.setProperty("bit", bit)
            cb.toggled.connect(self._binding_edited)
            self.mouse_mod_boxes.append(cb)
            mouse_mod_row.addWidget(cb)
        mouse_mod_row.addStretch(1)
        mo.addLayout(mouse_mod_row)
        mo.addStretch(1)
        self.stack.addWidget(mouse_page)

        eg.addWidget(self.stack)

        self.btn_write_one = QPushButton("⬇  Записати цю дію в клавіатуру")
        self.btn_write_one.setObjectName("accent")
        self.btn_write_one.clicked.connect(self._write_current)
        eg.addWidget(self.btn_write_one)

        clear_row = QHBoxLayout()
        btn_clear_one = QPushButton("🧹 Очистити цю кнопку")
        btn_clear_one.setToolTip(
            "Записати в клавіатуру порожню дію — кнопка перестане "
            "щось робити")
        btn_clear_one.clicked.connect(self._clear_current_on_device)
        clear_row.addWidget(btn_clear_one)
        btn_clear_all = QPushButton("Очистити всі")
        btn_clear_all.setToolTip(
            "Очистити всі кнопки та енкодер на поточному шарі")
        btn_clear_all.clicked.connect(self._clear_all_on_device)
        clear_row.addWidget(btn_clear_all)
        eg.addLayout(clear_row)
        right.addWidget(self.edit_group)

        # --- профілі (апаратні)
        prof_group = QGroupBox("Профілі прошивки")
        pg = QVBoxLayout(prof_group)

        set_row = QHBoxLayout()
        set_row.addWidget(QLabel("Готовий набір:"))
        self.cmb_kb_preset = QComboBox()
        self.cmb_kb_preset.setToolTip(
            "Заповнити всі кнопки та енкодер готовим набором дій")
        set_row.addWidget(self.cmb_kb_preset, 1)
        btn_set = QPushButton("Застосувати")
        btn_set.clicked.connect(self._apply_kb_preset)
        set_row.addWidget(btn_set)
        pg.addLayout(set_row)
        prof_row = QHBoxLayout()
        self.cmb_profiles = QComboBox()
        prof_row.addWidget(self.cmb_profiles, 1)
        b_load = QPushButton("Завантажити")
        b_load.clicked.connect(self._load_selected_profile)
        prof_row.addWidget(b_load)
        pg.addLayout(prof_row)

        prof_btns = QHBoxLayout()
        b_save = QPushButton("Зберегти як…")
        b_save.clicked.connect(self._save_profile_as)
        b_import = QPushButton("З файлу…")
        b_import.clicked.connect(self._import_profile)
        b_delete = QPushButton("Видалити")
        b_delete.clicked.connect(self._delete_profile)
        prof_btns.addWidget(b_save)
        prof_btns.addWidget(b_import)
        prof_btns.addWidget(b_delete)
        pg.addLayout(prof_btns)
        right.addWidget(prof_group)

        self.btn_write_all = QPushButton("⚡  Записати ВСЕ в клавіатуру")
        self.btn_write_all.setObjectName("accent")
        self.btn_write_all.clicked.connect(self._write_all)
        right.addWidget(self.btn_write_all)

        hint = QLabel("Порада: для роботи з програмними профілями без "
                      "перепрошивки перейдіть на вкладку «Фоновий режим» — "
                      "там клавіатура прошивається один раз вільними кодами "
                      "F13–F24, а дії виконує програма.")
        hint.setWordWrap(True)
        hint.setObjectName("hint")
        right.addWidget(hint)
        right.addStretch(1)

        root.addLayout(left)
        root.addLayout(right, 1)
        return central

    # ----------------------------------------------------- вкладка фону --

    def _build_bg_tab(self):
        page = QWidget()
        root = QVBoxLayout(page)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        # ---- верхня панель: вмикач, статус, прошивка
        bar = QHBoxLayout()
        self.chk_bg = QCheckBox("Фоновий режим")
        self.chk_bg.setToolTip("Глобальне перехоплення вільних кодів F13–F24")
        self.chk_bg.toggled.connect(self._bg_toggled)
        bar.addWidget(self.chk_bg)
        self.lbl_bg_status = QLabel("Вимкнено")
        self.lbl_bg_status.setObjectName("hint")
        bar.addWidget(self.lbl_bg_status, 1)
        bar.addWidget(QLabel("Підсвітка:"))
        self.cmb_flash_led = QComboBox()
        self.cmb_flash_led.setToolTip(
            "Анімація підсвітки, яка запишеться разом із вільними кодами")
        self.cmb_flash_led.currentIndexChanged.connect(
            self._flash_led_changed)
        bar.addWidget(self.cmb_flash_led)
        self.cmb_flash_led_color = QComboBox()
        self.cmb_flash_led_color.setToolTip("Колір підсвітки")
        for cid, (cname, _cv) in protocol.LED_COLORS.items():
            self.cmb_flash_led_color.addItem(cname, cid)
        self.cmb_flash_led_color.currentIndexChanged.connect(
            self._flash_led_changed)
        bar.addWidget(self.cmb_flash_led_color)
        btn_flash = QPushButton("⚡  Прошити вільні коди")
        btn_flash.setObjectName("accent")
        btn_flash.setToolTip(
            "Одноразово записує у клавіатуру коди F13–F24 — далі всі дії "
            "виконує програма, без перепрошивки")
        btn_flash.clicked.connect(self._flash_free_codes)
        bar.addWidget(btn_flash)
        root.addLayout(bar)

        if not KEYBOARD_OK:
            self.chk_bg.setEnabled(False)
            self.lbl_bg_status.setText(
                "⚠ Бібліотеку «keyboard» не встановлено — виконайте "
                "run.bat або: py -3 -m pip install keyboard")

        # ---- дві колонки: зліва профілі й перемикання, справа таблиця дій
        body = QHBoxLayout()
        body.setSpacing(10)
        left = QVBoxLayout()
        left.setSpacing(10)

        g_prof = QGroupBox("Профілі")
        pg = QVBoxLayout(g_prof)
        self.lst_profiles = QListWidget()
        self.lst_profiles.setMinimumWidth(270)
        self.lst_profiles.currentRowChanged.connect(
            self._app_profile_selected)
        self.lst_profiles.itemDoubleClicked.connect(
            lambda _i: self._app_profile_rename())
        self.lst_profiles.itemChanged.connect(self._profile_toggled)
        self.lst_profiles.setToolTip(
            "Галочка вмикає/вимикає профіль, подвійний клік — перейменувати")
        pg.addWidget(self.lst_profiles, 1)

        tools = QHBoxLayout()
        for text, tip, slot in (
                ("＋", "Додати профіль", self._app_profile_add),
                ("⧉", "Копіювати профіль", self._app_profile_copy),
                ("✎", "Перейменувати (або подвійний клік)",
                 self._app_profile_rename),
                ("🗑", "Видалити профіль", self._app_profile_delete)):
            b = QPushButton(text)
            b.setFixedWidth(46)
            b.setToolTip(tip)
            b.clicked.connect(slot)
            tools.addWidget(b)
        tools.addStretch(1)
        pg.addLayout(tools)

        pg.addWidget(QLabel("Вмикати для програми:"))
        self.edit_app = QLineEdit()
        self.edit_app.setPlaceholderText("напр. photoshop.exe")
        self.edit_app.editingFinished.connect(self._app_binding_changed)
        pg.addWidget(self.edit_app)
        arow = QHBoxLayout()
        b_pick = QPushButton("З запущених…")
        b_pick.clicked.connect(self._pick_running_app)
        arow.addWidget(b_pick, 1)
        b_clear = QPushButton("✕")
        b_clear.setFixedWidth(34)
        b_clear.setToolTip("Прибрати прив'язку до програми")
        b_clear.clicked.connect(self._clear_app_binding)
        arow.addWidget(b_clear)
        pg.addLayout(arow)
        left.addWidget(g_prof, 1)

        g_sw = QGroupBox("Перемикання (для всіх профілів)")
        sw = QVBoxLayout(g_sw)
        sw.addWidget(QLabel("Подвійне натискання:"))
        self.cmb_switch = QComboBox()
        self.cmb_switch.currentIndexChanged.connect(self._switch_changed)
        sw.addWidget(self.cmb_switch)
        self.chk_auto = QCheckBox("Автоперемикання за активним вікном")
        self.chk_auto.setToolTip(
            "Профіль з прив'язкою вмикається, коли його програма активна; "
            "програма без прив'язки повертає профіль, вибраний вручну")
        self.chk_auto.toggled.connect(self._auto_switch_toggled)
        sw.addWidget(self.chk_auto)
        left.addWidget(g_sw)

        left_wrap = QWidget()
        left_wrap.setLayout(left)
        left_wrap.setFixedWidth(320)
        body.addWidget(left_wrap)

        # ---- права колонка: макет клавіатури + редактор дії
        right = QVBoxLayout()
        right.setSpacing(10)

        self.g_bg_kb = QGroupBox("Профіль")
        kbv = QVBoxLayout(self.g_bg_kb)
        self.kb_view_bg = KeyboardView()
        self.kb_view_bg.actionSelected.connect(self._bg_action_selected)
        kbv.addWidget(self.kb_view_bg)
        right.addWidget(self.g_bg_kb)

        self.g_bg_edit = QGroupBox("Дія")
        eg = QGridLayout(self.g_bg_edit)
        eg.setVerticalSpacing(8)

        eg.addWidget(QLabel("Тип дії:"), 0, 0)
        self.cmb_bg_kind = QComboBox()
        for kid, kname in ACTION_KINDS.items():
            self.cmb_bg_kind.addItem(kname, kid)
        self.cmb_bg_kind.currentIndexChanged.connect(self._bg_kind_changed)
        eg.addWidget(self.cmb_bg_kind, 0, 1)

        self.lbl_bg_preset = QLabel("Готові:")
        eg.addWidget(self.lbl_bg_preset, 1, 0)
        prow = QHBoxLayout()
        self.cmb_bg_preset = QComboBox()
        prow.addWidget(self.cmb_bg_preset, 1)
        self.btn_bg_preset = QPushButton("Застосувати")
        self.btn_bg_preset.clicked.connect(self._bg_apply_preset)
        prow.addWidget(self.btn_bg_preset)
        eg.addLayout(prow, 1, 1)

        eg.addWidget(QLabel("Значення:"), 2, 0)
        vrow = QHBoxLayout()
        self.edit_bg_value = HotkeyCaptureEdit()
        self.edit_bg_value.editingFinished.connect(self._bg_value_changed)
        vrow.addWidget(self.edit_bg_value, 1)
        self.btn_bg_capture = QPushButton("⌨ Захопити")
        self.btn_bg_capture.setToolTip(
            "Натисніть, а потім введіть комбінацію з клавіатури")
        self.btn_bg_capture.clicked.connect(
            lambda: self.edit_bg_value.start_capture())
        vrow.addWidget(self.btn_bg_capture)
        self.btn_bg_browse = QPushButton("Огляд…")
        self.btn_bg_browse.clicked.connect(self._bg_browse_file)
        vrow.addWidget(self.btn_bg_browse)
        eg.addLayout(vrow, 2, 1)

        eg.addWidget(QLabel("Код клавіші:"), 3, 0)
        crow = QHBoxLayout()
        self.cmb_bg_code = QComboBox()
        for k in FREE_KEYS:
            self.cmb_bg_code.addItem(k.upper(), k)
        self.cmb_bg_code.currentIndexChanged.connect(self._bg_code_changed)
        self.cmb_bg_code.setToolTip(
            "Який вільний код надсилає ця кнопка (прошивається у клавіатуру)")
        crow.addWidget(self.cmb_bg_code)
        self.lbl_bg_note = QLabel("")
        self.lbl_bg_note.setObjectName("hint")
        crow.addWidget(self.lbl_bg_note, 1)
        eg.addLayout(crow, 3, 1)

        self.chk_bg_dbl = QCheckBox("Окрема дія на подвійне натискання")
        self.chk_bg_dbl.toggled.connect(self._bg_double_enabled_toggled)
        eg.addWidget(self.chk_bg_dbl, 4, 0, 1, 2)

        self.lbl_bg_dbl_kind = QLabel("Подвійне — тип:")
        eg.addWidget(self.lbl_bg_dbl_kind, 5, 0)
        self.cmb_bg_dbl_kind = QComboBox()
        for kid, kname in ACTION_KINDS.items():
            self.cmb_bg_dbl_kind.addItem(kname, kid)
        self.cmb_bg_dbl_kind.currentIndexChanged.connect(
            self._bg_double_changed)
        eg.addWidget(self.cmb_bg_dbl_kind, 5, 1)

        self.lbl_bg_dbl_val = QLabel("Подвійне — значення:")
        eg.addWidget(self.lbl_bg_dbl_val, 6, 0)
        drow = QHBoxLayout()
        self.edit_bg_dbl_value = HotkeyCaptureEdit()
        self.edit_bg_dbl_value.editingFinished.connect(self._bg_double_changed)
        drow.addWidget(self.edit_bg_dbl_value, 1)
        self.btn_bg_dbl_capture = QPushButton("⌨ Захопити")
        self.btn_bg_dbl_capture.clicked.connect(
            lambda: self.edit_bg_dbl_value.start_capture())
        drow.addWidget(self.btn_bg_dbl_capture)
        eg.addLayout(drow, 6, 1)

        self.lbl_layout_warn = QLabel("")
        self.lbl_layout_warn.setWordWrap(True)
        self.lbl_layout_warn.setObjectName("warn")
        self.lbl_layout_warn.setVisible(False)
        eg.addWidget(self.lbl_layout_warn, 7, 0, 1, 2)

        eg.setColumnStretch(1, 1)
        right.addWidget(self.g_bg_edit)
        right.addStretch(1)
        body.addLayout(right, 1)

        root.addLayout(body, 1)
        return page

    # ---------------------------------------- вкладка профільної прошивки --

    def _build_flash_tab(self):
        page = QWidget()
        root = QVBoxLayout(page)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        bar = QHBoxLayout()
        self.chk_flash_mode = QCheckBox(
            "Автопрошивка профілів за активною програмою")
        self.chk_flash_mode.setToolTip(
            "Коли активним стає вікно програми з правила — відповідний "
            "профіль записується у пам'ять клавіатури. Взаємовиключний "
            "з фоновим режимом.")
        self.chk_flash_mode.toggled.connect(self._flash_mode_toggled)
        bar.addWidget(self.chk_flash_mode)
        self.lbl_flash_status = QLabel("Вимкнено")
        self.lbl_flash_status.setObjectName("hint")
        bar.addWidget(self.lbl_flash_status, 1)
        self.chk_flash_notify = QCheckBox("Сповіщення про прошивку")
        self.chk_flash_notify.setToolTip(
            "Показувати повідомлення на екрані, коли профіль записується "
            "у клавіатуру")
        self.chk_flash_notify.toggled.connect(self._flash_notify_toggled)
        bar.addWidget(self.chk_flash_notify)
        root.addLayout(bar)

        hint = QLabel(
            "Профілі — це збережені набори з вкладки «Прошивка клавіатури» "
            "(кнопка «Зберегти як…»), разом із підсвіткою. Активне вікно з "
            "правила → у клавіатуру прошивається його профіль; жодне правило "
            "не підходить → прошивається загальний профіль. Клавіші працюють "
            "апаратно (без перехоплення) — програма лише перепрошиває "
            "клавіатуру при зміні вікна.")
        hint.setWordWrap(True)
        hint.setObjectName("hint")
        root.addWidget(hint)

        grow = QHBoxLayout()
        grow.addWidget(QLabel("Загальний профіль (коли інші не задіяні):"))
        self.cmb_flash_general = QComboBox()
        self.cmb_flash_general.currentIndexChanged.connect(
            self._flash_general_changed)
        grow.addWidget(self.cmb_flash_general, 1)
        root.addLayout(grow)

        g = QGroupBox("Правила: програма → профіль")
        gv = QVBoxLayout(g)
        self.tbl_rules = QTableWidget(0, 5)
        self.tbl_rules.setHorizontalHeaderLabels(
            ["Увімк.", "Програма (exe)", "Профіль", "", ""])
        hdr = self.tbl_rules.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(1, QHeaderView.Stretch)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.tbl_rules.verticalHeader().setVisible(False)
        self.tbl_rules.verticalHeader().setDefaultSectionSize(36)
        self.tbl_rules.setSelectionMode(QTableWidget.NoSelection)
        self.tbl_rules.setShowGrid(False)
        gv.addWidget(self.tbl_rules, 1)
        b_add = QPushButton("＋ Додати правило")
        b_add.clicked.connect(self._flash_rule_add)
        gv.addWidget(b_add)
        root.addWidget(g, 1)
        return page

    def _saved_profiles(self):
        d = profiles_dir()
        return [f[:-5] for f in sorted(os.listdir(d))
                if f.endswith(".json") and not f.startswith("_")]

    def _reload_flash_ui(self):
        was_loading = self._bg_loading
        self._bg_loading = True
        names = self._saved_profiles()
        fm = self.bg.flash_mode

        self.chk_flash_mode.setChecked(bool(fm.get("enabled")))
        self.cmb_flash_general.clear()
        self.cmb_flash_general.addItem("— не задано —", "")
        for n in names:
            self.cmb_flash_general.addItem(n, n)
        gi = self.cmb_flash_general.findData(fm.get("general", ""))
        self.cmb_flash_general.setCurrentIndex(max(gi, 0))

        self.chk_flash_notify.setChecked(bool(fm.get("notify", True)))

        rules = fm.get("rules", [])
        self.tbl_rules.setRowCount(len(rules))
        for row, rule in enumerate(rules):
            on = self.bg.is_on(rule)

            chk = QCheckBox()
            chk.setChecked(on)
            chk.setToolTip("Задіяти це правило")
            chk.toggled.connect(
                lambda v, row=row: self._flash_rule_toggled(row, v))
            holder = QWidget()
            hl = QHBoxLayout(holder)
            hl.setContentsMargins(10, 0, 6, 0)
            hl.addWidget(chk)
            self.tbl_rules.setCellWidget(row, 0, holder)

            e = QLineEdit(rule.get("app", ""))
            e.setPlaceholderText("напр. photoshop.exe")
            e.setEnabled(on)
            e.editingFinished.connect(
                lambda row=row, e=e: self._flash_rule_app_changed(row, e))
            self.tbl_rules.setCellWidget(row, 1, e)

            cmb = QComboBox()
            for n in names:
                cmb.addItem(n, n)
            ci = cmb.findData(rule.get("profile", ""))
            cmb.setCurrentIndex(max(ci, 0))
            cmb.setEnabled(on)
            cmb.currentIndexChanged.connect(
                lambda _i, row=row, c=cmb:
                self._flash_rule_profile_changed(row, c))
            self.tbl_rules.setCellWidget(row, 2, cmb)

            bp = QPushButton("З запущених…")
            bp.setEnabled(on)
            bp.clicked.connect(lambda _=False, row=row:
                               self._flash_rule_pick(row))
            self.tbl_rules.setCellWidget(row, 3, bp)
            bd = QPushButton("🗑")
            bd.setFixedWidth(40)
            bd.setToolTip("Видалити правило")
            bd.clicked.connect(lambda _=False, row=row:
                               self._flash_rule_del(row))
            self.tbl_rules.setCellWidget(row, 4, bd)

        self._update_flash_status()
        self._bg_loading = was_loading

    def _update_flash_status(self):
        if not self.bg.flash_mode.get("enabled"):
            self.lbl_flash_status.setText("Вимкнено")
        elif not self.device.is_connected:
            self.lbl_flash_status.setText(
                "🕓 Клавіатуру не підключено — прошивка призупинена")
        else:
            self.lbl_flash_status.setText(
                f"🟢 Активно · прошито: {self._last_flashed or '—'}")

    def _flash_notify_toggled(self, on):
        if self._bg_loading:
            return
        self.bg.flash_mode["notify"] = on
        self._save_bg()

    def _flash_rule_toggled(self, row, on):
        if self._bg_loading:
            return
        rules = self.bg.flash_mode.get("rules", [])
        if 0 <= row < len(rules):
            rules[row]["enabled"] = on
            self._save_bg()
            self._last_fg_exe = None
            self._reload_flash_ui()

    def _flash_mode_toggled(self, on):
        if self._bg_loading:
            return
        self.bg.flash_mode["enabled"] = on
        if on and self.chk_bg.isChecked():
            self.chk_bg.setChecked(False)  # режими взаємовиключні
            self.statusBar().showMessage(
                "Фоновий режим вимкнено: режими взаємовиключні", 5000)
        self._save_bg()
        self._last_flashed = None
        self._last_fg_exe = None
        logger.info("Профільна прошивка: %s",
                    "увімкнено" if on else "вимкнено")
        self._reload_flash_ui()

    def _flash_general_changed(self):
        if self._bg_loading:
            return
        self.bg.flash_mode["general"] = (
            self.cmb_flash_general.currentData() or "")
        self._save_bg()
        self._last_flashed = None
        self._last_fg_exe = None

    def _flash_rule_add(self):
        names = self._saved_profiles()
        if not names:
            QMessageBox.information(
                self, "Немає профілів",
                "Спершу збережіть хоча б один профіль на вкладці «Прошивка "
                "клавіатури» (кнопка «Зберегти як…»).")
            return
        self.bg.flash_mode.setdefault("rules", []).append(
            {"app": "", "profile": names[0], "enabled": True})
        self._save_bg()
        self._reload_flash_ui()

    def _flash_rule_del(self, row):
        rules = self.bg.flash_mode.get("rules", [])
        if 0 <= row < len(rules):
            del rules[row]
            self._save_bg()
            self._last_fg_exe = None
            self._reload_flash_ui()

    def _flash_rule_app_changed(self, row, edit):
        if self._bg_loading:
            return
        rules = self.bg.flash_mode.get("rules", [])
        if 0 <= row < len(rules):
            rules[row]["app"] = edit.text().strip()
            self._save_bg()
            self._last_fg_exe = None

    def _flash_rule_profile_changed(self, row, cmb):
        if self._bg_loading:
            return
        rules = self.bg.flash_mode.get("rules", [])
        if 0 <= row < len(rules):
            rules[row]["profile"] = cmb.currentData()
            self._save_bg()
            self._last_flashed = None
            self._last_fg_exe = None

    def _flash_rule_pick(self, row):
        apps = winapps.list_window_apps()
        if not apps:
            self.statusBar().showMessage("Вікон не знайдено", 4000)
            return
        items = [f"{exe}  —  {title[:70]}" for exe, title in apps]
        item, ok = QInputDialog.getItem(
            self, "Запущені програми", "Виберіть програму:", items, 0, False)
        if not ok or not item:
            return
        rules = self.bg.flash_mode.get("rules", [])
        if 0 <= row < len(rules):
            rules[row]["app"] = item.split("  —  ", 1)[0]
            self._save_bg()
            self._last_fg_exe = None
            self._reload_flash_ui()

    # --- виконання профільної прошивки ---

    def _compose_full_profile(self, prof):
        layout = LAYOUTS.get(prof.layout_id, self.layout_def)
        proto, rid = self._proto_args()
        reports = []
        for layer, acts in sorted(prof.bindings.items()):
            if layer > layout.layers:
                continue
            for action, b in sorted(acts.items()):
                if b.is_empty():
                    continue
                delay = b.delay if layout.delay_support else 0
                reports += protocol.compose(
                    proto, b.kind, rid, action, layer,
                    sequence=b.steps, delay=delay, media_id=b.media_id,
                    mouse_id=b.safe_mouse_id(), mods=b.mouse_mods)
        for layer, led in sorted(prof.led.items()):
            if layer > layout.layers:
                continue
            color = protocol.LED_COLORS.get(
                led.get("color", "random"), ("", 0))[1]
            reports += protocol.compose_led(
                proto, rid, layer, int(led.get("mode", 0)), color)
        return reports

    def _flash_profile_by_name(self, name, reason=""):
        path = os.path.join(profiles_dir(), f"{name}.json")
        if not os.path.exists(path):
            logger.error("Профіль «%s» не знайдено (%s)", name, path)
            self.lbl_flash_status.setText(f"⚠ Профіль «{name}» не знайдено")
            return False
        try:
            prof = Profile.load(path)
        except (OSError, ValueError):
            logger.exception("Не вдалося прочитати профіль «%s»", name)
            return False
        reports = self._compose_full_profile(prof)
        if not reports:
            logger.info("Профіль «%s» порожній — прошивати нічого", name)
            self._last_flashed = name
            return True
        if not self.device.is_connected and not self.device.connect():
            self._update_flash_status()
            logger.error("Прошивка «%s»: клавіатури немає", name)
            return False
        if self.device.write_reports(reports):
            self._last_flashed = name
            self._update_flash_status()
            logger.info("Прошито профіль «%s» (%s), звітів: %d",
                        name, reason, len(reports))
            if self.bg.flash_mode.get("notify", True):
                self.osd.show_message(name,
                                      f"⚡ прошито в клавіатуру · {reason}")
            return True
        self.lbl_flash_status.setText("⚠ Помилка запису у клавіатуру")
        return False

    def _flash_for_exe(self, exe):
        if not self.device.is_connected:
            self._update_flash_status()  # без клавіатури режим не працює
            return
        fm = self.bg.flash_mode
        target = None
        reason = ""
        for rule in fm.get("rules", []):
            if not self.bg.is_on(rule):
                continue
            app = (rule.get("app") or "").strip().lower()
            if app and app in exe:
                target = rule.get("profile")
                reason = f"активна {exe}"
                break
        if not target:
            target = fm.get("general") or ""
            reason = "загальний профіль"
        if not target or target == self._last_flashed:
            return
        self._flash_profile_by_name(target, reason)

    def _check_updates(self):
        self.lbl_update.setText("Перевіряю…")
        QApplication.processEvents()
        status, version, url, notes = updates.check_latest()
        logger.info("Перевірка оновлень: %s (%s)", status, version)
        if status == "update":
            self.lbl_update.setText(
                f"🔔 Доступна версія {version} — відкрити сторінку релізів?")
            if QMessageBox.question(
                    self, "Доступне оновлення",
                    f"Знайдено версію {version} (у вас {__version__})."
                    f"\n{(notes or '')[:400]}\n\n"
                    f"Відкрити сторінку завантаження?") == QMessageBox.Yes:
                QDesktopServices.openUrl(QUrl(url))
        elif status in ("up_to_date", "no_releases"):
            extra = " (релізів ще немає)" if status == "no_releases" else ""
            self.lbl_update.setText(
                f"✔ У вас найновіша версія ({__version__}){extra}")
        elif status == "not_configured":
            self.lbl_update.setText("ℹ " + notes)
        else:
            self.lbl_update.setText("⚠ " + notes)

    def _build_settings_tab(self):
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(10)
        cols = QHBoxLayout()
        cols.setSpacing(12)
        root = QVBoxLayout()      # ліва колонка
        root.setSpacing(10)
        right = QVBoxLayout()     # права колонка
        right.setSpacing(10)

        # ---- загальні
        g_gen = QGroupBox("Загальні")
        gg = QGridLayout(g_gen)
        gg.setVerticalSpacing(8)
        gg.addWidget(QLabel("Тема інтерфейсу:"), 0, 0)
        self.cmb_theme = QComboBox()
        self.cmb_theme.addItem("Авто (як у Windows)", "auto")
        self.cmb_theme.addItem("Темна", "dark")
        self.cmb_theme.addItem("Світла", "light")
        self.cmb_theme.currentIndexChanged.connect(self._theme_changed)
        gg.addWidget(self.cmb_theme, 0, 1)
        self.chk_autostart = QCheckBox(
            "Запускати разом із Windows (згорнуто у трей)")
        self.chk_autostart.toggled.connect(self._autostart_toggled)
        gg.addWidget(self.chk_autostart, 1, 0, 1, 2)
        self.chk_double_press = QCheckBox(
            "Обробляти подвійні натискання кнопок (не лише енкодера)")
        self.chk_double_press.setToolTip(
            "Дозволяє задати окрему дію на подвійне натискання будь-якої "
            "кнопки у фоновому режимі. Одиночна дія при цьому "
            "спрацьовує із затримкою ~0,5 с.")
        self.chk_double_press.toggled.connect(self._double_press_toggled)
        gg.addWidget(self.chk_double_press, 5, 0, 1, 2)

        self.chk_tray_close = QCheckBox(
            "Згортати у трей при закритті вікна (замість виходу)")
        self.chk_tray_close.toggled.connect(self._tray_close_toggled)
        gg.addWidget(self.chk_tray_close, 2, 0, 1, 2)
        dbg_row = QHBoxLayout()
        self.chk_debug = QCheckBox(
            "Дебаг — писати всі події та помилки у лог")
        self.chk_debug.toggled.connect(self._debug_toggled)
        dbg_row.addWidget(self.chk_debug)
        btn_log = QPushButton("Відкрити лог")
        btn_log.setFixedWidth(110)
        btn_log.clicked.connect(self._open_log)
        dbg_row.addWidget(btn_log)
        dbg_row.addStretch(1)
        gg.addLayout(dbg_row, 3, 0, 1, 2)
        lbl_dbg = QLabel("Лог пишеться у файл macropad.log поруч із програмою "
                         "— знадобиться, щоб знайти причину проблеми.")
        lbl_dbg.setWordWrap(True)
        lbl_dbg.setObjectName("hint")
        gg.addWidget(lbl_dbg, 4, 0, 1, 2)
        gg.setColumnStretch(1, 1)
        root.addWidget(g_gen)

        # ---- сповіщення про зміну профілю
        g_osd = QGroupBox("Сповіщення на екрані")
        go = QGridLayout(g_osd)
        go.setVerticalSpacing(8)
        self.chk_osd = QCheckBox("Показувати сповіщення")
        self.chk_osd.toggled.connect(self._osd_settings_changed)
        go.addWidget(self.chk_osd, 0, 0, 1, 2)
        go.addWidget(QLabel("Тривалість, с:"), 1, 0)
        self.spin_osd_dur = QDoubleSpinBox()
        self.spin_osd_dur.setRange(0.5, 10.0)
        self.spin_osd_dur.setSingleStep(0.5)
        self.spin_osd_dur.setDecimals(1)
        self.spin_osd_dur.valueChanged.connect(self._osd_settings_changed)
        go.addWidget(self.spin_osd_dur, 1, 1)
        go.addWidget(QLabel("Розташування:"), 2, 0)
        self.cmb_osd_pos = QComboBox()
        for pos_id, pos_name in (
                ("bottom", "Внизу по центру"),
                ("top", "Вгорі по центру"),
                ("center", "По центру екрана"),
                ("top-left", "Верхній лівий кут"),
                ("top-right", "Верхній правий кут"),
                ("bottom-left", "Нижній лівий кут"),
                ("bottom-right", "Нижній правий кут")):
            self.cmb_osd_pos.addItem(pos_name, pos_id)
        self.cmb_osd_pos.currentIndexChanged.connect(
            self._osd_settings_changed)
        go.addWidget(self.cmb_osd_pos, 2, 1)
        go.addWidget(QLabel("Розмір:"), 3, 0)
        self.cmb_osd_size = QComboBox()
        for size_id, size_name in (("small", "Малий"),
                                   ("medium", "Середній"),
                                   ("large", "Великий")):
            self.cmb_osd_size.addItem(size_name, size_id)
        self.cmb_osd_size.currentIndexChanged.connect(
            self._osd_settings_changed)
        go.addWidget(self.cmb_osd_size, 3, 1)
        go.addWidget(QLabel("Непрозорість фону:"), 4, 0)
        oprow = QHBoxLayout()
        self.sld_osd_opacity = QSlider(Qt.Horizontal)
        self.sld_osd_opacity.setRange(20, 100)
        self.sld_osd_opacity.valueChanged.connect(self._osd_settings_changed)
        self.lbl_osd_opacity = QLabel("85%")
        self.lbl_osd_opacity.setFixedWidth(42)
        oprow.addWidget(self.sld_osd_opacity, 1)
        oprow.addWidget(self.lbl_osd_opacity)
        go.addLayout(oprow, 4, 1)

        go.addWidget(QLabel("Заокруглення, px:"), 5, 0)
        self.spin_osd_radius = QSpinBox()
        self.spin_osd_radius.setRange(0, 40)
        self.spin_osd_radius.valueChanged.connect(self._osd_settings_changed)
        go.addWidget(self.spin_osd_radius, 5, 1)

        go.addWidget(QLabel("Товщина рамки, px:"), 6, 0)
        self.spin_osd_border = QSpinBox()
        self.spin_osd_border.setRange(0, 10)
        self.spin_osd_border.setToolTip("0 — без рамки")
        self.spin_osd_border.valueChanged.connect(self._osd_settings_changed)
        go.addWidget(self.spin_osd_border, 6, 1)

        go.addWidget(QLabel("Кольори:"), 7, 0)
        crow = QHBoxLayout()
        self.btn_osd_bg = self._color_button("Фон", "bg")
        self.btn_osd_fg = self._color_button("Текст", "fg")
        self.btn_osd_border = self._color_button("Рамка", "border")
        for b in (self.btn_osd_bg, self.btn_osd_fg, self.btn_osd_border):
            crow.addWidget(b)
        btn_osd_reset = QPushButton("Скинути")
        btn_osd_reset.setToolTip("Повернути стандартний вигляд сповіщення")
        btn_osd_reset.clicked.connect(self._osd_reset_style)
        crow.addWidget(btn_osd_reset)
        crow.addStretch(1)
        go.addLayout(crow, 7, 1)

        btn_osd_test = QPushButton("Перевірити сповіщення")
        btn_osd_test.clicked.connect(self._osd_test)
        go.addWidget(btn_osd_test, 8, 0, 1, 2)
        go.setColumnStretch(1, 1)
        right.addWidget(g_osd)

        # ---- поведінка при підключенні клавіатури
        g_dev = QGroupBox("Клавіатура")
        gd = QVBoxLayout(g_dev)
        self.chk_require_device = QCheckBox(
            "Фоновий режим працює лише при підключеній клавіатурі "
            "(без неї — призупиняється до появи підключення)")
        self.chk_require_device.toggled.connect(self._require_device_toggled)
        gd.addWidget(self.chk_require_device)
        self.chk_notify_device = QCheckBox(
            "Показувати сповіщення про підключення/відключення клавіатури")
        self.chk_notify_device.setEnabled(False)
        self.chk_notify_device.toggled.connect(self._notify_device_toggled)
        gd.addWidget(self.chk_notify_device)
        self.lbl_device_info = QLabel("Клавіатуру не підключено")
        self.lbl_device_info.setObjectName("hint")
        self.lbl_device_info.setWordWrap(True)
        gd.addWidget(self.lbl_device_info)
        root.addWidget(g_dev)
        root.addStretch(1)
        right.addStretch(1)

        left_w, right_w = QWidget(), QWidget()
        left_w.setLayout(root)
        right_w.setLayout(right)
        cols.addWidget(left_w, 1)
        cols.addWidget(right_w, 1)
        outer.addLayout(cols, 1)

        return page

    # ------------------------------------------------ вкладка «Про програму» --

    def _build_about_tab(self):
        page = QWidget()
        root = QVBoxLayout(page)
        root.setContentsMargins(24, 20, 24, 16)
        root.setSpacing(12)

        head = QHBoxLayout()
        icon = QLabel()
        icon.setPixmap(_app_icon().pixmap(72, 72))
        head.addWidget(icon)
        title = QLabel(
            f"<div style='font-size:18pt;font-weight:600;'>"
            f"МакроПад — конфігуратор</div>"
            f"<div style='font-size:11pt;color:#9aa0b0;'>Версія "
            f"{__version__}</div>")
        head.addWidget(title, 1)
        head.addStretch(1)
        root.addLayout(head)

        desc = QLabel(
            "Програма для налаштування макро-клавіатур з енкодером. "
            "Три режими роботи:<br>"
            "&nbsp;&nbsp;<b>1. Прошивка клавіатури</b> — налаштування "
            "записуються в пам'ять пристрою і працюють без програми.<br>"
            "&nbsp;&nbsp;<b>2. Фоновий режим</b> — клавіатура надсилає "
            "вільні коди F13–F24, а дії виконує програма; профілі "
            "перемикаються миттєво.<br>"
            "&nbsp;&nbsp;<b>3. Профільна прошивка</b> — клавіатура "
            "автоматично перепрошивається профілем активної програми.")
        desc.setWordWrap(True)
        desc.setTextFormat(Qt.RichText)
        root.addWidget(desc)

        g_links = QGroupBox("Посилання")
        gl = QVBoxLayout(g_links)
        urow = QHBoxLayout()
        btn_upd = QPushButton("⟳  Перевірити оновлення")
        btn_upd.clicked.connect(self._check_updates)
        urow.addWidget(btn_upd)
        self.lbl_update = QLabel("")
        self.lbl_update.setObjectName("hint")
        self.lbl_update.setWordWrap(True)
        urow.addWidget(self.lbl_update, 1)
        gl.addLayout(urow)

        row = QHBoxLayout()
        btn_gh = QPushButton("🌐  GitHub — сторінка проєкту")
        btn_gh.setToolTip(updates.repo_url())
        btn_gh.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl(updates.repo_url())))
        row.addWidget(btn_gh)
        btn_rel = QPushButton("Релізи та завантаження")
        btn_rel.setToolTip(updates.releases_url())
        btn_rel.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl(updates.releases_url())))
        row.addWidget(btn_rel)
        btn_src = QPushButton("Проєкт-джерело протоколу")
        btn_src.setToolTip("https://github.com/rOzzy1987/MacroPad")
        btn_src.clicked.connect(
            lambda: QDesktopServices.openUrl(
                QUrl("https://github.com/rOzzy1987/MacroPad")))
        row.addWidget(btn_src)
        row.addStretch(1)
        gl.addLayout(row)
        note = QLabel(
            "Протокол обміну з клавіатурою портовано з проєкту "
            "rOzzy1987/MacroPad (ліцензія GPL-3.0).")
        note.setWordWrap(True)
        note.setObjectName("hint")
        gl.addWidget(note)
        root.addWidget(g_links)

        g_dev2 = QGroupBox("Підключений пристрій")
        gd2 = QVBoxLayout(g_dev2)
        self.lbl_about_device = QLabel(self._device_info_text())
        self.lbl_about_device.setWordWrap(True)
        gd2.addWidget(self.lbl_about_device)
        root.addWidget(g_dev2)

        g_files = QGroupBox("Файли програми")
        gf = QVBoxLayout(g_files)
        self.lbl_paths = QLabel("")
        self.lbl_paths.setObjectName("hint")
        self.lbl_paths.setWordWrap(True)
        self.lbl_paths.setTextInteractionFlags(Qt.TextSelectableByMouse)
        gf.addWidget(self.lbl_paths)
        frow = QHBoxLayout()
        btn_prof_dir = QPushButton("Відкрити папку профілів")
        btn_prof_dir.clicked.connect(
            lambda: os.startfile(profiles_dir()))
        frow.addWidget(btn_prof_dir)
        frow.addStretch(1)
        gf.addLayout(frow)
        root.addWidget(g_files)
        root.addStretch(1)
        return page

    def _build_tray(self):
        self.tray = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(_app_icon(), self)
        self.tray.setToolTip("МакроПад — конфігуратор")
        menu = QMenu()
        a_show = QAction("Показати вікно", self)
        a_show.triggered.connect(self._tray_show)
        a_quit = QAction("Вийти", self)
        a_quit.triggered.connect(self._tray_quit)
        menu.addAction(a_show)
        menu.addSeparator()
        menu.addAction(a_quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(
            lambda r: self._tray_show()
            if r == QSystemTrayIcon.DoubleClick else None)
        self.tray.show()

    def _tray_show(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _tray_quit(self):
        self._really_quit = True
        self.close()

    # ------------------------------------------------------------ пристрій --

    def _try_connect(self):
        """Періодична перевірка: підключення, відключення, зміна стану."""
        self._check_layout_warning()
        # тема «Авто»: слідкуємо за зміною системної теми Windows
        if (self.bg.theme == "auto"
                and theme.resolve("auto") != getattr(
                    self, "_resolved_theme", None)):
            self._apply_theme()
        if self.device.is_connected and not self.device.still_present():
            self.device.disconnect()
        if not self.device.is_connected:
            self.device.connect()
        now = self.device.is_connected

        if now:
            self.lbl_status.setText(f"🟢 Підключено: {self.device.describe()}")
        else:
            self.lbl_status.setText("🔌 Клавіатуру не знайдено — під'єднайте її")

        if now and not self._device_was_connected:
            self.statusBar().showMessage("Клавіатуру знайдено", 4000)
            auto = layout_for_pid(self.device.pid)
            if auto and auto.id != self.layout_def.id:
                idx = self.cmb_layout.findData(auto.id)
                if idx >= 0:
                    self.cmb_layout.setCurrentIndex(idx)  # викличе _layout_changed

        if now != self._device_was_connected:
            self._device_was_connected = now
            self._device_conn_changed(now)
        self._update_device_info()

    def _device_info_text(self):
        if not self.device.is_connected:
            return "Клавіатуру не підключено"
        auto = layout_for_pid(self.device.pid)
        name = auto.name if auto else self.layout_def.name
        proto = "Extended" if self.device.protocol == "extended" else "Legacy"
        return (f"Виявлено: {name} · VID 0x{self.device.vid:04X} · "
                f"PID 0x{self.device.pid:04X} · протокол {proto} · "
                f"report id {self.device.version}")

    def _update_device_info(self):
        text = self._device_info_text()
        self.lbl_device_info.setText(text)
        self.lbl_about_device.setText(text)
        self.lbl_paths.setText(
            f"Профілі: {profiles_dir()}\nЛог: {debuglog.log_path()}")

    def _device_conn_changed(self, connected):
        """Перехід підключено/відключено."""
        logger.info("Клавіатура %s",
                    "підключена" if connected else "відключена")
        self._update_listener_state()
        if self.bg.flash_mode.get("enabled"):
            if connected:
                # клавіатура з'явилася — перепрошити під поточне вікно
                self._last_flashed = None
                self._last_fg_exe = None
            self._update_flash_status()
        if self.bg.require_device and self.bg.notify_device:
            if connected:
                auto = layout_for_pid(self.device.pid)
                name = auto.name if auto else self.layout_def.name
                info = (f"{name} · VID 0x{self.device.vid:04X} · "
                        f"PID 0x{self.device.pid:04X}")
                self.osd.show_message("Клавіатуру підключено ✔", info,
                                      force=True)
            else:
                sub = ("фоновий режим призупинено"
                       if self.chk_bg.isChecked() else "")
                self.osd.show_message("Клавіатуру відключено ✖", sub,
                                      force=True)

    def _write(self, reports, ok_msg):
        if not self.device.is_connected and not self.device.connect():
            QMessageBox.warning(self, "Немає з'єднання",
                                "Клавіатуру не знайдено. Під'єднайте пристрій "
                                "і спробуйте ще раз.")
            return False
        if not reports:
            self.statusBar().showMessage("Нічого записувати", 3000)
            return False
        if self.device.write_reports(reports):
            self.statusBar().showMessage(ok_msg, 4000)
            return True
        self.lbl_status.setText("🔌 З'єднання втрачено")
        QMessageBox.warning(self, "Помилка запису",
                            "Не вдалося записати. Перевірте з'єднання.")
        return False

    def _proto_args(self):
        """(протокол, report_id) — від підключеного пристрою або розкладки."""
        if self.device.is_connected and self.device.version is not None:
            return self.device.protocol, self.device.version
        proto = self.layout_def.default_protocol
        return proto, 0 if proto == "legacy" else 3

    # ------------------------------------------------------------ розкладка --

    def _layout_changed(self):
        lid = self.cmb_layout.currentData()
        self._apply_layout(LAYOUTS[lid])

    def _layout_actions(self):
        acts = []
        for c in self.layout_def.controls:
            acts.extend(c.actions)
        return acts

    def _apply_layout(self, layout_def, keep_profile=False):
        self.layout_def = layout_def
        if not keep_profile and self.profile.layout_id != layout_def.id:
            self.profile = Profile(layout_def.id)
        idx = self.cmb_layout.findData(layout_def.id)
        if idx >= 0 and self.cmb_layout.currentIndex() != idx:
            self.cmb_layout.blockSignals(True)
            self.cmb_layout.setCurrentIndex(idx)
            self.cmb_layout.blockSignals(False)

        for i, rb in enumerate(self.layer_buttons, start=1):
            rb.setVisible(i <= layout_def.layers)
        self.layer_buttons[0].setChecked(True)
        self.current_layer = 1

        self.cmb_led_mode.clear()
        self.cmb_led_mode.addItem("Вимкнено (режим 1)", 0)
        for m in range(1, layout_def.led_modes):
            self.cmb_led_mode.addItem(f"Режим {m + 1}", m)
        show_color = layout_def.led_color_support
        self.cmb_led_color.setVisible(show_color)
        self.lbl_led_color.setVisible(show_color)

        self.lbl_delay.setVisible(layout_def.delay_support)
        self.spin_delay.setVisible(layout_def.delay_support)

        self.cmb_kb_preset.clear()
        for p in profile_presets.for_layout(layout_def.id):
            self.cmb_kb_preset.addItem(f"{p['name']} — {p['desc']}", p)

        self.kb_view.set_layout(layout_def)
        self.kb_view_bg.set_layout(layout_def)
        self._refresh_summaries()

        # фоновий режим: коди за замовчуванням і оновлення таблиці
        self.bg.ensure_codes(self._layout_actions())
        self._save_bg()
        self._reload_bg_ui()

    def _layer_changed(self, layer):
        self.current_layer = layer
        self._refresh_summaries()
        if self.current_action is not None:
            self._load_binding_into_editor()

    # ------------------------------------------------------------- редактор --

    def _current_binding(self) -> Binding:
        b = self.profile.get(self.current_layer, self.current_action)
        if b is None:
            b = Binding()
        return b

    def _action_selected(self, action):
        self.current_action = action
        self.edit_group.setTitle(
            f"Налаштування: {action_label(action)} — шар {self.current_layer}")
        self._load_binding_into_editor()

    def _load_binding_into_editor(self):
        self._loading_ui = True
        b = self._current_binding()
        idx = self.cmb_kind.findData(b.kind)
        self.cmb_kind.setCurrentIndex(max(idx, 0))
        self.stack.setCurrentIndex(max(idx, 0))
        self._reload_steps_list(b)
        self.spin_delay.setValue(b.delay)
        mi = self.cmb_media.findData(b.media_id)
        self.cmb_media.setCurrentIndex(max(mi, 0))
        mo = self.cmb_mouse.findData(b.mouse_id)
        self.cmb_mouse.setCurrentIndex(max(mo, 0))
        for cb in self.mouse_mod_boxes:
            cb.setChecked(bool(b.mouse_mods & cb.property("bit")))
        self.capture.clear()
        self._loading_ui = False

    def _reload_steps_list(self, b):
        self.steps_list.clear()
        for mods, key in b.steps:
            self.steps_list.addItem(step_text(mods, key))
        self.lbl_steps.setText(
            f"Кроків: {len(b.steps)} / {self.layout_def.max_sequence}")

    def _store_binding(self):
        """Зчитує редактор у профіль."""
        if self.current_action is None or self._loading_ui:
            return
        b = self._current_binding()
        b.kind = self.cmb_kind.currentData()
        b.delay = self.spin_delay.value()
        b.media_id = self.cmb_media.currentData()
        b.mouse_id = self.cmb_mouse.currentData()
        b.mouse_mods = 0
        for cb in self.mouse_mod_boxes:
            if cb.isChecked():
                b.mouse_mods |= cb.property("bit")
        self.profile.set(self.current_layer, self.current_action, b)
        self._refresh_summaries()

    def _binding_edited(self, *_):
        self._store_binding()

    def _kind_changed(self):
        self.stack.setCurrentIndex(self.cmb_kind.currentIndex())
        self._store_binding()

    def _step_captured(self, mods, key):
        self._add_step(mods, key)

    def _add_preset(self):
        steps = self.cmb_presets.currentData() or []
        for mods, code in steps:
            self._add_step(mods, code)

    def _manual_add(self):
        mods = 0
        for cb in self.manual_mod_boxes:
            if cb.isChecked():
                mods |= cb.property("bit")
        self._add_step(mods, self.cmb_manual_key.currentData())

    def _add_step(self, mods, key):
        if self.current_action is None:
            return
        b = self._current_binding()
        if len(b.steps) >= self.layout_def.max_sequence:
            self.statusBar().showMessage(
                f"Максимум {self.layout_def.max_sequence} кроків для цієї "
                f"клавіатури", 4000)
            return
        b.steps.append((mods, key))
        self.profile.set(self.current_layer, self.current_action, b)
        self._reload_steps_list(b)
        self._refresh_summaries()

    def _delete_step(self):
        row = self.steps_list.currentRow()
        b = self._current_binding()
        if row < 0 or row >= len(b.steps):
            return
        del b.steps[row]
        self.profile.set(self.current_layer, self.current_action, b)
        self._reload_steps_list(b)
        self._refresh_summaries()

    def _clear_steps(self):
        b = self._current_binding()
        b.steps = []
        self.profile.set(self.current_layer, self.current_action, b)
        self._reload_steps_list(b)
        self._refresh_summaries()

    def _refresh_summaries(self):
        acts = self.profile.bindings.get(self.current_layer, {})
        self.kb_view.summaries = {a: b.summary() for a, b in acts.items()}
        self.kb_view.update()

    # --------------------------------------------------------------- запис --

    def _compose_binding(self, layer, action, b):
        proto, rid = self._proto_args()
        delay = b.delay if self.layout_def.delay_support else 0
        return protocol.compose(
            proto, b.kind, rid, action, layer,
            sequence=b.steps, delay=delay,
            media_id=b.media_id, mouse_id=b.safe_mouse_id(),
            mods=b.mouse_mods)

    def _write_current(self):
        if self.current_action is None:
            return
        self._store_binding()
        b = self._current_binding()
        if b.is_empty():
            self.statusBar().showMessage("Дія порожня — додайте хоч один крок",
                                         4000)
            return
        reports = self._compose_binding(self.current_layer,
                                        self.current_action, b)
        self._write(reports,
                    f"✅ Записано: {action_label(self.current_action)}")

    def _write_all(self):
        self._store_binding()
        reports = []
        count = 0
        for layer, acts in sorted(self.profile.bindings.items()):
            if layer > self.layout_def.layers:
                continue
            for action, b in sorted(acts.items()):
                if b.is_empty():
                    continue
                reports += self._compose_binding(layer, action, b)
                count += 1
        if count == 0:
            self.statusBar().showMessage("Немає налаштованих дій", 4000)
            return
        if self._write(reports, f"✅ Записано дій: {count}"):
            QMessageBox.information(self, "Готово",
                                    f"Записано {count} дій у клавіатуру.")

    def _apply_kb_preset(self):
        preset = self.cmb_kb_preset.currentData()
        if not preset:
            self.statusBar().showMessage(
                "Для цієї клавіатури готових наборів немає", 4000)
            return
        layer = self.current_layer
        if QMessageBox.question(
                self, "Готовий набір",
                f"Застосувати набір «{preset['name']}» до шару {layer}?"
                f"\nПоточні призначення цього шару буде замінено."
                ) != QMessageBox.Yes:
            return

        actions = self._layout_actions()
        self.profile.bindings.pop(layer, None)
        for action, data in preset["bindings"].items():
            if action in actions:
                self.profile.set(layer, action, Binding.from_dict(data))
        if preset.get("led"):
            self.profile.led[layer] = dict(preset["led"])
        self._load_binding_into_editor()
        self._refresh_summaries()
        logger.info("Застосовано набір «%s» до шару %d", preset["name"], layer)

        if QMessageBox.question(
                self, "Записати в клавіатуру",
                "Набір застосовано. Записати його в клавіатуру зараз?"
                ) == QMessageBox.Yes:
            self._write_all()

    def _clear_reports(self, layer, action):
        """Звіти, що роблять дію порожньою (кнопка нічого не виконує)."""
        proto, rid = self._proto_args()
        return protocol.compose(proto, "keys", rid, action, layer,
                                sequence=[], delay=0)

    def _clear_current_on_device(self):
        if self.current_action is None:
            return
        layer, action = self.current_layer, self.current_action
        if self._write(self._clear_reports(layer, action),
                       f"🧹 Очищено: {action_label(action)}"):
            self.profile.set(layer, action, None)
            logger.info("Очищено дію %s (шар %d)", action_label(action), layer)
            self._load_binding_into_editor()
            self._refresh_summaries()

    def _clear_all_on_device(self):
        layer = self.current_layer
        actions = self._layout_actions()
        if QMessageBox.question(
                self, "Очистити всі кнопки",
                f"Записати порожні дії для всіх {len(actions)} елементів "
                f"на шарі {layer}?\nПісля цього вони нічого не "
                f"виконуватимуть.") != QMessageBox.Yes:
            return
        reports = []
        for a in actions:
            reports += self._clear_reports(layer, a)
        if self._write(reports, f"🧹 Очищено елементів: {len(actions)}"):
            for a in actions:
                self.profile.set(layer, a, None)
            logger.info("Очищено всі елементи на шарі %d", layer)
            self._load_binding_into_editor()
            self._refresh_summaries()

    def _write_led(self):
        proto, rid = self._proto_args()
        mode = self.cmb_led_mode.currentData()
        color_id = (self.cmb_led_color.currentData()
                    if self.layout_def.led_color_support else "random")
        color = protocol.LED_COLORS[color_id][1]
        self.profile.led[self.current_layer] = {"mode": mode, "color": color_id}
        reports = protocol.compose_led(proto, rid, self.current_layer, mode,
                                       color)
        if not reports:
            self.statusBar().showMessage(
                "Цей режим підсвітки недоступний для цієї клавіатури", 4000)
            return
        self._write(reports, "✅ Підсвітку записано")

    # ------------------------------------------------------ фоновий режим --

    def _bg_config_path(self):
        return os.path.join(profiles_dir(), BG_CONFIG)

    def _save_bg(self):
        try:
            self.bg.save(self._bg_config_path())
        except OSError:
            pass

    def _bg_keys(self):
        """Клавіші для перехоплення: усі коди дій поточної розкладки."""
        return sorted({self.bg.codes[a] for a in self._layout_actions()
                       if a in self.bg.codes})

    def _bg_toggled(self, on):
        self.bg.enabled = on
        if on and self.bg.flash_mode.get("enabled"):
            self.chk_flash_mode.setChecked(False)  # режими взаємовиключні
            self.statusBar().showMessage(
                "Профільну прошивку вимкнено: режими взаємовиключні", 5000)
        self._save_bg()
        self._update_listener_state()

    def _restart_listener(self):
        self.listener.stop()
        self._update_listener_state()

    def _update_listener_state(self):
        """Вмикає/вимикає глобальний хук згідно з усіма налаштуваннями."""
        want = (self.chk_bg.isChecked()
                and (not self.bg.require_device
                     or self.device.is_connected))
        if want:
            if self.listener.start(self._bg_keys()):
                self.lbl_bg_status.setText(
                    "🟢 Активно: перехоплюються " + ", ".join(
                        k.upper() for k in self._bg_keys()))
            else:
                self.lbl_bg_status.setText(
                    "⚠ Не вдалося встановити глобальний хук")
        else:
            self.listener.stop()
            if not self.chk_bg.isChecked():
                self.lbl_bg_status.setText("Вимкнено")
            else:
                self.lbl_bg_status.setText(
                    "🕓 Клавіатуру не підключено — фоновий режим "
                    "призупинено до її появи (див. «Налаштування»)")

    def _require_device_toggled(self, on):
        if self._bg_loading:
            return
        self.bg.require_device = on
        self.chk_notify_device.setEnabled(on)
        self._save_bg()
        self._update_listener_state()

    def _notify_device_toggled(self, on):
        if self._bg_loading:
            return
        self.bg.notify_device = on
        self._save_bg()

    def _flash_free_codes(self):
        """Прошиває кожен елемент клавіатури його вільним кодом (шар 1)."""
        self.bg.ensure_codes(self._layout_actions())
        reports = []
        pairs = []
        for a in self._layout_actions():
            key = self.bg.codes.get(a)
            if not key:
                continue
            hid_code = FREE_KEY_TO_HID[key]
            b = Binding(kind="keys", steps=[(0, hid_code)])
            reports += self._compose_binding(1, a, b)
            pairs.append(f"{action_label(a)} → {key.upper()}")

        # разом із кодами зашиваємо і вибрану анімацію підсвітки
        proto, rid = self._proto_args()
        led_mode = int(self.bg.flash_led.get("mode", 0))
        color_id = (self.bg.flash_led.get("color", "random")
                    if self.layout_def.led_color_support else "random")
        led_reports = protocol.compose_led(
            proto, rid, 1, led_mode, protocol.LED_COLORS[color_id][1])
        if led_reports:
            reports += led_reports
            led_name = ("Вимкнено" if led_mode == 0
                        else f"Анімація {led_mode + 1}")
            pairs.append(f"Підсвітка → {led_name}")

        logger.info("Прошивка вільних кодів: %s", "; ".join(pairs))
        if self._write(reports, "✅ Вільні коди прошито"):
            QMessageBox.information(
                self, "Прошито",
                "Клавіатуру прошито вільними кодами:\n\n" + "\n".join(pairs)
                + "\n\nТепер увімкніть фоновий режим — і дії виконуватиме "
                  "програма згідно з активним профілем.")
            self._restart_listener()

    # --- обробка натискань ---

    def _bg_key_pressed(self, keyname):
        logger.debug("Натискання: %s", keyname)
        action = next((a for a in self._layout_actions()
                       if self.bg.codes.get(a) == keyname), None)
        if action is None:
            logger.debug("Клавіша %s не прив'язана до жодної дії", keyname)
            return
        is_switch = action == self.bg.switch_action
        wants_double = is_switch or (self.bg.double_press
                                     and self.bg.has_double(action))
        if not wants_double:
            self._exec_bg_binding(action)
            return

        now = time.monotonic()
        if now - self._last_press.get(action, 0.0) < DOUBLE_PRESS_SEC:
            self._last_press[action] = 0.0
            self._pending_single = None  # скасувати відкладену одиночну дію
            if is_switch:
                self._switch_app_profile()
            else:
                dbl = self.bg.double_binding_for(action)
                logger.debug("Подвійне натискання: %s", action_label(action))
                if dbl:
                    self._exec_binding_dict(dbl)
            return

        self._last_press[action] = now
        binding = self.bg.binding_for(action)
        if binding and binding.get("kind", "none") != "none":
            token = object()
            self._pending_single = token
            QTimer.singleShot(
                int(DOUBLE_PRESS_SEC * 1000) + 30,
                lambda: self._run_pending_single(token, binding))

    def _run_pending_single(self, token, binding):
        if self._pending_single is token:
            self._pending_single = None
            self._exec_binding_dict(binding)

    def _exec_bg_binding(self, action):
        binding = self.bg.binding_for(action)
        if binding:
            self._exec_binding_dict(binding)

    def _exec_binding_dict(self, binding):
        ok, msg = execute_action(binding.get("kind", "none"),
                                 binding.get("value", ""))
        if not ok:
            self.statusBar().showMessage(f"⚠ Помилка дії: {msg}", 4000)

    def _switch_app_profile(self):
        name = self.bg.next_profile()
        logger.info("Профіль перемкнено вручну: %s", name)
        self._base_active = self.bg.active
        self._save_bg()
        self._reload_bg_ui()
        self.osd.show_message(name, "профіль увімкнено")

    # --- автоперемикання за активним вікном ---

    def _fg_tick(self):
        bg_active = self.chk_bg.isChecked() and self.bg.auto_switch
        flash_active = bool(self.bg.flash_mode.get("enabled"))
        if not (bg_active or flash_active):
            return
        pid, exe = winapps.foreground_pid_exe()
        if not exe or pid == os.getpid():
            return  # вікно не визначено або це наше власне вікно
        if exe == self._last_fg_exe:
            return  # активне вікно не змінилося
        self._last_fg_exe = exe
        if bg_active:
            self._bg_auto_switch(exe)
        if flash_active:
            self._flash_for_exe(exe)

    def _bg_auto_switch(self, exe):
        target = self.bg.match_profile_for_exe(exe)
        if target is None:
            target = self._base_active  # повернення до вибраного вручну
            subtitle = "повернення до базового профілю"
        else:
            subtitle = f"активна програма: {exe}"
        target = max(0, min(target, len(self.bg.profiles) - 1))
        if target == self.bg.active:
            return
        self.bg.active = target
        logger.info("Автоперемикання профілю: %s (%s)",
                    self.bg.active_profile()["name"], subtitle)
        self._save_bg()
        self._reload_bg_ui()
        self.osd.show_message(self.bg.active_profile()["name"], subtitle)

    def _app_binding_changed(self):
        if self._bg_loading:
            return
        self.bg.active_profile()["app"] = self.edit_app.text().strip()
        self._save_bg()
        self._last_fg_exe = None  # переоцінити активне вікно
        self._reload_bg_ui()      # оновити позначку [exe] у списку профілів

    def _auto_switch_toggled(self, on):
        if self._bg_loading:
            return
        self.bg.auto_switch = on
        self._save_bg()
        self._last_fg_exe = None

    def _clear_app_binding(self):
        self.edit_app.clear()
        self.bg.active_profile()["app"] = ""
        self._save_bg()
        self._last_fg_exe = None
        self._reload_bg_ui()

    def _color_button(self, label, key):
        b = QPushButton(label)
        b.setFixedWidth(78)
        b.clicked.connect(lambda _=False, k=key, w=b:
                          self._pick_osd_color(k, w))
        return b

    def _update_osd_color_buttons(self):
        for btn, key in ((self.btn_osd_bg, "bg"), (self.btn_osd_fg, "fg"),
                         (self.btn_osd_border, "border")):
            col = QColor(self.bg.osd.get(key, "#000000"))
            text = "#ffffff" if col.lightness() < 128 else "#000000"
            btn.setStyleSheet(
                f"QPushButton {{ background: {col.name()}; color: {text}; "
                f"border: 1px solid #888; border-radius: 6px; }}")

    def _pick_osd_color(self, key, _btn):
        cur = QColor(self.bg.osd.get(key, "#000000"))
        col = QColorDialog.getColor(cur, self, "Виберіть колір")
        if not col.isValid():
            return
        self.bg.osd[key] = col.name()
        self._save_bg()
        self._apply_osd()
        self._update_osd_color_buttons()
        self._osd_test()

    def _osd_reset_style(self):
        from .background import DEFAULT_OSD
        keep = {k: self.bg.osd.get(k) for k in ("enabled",)}
        self.bg.osd = {**dict(DEFAULT_OSD), **keep}
        self._save_bg()
        self._reload_bg_ui()
        self._osd_test()

    def _osd_settings_changed(self, *_):
        if self._bg_loading:
            return
        self.bg.osd = {
            **self.bg.osd,
            "enabled": self.chk_osd.isChecked(),
            "duration": self.spin_osd_dur.value(),
            "position": self.cmb_osd_pos.currentData(),
            "size": self.cmb_osd_size.currentData(),
            "opacity": self.sld_osd_opacity.value() / 100.0,
            "radius": self.spin_osd_radius.value(),
            "border_width": self.spin_osd_border.value(),
        }
        self.lbl_osd_opacity.setText(f"{self.sld_osd_opacity.value()}%")
        self._save_bg()
        self._apply_osd()

    def _apply_osd(self):
        o = self.bg.osd
        self.osd.configure(
            enabled=o.get("enabled", True),
            duration=float(o.get("duration", 1.5)),
            position=o.get("position", "bottom"),
            size=o.get("size", "medium"),
            opacity=float(o.get("opacity", 0.85)),
            bg=o.get("bg", "#12141a"),
            fg=o.get("fg", "#e8eaf0"),
            border=o.get("border", "#4f8cff"),
            radius=int(o.get("radius", 14)),
            border_width=int(o.get("border_width", 1)))

    def _theme_changed(self):
        if self._bg_loading:
            return
        self.bg.theme = self.cmb_theme.currentData()
        self._save_bg()
        self._apply_theme()

    def _apply_theme(self):
        resolved = theme.resolve(self.bg.theme)
        self._resolved_theme = resolved
        theme.apply(self.bg.theme)
        self.kb_view.set_dark(resolved != "light")
        self.kb_view_bg.set_dark(resolved != "light")

    def _autostart_toggled(self, on):
        if self._bg_loading:
            return
        try:
            autostart.set_enabled(on)
            self.statusBar().showMessage(
                "Автозапуск " + ("увімкнено" if on else "вимкнено"), 4000)
        except OSError as e:
            QMessageBox.warning(self, "Автозапуск",
                                f"Не вдалося змінити автозапуск:\n{e}")
            self._reload_bg_ui()

    def _tray_close_toggled(self, on):
        if self._bg_loading:
            return
        self.bg.close_to_tray = on
        self._save_bg()

    def _debug_toggled(self, on):
        if self._bg_loading:
            return
        self.bg.debug = on
        self._save_bg()
        if on:
            debuglog.enable()
            self.statusBar().showMessage(
                f"Дебаг-лог: {debuglog.log_path()}", 6000)
        else:
            debuglog.disable()

    def _open_log(self):
        path = debuglog.log_path()
        if os.path.exists(path):
            os.startfile(path)
        else:
            self.statusBar().showMessage(
                "Лог ще порожній — увімкніть «Дебаг» і повторіть дію, "
                "яку хочете відстежити", 6000)

    def _flash_led_changed(self, *_):
        if self._bg_loading:
            return
        self.bg.flash_led = {
            "mode": self.cmb_flash_led.currentData() or 0,
            "color": self.cmb_flash_led_color.currentData() or "random",
        }
        self._save_bg()

    def _osd_test(self):
        self.osd.show_message(self.bg.active_profile()["name"],
                              "перевірка сповіщення", force=True)

    def _pick_running_app(self):
        apps = winapps.list_window_apps()
        if not apps:
            self.statusBar().showMessage("Вікон не знайдено", 4000)
            return
        items = [f"{exe}  —  {title[:70]}" for exe, title in apps]
        item, ok = QInputDialog.getItem(
            self, "Запущені програми",
            "Виберіть програму для цього профілю:", items, 0, False)
        if not ok or not item:
            return
        exe = item.split("  —  ", 1)[0]
        self.edit_app.setText(exe)
        self._app_binding_changed()

    # --- UI фонового режиму ---

    def _reload_bg_ui(self):
        self._bg_loading = True

        self.lst_profiles.clear()
        for i, p in enumerate(self.bg.profiles):
            app = (p.get("app") or "").strip()
            on = self.bg.is_on(p)
            mark = "●  " if i == self.bg.active and on else "    "
            text = mark + p["name"] + (f"\n        ⇢ {app}" if app else "")
            item = QListWidgetItem(text)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if on else Qt.Unchecked)
            if not on:
                item.setForeground(QColor("#7a8090"))
                item.setToolTip("Профіль вимкнено — пропускається при "
                                "перемиканні та автовиборі")
            self.lst_profiles.addItem(item)
        self.lst_profiles.setCurrentRow(self.bg.active)
        self.g_bg_kb.setTitle(
            f"Профіль «{self.bg.active_profile()['name']}» — клацніть "
            f"елемент, щоб налаштувати")
        self.edit_app.setText(self.bg.active_profile().get("app", ""))
        self.chk_auto.setChecked(self.bg.auto_switch)

        self.cmb_switch.clear()
        for a in self._layout_actions():
            if a >= 13 and (a - 13) % 3 != 1:
                continue  # повороти енкодера не можуть бути перемикачем
            key = self.bg.codes.get(a, "")
            self.cmb_switch.addItem(
                f"{action_label(a)} ({key.upper()})" if key
                else action_label(a), a)
        si = self.cmb_switch.findData(self.bg.switch_action)
        if si < 0 and self.cmb_switch.count():
            si = self.cmb_switch.count() - 1  # останній = натиск енкодера
            self.bg.switch_action = self.cmb_switch.itemData(si)
        self.cmb_switch.setCurrentIndex(max(si, 0))

        # налаштування сповіщень
        o = self.bg.osd
        self.chk_osd.setChecked(o.get("enabled", True))
        self.spin_osd_dur.setValue(float(o.get("duration", 1.5)))
        pi = self.cmb_osd_pos.findData(o.get("position", "bottom"))
        self.cmb_osd_pos.setCurrentIndex(max(pi, 0))
        zi = self.cmb_osd_size.findData(o.get("size", "medium"))
        self.cmb_osd_size.setCurrentIndex(max(zi, 0))
        self.sld_osd_opacity.setValue(
            int(float(o.get("opacity", 0.85)) * 100))
        self.lbl_osd_opacity.setText(f"{self.sld_osd_opacity.value()}%")
        self.spin_osd_radius.setValue(int(o.get("radius", 14)))
        self.spin_osd_border.setValue(int(o.get("border_width", 1)))
        self._update_osd_color_buttons()
        self._apply_osd()

        # налаштування клавіатури
        self.chk_require_device.setChecked(self.bg.require_device)
        self.chk_notify_device.setChecked(self.bg.notify_device)
        self.chk_notify_device.setEnabled(self.bg.require_device)

        # загальні
        ti = self.cmb_theme.findData(self.bg.theme)
        self.cmb_theme.setCurrentIndex(max(ti, 0))
        try:
            self.chk_autostart.setChecked(autostart.is_enabled())
        except OSError:
            self.chk_autostart.setEnabled(False)
        self.chk_tray_close.setChecked(self.bg.close_to_tray)
        self.chk_debug.setChecked(self.bg.debug)
        self.chk_double_press.setChecked(self.bg.double_press)
        self._refresh_bg_summaries()

        # підсвітка для прошивки вільних кодів
        self.cmb_flash_led.clear()
        self.cmb_flash_led.addItem("Вимкнено", 0)
        for m in range(1, self.layout_def.led_modes):
            self.cmb_flash_led.addItem(f"Анімація {m + 1}", m)
        li = self.cmb_flash_led.findData(int(self.bg.flash_led.get("mode", 0)))
        self.cmb_flash_led.setCurrentIndex(max(li, 0))
        ci = self.cmb_flash_led_color.findData(
            self.bg.flash_led.get("color", "random"))
        self.cmb_flash_led_color.setCurrentIndex(max(ci, 0))
        self.cmb_flash_led_color.setVisible(self.layout_def.led_color_support)

        # макет клавіатури з підписами дій
        self._refresh_bg_summaries()
        if self._bg_action not in self._layout_actions():
            self._bg_action = (self._layout_actions() or [None])[0]
        self._load_bg_action_into_editor()

        self._bg_loading = False

    # --- редактор дії фонового режиму ---

    def _bg_summary(self, binding):
        if not binding:
            return ""
        kind = binding.get("kind", "none")
        value = (binding.get("value") or "").strip()
        if kind == "none" or not value:
            return ""
        prefix = {"hotkey": "⌨ ", "text": "✎ ", "open": "▶ "}.get(kind, "")
        return prefix + value

    def _refresh_bg_summaries(self):
        acts = self.bg.active_profile().get("bindings", {})
        out = {}
        for a, b in acts.items():
            text = self._bg_summary(b)
            dbl = (b or {}).get("double")
            if dbl and dbl.get("kind", "none") != "none":
                text = (text + " / ⏩" + self._bg_summary(dbl)).strip(" /")
            if text:
                out[int(a)] = text
        self.kb_view_bg.summaries = out
        self.kb_view_bg.update()

    def _bg_action_selected(self, action):
        self._bg_action = action
        if not self._bg_loading:
            self._load_bg_action_into_editor()

    def _load_bg_action_into_editor(self):
        a = self._bg_action
        if a is None:
            return
        was_loading = self._bg_loading
        self._bg_loading = True

        self.g_bg_edit.setTitle(f"Дія: {action_label(a)}")
        binding = self.bg.binding_for(a) or {}
        kind = binding.get("kind", "none")
        ki = self.cmb_bg_kind.findData(kind)
        self.cmb_bg_kind.setCurrentIndex(max(ki, 0))
        self.edit_bg_value.setText(binding.get("value", ""))
        ci = self.cmb_bg_code.findData(self.bg.codes.get(a))
        self.cmb_bg_code.setCurrentIndex(max(ci, 0))

        note = ""
        if a == self.bg.switch_action:
            note = "⚑ перемикач профілів (подвійне натискання)"
        self.lbl_bg_note.setText(note)

        dbl = self.bg.double_binding_for(a) or {}
        has_dbl = bool(dbl) and dbl.get("kind", "none") != "none"
        self.chk_bg_dbl.setChecked(has_dbl)
        dki = self.cmb_bg_dbl_kind.findData(dbl.get("kind", "hotkey"))
        self.cmb_bg_dbl_kind.setCurrentIndex(max(dki, 0))
        self.edit_bg_dbl_value.setText(dbl.get("value", ""))
        self._update_bg_editor_fields(kind)

        self._bg_loading = was_loading

    def _update_bg_editor_fields(self, kind):
        """Показує доречні елементи для вибраного типу дії."""
        is_hotkey = kind == "hotkey"
        is_open = kind == "open"
        active = kind != "none"

        self.edit_bg_value.setEnabled(active)
        self.btn_bg_capture.setVisible(is_hotkey)
        self.btn_bg_browse.setVisible(is_open)
        self.lbl_bg_preset.setVisible(is_hotkey or is_open)
        self.cmb_bg_preset.setVisible(is_hotkey or is_open)
        self.btn_bg_preset.setVisible(is_hotkey or is_open)

        placeholder = {
            "hotkey": "напр. ctrl+shift+s",
            "text": "текст, який буде надруковано",
            "open": "шлях до програми, файлу або URL",
        }.get(kind, "—")
        self.edit_bg_value.setPlaceholderText(placeholder)

        self.cmb_bg_preset.clear()
        presets = (HOTKEY_PRESETS if is_hotkey
                   else SYSTEM_PRESETS if is_open else [])
        for label, value in presets:
            self.cmb_bg_preset.addItem(label, value)

        # блок подвійного натискання
        a = self._bg_action
        is_switch = a is not None and a == self.bg.switch_action
        allow_dbl = self.bg.double_press and not is_switch
        self.chk_bg_dbl.setVisible(allow_dbl)
        show_dbl = allow_dbl and self.chk_bg_dbl.isChecked()
        for w in (self.lbl_bg_dbl_kind, self.cmb_bg_dbl_kind,
                  self.lbl_bg_dbl_val, self.edit_bg_dbl_value,
                  self.btn_bg_dbl_capture):
            w.setVisible(show_dbl)

    def _check_layout_warning(self):
        """Попереджає, якщо активна нелатинська розкладка."""
        try:
            _lang, name, is_latin = winapps.current_layout()
        except Exception:
            return
        if is_latin:
            self.lbl_layout_warn.setVisible(False)
            return
        self.lbl_layout_warn.setText(
            f"⚠ Активна розкладка: {name}. Захоплення клавіш працює "
            f"(визначаємо фізичну клавішу), але буквені комбінації "
            f"(ctrl+c тощо) у деяких програмах можуть спрацьовувати "
            f"інакше — перевірте дію або перемкніть мову на англійську.")
        self.lbl_layout_warn.setVisible(True)

    def _bg_apply_preset(self):
        value = self.cmb_bg_preset.currentData()
        if value:
            self.edit_bg_value.setText(value)
            self._bg_value_changed()

    def _bg_browse_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Виберіть програму або файл", "",
            "Програми (*.exe *.bat *.cmd);;Усі файли (*.*)")
        if path:
            self.edit_bg_value.setText(path)
            self._bg_value_changed()

    def _bg_store_current(self):
        if self._bg_loading or self._bg_action is None:
            return
        self.bg.set_binding(self._bg_action,
                            self.cmb_bg_kind.currentData(),
                            self.edit_bg_value.text())
        self._save_bg()
        self._refresh_bg_summaries()

    def _bg_kind_changed(self):
        if self._bg_loading:
            return
        self._update_bg_editor_fields(self.cmb_bg_kind.currentData())
        self._bg_store_current()

    def _bg_value_changed(self):
        self._bg_store_current()

    def _double_press_toggled(self, on):
        if self._bg_loading:
            return
        self.bg.double_press = on
        self._save_bg()
        self._load_bg_action_into_editor()

    def _bg_double_enabled_toggled(self, on):
        if self._bg_loading:
            return
        if not on and self._bg_action is not None:
            self.bg.set_double_binding(self._bg_action, "none", "")
            self.edit_bg_dbl_value.clear()
            self._save_bg()
            self._refresh_bg_summaries()
        self._update_bg_editor_fields(self.cmb_bg_kind.currentData())

    def _bg_double_changed(self, *_):
        if self._bg_loading or self._bg_action is None:
            return
        if not self.chk_bg_dbl.isChecked():
            return
        self.bg.set_double_binding(self._bg_action,
                                   self.cmb_bg_dbl_kind.currentData(),
                                   self.edit_bg_dbl_value.text())
        self._save_bg()
        self._refresh_bg_summaries()

    def _bg_code_changed(self):
        if self._bg_loading or self._bg_action is None:
            return
        self.bg.codes[self._bg_action] = self.cmb_bg_code.currentData()
        self._save_bg()
        self._restart_listener()
        self._reload_bg_ui()  # оновити підписи перемикача

    def _switch_changed(self):
        if self._bg_loading:
            return
        a = self.cmb_switch.currentData()
        if a is not None:
            self.bg.switch_action = a
            self._save_bg()

    def _profile_toggled(self, item):
        if self._bg_loading:
            return
        row = self.lst_profiles.row(item)
        if not (0 <= row < len(self.bg.profiles)):
            return
        on = item.checkState() == Qt.Checked
        self.bg.profiles[row]["enabled"] = on
        if not on and row == self.bg.active:
            # активний профіль вимкнули — перейти на найближчий задіяний
            self.bg.next_profile()
            self._base_active = self.bg.active
        self._save_bg()
        self._last_fg_exe = None
        self._reload_bg_ui()

    def _app_profile_selected(self, idx):
        if self._bg_loading or idx < 0:
            return
        self.bg.active = idx
        self._base_active = idx
        self._save_bg()
        self._reload_bg_ui()
        self.osd.show_message(self.bg.active_profile()["name"],
                              "профіль увімкнено")

    def _app_profile_add(self):
        name, ok = QInputDialog.getText(self, "Новий профіль",
                                        "Назва профілю:")
        if not ok or not name.strip():
            return
        self.bg.profiles.append({"name": name.strip(), "bindings": {},
                                 "app": "", "enabled": True})
        self.bg.active = len(self.bg.profiles) - 1
        self._base_active = self.bg.active
        self._save_bg()
        self._reload_bg_ui()

    def _app_profile_copy(self):
        p = copy.deepcopy(self.bg.active_profile())
        p["name"] = f"{p['name']} (копія)"
        p["enabled"] = True
        self.bg.profiles.append(p)
        self.bg.active = len(self.bg.profiles) - 1
        self._base_active = self.bg.active
        self._save_bg()
        self._reload_bg_ui()
        self.statusBar().showMessage(f"Створено копію: «{p['name']}»", 4000)

    def _app_profile_rename(self):
        p = self.bg.active_profile()
        name, ok = QInputDialog.getText(self, "Перейменувати профіль",
                                        "Нова назва:", text=p["name"])
        if not ok or not name.strip():
            return
        p["name"] = name.strip()
        self._save_bg()
        self._reload_bg_ui()

    def _app_profile_delete(self):
        if len(self.bg.profiles) <= 1:
            self.statusBar().showMessage("Останній профіль видалити не можна",
                                         4000)
            return
        p = self.bg.active_profile()
        if QMessageBox.question(
                self, "Видалити профіль",
                f"Видалити профіль «{p['name']}»?") != QMessageBox.Yes:
            return
        self.bg.profiles.pop(self.bg.active)
        self.bg.active = 0
        self._base_active = 0
        self._save_bg()
        self._reload_bg_ui()

    # -------------------------------------------------------------- профілі --

    def _refresh_profile_list(self):
        self.cmb_profiles.clear()
        d = profiles_dir()
        for f in sorted(os.listdir(d)):
            if f.endswith(".json") and not f.startswith("_"):
                self.cmb_profiles.addItem(f[:-5], os.path.join(d, f))
        self._reload_flash_ui()  # список профілів для правил прошивки

    def _save_profile_as(self):
        name, ok = QInputDialog.getText(self, "Зберегти профіль",
                                        "Назва профілю:")
        if not ok or not name.strip():
            return
        safe = "".join(c for c in name.strip() if c not in '\\/:*?"<>|')
        path = os.path.join(profiles_dir(), f"{safe}.json")
        self._store_binding()
        self.profile.save(path)
        self._refresh_profile_list()
        idx = self.cmb_profiles.findText(safe)
        if idx >= 0:
            self.cmb_profiles.setCurrentIndex(idx)
        self.statusBar().showMessage(f"Профіль «{safe}» збережено", 4000)

    def _load_selected_profile(self):
        path = self.cmb_profiles.currentData()
        if not path:
            return
        self._load_profile_file(path)

    def _import_profile(self):
        path, _ = QFileDialog.getOpenFileName(self, "Відкрити профіль",
                                              profiles_dir(),
                                              "Профілі (*.json)")
        if path:
            self._load_profile_file(path)

    def _load_profile_file(self, path):
        try:
            self.profile = Profile.load(path)
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, "Помилка",
                                f"Не вдалося прочитати профіль:\n{e}")
            return
        layout_def = LAYOUTS.get(self.profile.layout_id, self.layout_def)
        self._apply_layout(layout_def, keep_profile=True)
        self.statusBar().showMessage(
            f"Профіль «{os.path.basename(path)[:-5]}» завантажено", 4000)

    def _delete_profile(self):
        path = self.cmb_profiles.currentData()
        if not path:
            return
        name = self.cmb_profiles.currentText()
        if QMessageBox.question(
                self, "Видалити профіль",
                f"Видалити профіль «{name}»?") == QMessageBox.Yes:
            os.remove(path)
            self._refresh_profile_list()

    # -------------------------------------------------- автозбереження/вихід --

    def _autosave_path(self):
        return os.path.join(profiles_dir(), AUTOSAVE)

    def _load_autosave(self):
        path = self._autosave_path()
        if os.path.exists(path):
            try:
                self.profile = Profile.load(path)
                self.layout_def = LAYOUTS.get(self.profile.layout_id,
                                              self.layout_def)
            except (OSError, ValueError):
                pass

    def closeEvent(self, e):
        # згортання у трей замість виходу (керується у «Налаштуваннях»)
        if (not self._really_quit and self.tray and self.tray.isVisible()
                and self.bg.close_to_tray):
            e.ignore()
            self.hide()
            if not self._tray_notified:
                self._tray_notified = True
                self.tray.showMessage(
                    "МакроПад працює у фоні",
                    "Гарячі клавіші активні. Значок у треї: подвійний клік — "
                    "відкрити, правий клік — вийти.",
                    QSystemTrayIcon.Information, 4000)
            return

        self._store_binding()
        try:
            self.profile.save(self._autosave_path())
        except OSError:
            pass
        self._save_bg()
        self.listener.stop()
        if self.tray:
            self.tray.hide()
        self.device.disconnect()
        super().closeEvent(e)
