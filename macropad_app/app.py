# -*- coding: utf-8 -*-
"""Головне вікно: верхня панель, три режими, пад і логіка роботи."""

import os
import sys
import time

from PySide6.QtCore import QEvent, QProcess, Qt, QTimer
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QApplication, QFrame, QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox, QScrollArea,
    QStackedWidget, QSystemTrayIcon, QWidget,
)

from . import i18n, pad, store, system
from .engine import KEYBOARD_OK, Listener, execute
from .panels import (
    AppPicker, BgProfilesPanel, EditorPanel, FlashPanel, HwProfilesPanel,
    SettingsPanel,
)
from .i18n import tr
from .system import logger
from .ui_kit import (
    C, Osd, Overlay, PadView, Segmented, SwitchRow, Toast, Toggle,
    app_icon, apply_theme, button, chip, clear_layout, dot_icon, flow, hbox,
    icon, icon_button, label, resolve_theme, vbox,
)


def _page(*items):
    """Сторінка режиму: вміст по центру (ширина до 840) з прокруткою."""
    inner = QWidget()
    inner.setMaximumWidth(840)
    inner.setLayout(vbox(*items, None, spacing=18))
    outer = QWidget()
    outer.setLayout(hbox(inner, margins=(24, 26, 24, 32)))
    outer.layout().setAlignment(inner, Qt.AlignHCenter)
    sc = QScrollArea()
    sc.setWidgetResizable(True)
    sc.setWidget(outer)
    sc.inner = inner
    return sc


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(tr("МакроПад"))
        self.setWindowIcon(app_icon())
        self.setMinimumSize(900, 660)
        self.resize(1280, 820)

        self.pad = pad.Pad()
        self.cfg = store.Config.load()
        i18n.set_lang(self.cfg.lang)
        system.set_debug(self.cfg.debug)
        logger.info("Запуск програми")
        self.hw = self._load_autosave()
        self.mode = "hw"
        self.base_active = self.cfg.active
        self.last_fg = None
        self.last_flashed = None
        self._was_connected = False
        self._last_press = {}
        self._pending = None
        self._quit = False
        self._tray_told = False
        self._modals = []

        apply_theme(self.cfg.theme)
        self._resolved = resolve_theme(self.cfg.theme)
        self.listener = Listener(self)
        self.listener.pressed.connect(self._key_pressed)
        self.osd = Osd()
        self.osd.configure(self.cfg.osd)

        self._build()
        self._build_tray()
        self.refresh()

        self._t_conn = QTimer(self, timeout=self.tick_connect)
        self._t_conn.start(2500)
        self._t_fg = QTimer(self, timeout=self._tick_fg)
        self._t_fg.start(700)
        self.tick_connect()
        self._update_listener()

    # ================================================================ UI ==

    def _build(self):
        self.root = QWidget()
        self.root.setObjectName("root")
        self.root.installEventFilter(self)
        self.setCentralWidget(self.root)

        # ---- верхня панель
        bar = QFrame()
        bar.setObjectName("topbar")
        logo = QLabel()
        logo.setPixmap(app_icon().pixmap(28, 28))
        self.seg_mode = Segmented([("hw", "Прошивка"), ("bg", "Фоновий режим"),
                                   ("auto", "Автопрошивка")], "hw")
        self.seg_mode.changed.connect(self.set_mode)
        self.btn_device = button("", "device", self._device_clicked)
        self.btn_device.setIconSize(self.btn_device.iconSize() * 0.6)
        bar.setLayout(hbox(logo, label("МакроПад", "brand"), self.seg_mode,
                           None, self.btn_device,
                           icon_button("gear", "Налаштування",
                                       self.open_settings, box=True),
                           spacing=14, margins=(20, 10, 20, 10)))

        # ---- прошивка
        self.lbl_hw_name = label("", "h1")
        self.pad_hw = PadView()
        self.pad_hw.clicked.connect(lambda a: self.open_editor("hw", a))
        self.seg_led = Segmented(list(enumerate(pad.LED_MODES)))
        self.seg_led.changed.connect(self._led_changed)
        self.row_hw = SwitchRow("Режим прошивки", "", True, self._hw_toggled)
        self.row_hw.title.setObjectName("h2")
        hw_card = QFrame()
        hw_card.setObjectName("card")
        hw_card.setLayout(hbox(self.row_hw, margins=(16, 8, 16, 8)))
        page_hw = _page(
            hw_card,
            hbox(vbox(label("ПРОФІЛЬ ПРОШИВКИ", "caps"), self.lbl_hw_name,
                      spacing=0), None,
                 button("Профілі й набори", None, self.open_hw_profiles,
                        icon("layers"))),
            self.pad_hw,
            label("Клацніть кнопку або зону енкодера, щоб задати дію.",
                  "muted"),
            hbox(label("Підсвітка", "muted"), self.seg_led,
                 button("Застосувати", None, self.apply_led),
                 button("Очистити всі на пристрої", "danger", self.clear_all),
                 None,
                 button("Записати все в пад", "accent", self.write_all,
                        icon("bolt", "#ffffff")), spacing=10))

        # ---- фоновий режим
        self.row_bg = SwitchRow("Фоновий режим", "", self.cfg.enabled,
                                self._bg_toggled)
        self.row_bg.title.setObjectName("h2")
        bg_card = QFrame()
        bg_card.setObjectName("card")
        bg_card.setLayout(hbox(self.row_bg, button(
            "Прошити вільні коди", None, self.open_flash,
            icon("bolt", "#f2b25c")), spacing=16, margins=(16, 8, 16, 8)))
        bg_card.layout().setStretch(0, 1)
        self.bg_chips = QWidget()
        self.bg_chips_l = hbox(spacing=0)
        self.bg_chips.setLayout(self.bg_chips_l)
        self.pad_bg = PadView()
        self.pad_bg.clicked.connect(lambda a: self.open_editor("bg", a))
        self.lbl_bg_hint = label("", "muted", wrap=True)
        page_bg = _page(bg_card, self.bg_chips, self.pad_bg, self.lbl_bg_hint)
        if not KEYBOARD_OK:
            self.row_bg.toggle.setEnabled(False)

        # ---- автопрошивка
        self.row_auto = SwitchRow("Автопрошивка за активною програмою", "",
                                  False, self._auto_toggled)
        self.row_auto.title.setObjectName("h2")
        self.row_notify = SwitchRow("Сповіщення", "", False,
                                    self._auto_notify)
        auto_card = QFrame()
        auto_card.setObjectName("card")
        auto_card.setLayout(hbox(self.row_auto, self.row_notify, spacing=24,
                                 margins=(16, 8, 16, 8)))
        auto_card.layout().setStretch(0, 1)
        self.general_box = vbox(spacing=8)
        self.rules_box = vbox(spacing=8)
        page_auto = _page(
            auto_card,
            label("Коли стає активним вікно з правила, у пад записується його "
                  "профіль прошивки. Клавіші працюють апаратно — навіть в "
                  "іграх. Вмикання вимикає фоновий режим.", "muted",
                  wrap=True),
            self.general_box, self.rules_box)

        self.stack = QStackedWidget()
        self._pages = (page_hw, page_bg, page_auto)
        for p in self._pages:
            self.stack.addWidget(p)
        self.root.setLayout(vbox(bar, self.stack, spacing=0))

        # ---- плаваючі вікна
        self.editor = EditorPanel(self)
        self.overlay = Overlay(self.root)
        self.overlay.clicked.connect(self._overlay_clicked)
        self.p_hw = HwProfilesPanel(self)
        self.p_bg = BgProfilesPanel(self)
        self.p_flash = FlashPanel(self)
        self.p_settings = SettingsPanel(self)
        self.p_picker = AppPicker(self)
        for p in (self.p_hw, self.p_bg, self.p_flash, self.p_settings,
                  self.p_picker):
            p.closed.connect(lambda p=p: self._modal_closed(p))
        self.toast_w = Toast(self.root)

    def eventFilter(self, obj, e):
        if obj is self.root and e.type() == QEvent.Resize:
            self.overlay.setGeometry(self.root.rect())
        return super().eventFilter(obj, e)

    def _build_tray(self):
        self.tray = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(app_icon(), self)
        self.tray.setToolTip(tr("МакроПад"))
        menu = QMenu(self)
        a_show = QAction(tr("Показати вікно"), self, triggered=self.show_window)
        a_quit = QAction(tr("Вийти"), self, triggered=self.quit)
        menu.addAction(a_show)
        menu.addSeparator()
        menu.addAction(a_quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(
            lambda r: self.show_window()
            if r == QSystemTrayIcon.DoubleClick else None)
        self.tray.show()

    # ============================================================ стан UI ==

    def toast(self, text):
        self.toast_w.show_msg(text)

    def refresh(self):
        """Оновлює все, що показує стан."""
        cfg = self.cfg
        self.lbl_hw_name.setText(self.hw.name or tr("Без назви"))
        self.seg_led.set(self.hw.led)
        self.pad_hw.items = {a: (self.hw.get(a).summary(),
                                 self.hw.get(a).kind_label(), "")
                             for a in pad.ACTIONS}
        bg_items = {}
        for a in pad.ACTIONS:
            e = cfg.binding(a)
            kind = dict(store.BG_KINDS).get(e.get("kind", "none"), "")
            value = (e.get("value") or "").strip()
            summary = f"«{value}»" if e.get("kind") == "text" and value else value
            if e.get("kind", "none") == "none" or not value:
                summary, kind = "", "Порожньо"
            if e.get("double"):
                kind += " · ×2"
            bg_items[a] = (summary, kind, cfg.codes.get(a, "").upper())
        self.pad_bg.items = bg_items
        sel = self.editor.action if self.editor.isVisible() else None
        self.pad_hw.selected = sel if self.mode == "hw" else None
        self.pad_bg.selected = sel if self.mode == "bg" else None
        self.pad_hw.update()
        self.pad_bg.update()
        # відкритий редактор — вміст притискаємо вліво, щоб не перекривати
        align = Qt.AlignLeft if sel else Qt.AlignHCenter
        for pg in self._pages:
            pg.widget().layout().setAlignment(pg.inner, align)

        # фон: чипи профілів
        clear_layout(self.bg_chips_l)
        chips = []
        for i, p in enumerate(cfg.profiles):
            sub = ((p.get("app") or tr("без прив’язки")) if cfg.is_on(p)
                   else tr("вимкнено"))
            c = chip(f"{p['name']}  ·  {sub}", i == cfg.active,
                     lambda i=i: self._pick_bg_profile(i))
            c.setEnabled(cfg.is_on(p))
            chips.append(c)
        chips.append(button("Керувати профілями…", "dashed",
                            self.open_bg_profiles))
        self.bg_chips_l.addWidget(label("ПРОФІЛЬ", "caps"))
        self.bg_chips_l.addSpacing(10)
        self.bg_chips_l.addWidget(flow(chips), 1)
        sw = ("натиск енкодера" if cfg.switch_action == pad.KNOB_PUSH
              else f"кнопка {cfg.switch_action}")
        self.lbl_bg_hint.setText(tr(
            f"Подвійне натискання «{sw}» — наступний профіль  ·  "
            f"автоперемикання за вікном: "
            f"{'увімкнено' if cfg.auto_switch else 'вимкнено'}"))
        self.row_bg.set(cfg.enabled)
        self._update_bg_status()

        # автопрошивка
        fm = cfg.flash_mode
        self.row_auto.set(fm["enabled"])
        self.row_notify.set(fm.get("notify", True))
        self._update_auto_status()
        self._build_auto_lists()

        # індикатори режимів
        hw_on = not (cfg.enabled or fm["enabled"])
        self.row_hw.set(hw_on)
        other = ("«Фоновий режим»" if cfg.enabled else "«Автопрошивка»")
        self.row_hw.hint.setText(tr(
            "Активний — пад працює з власної пам’яті, програма не потрібна"
            if hw_on else f"Неактивний — зараз працює {other}. Увімкніть, "
            "щоб повернутись до прошивки"))
        self.row_hw.hint.show()
        for m, on in (("hw", hw_on), ("bg", cfg.enabled),
                      ("auto", fm["enabled"])):
            self.seg_mode.buttons[m].setIcon(dot_icon(C["ok"]) if on else
                                             dot_icon("#00000000"))
        self._update_device_btn()

    def _update_device_btn(self):
        on = self.pad.connected
        self.btn_device.setIcon(dot_icon(C["ok"] if on else C["faint"]))
        self.btn_device.setText(tr("3 кнопки + енкодер") + "\n" + tr(
            "Підключено · Legacy" if on else "Не підключено"))
        self.btn_device.setToolTip(tr(self.pad.describe() if on else
                                      "Під’єднайте пад — пошук кожні 2,5 с"))

    def _update_bg_status(self):
        cfg = self.cfg
        if not KEYBOARD_OK:
            text = "Бібліотеку keyboard не встановлено (pip install keyboard)"
        elif not cfg.enabled:
            text = "Вимкнено — пад надсилає F13–F24 без дій"
        elif self.listener.running:
            text = f"Активно · профіль «{cfg.profile()['name']}»"
        elif cfg.require_device and not self.pad.connected:
            text = "Пад не підключено — призупинено до його появи"
        else:
            text = "Не вдалося встановити глобальний хук"
        self.row_bg.hint.setText(tr(text))
        self.row_bg.hint.show()

    def _update_auto_status(self):
        fm = self.cfg.flash_mode
        if not fm["enabled"]:
            text = "Вимкнено"
        elif not self.pad.connected:
            text = "Пад не підключено — призупинено"
        else:
            text = f"Активно · прошито: {self.last_flashed or '—'}"
        self.row_auto.hint.setText(tr(text))
        self.row_auto.hint.show()

    def _build_auto_lists(self):
        fm = self.cfg.flash_mode
        names = store.saved_profile_names()
        clear_layout(self.general_box)
        self.general_box.addWidget(label(
            "ЗАГАЛЬНИЙ ПРОФІЛЬ — КОЛИ ЖОДНЕ ПРАВИЛО НЕ ПІДХОДИТЬ", "caps"))
        if names:
            self.general_box.addWidget(flow(
                [chip(n, fm.get("general") == n,
                      lambda n=n: self._set_general(n)) for n in names]))
        else:
            self.general_box.addWidget(label(
                "Немає збережених профілів прошивки — збережіть набір у режимі "
                "«Прошивка» (Профілі й набори → Зберегти поточний як…).",
                "warn", wrap=True))

        clear_layout(self.rules_box)
        self.rules_box.addWidget(label("ПРАВИЛА: ПРОГРАМА → ПРОФІЛЬ", "caps"))
        for i, r in enumerate(fm["rules"]):
            on = self.cfg.is_on(r)
            row = QFrame()
            row.setObjectName("card")
            t = Toggle(on)
            t.setToolTip(tr("Задіяти правило"))
            t.toggled.connect(lambda v, i=i: self._rule_set(i, "enabled", v))
            exe = QLineEdit(r.get("app", ""))
            exe.setPlaceholderText(tr("напр. photoshop.exe"))
            exe.editingFinished.connect(
                lambda i=i, e=exe: self._rule_set(i, "app", e.text().strip()))
            prof = button(r.get("profile") or "— профіль —", None, None,
                          icon("chev"))
            prof.setLayoutDirection(Qt.RightToLeft)
            menu = QMenu(prof)
            for n in names:
                menu.addAction(n, lambda n=n, i=i: self._rule_set(i, "profile", n))
            prof.setMenu(menu)
            arrow = QLabel()
            arrow.setPixmap(icon("arrow").pixmap(18, 18))
            row.setLayout(hbox(
                t, exe, button("З запущених…", None,
                               lambda i=i: self.pick_app(
                                   lambda x, i=i: self._rule_set(i, "app", x))),
                arrow, prof,
                icon_button("trash", "Видалити правило",
                            lambda i=i: self._rule_del(i), color=C["danger"]),
                spacing=10, margins=(12, 8, 8, 8)))
            row.layout().setStretch(1, 1)
            self.rules_box.addWidget(row)
        self.rules_box.addLayout(hbox(button("＋ Додати правило", "dashed",
                                             self._rule_add), None))

    # =========================================================== режими ==

    def set_mode(self, mode):
        self.mode = mode
        self.seg_mode.set(mode)
        self.stack.setCurrentIndex(("hw", "bg", "auto").index(mode))
        self.editor.close_panel()
        self.refresh()

    def open_editor(self, mode, action):
        self.editor.open_for(mode, action)
        self.refresh()

    def editor_closed(self):
        self.refresh()

    def refresh_editor(self):
        if self.editor.isVisible():
            self.editor.rebuild()

    def hw_changed(self):
        self.cfg.hw_name = self.hw.name
        try:
            self.hw.save(os.path.join(system.profiles_dir(), store.AUTOSAVE))
        except OSError:
            pass
        self.cfg.save()
        self.refresh()

    def cfg_changed(self, restart=False):
        self.cfg.save()
        self.osd.configure(self.cfg.osd)
        if restart:
            self.listener.stop()
            self._update_listener()
        self.refresh()

    # ---- модальні вікна
    def open_modal(self, panel):
        if panel in self._modals:
            self._modals.remove(panel)
        self._modals.append(panel)
        panel.modal = True
        self.overlay.setGeometry(self.root.rect())
        self.overlay.show()
        self.overlay.raise_()
        panel.rebuild()
        panel.open_center(110 if panel is self.p_picker else 60)

    def _modal_closed(self, panel):
        if panel in self._modals:
            self._modals.remove(panel)
        if self._modals:
            self.overlay.raise_()
            self._modals[-1].raise_()
        else:
            self.overlay.hide()
        self.toast_w.raise_()

    def _overlay_clicked(self):
        if self._modals:
            self._modals[-1].close_panel()

    def open_hw_profiles(self):
        self.open_modal(self.p_hw)

    def open_bg_profiles(self):
        self.p_bg.sel = self.cfg.active
        self.open_modal(self.p_bg)

    def open_flash(self):
        self.open_modal(self.p_flash)

    def open_settings(self):
        self.open_modal(self.p_settings)

    def pick_app(self, callback):
        self.p_picker.callback = callback
        self.open_modal(self.p_picker)

    # ============================================================== пад ==

    def _device_clicked(self):
        self.pad.disconnect()
        self.tick_connect()
        self.toast("Пад знайдено: " + self.pad.describe() if self.pad.connected
                   else "Пад не знайдено — під’єднайте його")

    def tick_connect(self):
        if self.cfg.theme == "auto" and resolve_theme("auto") != self._resolved:
            self.set_theme("auto")
        if self.pad.connected and not self.pad.still_present():
            self.pad.disconnect()
        if not self.pad.connected:
            self.pad.connect()
        now = self.pad.connected
        if now != self._was_connected:
            self._was_connected = now
            self._conn_changed(now)
        self._update_device_btn()

    def _conn_changed(self, connected):
        logger.info("Пад %s", "підключено" if connected else "відключено")
        self._update_listener()
        if self.cfg.flash_mode["enabled"] and connected:
            self.last_flashed = self.last_fg = None
        self._update_auto_status()
        if self.cfg.require_device and self.cfg.notify_device:
            if connected:
                self.osd.show_message("Пад підключено ✔", f"3 кнопки + енкодер"
                                      f" · VID {pad.VID:04X} · PID {pad.PID:04X}",
                                      force=True)
            else:
                self.osd.show_message("Пад відключено ✖",
                                      "фоновий режим призупинено"
                                      if self.cfg.enabled else "", force=True)
        if self.p_settings.isVisible():
            self.p_settings.rebuild()

    def write(self, reports, ok_msg):
        if not self.pad.connected and not self.pad.connect():
            QMessageBox.warning(self, tr("Немає з’єднання"),
                                tr("Пад не знайдено. Під’єднайте його й "
                                   "спробуйте ще раз."))
            return False
        if self.pad.write(reports):
            self.toast(ok_msg)
            logger.info(ok_msg)
            return True
        self._update_device_btn()
        QMessageBox.warning(self, tr("Помилка запису"),
                            tr("Не вдалося записати. Перевірте з’єднання."))
        return False

    def write_one(self, a):
        b = self.hw.get(a)
        if b.empty():
            self.toast("Дія порожня — додайте хоч один крок")
            return
        self.write(pad.binding_reports(self.pad.rid, a, b),
                   f"Записано: {pad.ACTION_NAMES[a]}")

    def clear_one(self, a):
        if self.write(pad.key_reports(self.pad.rid, a, []),
                      f"Очищено: {pad.ACTION_NAMES[a]}"):
            self.hw.set(a, None)
            self.hw_changed()
            self.refresh_editor()

    def clear_all(self):
        if QMessageBox.question(self, tr("Очистити всі"),
                                tr("Записати порожні дії для всіх кнопок і "
                                   "енкодера? Після цього вони нічого не "
                                   "робитимуть.")) != QMessageBox.Yes:
            return
        reports = []
        for a in pad.ACTIONS:
            reports += pad.key_reports(self.pad.rid, a, [])
        if self.write(reports, "Усі кнопки й енкодер очищено"):
            self.hw.bindings.clear()
            self.hw_changed()
            self.refresh_editor()

    def write_all(self):
        acts = [(a, b) for a, b in sorted(self.hw.bindings.items())
                if not b.empty()]
        if not acts:
            self.toast("Немає налаштованих дій")
            return
        reports = []
        for a, b in acts:
            reports += pad.binding_reports(self.pad.rid, a, b)
        if self.hw.led is not None:
            reports += pad.led_reports(self.pad.rid, self.hw.led)
        self.write(reports, f"Записано дій у пад: {len(acts)}")

    def _led_changed(self, m):
        self.hw.led = m
        self.hw_changed()

    def apply_led(self):
        if self.hw.led is None:
            self.toast("Спершу виберіть режим підсвітки")
            return
        self.write(pad.led_reports(self.pad.rid, self.hw.led),
                   "Підсвітку записано")

    # ---- профілі прошивки (файли)
    def save_hw_profile(self, name):
        self.hw.name = name
        try:
            self.hw.save(store.profile_path(name))
        except OSError as e:
            QMessageBox.warning(self, tr("Помилка"),
                                tr(f"Не вдалося зберегти:\n{e}"))
            return
        self.hw_changed()
        self.toast(f"Профіль «{name}» збережено")

    def load_hw_profile(self, path, name):
        try:
            self.hw = store.HwProfile.load(path, name)
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, tr("Помилка"),
                                tr(f"Не вдалося прочитати профіль:\n{e}"))
            return
        self.hw_changed()
        self.toast(f"Профіль «{name}» завантажено — натисніть «Записати все»")

    def _load_autosave(self):
        path = os.path.join(system.profiles_dir(), store.AUTOSAVE)
        try:
            return store.HwProfile.load(path, self.cfg.hw_name)
        except (OSError, ValueError):
            return store.HwProfile(self.cfg.hw_name)

    # ================================================== фоновий режим ==

    def _hw_toggled(self, on):
        """Режим прошивки = вимкнені фоновий режим і автопрошивка."""
        if not on:
            self.row_hw.set(True)
            self.toast("Щоб вимкнути, увімкніть фоновий режим або "
                       "автопрошивку")
            return
        cfg = self.cfg
        was = "фоновий режим" if cfg.enabled else "автопрошивку"
        cfg.enabled = False
        cfg.flash_mode["enabled"] = False
        self._update_listener()
        self.cfg_changed()
        if QMessageBox.question(
                self, tr("Режим прошивки"), tr(
                f"Вимкнено {was}. Зараз у паді записано інше (вільні коди або "
                "профіль іншої програми).\nЗаписати поточний профіль «"
                f"{self.hw.name or 'Без назви'}» у пад?")) == QMessageBox.Yes:
            self.write_all()

    def _bg_toggled(self, on):
        self.cfg.enabled = on
        if on and self.cfg.flash_mode["enabled"]:
            self.cfg.flash_mode["enabled"] = False
            self.toast("Автопрошивку вимкнено — режими взаємовиключні")
        self.cfg.save()
        self._update_listener()
        self.refresh()

    def _update_listener(self):
        want = self.cfg.enabled and (not self.cfg.require_device
                                     or self.pad.connected)
        if want:
            if not self.listener.running:
                self.listener.start(sorted(set(self.cfg.codes.values())))
        else:
            self.listener.stop()
        self._update_bg_status()

    def _pick_bg_profile(self, i):
        self.cfg.active = self.base_active = i
        self.cfg_changed()
        self.osd.show_message(self.cfg.profile()["name"], "профіль увімкнено")
        self.refresh_editor()

    def flash_free_codes(self):
        reports = []
        for a in pad.ACTIONS:
            reports += pad.key_reports(self.pad.rid, a, [
                (0, store.FREE_KEY_TO_HID[self.cfg.codes[a]])])
        reports += pad.led_reports(self.pad.rid, self.cfg.flash_led)
        if self.write(reports, "Вільні коди записано в пад"):
            self.listener.stop()
            self._update_listener()
            return True
        return False

    def _key_pressed(self, key):
        cfg = self.cfg
        action = next((a for a, k in cfg.codes.items() if k == key), None)
        if action is None:
            return
        is_switch = action == cfg.switch_action
        entry = cfg.binding(action)
        wants_double = is_switch or (cfg.double_press and entry.get("double"))
        if not wants_double:
            self._run(entry)
            return
        now = time.monotonic()
        if now - self._last_press.get(action, 0.0) < cfg.double_ms / 1000:
            self._last_press[action] = 0.0
            self._pending = None
            if is_switch:
                name = cfg.next_profile()
                self.base_active = cfg.active
                cfg.save()
                self.refresh()
                self.refresh_editor()
                self.osd.show_message(name, "профіль увімкнено")
            else:
                self._run(entry["double"])
            return
        self._last_press[action] = now
        if entry.get("kind", "none") != "none":
            token = self._pending = object()
            QTimer.singleShot(cfg.double_ms + 30,
                              lambda: self._pending is token and self._run(entry))

    def _run(self, entry):
        err = execute(entry)
        if err:
            self.toast(f"Помилка дії: {err}")

    # ================================================ автоперемикання ==

    def _tick_fg(self):
        bg = self.cfg.enabled and self.cfg.auto_switch
        flash = self.cfg.flash_mode["enabled"]
        if not (bg or flash):
            return
        pid, exe = system.foreground_exe()
        if not exe or pid == os.getpid() or exe == self.last_fg:
            return
        self.last_fg = exe
        if bg:
            self._bg_auto(exe)
        if flash:
            self._flash_for(exe)

    def _bg_auto(self, exe):
        cfg = self.cfg
        target = cfg.match_exe(exe)
        sub = f"активна програма: {exe}"
        if target is None:
            target, sub = self.base_active, "повернення до базового профілю"
        target = max(0, min(target, len(cfg.profiles) - 1))
        if target != cfg.active:
            cfg.active = target
            cfg.save()
            self.refresh()
            self.refresh_editor()
            self.osd.show_message(cfg.profile()["name"], sub)

    def _flash_for(self, exe):
        if not self.pad.connected:
            return
        fm = self.cfg.flash_mode
        target, reason = None, ""
        for r in fm["rules"]:
            app = (r.get("app") or "").strip().lower()
            if self.cfg.is_on(r) and app and app in exe:
                target, reason = r.get("profile"), f"активна {exe}"
                break
        if not target:
            target, reason = fm.get("general"), "загальний профіль"
        if target and target != self.last_flashed:
            self._flash_profile(target, reason)

    def _flash_profile(self, name, reason):
        try:
            prof = store.HwProfile.load(store.profile_path(name), name)
        except (OSError, ValueError):
            logger.error("Профіль «%s» не знайдено", name)
            return
        reports = []
        for a, b in sorted(prof.bindings.items()):
            reports += pad.binding_reports(self.pad.rid, a, b)
        if prof.led is not None:
            reports += pad.led_reports(self.pad.rid, prof.led)
        if self.pad.write(reports):
            self.last_flashed = name
            logger.info("Автопрошивка: «%s» (%s)", name, reason)
            if self.cfg.flash_mode.get("notify", True):
                self.osd.show_message(name, f"прошито в пад · {reason}")
        self._update_auto_status()

    def _auto_toggled(self, on):
        self.cfg.flash_mode["enabled"] = on
        if on and self.cfg.enabled:
            self.cfg.enabled = False
            self._update_listener()
            self.toast("Фоновий режим вимкнено — режими взаємовиключні")
        self.last_flashed = self.last_fg = None
        self.cfg_changed()

    def _auto_notify(self, on):
        self.cfg.flash_mode["notify"] = on
        self.cfg.save()

    def _set_general(self, name):
        self.cfg.flash_mode["general"] = name
        self.last_flashed = self.last_fg = None
        self.cfg_changed()

    def _rule_set(self, i, key, value):
        self.cfg.flash_mode["rules"][i][key] = value
        self.last_flashed = self.last_fg = None
        self.cfg_changed()

    def _rule_add(self):
        names = store.saved_profile_names()
        self.cfg.flash_mode["rules"].append(
            {"app": "", "profile": names[0] if names else "", "enabled": True})
        self.cfg_changed()

    def _rule_del(self, i):
        del self.cfg.flash_mode["rules"][i]
        self.last_fg = None
        self.cfg_changed()

    # ===================================================== налаштування ==

    def set_theme(self, name):
        self.cfg.theme = name
        self.cfg.save()
        apply_theme(name)
        self._resolved = resolve_theme(name)
        self.refresh()
        for p in self._modals:
            p.rebuild()
        self.refresh_editor()

    def set_autostart(self, on):
        try:
            system.set_autostart(on)
            self.toast(tr("Автозапуск") + " " + tr("увімкнено" if on else "вимкнено"))
        except OSError as e:
            QMessageBox.warning(self, tr("Автозапуск"), tr(f"Не вдалося:\n{e}"))

    def set_language(self, lang):
        if lang == self.cfg.lang:
            return
        self.cfg.lang = lang
        self.cfg.save()
        i18n.set_lang(lang)        # діалог уже новою мовою
        if QMessageBox.question(
                self, tr("Мову змінено"),
                tr("Перезапустити програму зараз, щоб застосувати мову?")
        ) == QMessageBox.Yes:
            self.restart()

    def restart(self):
        if getattr(self, "server", None):
            self.server.close()        # щоб нова копія не вважала себе другою
        args = [a for a in sys.argv[1:] if a != "--minimized"]
        if not getattr(sys, "frozen", False):
            args = ["-m", "macropad_app"] + args
        QProcess.startDetached(sys.executable, args, system.base_dir())
        self.quit()

    def osd_test(self):
        self.osd.show_message(self.cfg.profile()["name"],
                              "перевірка сповіщення", force=True)

    # ========================================================= вікно ==

    def show_window(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def quit(self):
        self._quit = True
        self.close()

    def closeEvent(self, e):
        if (not self._quit and self.tray and self.cfg.close_to_tray):
            e.ignore()
            self.hide()
            if not self._tray_told:
                self._tray_told = True
                self.tray.showMessage(
                    tr("МакроПад працює у фоні"),
                    tr("Подвійний клік по значку — відкрити, правий клік — "
                       "вийти."),
                    QSystemTrayIcon.Information, 4000)
            return
        try:
            self.hw.save(os.path.join(system.profiles_dir(), store.AUTOSAVE))
        except OSError:
            pass
        self.cfg.save()
        self.listener.stop()
        if self.tray:
            self.tray.hide()
        self.pad.disconnect()
        super().closeEvent(e)
        QApplication.quit()
