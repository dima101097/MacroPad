# -*- coding: utf-8 -*-
"""Плаваючі вікна: редактор дії, профілі, прошивка вільних кодів,
налаштування, вибір запущеної програми."""

import os

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup, QColorDialog, QDoubleSpinBox, QFileDialog, QFrame,
    QGridLayout, QInputDialog, QLineEdit, QMessageBox, QPlainTextEdit,
    QSlider, QSpinBox, QStackedWidget, QWidget,
)

from . import __version__, i18n, pad, store, system
from .i18n import tr
from .keys import (
    HOTKEY_PRESETS, HW_PRESETS, MOD_NAMES, OPEN_PRESETS, SETS, SPECIAL_KEYS,
    HID_KEYS, parse_step, step_text,
)
from .ui_kit import (
    C, FloatingPanel, FlowLayout, HotkeyCapture, KeyCapture, Segmented,
    SwitchRow, Toggle, button, chip, clear_layout, dot_icon, flow, hbox,
    hline, icon, icon_button, label, vbox,
)


def _ask(parent, title, text):
    return QMessageBox.question(parent, tr(title), tr(text)) == QMessageBox.Yes


class ClickFrame(QFrame):
    clicked = Signal()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit()


class Collapsible(QWidget):
    """Заголовок-кнопка, що розгортає вміст."""

    def __init__(self, title, content, panel, key=None):
        super().__init__()
        self.content, self.panel, self.key = content, panel, key or title
        self.btn = button(title, "dashed", self._toggle, icon("chev"))
        self.btn.setLayoutDirection(Qt.RightToLeft)
        self.btn.setStyleSheet("text-align: right;")
        opened = getattr(panel, "opened", set())
        content.setVisible(self.key in opened)
        self.setLayout(vbox(self.btn, content, spacing=8))

    def _toggle(self):
        on = not self.content.isVisible()
        self.content.setVisible(on)
        opened = getattr(self.panel, "opened", None)
        if opened is not None:
            (opened.add if on else opened.discard)(self.key)
        self.panel.refit()


# ================================================================ редактор ==

class EditorPanel(FloatingPanel):
    """Плаваюче вікно налаштування дії вибраної кнопки/зони енкодера."""

    def __init__(self, app):
        super().__init__(app.root, "", width=430)
        self.app = app
        self.mode, self.action = "hw", None
        self.opened = set()          # розгорнуті «Готові…» між перебудовами
        self.closed.connect(app.editor_closed)

    def open_for(self, mode, action):
        self.mode, self.action = mode, action
        self.rebuild(keep_scroll=False)
        self.open_right()

    def rebuild(self, keep_scroll=True):
        bar = self.scroll.verticalScrollBar()
        pos = bar.value() if keep_scroll else 0
        clear_layout(self.body_l)
        clear_layout(self.foot_l)
        self.foot.show()
        name = pad.ACTION_NAMES[self.action]
        self._first = True
        if self.mode == "hw":
            self.set_title(name, "Прошивка · запис у пам’ять пада")
            self._build_hw()
        else:
            self.set_title(name, "Фоновий режим · профіль «"
                           f"{self.app.cfg.profile()['name']}»")
            self._build_bg()
        self.refit()
        QTimer.singleShot(50, lambda: bar.setValue(pos))  # після розкладки

    def _section(self, title, right=None):
        """Однаковий заголовок розділу в обох режимах."""
        if not self._first:
            self.body_l.addWidget(hline())
        self._first = False
        self.body_l.addLayout(hbox(label(title, "caps"), None, right))

    def _footer(self, clear_text, clear, ok_text, ok, ok_icon=None):
        self.foot_l.addWidget(button(clear_text, "danger", clear))
        self.foot_l.addStretch(1)
        self.foot_l.addWidget(button(ok_text, "accent", ok, ok_icon))

    # ------------------------------------------------------ прошивка --
    def _b(self):
        return self.app.hw.get(self.action)

    def _store(self, b, rebuild=False):
        self.app.hw.set(self.action, b)
        self.app.hw_changed()
        if rebuild:
            self.rebuild()

    def _build_hw(self):
        b = self._b()
        add = self.body_l.addWidget
        self._section("ТИП ДІЇ")
        seg = Segmented([("keys", "Клавіші"), ("media", "Медіа"),
                         ("mouse", "Миша")], b.kind, stretch=True)
        seg.changed.connect(self._hw_kind)
        add(seg)

        if b.kind == "keys":
            self.lbl_count = label("", "muted")
            self._section("ДІЯ — МАКРОС", self.lbl_count)
            cap = KeyCapture()
            cap.captured.connect(lambda m, k: self._add_step((m, k)))
            add(cap)
            self.steps_w = QWidget()
            self.steps_l = FlowLayout(self.steps_w, 6)
            add(self.steps_w)
            self.lbl_nosteps = label("Кроків ще немає — натисніть комбінацію "
                                     "в полі вище", "faint", wrap=True)
            add(self.lbl_nosteps)
            self._fill_steps()

            presets = flow([button(f"{n}  ·  {c}", "chip",
                                   lambda c=c: self._add_step(parse_step(c)))
                            for n, c in HW_PRESETS])
            add(Collapsible("Готові дії", presets, self, "hw"))

            self._man_mods = 0
            mods = [chip(n) for _bit, n in MOD_NAMES]
            for (bit, _n), c in zip(MOD_NAMES, mods):
                c.toggled.connect(lambda on, bit=bit: self._man_mod(bit, on))
            keys = flow([button(k, "chip", lambda k=k: self._add_step(
                (self._man_mods, HID_KEYS[k]))) for k in SPECIAL_KEYS])
            special = QWidget()
            special.setLayout(vbox(hbox(label("З модифікаторами:", "muted"),
                                        *mods, None), keys))
            add(Collapsible("Клавіші, які не захоплюються", special, self))

        elif b.kind == "media":
            self._section("ДІЯ")
            add(self._tiles(pad.MEDIA, b.media_id, self._set_media))
        else:
            self._section("ДІЯ")
            add(self._tiles(pad.MOUSE, b.mouse_id, self._set_mouse))
            mods = []
            for bit, n in MOD_NAMES:
                c = chip(n, bool(b.mouse_mods & bit))
                c.toggled.connect(lambda on, bit=bit: self._mouse_mod(bit, on))
                mods.append(c)
            self.body_l.addLayout(hbox(label("Утримувати:", "muted"), *mods,
                                       None))

        self._footer("Очистити на пристрої",
                     lambda: self.app.clear_one(self.action),
                     "Записати цю дію", lambda: self.app.write_one(self.action),
                     icon("download", "#ffffff"))

    def _tiles(self, table, current, setter):
        w = QWidget()
        grid = QGridLayout(w)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(8)
        group = QButtonGroup(w)
        for i, (key, val) in enumerate(table.items()):
            t = button(val[0], "tile", lambda key=key: setter(key))
            t.setCheckable(True)
            t.setChecked(key == current)
            group.addButton(t)
            grid.addWidget(t, i // 2, i % 2)
        return w

    def _hw_kind(self, kind):
        b = self._b()
        if b.kind != kind:
            self._store(store.Binding(kind), rebuild=True)

    def _fill_steps(self):
        clear_layout(self.steps_l)
        steps = self._b().steps if self._b().kind == "keys" else []
        for i, (m, k) in enumerate(steps):
            c = button(f"{i + 1}.  {step_text(m, k)}", "chip",
                       lambda i=i: self._del_step(i), icon("close"),
                       "Видалити крок")
            c.setLayoutDirection(Qt.RightToLeft)
            self.steps_l.addWidget(c)
        self.lbl_count.setText(f"{len(steps)} / {pad.MAX_STEPS}")
        self.lbl_nosteps.setVisible(not steps)
        self.refit()

    def _add_step(self, step):
        b = self._b()
        if b.kind != "keys":
            b = store.Binding("keys")
        if len(b.steps) >= pad.MAX_STEPS:
            self.app.toast(f"Максимум {pad.MAX_STEPS} кроків для цього пада")
            return
        b.steps.append(step)
        self._store(b)
        self._fill_steps()

    def _del_step(self, i):
        b = self._b()
        del b.steps[i]
        self._store(b)
        self._fill_steps()

    def _man_mod(self, bit, on):
        self._man_mods = (self._man_mods | bit) if on else (self._man_mods & ~bit)

    def _set_media(self, mid):
        self._store(store.Binding("media", media_id=mid))

    def _set_mouse(self, mid):
        b = self._b()
        self._store(store.Binding("mouse", mouse_id=mid,
                                  mouse_mods=b.mouse_mods))

    def _mouse_mod(self, bit, on):
        b = self._b()
        b.mouse_mods = (b.mouse_mods | bit) if on else (b.mouse_mods & ~bit)
        self._store(b)

    # ---------------------------------------------------- фоновий режим --
    def _entry(self):
        return dict(self.app.cfg.binding(self.action))

    def _save_entry(self, e, rebuild=False):
        self.app.cfg.set_binding(self.action, e)
        self.app.cfg_changed()
        if rebuild:
            self.rebuild()

    def _build_bg(self):
        cfg, a, e = self.app.cfg, self.action, self._entry()
        add = self.body_l.addWidget
        self._section("ТИП ДІЇ")
        seg = Segmented(store.BG_KINDS, e.get("kind", "none"), stretch=True)
        seg.changed.connect(lambda k: self._save_entry(
            {**self._entry(), "kind": k, "value": ""}, rebuild=True))
        add(seg)
        kind = e.get("kind", "none")
        self._section("ДІЯ")
        self._value_editor(kind, e.get("value", ""),
                           lambda v: self._save_entry({**self._entry(),
                                                       "value": v}),
                           self._preset, "bg")

        grid_w = QWidget()
        grid = QGridLayout(grid_w)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(6)
        owners = {k: act for act, k in cfg.codes.items()}
        for i, k in enumerate(store.FREE_KEYS):
            c = chip(k.upper(), cfg.codes.get(a) == k,
                     lambda k=k: self._set_code(k))
            if owners.get(k, a) != a:
                c.setToolTip(tr(f"Зайнято: {pad.ACTION_NAMES[owners[k]]} — "
                                "коди обміняються"))
                c.setStyleSheet(f"color: {C['faint']};")
            grid.addWidget(c, i // 6, i % 6)
        add(hline())
        add(Collapsible(f"Вільний код, який надсилає кнопка:  "
                        f"{cfg.codes.get(a, '—').upper()}", grid_w, self,
                        "code"))

        self._section("ПОДВІЙНЕ НАТИСКАННЯ")
        if a == cfg.switch_action:
            add(label("Подвійне натискання цієї кнопки перемикає профілі. "
                      "Змінити перемикач — у «Керувати профілями».", "warn",
                      wrap=True))
        else:
            dbl = e.get("double")
            row = SwitchRow("Окрема дія на подвійне натискання",
                            f"Два натискання протягом {cfg.double_ms} мс",
                            bool(dbl), self._toggle_double)
            add(row)
            if not cfg.double_press:
                warn = label("Подвійні натискання кнопок вимкнено в "
                             "Налаштуваннях — ця дія не спрацює.", "warn",
                             wrap=True)
                row = hbox(warn, button("Увімкнути", None,
                                        self._enable_double), spacing=12)
                row.setStretch(0, 1)
                self.body_l.addLayout(row)
            if dbl:
                dseg = Segmented(store.BG_KINDS[1:], dbl.get("kind", "hotkey"),
                                 stretch=True)
                dseg.changed.connect(lambda k: self._save_entry(
                    {**self._entry(), "double": {"kind": k, "value": ""}},
                    rebuild=True))
                add(dseg)
                self._value_editor(dbl.get("kind", "hotkey"),
                                   dbl.get("value", ""), self._set_double,
                                   self._preset_double, "dbl")

        lang, latin = system.keyboard_layout()
        if not latin:
            add(label(f"Активна розкладка: {lang}. Буквені комбінації "
                      "(ctrl+c тощо) у деяких програмах можуть спрацьовувати "
                      "інакше — перевірте або перемкніть мову на англійську.",
                      "warn", wrap=True))

        self._footer("Очистити дію", self._clear_bg, "Готово",
                     self.close_panel)

    def _value_editor(self, kind, value, save, pick, key):
        """Поле значення дії + готові дії; save(v) — зберегти, pick(v) —
        вибрати готову дію (з перебудовою вікна)."""
        add = self.body_l.addWidget
        if kind == "none":
            add(label("Кнопка нічого не робитиме в цьому профілі.", "muted",
                      wrap=True))
        elif kind == "hotkey":
            cap = HotkeyCapture()
            cap.setText(value)
            cap.editingFinished.connect(lambda: save(cap.text().strip()))
            manual = button("Ввести вручну", "ghost")
            manual.setCheckable(True)

            def _manual(on):
                cap.capturing = not on
                manual.setText(tr("Захоплювати" if on else "Ввести вручну"))
                cap.setPlaceholderText(tr(
                    "напр. ctrl+shift+s або volume up" if on
                    else "Клацніть і натисніть комбінацію (Backspace — стерти)"))
                cap.setFocus()
            manual.toggled.connect(_manual)
            self.body_l.addLayout(hbox(cap, manual))
        elif kind == "text":
            ed = QPlainTextEdit(value)
            ed.setPlaceholderText(tr("Текст, який буде надруковано"))
            ed.setFixedHeight(84)
            ed.textChanged.connect(lambda: save(ed.toPlainText()))
            add(ed)
        else:
            ed = QLineEdit(value)
            ed.setPlaceholderText(tr("Програма, файл, URL або команда"))
            ed.editingFinished.connect(lambda: save(ed.text().strip()))

            def _browse():
                path, _ = QFileDialog.getOpenFileName(
                    self, tr("Виберіть програму або файл"), "",
                    tr("Програми (*.exe *.bat *.cmd *.lnk);;Усі файли (*.*)"))
                if path:
                    ed.setText(os.path.normpath(path))
                    save(ed.text())
            self.body_l.addLayout(hbox(ed, button("Огляд…", None, _browse)))
        presets = (HOTKEY_PRESETS if kind == "hotkey" else
                   OPEN_PRESETS if kind == "open" else [])
        if presets:
            add(Collapsible("Готові дії", flow(
                [button(n, "chip", lambda v=v: pick(v), tip=v)
                 for n, v in presets]), self, key))

    def _clear_bg(self):
        self._save_entry({"kind": "none", "value": ""}, rebuild=True)

    def _preset(self, v):
        self._save_entry({**self._entry(), "value": v}, rebuild=True)

    def _preset_double(self, v):
        self._set_double(v)
        self.rebuild()

    def _set_code(self, k):
        cfg, a = self.app.cfg, self.action
        old = cfg.codes.get(a)
        for act, code in list(cfg.codes.items()):
            if code == k and act != a:
                cfg.codes[act] = old
        cfg.codes[a] = k
        self.app.cfg_changed(restart=True)
        self.app.toast("Код змінено — перепрошийте вільні коди")
        self.rebuild()

    def _enable_double(self):
        self.app.cfg.double_press = True
        self.app.cfg_changed()
        self.app.toast("Подвійні натискання кнопок увімкнено")
        self.rebuild()

    def _toggle_double(self, on):
        e = self._entry()
        if on:
            e["double"] = {"kind": "hotkey", "value": ""}
        else:
            e.pop("double", None)
        self._save_entry(e, rebuild=True)

    def _set_double(self, v):
        e = self._entry()
        e["double"] = {**(e.get("double") or {"kind": "hotkey"}), "value": v}
        self._save_entry(e)


# ========================================================= профілі прошивки ==

class HwProfilesPanel(FloatingPanel):
    def __init__(self, app):
        super().__init__(app.root, "Профілі прошивки", width=640, max_body=620)
        self.app = app

    def rebuild(self):
        clear_layout(self.body_l)
        add = self.body_l.addWidget
        add(label("ЗБЕРЕЖЕНІ ПРОФІЛІ", "caps"))
        names = store.saved_profile_names()
        if not names:
            add(label("Ще немає збережених профілів.", "faint"))
        for n in names:
            cur = n == self.app.hw.name
            row = QFrame()
            row.setObjectName("rowSel" if cur else "row")
            row.setLayout(hbox(
                label(n, "h2"), label("поточний", "code") if cur else None,
                None, button("Завантажити", None, lambda n=n: self._load(n)),
                icon_button("trash", f"Видалити профіль {n}",
                            lambda n=n: self._delete(n), color=C["danger"]),
                spacing=10, margins=(14, 6, 6, 6)))
            add(row)

        self.save_edit = QLineEdit(self.app.hw.name or "")
        self.save_edit.setPlaceholderText(tr("Назва профілю"))
        self.save_edit.returnPressed.connect(self._save)
        self.save_row = QWidget()
        self.save_row.setLayout(hbox(self.save_edit,
                                     button("Зберегти", "accent", self._save)))
        self.save_row.hide()
        add(self.save_row)
        self.body_l.addLayout(hbox(
            button("Зберегти поточний як…", None, self._show_save),
            button("З файлу…", None, self._import),
            button("Відкрити папку профілів", "ghost",
                   lambda: os.startfile(system.profiles_dir())), None))

        add(hline())
        add(label("ГОТОВІ НАБОРИ — ЗАПОВНЮЮТЬ УСІ КНОПКИ Й ЕНКОДЕР", "caps"))
        grid_w = QWidget()
        grid = QGridLayout(grid_w)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(8)
        for i, (name, desc, binds) in enumerate(SETS):
            b = button(f"{tr(name)}\n{tr(desc)}", "setcard",
                       lambda i=i: self._apply_set(i))
            grid.addWidget(b, i // 2, i % 2)
        add(grid_w)
        self.refit()

    def _show_save(self):
        self.save_row.setVisible(not self.save_row.isVisible())
        self.save_edit.setFocus()
        self.save_edit.selectAll()
        self.refit()

    def _save(self):
        name = self.save_edit.text().strip()
        if not name:
            return
        self.app.save_hw_profile(name)
        self.rebuild()

    def _load(self, name):
        self.app.load_hw_profile(store.profile_path(name), name)
        self.close_panel()

    def _delete(self, name):
        if _ask(self, "Видалити профіль", f"Видалити профіль «{name}»?"):
            os.remove(store.profile_path(name))
            if self.app.hw.name == name:
                self.app.hw.name = ""
                self.app.hw_changed()
            self.rebuild()
            self.app.refresh()

    def _import(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("Відкрити профіль"),
                                              system.profiles_dir(),
                                              tr("Профілі (*.json)"))
        if path:
            self.app.load_hw_profile(path, os.path.basename(path)[:-5])
            self.close_panel()

    def _apply_set(self, i):
        name, _desc, binds = SETS[i]
        p = store.HwProfile(name)
        p.led = self.app.hw.led
        for a, d in binds.items():
            p.set(a, store.Binding.from_dict(d))
        self.app.hw = p
        self.app.hw_changed()
        self.close_panel()
        if _ask(self.app, "Готовий набір",
                f"Набір «{name}» застосовано. Записати його в пад зараз?"):
            self.app.write_all()


# =================================================== профілі фонового режиму ==

class BgProfilesPanel(FloatingPanel):
    def __init__(self, app):
        super().__init__(app.root, "Профілі фонового режиму", width=780,
                         max_body=620)
        self.app = app
        self.sel = 0

    def rebuild(self):
        cfg = self.app.cfg
        self.sel = max(0, min(self.sel, len(cfg.profiles) - 1))
        clear_layout(self.body_l)

        left = vbox(spacing=6)
        for i, p in enumerate(cfg.profiles):
            row = ClickFrame()
            row.setObjectName("rowSel" if i == self.sel else "row")
            row.setCursor(Qt.PointingHandCursor)
            row.clicked.connect(lambda i=i: self._select(i))
            t = Toggle(cfg.is_on(p))
            t.setToolTip(tr("Задіяти профіль (вимкнені пропускаються)"))
            t.toggled.connect(lambda on, i=i: self._enable(i, on))
            texts = vbox(label(p["name"], "h2"),
                         label(p.get("app") or "без прив’язки", "muted"),
                         spacing=0)
            row.setLayout(hbox(t, texts, None,
                               label("активний", "ok") if i == cfg.active
                               else None, spacing=12, margins=(10, 8, 12, 8)))
            left.addWidget(row)
        left.addLayout(hbox(button("＋ Новий", None, self._add),
                            button("Копіювати", None, self._copy),
                            button("Видалити", "danger", self._delete), None))
        left.addStretch(1)

        p = cfg.profiles[self.sel]
        name = QLineEdit(p["name"])
        name.editingFinished.connect(lambda: self._rename(name.text()))
        app_e = QLineEdit(p.get("app", ""))
        app_e.setPlaceholderText(tr("напр. photoshop.exe"))
        app_e.editingFinished.connect(lambda: self._set_app(app_e.text()))

        sw_card = QFrame()
        sw_card.setObjectName("subcard")
        chips = []
        group = QButtonGroup(sw_card)
        for a in (1, 2, 3, pad.KNOB_PUSH):
            title = "Натиск енкодера" if a == pad.KNOB_PUSH else f"Кнопка {a}"
            c = chip(f"{tr(title)} · {cfg.codes.get(a, '').upper()}",
                     cfg.switch_action == a, lambda a=a: self._switch(a))
            group.addButton(c)
            chips.append(c)
        auto = SwitchRow("Автоперемикання за активним вікном",
                         "Без прив’язки повертається профіль, вибраний вручну",
                         cfg.auto_switch, self._auto)
        sw_card.setLayout(vbox(label("ПЕРЕМИКАННЯ (ДЛЯ ВСІХ ПРОФІЛІВ)", "caps"),
                               label("Подвійне натискання перемикає профіль "
                                     "по колу:"),
                               flow(chips), auto, spacing=8,
                               margins=(14, 12, 14, 8)))

        right = vbox(label("Назва профілю", "muted"), name,
                     label("Вмикати для програми", "muted"),
                     hbox(app_e, button("З запущених…", None, self._pick),
                          icon_button("close", "Прибрати прив’язку",
                                      lambda: self._set_app(""), box=True)),
                     hbox(button("Зробити активним зараз", None,
                                 self._activate), None),
                     sw_card, None, spacing=8)
        cols = hbox(left, right, spacing=20)
        cols.setStretch(0, 5)
        cols.setStretch(1, 6)
        self.body_l.addLayout(cols)
        self.refit()

    def _changed(self):
        self.app.cfg_changed()
        self.app.last_fg = None
        self.rebuild()

    def _select(self, i):
        self.sel = i
        self.rebuild()

    def _enable(self, i, on):
        cfg = self.app.cfg
        cfg.profiles[i]["enabled"] = on
        if not on and i == cfg.active:
            cfg.next_profile()
            self.app.base_active = cfg.active
        self._changed()

    def _add(self):
        name, ok = QInputDialog.getText(self, tr("Новий профіль"),
                                        tr("Назва профілю:"))
        if ok and name.strip():
            self.app.cfg.profiles.append({"name": name.strip(), "bindings": {},
                                          "app": "", "enabled": True})
            self.sel = len(self.app.cfg.profiles) - 1
            self._changed()

    def _copy(self):
        cfg = self.app.cfg
        cfg.profiles.append(cfg.copy_profile(self.sel))
        self.sel = len(cfg.profiles) - 1
        self._changed()

    def _delete(self):
        cfg = self.app.cfg
        if len(cfg.profiles) <= 1:
            self.app.toast("Останній профіль видалити не можна")
            return
        if not _ask(self, "Видалити профіль",
                    f"Видалити профіль «{cfg.profiles[self.sel]['name']}»?"):
            return
        cfg.profiles.pop(self.sel)
        cfg.active = self.app.base_active = 0
        self.sel = 0
        self._changed()

    def _rename(self, text):
        if text.strip() and text.strip() != self.app.cfg.profiles[self.sel]["name"]:
            self.app.cfg.profiles[self.sel]["name"] = text.strip()
            self._changed()

    def _set_app(self, text):
        self.app.cfg.profiles[self.sel]["app"] = text.strip().lower()
        self._changed()

    def _pick(self):
        self.app.pick_app(self._set_app)

    def _activate(self):
        cfg = self.app.cfg
        cfg.active = self.app.base_active = self.sel
        self._changed()
        self.app.osd.show_message(cfg.profile()["name"], "профіль увімкнено")

    def _switch(self, a):
        self.app.cfg.switch_action = a
        self.app.cfg_changed()

    def _auto(self, on):
        self.app.cfg.auto_switch = on
        self.app.cfg_changed()
        self.app.last_fg = None


# ======================================================= вільні коди ==

class FlashPanel(FloatingPanel):
    def __init__(self, app):
        super().__init__(app.root, "Прошити вільні коди", width=560)
        self.app = app

    def rebuild(self):
        cfg = self.app.cfg
        clear_layout(self.body_l)
        clear_layout(self.foot_l)
        add = self.body_l.addWidget
        add(label("Кнопки й енкодер один раз прошиваються «вільними» "
                  "клавішами F13–F24. Далі всі дії виконує програма — "
                  "профілі перемикаються без перепрошивки.", "muted",
                  wrap=True))
        grid_w = QWidget()
        grid = QGridLayout(grid_w)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(6)
        for i, a in enumerate(pad.ACTIONS):
            f = QFrame()
            f.setObjectName("row")
            f.setLayout(hbox(label(pad.ACTION_NAMES[a]), None,
                             label(cfg.codes.get(a, "—").upper(), "code"),
                             margins=(12, 8, 12, 8)))
            grid.addWidget(f, i // 2, i % 2)
        add(grid_w)
        led = Segmented(list(enumerate(pad.LED_MODES)), cfg.flash_led)
        led.changed.connect(self._led)
        self.body_l.addLayout(hbox(label("Підсвітка разом із кодами:",
                                         "muted"), led, None))
        self.foot.show()
        self.foot_l.addStretch(1)
        self.foot_l.addWidget(button("Скасувати", None, self.close_panel))
        self.foot_l.addWidget(button("Прошити", "accent", self._flash,
                                     icon("bolt", "#ffffff")))
        self.refit()

    def _led(self, m):
        self.app.cfg.flash_led = m
        self.app.cfg_changed()

    def _flash(self):
        if self.app.flash_free_codes():
            self.close_panel()


# ============================================================ налаштування ==

OSD_POSITIONS = [("top-left", "Верхній лівий кут"), ("top", "Вгорі по центру"),
                 ("top-right", "Верхній правий кут"), None,
                 ("center", "По центру екрана"), None,
                 ("bottom-left", "Нижній лівий кут"),
                 ("bottom", "Внизу по центру"),
                 ("bottom-right", "Нижній правий кут")]


class SettingsPanel(FloatingPanel):
    def __init__(self, app):
        super().__init__(app.root, "Налаштування", width=780, max_body=600)
        self.app = app
        self.page = 0

    def rebuild(self):
        clear_layout(self.body_l)
        self.body_l.setContentsMargins(0, 0, 0, 0)
        nav = QFrame()
        nav.setObjectName("nav")
        nav.setFixedWidth(180)
        nav_l = vbox(spacing=4, margins=(10, 14, 10, 14))
        nav.setLayout(nav_l)
        self.stack = QStackedWidget()
        group = QButtonGroup(nav)
        for i, (title, build) in enumerate((
                ("Загальні", self._general), ("Сповіщення", self._osd),
                ("Пад", self._device), ("Про програму", self._about))):
            b = button(title, "navbtn", lambda i=i: self._go(i))
            b.setCheckable(True)
            b.setChecked(i == self.page)
            group.addButton(b)
            nav_l.addWidget(b)
            page = QWidget()
            lay = vbox(spacing=6, margins=(20, 16, 20, 18))
            page.setLayout(lay)
            build(lay)
            lay.addStretch(1)
            self.stack.addWidget(page)
        nav_l.addStretch(1)
        self.stack.setCurrentIndex(self.page)
        self.body_l.addLayout(hbox(nav, self.stack, spacing=0))
        self.refit()

    def _go(self, i):
        self.page = i
        self.stack.setCurrentIndex(i)
        self.refit()

    def _set(self, attr, value, restart=False):
        setattr(self.app.cfg, attr, value)
        self.app.cfg_changed(restart=restart)

    # ---- загальні
    def _general(self, lay):
        cfg = self.app.cfg
        theme = Segmented([("auto", "Авто"), ("dark", "Темна"),
                           ("light", "Світла")], cfg.theme)
        theme.changed.connect(self.app.set_theme)
        lay.addLayout(hbox(label("Тема інтерфейсу"), None, theme,
                           margins=(0, 4, 0, 8)))
        lang = Segmented(i18n.LANGS, cfg.lang)
        for code, name in i18n.LANGS:      # назви мов — завжди рідною мовою
            lang.buttons[code].setText(name)
        lang.changed.connect(self.app.set_language)
        lay.addLayout(hbox(label("Мова"), None, lang, margins=(0, 0, 0, 8)))
        lay.addWidget(hline())
        try:
            auto_on = system.autostart_enabled()
        except OSError:
            auto_on = False
        for title, hint, val, slot in (
                ("Запускати разом із Windows",
                 "Стартує згорнутою у трей з увімкненим фоновим режимом",
                 auto_on, self.app.set_autostart),
                ("Згортати у трей при закритті", "Замість виходу з програми",
                 cfg.close_to_tray, lambda on: self._set("close_to_tray", on)),
                ("Подвійні натискання кнопок",
                 "Окрема дія на подвійне натискання будь-якої кнопки у "
                 "фоновому режимі; одиночна спрацьовує із затримкою на час "
                 "нижче",
                 cfg.double_press, self._double),
                ("Дебаг-лог", "Писати всі події та помилки у macropad.log",
                 cfg.debug, self._debug)):
            lay.addWidget(SwitchRow(title, hint, val, slot))
            if slot == self._double:
                ms = QSpinBox()
                ms.setRange(150, 1500)
                ms.setSingleStep(50)
                ms.setSuffix(tr(" мс"))
                ms.setValue(cfg.double_ms)
                ms.valueChanged.connect(lambda v: self._set("double_ms", v))
                row = hbox(vbox(
                    label("Час подвійного натискання"),
                    label("Максимальна пауза між двома натисканнями (і для "
                          "перемикання профілів). Менше — швидша одиночна "
                          "дія, більше — легше встигнути", "muted",
                          wrap=True), spacing=1), ms, spacing=14,
                    margins=(0, 2, 0, 6))
                row.setStretch(0, 1)
                lay.addLayout(row)
            lay.addWidget(hline())
        lay.addLayout(hbox(button("Відкрити лог", None, self._open_log), None,
                           margins=(0, 8, 0, 0)))

    def _double(self, on):
        self._set("double_press", on)
        self.app.refresh_editor()

    def _debug(self, on):
        self._set("debug", on)
        system.set_debug(on)

    def _open_log(self):
        if os.path.exists(system.log_path()):
            os.startfile(system.log_path())
        else:
            self.app.toast("Лог порожній — увімкніть «Дебаг-лог» і повторіть "
                           "дію")

    # ---- сповіщення
    def _osd(self, lay):
        o = self.app.cfg.osd
        lay.addWidget(SwitchRow("Показувати сповіщення про зміну профілю", "",
                                o["enabled"], lambda on: self._o("enabled", on)))
        lay.addWidget(hline())

        pos_w = QFrame()
        pos_w.setObjectName("subcard")
        grid = QGridLayout(pos_w)
        grid.setContentsMargins(6, 6, 6, 6)
        grid.setSpacing(4)
        group = QButtonGroup(pos_w)
        for i, item in enumerate(OSD_POSITIONS):
            if item:
                b = button("", "pos", lambda v=item[0]: self._o("position", v),
                           tip=item[1])
                b.setAccessibleName(tr(item[1]))
                b.setCheckable(True)
                b.setChecked(o["position"] == item[0])
                group.addButton(b)
                grid.addWidget(b, i // 3, i % 3)
        pos_w.setFixedWidth(132)

        size = Segmented([("small", "Малий"), ("medium", "Середній"),
                          ("large", "Великий")], o["size"])
        size.changed.connect(lambda v: self._o("size", v))
        dur = QDoubleSpinBox()
        dur.setRange(0.5, 10)
        dur.setSingleStep(0.5)
        dur.setDecimals(1)
        dur.setSuffix(tr(" с"))
        dur.setValue(float(o["duration"]))
        dur.valueChanged.connect(lambda v: self._o("duration", v))
        op_lbl = label(f"{int(float(o['opacity']) * 100)}%")
        op = QSlider(Qt.Horizontal)
        op.setRange(20, 100)
        op.setValue(int(float(o["opacity"]) * 100))
        op.valueChanged.connect(lambda v: (op_lbl.setText(f"{v}%"),
                                           self._o("opacity", v / 100)))
        rad = QSpinBox()
        rad.setRange(0, 40)
        rad.setValue(int(o["radius"]))
        rad.valueChanged.connect(lambda v: self._o("radius", v))
        bw = QSpinBox()
        bw.setRange(0, 10)
        bw.setValue(int(o["border_width"]))
        bw.valueChanged.connect(lambda v: self._o("border_width", v))

        form = QGridLayout()
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(8)
        for r, (t, w) in enumerate((("Розмір", size), ("Тривалість", dur),
                                    ("Непрозорість", hbox(op, op_lbl)),
                                    ("Кути, px", rad), ("Рамка, px", bw))):
            form.addWidget(label(t, "muted"), r, 0)
            (form.addLayout if not isinstance(w, QWidget) else form.addWidget)(
                w, r, 1)
        lay.addLayout(hbox(vbox(label("Розташування", "muted"), pos_w, None),
                           form, spacing=24, margins=(0, 6, 0, 6)))

        self._color_btns = {}
        colors = []
        for key, title in (("bg", "Фон"), ("fg", "Текст"), ("border", "Рамка")):
            b = button(title, None, lambda k=key: self._pick_color(k))
            b.setIcon(self._swatch(o[key]))
            self._color_btns[key] = b
            colors.append(b)
        lay.addLayout(hbox(label("Кольори", "muted"), *colors,
                           button("Скинути стиль", "ghost", self._reset_osd),
                           None, margins=(0, 6, 0, 6)))
        lay.addLayout(hbox(button("Перевірити сповіщення", None,
                                  self.app.osd_test), None))

    def _swatch(self, color):
        pm = QPixmap(16, 16)
        pm.fill(QColor(color))
        return QIcon(pm)

    def _o(self, key, value):
        self.app.cfg.osd[key] = value
        self.app.cfg_changed()

    def _pick_color(self, key):
        col = QColorDialog.getColor(QColor(self.app.cfg.osd[key]), self,
                                    tr("Виберіть колір"))
        if col.isValid():
            self._o(key, col.name())
            self._color_btns[key].setIcon(self._swatch(col.name()))
            self.app.osd_test()

    def _reset_osd(self):
        self.app.cfg.osd = {**store.DEFAULT_OSD,
                            "enabled": self.app.cfg.osd["enabled"]}
        self.app.cfg_changed()
        self.rebuild()
        self.app.osd_test()

    # ---- пад
    def _device(self, lay):
        app, cfg = self.app, self.app.cfg
        card = QFrame()
        card.setObjectName("subcard")
        on = app.pad.connected
        title = label("3 кнопки + енкодер", "h2")
        state = label(app.pad.describe() if on else "Не підключено — "
                      "під’єднайте пад", "muted", wrap=True)
        dot = label()
        dot.setPixmap(dot_icon(C["ok"] if on else C["faint"]).pixmap(10, 10))
        card.setLayout(vbox(hbox(dot, title, None), state,
                            label("1 шар · до 5 кроків у макросі · 3 режими "
                                  "підсвітки", "muted"),
                            spacing=4, margins=(14, 12, 14, 12)))
        lay.addWidget(card)
        lay.addSpacing(6)
        notify = SwitchRow("Сповіщення про підключення / відключення",
                           "З моделлю, VID/PID і протоколом", cfg.notify_device,
                           lambda v: self._set("notify_device", v))
        notify.toggle.setEnabled(cfg.require_device)

        def _req(v):
            self._set("require_device", v, restart=True)
            notify.toggle.setEnabled(v)
        lay.addWidget(SwitchRow("Фоновий режим лише при підключеному паді",
                                "Без нього — призупиняється до появи",
                                cfg.require_device, _req))
        lay.addWidget(hline())
        lay.addWidget(notify)
        lay.addLayout(hbox(button("Перепідключити", None, self._reconnect),
                           None, margins=(0, 10, 0, 0)))

    def _reconnect(self):
        self.app.pad.disconnect()
        self.app.tick_connect()
        self.rebuild()

    # ---- про програму
    def _about(self, lay):
        lay.addWidget(label("МакроПад — конфігуратор", "h1"))
        lay.addWidget(label(f"Версія {__version__}", "muted"))
        lay.addSpacing(6)
        modes = label(
            "<b>Прошивка</b> — дії записуються в пам’ять пада й працюють без "
            "програми.<br><b>Фоновий режим</b> — пад надсилає вільні коди "
            "F13–F24, дії виконує програма; профілі перемикаються миттєво."
            "<br><b>Автопрошивка</b> — пад перепрошивається профілем "
            "активної програми.", wrap=True)
        modes.setTextFormat(Qt.RichText)
        lay.addWidget(modes)
        lay.addSpacing(6)
        self.lbl_upd = label("", "muted", wrap=True)
        lay.addLayout(hbox(button("Перевірити оновлення", None, self._updates),
                           self.lbl_upd, spacing=12))
        lay.addLayout(hbox(*[button(t, "ghost",
                                    lambda u=u: QDesktopServices.openUrl(QUrl(u)))
                             for t, u in (("GitHub — сторінка проєкту",
                                           system.REPO_URL),
                                          ("Релізи", system.RELEASES_URL),
                                          ("Джерело протоколу",
                                           system.PROTOCOL_URL))], None))
        lay.addLayout(hbox(button("Відкрити папку профілів", None,
                                  lambda: os.startfile(system.profiles_dir())),
                           None))
        paths = label(f"Профілі: {system.profiles_dir()}\n"
                      f"Лог: {system.log_path()}", "faint", wrap=True)
        paths.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(paths)
        lay.addWidget(label("Протокол обміну портовано з rOzzy1987/MacroPad "
                            "(GPL-3.0).", "faint", wrap=True))

    def _updates(self):
        self.lbl_upd.setText(tr("Перевіряю…"))
        self.lbl_upd.repaint()
        newer, text = system.check_updates()
        self.lbl_upd.setText(tr(text))
        if newer and _ask(self, "Доступне оновлення",
                          f"{text} (у вас {__version__}). Відкрити сторінку "
                          "релізів?"):
            QDesktopServices.openUrl(QUrl(system.RELEASES_URL))


# ========================================================= вибір програми ==

class AppPicker(FloatingPanel):
    def __init__(self, app):
        super().__init__(app.root, "Запущені програми", width=420,
                         max_body=420)
        self.app = app
        self.callback = None

    def rebuild(self):
        clear_layout(self.body_l)
        apps = system.running_apps()
        if not apps:
            self.body_l.addWidget(label("Вікон не знайдено", "muted"))
        for exe, title in apps:
            b = button(f"{exe}   ·   {title[:48]}", "navbtn",
                       lambda exe=exe: self._pick(exe))
            b.setStyleSheet(f"color: {C['text']}; font-weight: 400;")
            self.body_l.addWidget(b)
        self.body_l.setSpacing(2)
        self.refit()

    def _pick(self, exe):
        cb = self.callback
        self.close_panel()
        if cb:
            cb(exe)
