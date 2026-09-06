# -*- coding: utf-8 -*-
"""Віджети: візуальний макет клавіатури та поле захоплення комбінацій."""

from PySide6.QtCore import Qt, QRectF, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QLineEdit, QWidget

from .keycodes import (
    MOD_ALT, MOD_CTRL, MOD_SHIFT, MOD_WIN, QT_TO_HID, VK_TO_HID, VK_TO_NAME,
    step_text,
)

SCALE = 5.2  # мм -> пікселі

DARK_COLORS = {
    "bg": "#23262e", "btn": "#3a3f4d", "hover": "#464c5e",
    "selected": "#4f8cff", "bound": "#67d18a", "text": "#e8eaf0",
    "sub": "#9aa0b0", "border": "#555b6b",
}
LIGHT_COLORS = {
    "bg": "#e6e9f0", "btn": "#ffffff", "hover": "#f0f3f8",
    "selected": "#2f66cc", "bound": "#2f9e5f", "text": "#23262c",
    "sub": "#6a7080", "border": "#b9bfcc",
}


class KeyboardView(QWidget):
    """Малює клавіатуру; клік по кнопці/зоні енкодера обирає дію."""

    actionSelected = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.layout_def = None
        self.selected_action = None
        self._zones = []       # [(QRectF, action, підпис, is_knob_zone)]
        self._hover = None
        self.summaries = {}    # {action: короткий текст біндингу}
        self.colors = dict(DARK_COLORS)
        self.setMouseTracking(True)

    def set_dark(self, dark: bool):
        self.colors = dict(DARK_COLORS if dark else LIGHT_COLORS)
        self.update()

    def set_layout(self, layout_def):
        self.layout_def = layout_def
        self.selected_action = None
        self._rebuild_zones()
        if self.layout_def and self.layout_def.controls:
            self.select_action(self.layout_def.controls[0].actions[0])
        self.update()

    def select_action(self, action):
        self.selected_action = action
        self.actionSelected.emit(action)
        self.update()

    def _rebuild_zones(self):
        self._zones = []
        if not self.layout_def:
            return
        pad = 14
        max_x = max_y = 0
        for c in self.layout_def.controls:
            rect = QRectF(pad + c.x * SCALE, pad + c.y * SCALE,
                          c.w * SCALE, c.h * SCALE)
            if c.kind == "button":
                self._zones.append((rect, c.actions[0], c.name, False))
            else:
                left, push, right = c.actions
                third = rect.width() / 3
                self._zones.append((QRectF(rect.x(), rect.y(), third, rect.height()),
                                    left, "◀", True))
                self._zones.append((QRectF(rect.x() + third, rect.y(), third,
                                           rect.height()), push, "⦿", True))
                self._zones.append((QRectF(rect.x() + 2 * third, rect.y(), third,
                                           rect.height()), right, "▶", True))
            max_x = max(max_x, rect.right())
            max_y = max(max_y, rect.bottom())
        self.setMinimumSize(int(max_x + pad), int(max_y + pad + 4))

    # -------------------------------------------------------------- events --

    def mouseMoveEvent(self, e):
        pos = e.position()
        hover = None
        for rect, action, _, _ in self._zones:
            if rect.contains(pos):
                hover = action
                break
        if hover != self._hover:
            self._hover = hover
            self.setCursor(Qt.PointingHandCursor if hover else Qt.ArrowCursor)
            self.update()

    def mousePressEvent(self, e):
        for rect, action, _, _ in self._zones:
            if rect.contains(e.position()):
                self.select_action(action)
                return

    def paintEvent(self, _):
        c = {k: QColor(v) for k, v in self.colors.items()}
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), c["bg"])

        if not self.layout_def:
            p.setPen(c["sub"])
            p.drawText(self.rect(), Qt.AlignCenter, "Розкладку не вибрано")
            return

        name_font = QFont(self.font())
        name_font.setPointSize(11)
        name_font.setBold(True)
        sub_font = QFont(self.font())
        sub_font.setPointSize(7)

        for rect, action, label, is_knob in self._zones:
            selected = action == self.selected_action
            hovered = action == self._hover
            fill = c["hover"] if hovered else c["btn"]
            p.setBrush(fill)
            border = c["selected"] if selected else (
                c["bound"] if self.summaries.get(action) else c["border"])
            p.setPen(QPen(border, 2.4 if selected else 1.4))
            r = rect.adjusted(2, 2, -2, -2)
            if is_knob:
                p.drawRoundedRect(r, r.width() / 2.6, r.width() / 2.6)
            else:
                p.drawRoundedRect(r, 9, 9)

            p.setPen(c["text"])
            p.setFont(name_font)
            text_rect = r.adjusted(0, 4, 0, -r.height() / 2.4)
            p.drawText(text_rect, Qt.AlignHCenter | Qt.AlignVCenter, label)

            summary = self.summaries.get(action, "")
            if summary:
                p.setPen(c["bound"] if not selected else c["selected"])
                p.setFont(sub_font)
                sum_rect = r.adjusted(2, r.height() / 2.2, -2, -3)
                fm = p.fontMetrics()
                elided = fm.elidedText(summary, Qt.ElideRight,
                                       int(sum_rect.width()))
                p.drawText(sum_rect, Qt.AlignHCenter | Qt.AlignTop, elided)


class HotkeyCaptureEdit(QLineEdit):
    """Поле комбінації у форматі бібліотеки keyboard: «ctrl+shift+s»."""

    QT_NAMES = {
        Qt.Key_Return: "enter", Qt.Key_Enter: "enter", Qt.Key_Escape: "esc",
        Qt.Key_Backspace: "backspace", Qt.Key_Tab: "tab",
        Qt.Key_Space: "space", Qt.Key_Delete: "delete",
        Qt.Key_Insert: "insert", Qt.Key_Home: "home", Qt.Key_End: "end",
        Qt.Key_PageUp: "page up", Qt.Key_PageDown: "page down",
        Qt.Key_Up: "up", Qt.Key_Down: "down", Qt.Key_Left: "left",
        Qt.Key_Right: "right", Qt.Key_Print: "print screen",
        Qt.Key_Minus: "-", Qt.Key_Equal: "=", Qt.Key_Comma: ",",
        Qt.Key_Period: ".", Qt.Key_Slash: "/", Qt.Key_Backslash: "\\",
        Qt.Key_Semicolon: ";", Qt.Key_Apostrophe: "'",
        Qt.Key_BracketLeft: "[", Qt.Key_BracketRight: "]",
        Qt.Key_QuoteLeft: "`",
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self._capturing = False
        self.setPlaceholderText("напр. ctrl+shift+s")

    def start_capture(self):
        self._capturing = True
        self.setText("Натисніть комбінацію…")
        self.setFocus()

    def _key_name(self, e):
        # спершу віртуальний код Windows — не залежить від розкладки
        name = VK_TO_NAME.get(e.nativeVirtualKey())
        if name:
            return name
        key = e.key()
        if Qt.Key_A <= key <= Qt.Key_Z:
            return chr(key).lower()
        if Qt.Key_0 <= key <= Qt.Key_9:
            return chr(key)
        if Qt.Key_F1 <= key <= Qt.Key_F24:
            return f"f{key - Qt.Key_F1 + 1}"
        return self.QT_NAMES.get(key)

    def keyPressEvent(self, e):
        if not self._capturing:
            super().keyPressEvent(e)
            return
        if e.isAutoRepeat():
            return
        key = e.key()
        if key in (Qt.Key_Control, Qt.Key_Shift, Qt.Key_Alt, Qt.Key_Meta,
                   Qt.Key_AltGr):
            return
        name = self._key_name(e)
        if name is None:
            return
        parts = []
        qm = e.modifiers()
        if qm & Qt.ControlModifier:
            parts.append("ctrl")
        if qm & Qt.ShiftModifier:
            parts.append("shift")
        if qm & Qt.AltModifier:
            parts.append("alt")
        if qm & Qt.MetaModifier:
            parts.append("windows")
        parts.append(name)
        self._capturing = False
        self.setText("+".join(parts))
        self.editingFinished.emit()


class KeyCaptureEdit(QLineEdit):
    """Поле, що ловить натиснуту комбінацію та віддає (модифікатори, HID-код)."""

    captured = Signal(int, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setPlaceholderText("Клацніть сюди і натисніть комбінацію…")

    def _mods(self, e):
        mods = 0
        qm = e.modifiers()
        if qm & Qt.ControlModifier:
            mods |= MOD_CTRL
        if qm & Qt.ShiftModifier:
            mods |= MOD_SHIFT
        if qm & Qt.AltModifier:
            mods |= MOD_ALT
        if qm & Qt.MetaModifier:
            mods |= MOD_WIN
        return mods

    def keyPressEvent(self, e):
        if e.isAutoRepeat():
            return
        key = e.key()
        if key in (Qt.Key_Control, Qt.Key_Shift, Qt.Key_Alt, Qt.Key_Meta,
                   Qt.Key_AltGr):
            self.setText("… + ?")
            return
        # VK не залежить від розкладки; Qt-код — запасний варіант
        hid_code = VK_TO_HID.get(e.nativeVirtualKey()) or QT_TO_HID.get(key)
        if hid_code is None:
            self.setText("Ця клавіша не підтримується")
            return
        mods = self._mods(e)
        self.setText(step_text(mods, hid_code))
        self.captured.emit(mods, hid_code)

    def keyReleaseEvent(self, e):
        if not self.text() or self.text().startswith("…"):
            self.clear()
