# -*- coding: utf-8 -*-
"""Віджети та стиль нового інтерфейсу: тема, перемикачі, сегменти, плаваючі
панелі, тост, намальований пад, поля захоплення клавіш, сповіщення OSD."""

import math
from string import Template

from PySide6.QtCore import (
    QEvent, QPoint, QPointF, QPropertyAnimation, QRect, QRectF, QSize, Qt,
    QTimer, Signal,
)
from PySide6.QtGui import (
    QColor, QFont, QGuiApplication, QIcon, QPainter, QPainterPath, QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QAbstractButton, QApplication, QButtonGroup, QFrame,
    QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QLayout, QLineEdit,
    QPushButton, QScrollArea, QToolTip, QVBoxLayout, QWidget,
)

from .i18n import tr
from .keys import MOD_ALT, MOD_CTRL, MOD_SHIFT, MOD_WIN, VK_TO_HID, VK_TO_NAME
from .system import system_is_light

# ------------------------------------------------------------------ тема --

DARK = dict(bg="#15171c", bar="#1b1e24", card="#1f222a", panel="#20232b",
            field="#15171c", raised="#262a33", key="#2a2e38", keyHi="#313642",
            border="#2f3340", border2="#3a3f4d", text="#e8eaf0",
            muted="#a3a9b8", faint="#8a90a0", accent="#2f66cc",
            accent2="#4f8cff", accentText="#8fb3ff", sel="#2b3346",
            ok="#3ecf8e", warn="#f2b25c", danger="#ff9b9b", off="#3a3f4d",
            overlay="#9e08090c")
LIGHT = dict(bg="#eef0f4", bar="#ffffff", card="#ffffff", panel="#ffffff",
             field="#f6f7fa", raised="#f1f3f7", key="#f4f5f8", keyHi="#e9edf5",
             border="#dde1e8", border2="#c6cbd6", text="#1f232b",
             muted="#596071", faint="#6b7282", accent="#2f66cc",
             accent2="#2f66cc", accentText="#2456b8", sel="#e2eafa",
             ok="#1b8f5c", warn="#9a6200", danger="#c23a3a", off="#c6cbd6",
             overlay="#66101420")
C = dict(DARK)

_QSS = Template("""
* { font-family: "Segoe UI"; font-size: 10pt; color: $text; }
QMainWindow, QWidget#root { background: $bg; }
QToolTip { background: $panel; color: $text; border: 1px solid $border2;
           padding: 4px 8px; }
QFrame#topbar { background: $bar; border-bottom: 1px solid $border; }
QLabel#brand { font-size: 13pt; font-weight: 600; }
QLabel#h1 { font-size: 16pt; font-weight: 600; }
QLabel#h2 { font-size: 11.5pt; font-weight: 600; }
QLabel#caps { color: $muted; font-size: 8.5pt; font-weight: 600; }
QLabel#muted { color: $muted; }
QLabel#faint { color: $faint; }
QLabel#warn { color: $warn; }
QLabel#ok { color: $ok; }
QLabel#code { color: $accentText; font-weight: 600; }
QLabel#toast { background: $sel; border: 1px solid $accent2;
               border-radius: 12px; padding: 10px 18px; }
QFrame#seg { background: $raised; border-radius: 10px; }
QPushButton#segbtn { background: transparent; border: none;
    border-radius: 7px; padding: 6px 14px; color: $muted;
    font-weight: 600; }
QPushButton#segbtn:hover { color: $text; }
QPushButton#segbtn:checked { background: $accent; color: #ffffff; }
QPushButton { background: $raised; border: 1px solid $border2;
    border-radius: 9px; padding: 8px 14px; }
QPushButton:hover { border-color: $accent2; }
QPushButton:disabled { color: $faint; }
QPushButton#accent { background: $accent; border: 1px solid $accent2;
    color: #ffffff; font-weight: 600; padding: 9px 18px; }
QPushButton#accent:hover { background: #3a75e0; }
QPushButton#ghost { background: transparent; border: none;
    color: $accentText; padding: 8px 6px; }
QPushButton#danger { background: transparent; border: none;
    color: $danger; padding: 8px 6px; }
QPushButton#dashed { background: transparent; border: 1px dashed $border2;
    color: $muted; }
QPushButton#dashed:hover { color: $text; border-color: $accent2; }
QPushButton#chip { background: $raised; border: 1px solid $border2;
    border-radius: 8px; padding: 6px 11px; }
QPushButton#chip:checked { background: $accent; border-color: $accent2;
    color: #ffffff; }
QPushButton#icon { background: transparent; border: none;
    border-radius: 8px; padding: 6px; }
QPushButton#icon:hover { background: $raised; }
QPushButton#iconbox { background: $raised; border: 1px solid $border2;
    border-radius: 11px; padding: 9px; }
QPushButton#device { background: $raised; border: 1px solid $border2;
    border-radius: 20px; padding: 6px 14px; text-align: left; }
QPushButton#navbtn { background: transparent; border: none;
    border-radius: 8px; padding: 9px 12px; color: $muted;
    font-weight: 600; text-align: left; }
QPushButton#navbtn:checked { background: $sel; color: $text; }
QPushButton#tile { background: $raised; border: 1px solid $border2;
    border-radius: 10px; padding: 12px; text-align: left; font-weight: 600; }
QPushButton#tile:checked { background: $accent; border-color: $accent2;
    color: #ffffff; }
QPushButton#setcard { background: $raised; border: 1px solid $border2;
    border-radius: 12px; padding: 12px; text-align: left; }
QPushButton#pos { background: $raised; border: 1px solid $border2;
    border-radius: 6px; min-height: 26px; min-width: 32px; padding: 0; }
QPushButton#pos:checked { background: $accent; border-color: $accent2; }
QFrame#card { background: $card; border: 1px solid $border;
    border-radius: 14px; }
QFrame#subcard { background: $bar; border: 1px solid $border;
    border-radius: 12px; }
QFrame#row { background: $bar; border: 1px solid $border;
    border-radius: 10px; }
QFrame#rowSel { background: $sel; border: 1px solid $accent2;
    border-radius: 10px; }
QFrame#panel { background: $panel; border: 1px solid $border2;
    border-radius: 16px; }
QFrame#panelHead { border: none; border-bottom: 1px solid $border;
    background: transparent; }
QFrame#panelFoot { background: $bar; border: none;
    border-top: 1px solid $border; border-bottom-left-radius: 16px;
    border-bottom-right-radius: 16px; }
QFrame#nav { background: $bar; border: none;
    border-right: 1px solid $border; border-bottom-left-radius: 15px; }
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button { width: 0;
    border: none; }
QFrame#line { background: $border; border: none; max-height: 1px;
    min-height: 1px; }
QLineEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox {
    background: $field; border: 1px solid $border2; border-radius: 9px;
    padding: 7px 10px; selection-background-color: $accent; }
QLineEdit:focus, QPlainTextEdit:focus, QSpinBox:focus,
QDoubleSpinBox:focus { border-color: $accent2; }
QLineEdit#capture { border: 1px dashed $accent2; padding: 11px 12px; }
QScrollArea, QScrollArea > QWidget > QWidget { background: transparent;
    border: none; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: $border2; border-radius: 4px;
    min-height: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
QSlider::groove:horizontal { height: 5px; background: $border2;
    border-radius: 2px; }
QSlider::handle:horizontal { width: 16px; margin: -6px 0;
    border-radius: 8px; background: $accent2; }
QMenu { background: $panel; border: 1px solid $border2; padding: 4px; }
QMenu::item { padding: 6px 18px; border-radius: 6px; }
QMenu::item:selected { background: $accent; color: #ffffff; }
QMessageBox, QInputDialog, QColorDialog, QFileDialog { background: $panel; }
""")


def resolve_theme(name):
    if name == "auto":
        return "light" if system_is_light() else "dark"
    return name


def apply_theme(name):
    C.clear()
    C.update(LIGHT if resolve_theme(name) == "light" else DARK)
    app = QApplication.instance()
    if app:
        app.setStyleSheet(_QSS.substitute(C))


# ------------------------------------------------------------------ іконки --

def _draw_icon(p, name):
    """Малює іконку у полі 24×24 поточним пером."""
    if name == "gear":
        p.drawEllipse(QPointF(12, 12), 3, 3)
        p.drawEllipse(QPointF(12, 12), 7, 7)
        for i in range(8):
            a = i * math.pi / 4
            p.drawLine(QPointF(12 + 7 * math.cos(a), 12 + 7 * math.sin(a)),
                       QPointF(12 + 10 * math.cos(a), 12 + 10 * math.sin(a)))
    elif name == "refresh":
        p.drawArc(QRectF(4, 4, 16, 16), 60 * 16, 290 * 16)
        p.drawLine(QPointF(20, 4), QPointF(20, 9))
        p.drawLine(QPointF(20, 9), QPointF(15, 9))
    elif name == "close":
        p.drawLine(QPointF(6, 6), QPointF(18, 18))
        p.drawLine(QPointF(18, 6), QPointF(6, 18))
    elif name == "trash":
        p.drawLine(QPointF(4, 6), QPointF(20, 6))
        p.drawPolyline([QPointF(9, 6), QPointF(9, 3.5), QPointF(15, 3.5),
                        QPointF(15, 6)])
        p.drawPolyline([QPointF(6, 6), QPointF(7, 20), QPointF(17, 20),
                        QPointF(18, 6)])
    elif name == "layers":
        p.drawPolygon([QPointF(12, 3), QPointF(21, 8), QPointF(12, 13),
                       QPointF(3, 8)])
        p.drawPolyline([QPointF(3, 13), QPointF(12, 18), QPointF(21, 13)])
    elif name == "bolt":
        p.drawPolygon([QPointF(13, 2), QPointF(4, 14), QPointF(11, 14),
                       QPointF(10, 22), QPointF(19, 10), QPointF(12, 10)])
    elif name == "download":
        p.drawLine(QPointF(12, 4), QPointF(12, 16))
        p.drawPolyline([QPointF(6, 10), QPointF(12, 16), QPointF(18, 10)])
        p.drawLine(QPointF(5, 20), QPointF(19, 20))
    elif name == "chev":
        p.drawPolyline([QPointF(6, 9), QPointF(12, 15), QPointF(18, 9)])
    elif name == "arrow":
        p.drawLine(QPointF(5, 12), QPointF(19, 12))
        p.drawPolyline([QPointF(13, 6), QPointF(19, 12), QPointF(13, 18)])
    elif name == "grip":
        p.setBrush(p.pen().color())
        for x in (8, 16):
            for y in (6, 12, 18):
                p.drawEllipse(QPointF(x, y), 1.6, 1.6)
    elif name == "rotl":
        p.drawArc(QRectF(4, 4, 16, 16), 100 * 16, 270 * 16)
        p.drawPolyline([QPointF(4, 3), QPointF(4, 8.5), QPointF(9.5, 8.5)])
    elif name == "rotr":
        p.drawArc(QRectF(4, 4, 16, 16), 170 * 16, 270 * 16)
        p.drawPolyline([QPointF(20, 3), QPointF(20, 8.5), QPointF(14.5, 8.5)])


def icon(name, color="#a3a9b8", size=20, width=2.0):
    pm = QPixmap(size * 2, size * 2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size * 2 / 24, size * 2 / 24)
    p.setPen(QPen(QColor(color), width, Qt.SolidLine, Qt.RoundCap,
                  Qt.RoundJoin))
    _draw_icon(p, name)
    p.end()
    pm.setDevicePixelRatio(2)
    return QIcon(pm)


def app_icon():
    pm = QPixmap(64, 64)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor("#2f66cc"))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(4, 4, 56, 56, 14, 14)
    p.setPen(QColor("#ffffff"))
    f = p.font()
    f.setPixelSize(36)
    f.setBold(True)
    p.setFont(f)
    p.drawText(pm.rect(), Qt.AlignCenter, "M")
    p.end()
    return QIcon(pm)


def dot_icon(color, d=8):
    pm = QPixmap(d * 2, d * 2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor(color))
    p.setPen(Qt.NoPen)
    p.drawEllipse(0, 0, d * 2, d * 2)
    p.end()
    pm.setDevicePixelRatio(2)
    return QIcon(pm)


# ------------------------------------------------------------ дрібні фабрики --

def label(text="", name=None, wrap=False):
    w = QLabel(tr(text))
    if name:
        w.setObjectName(name)
    w.setWordWrap(wrap)
    return w


def button(text="", name=None, slot=None, ico=None, tip=None):
    b = QPushButton(tr(text))
    if name:
        b.setObjectName(name)
    if ico:
        b.setIcon(ico)
    if tip:
        b.setToolTip(tr(tip))
    if slot:
        b.clicked.connect(lambda _=False: slot())
    b.setCursor(Qt.PointingHandCursor)
    return b


def icon_button(name, tip, slot, box=False, color="#a3a9b8"):
    b = button("", "iconbox" if box else "icon", slot, icon(name, color), tip)
    b.setAccessibleName(tr(tip))
    b.setIconSize(QSize(18, 18))
    return b


def chip(text, checked=False, slot=None):
    b = button(text, "chip", slot)
    b.setCheckable(True)
    b.setChecked(checked)
    return b


def hline():
    f = QFrame()
    f.setObjectName("line")
    return f


def hbox(*items, spacing=8, margins=(0, 0, 0, 0)):
    lay = QHBoxLayout()
    lay.setSpacing(spacing)
    lay.setContentsMargins(*margins)
    for it in items:
        if it is None:
            lay.addStretch(1)
        elif isinstance(it, QLayout):
            lay.addLayout(it)
        else:
            lay.addWidget(it)
    return lay


def vbox(*items, spacing=8, margins=(0, 0, 0, 0)):
    lay = QVBoxLayout()
    lay.setSpacing(spacing)
    lay.setContentsMargins(*margins)
    for it in items:
        if it is None:
            lay.addStretch(1)
        elif isinstance(it, QLayout):
            lay.addLayout(it)
        else:
            lay.addWidget(it)
    return lay


def clear_layout(lay):
    while lay.count():
        it = lay.takeAt(0)
        w, sub = it.widget(), it.layout()
        if w:
            w.hide()
            w.setParent(None)
            w.deleteLater()
        elif sub:
            clear_layout(sub)
            sub.deleteLater()


class FlowLayout(QLayout):
    """Розкладка «рядками з переносом» (для чипів)."""

    def __init__(self, parent=None, spacing=6):
        super().__init__(parent)
        self._items = []
        self.setSpacing(spacing)
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return self._place(QRect(0, 0, w, 0), True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._place(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        s = QSize()
        for it in self._items:
            s = s.expandedTo(it.minimumSize())
        return s

    def _place(self, rect, test):
        x, y, line, sp = rect.x(), rect.y(), 0, self.spacing()
        for it in self._items:
            hint = it.sizeHint()
            if x + hint.width() > rect.right() + 1 and line > 0:
                x, y, line = rect.x(), y + line + sp, 0
            if not test:
                it.setGeometry(QRect(QPoint(x, y), hint))
            x += hint.width() + sp
            line = max(line, hint.height())
        return y + line - rect.y()


def flow(widgets, spacing=6):
    w = QWidget()
    lay = FlowLayout(w, spacing)
    for b in widgets:
        lay.addWidget(b)
    return w


# ---------------------------------------------------------- перемикачі --

class Toggle(QAbstractButton):
    def __init__(self, checked=False, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(44, 26)

    def sizeHint(self):
        return QSize(44, 26)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if not self.isEnabled():
            p.setOpacity(0.45)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(C["accent"] if self.isChecked() else C["off"]))
        p.drawRoundedRect(QRectF(0, 0, 44, 26), 13, 13)
        p.setBrush(QColor("#ffffff"))
        x = 21 if self.isChecked() else 3
        p.drawEllipse(QRectF(x, 3, 20, 20))
        if self.hasFocus():
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(C["accentText"]), 1.5))
            p.drawRoundedRect(QRectF(0.75, 0.75, 42.5, 24.5), 12, 12)


class SwitchRow(QWidget):
    """Рядок: заголовок, підказка і перемикач. Клік по рядку перемикає."""

    def __init__(self, title, hint="", checked=False, on_toggle=None):
        super().__init__()
        self.toggle = Toggle(checked)
        self.toggle.setAccessibleName(tr(title))
        self.title = label(title)
        self.hint = label(hint, "muted", wrap=True)
        self.hint.setVisible(bool(hint))
        texts = vbox(self.title, self.hint, spacing=1)
        lay = hbox(texts, self.toggle, spacing=14, margins=(0, 6, 0, 6))
        lay.setStretch(0, 1)
        self.setLayout(lay)
        self.setCursor(Qt.PointingHandCursor)
        if on_toggle:
            self.toggle.toggled.connect(on_toggle)

    def mouseReleaseEvent(self, e):
        if self.toggle.isEnabled() and e.button() == Qt.LeftButton:
            self.toggle.click()

    def set(self, on):
        self.toggle.blockSignals(True)
        self.toggle.setChecked(bool(on))
        self.toggle.blockSignals(False)
        self.toggle.update()


class Segmented(QFrame):
    """Сегментований перемикач. changed(value)."""

    changed = Signal(object)

    def __init__(self, items, value=None, stretch=False):
        super().__init__()
        self.setObjectName("seg")
        lay = hbox(spacing=3, margins=(4, 4, 4, 4))
        self.setLayout(lay)
        self.group = QButtonGroup(self)
        self.buttons = {}
        for v, text in items:
            b = button(text, "segbtn")
            b.setCheckable(True)
            b.setIconSize(QSize(8, 8))
            self.group.addButton(b)
            self.buttons[v] = b
            lay.addWidget(b, 1 if stretch else 0)
            b.clicked.connect(lambda _=False, v=v: self.changed.emit(v))
        self.set(value)

    def set(self, value):
        b = self.buttons.get(value)
        if b:
            b.setChecked(True)
        elif self.group.checkedButton():       # нічого не вибрано
            self.group.setExclusive(False)
            self.group.checkedButton().setChecked(False)
            self.group.setExclusive(True)

    def value(self):
        return next((v for v, b in self.buttons.items() if b.isChecked()),
                    None)


# -------------------------------------------------- плаваючі вікна --

class Overlay(QWidget):
    """Затемнення під модальним вікном; клік — закрити."""

    clicked = Signal()

    def __init__(self, host):
        super().__init__(host)
        self.hide()

    def paintEvent(self, _):
        QPainter(self).fillRect(self.rect(), QColor(C["overlay"]))

    def mousePressEvent(self, _):
        self.clicked.emit()


class FloatingPanel(QFrame):
    """Плаваюче вікно всередині головного: перетягується за шапку."""

    closed = Signal()

    def __init__(self, host, title, subtitle="", width=430, max_body=560):
        super().__init__(host)
        self.setObjectName("panel")
        self.setFixedWidth(width)
        self._max_body = max_body
        self._drag = None
        self.modal = False
        sh = QGraphicsDropShadowEffect(self)
        sh.setBlurRadius(48)
        sh.setOffset(0, 14)
        sh.setColor(QColor(0, 0, 0, 140))
        self.setGraphicsEffect(sh)

        self.head = QFrame()
        self.head.setObjectName("panelHead")
        self.head.setCursor(Qt.SizeAllCursor)
        self.head.installEventFilter(self)
        grip = QLabel()
        grip.setPixmap(icon("grip", "#6f7585", 14).pixmap(14, 14))
        self.lbl_title = label(title, "h2")
        self.lbl_sub = label(subtitle, "muted")
        self.lbl_sub.setVisible(bool(subtitle))
        self.head.setLayout(hbox(grip, vbox(self.lbl_title, self.lbl_sub,
                                            spacing=0),
                                 None, icon_button("close", "Закрити",
                                                   self.close_panel),
                                 spacing=10, margins=(14, 10, 8, 10)))

        self.body = QWidget()
        self.body_l = vbox(spacing=12, margins=(16, 14, 16, 16))
        self.body.setLayout(self.body_l)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setWidget(self.body)

        self.foot = QFrame()
        self.foot.setObjectName("panelFoot")
        self.foot_l = hbox(spacing=8, margins=(16, 10, 16, 10))
        self.foot.setLayout(self.foot_l)
        self.foot.hide()

        self.setLayout(vbox(self.head, self.scroll, self.foot, spacing=0))
        self.hide()

    def set_title(self, title, subtitle=""):
        self.lbl_title.setText(tr(title))
        self.lbl_sub.setText(tr(subtitle))
        self.lbl_sub.setVisible(bool(subtitle))

    def fit(self):
        """Підганяє висоту під вміст (з прокруткою, якщо задовго)."""
        lay = self.body.layout()
        w = self.width() - 2
        h = lay.heightForWidth(w) if lay.hasHeightForWidth() else -1
        if h <= 0:
            h = lay.sizeHint().height()
        host_h = self.parentWidget().height() if self.parentWidget() else 900
        self.scroll.setFixedHeight(max(60, min(h + 2, self._max_body,
                                               host_h - 180)))
        self.adjustSize()
        self.move(self._clamp(self.pos()))

    def refit(self):
        QTimer.singleShot(0, self.fit)

    def _clamp(self, pt):
        host = self.parentWidget()
        x = max(8, min(pt.x(), host.width() - self.width() - 8))
        y = max(8, min(pt.y(), host.height() - 60))
        return QPoint(x, y)

    def open_right(self, top=74):
        self.fit()
        host = self.parentWidget()
        if not self.isVisible():
            self.move(self._clamp(QPoint(host.width() - self.width() - 24,
                                         top)))
        self.show()
        self.raise_()
        self.refit()

    def open_center(self, top=60):
        self.fit()
        host = self.parentWidget()
        self.move(self._clamp(QPoint((host.width() - self.width()) // 2,
                                     top)))
        self.show()
        self.raise_()
        self.refit()

    def close_panel(self):
        if self.isVisible():
            self.hide()
            self.closed.emit()

    def eventFilter(self, obj, e):
        if obj is self.head:
            t = e.type()
            if t == QEvent.MouseButtonPress and e.button() == Qt.LeftButton:
                self._drag = e.globalPosition().toPoint() - self.pos()
                self.raise_()
                return True
            if t == QEvent.MouseMove and self._drag is not None:
                self.move(self._clamp(e.globalPosition().toPoint()
                                      - self._drag))
                return True
            if t == QEvent.MouseButtonRelease:
                self._drag = None
        return super().eventFilter(obj, e)


class Toast(QLabel):
    def __init__(self, host):
        super().__init__(host)
        self.setObjectName("toast")
        self.setWordWrap(False)
        self._t = QTimer(self)
        self._t.setSingleShot(True)
        self._t.timeout.connect(self.hide)
        self.hide()

    def show_msg(self, text, ms=3000):
        self.setText(tr(text))
        self.adjustSize()
        host = self.parentWidget()
        self.move((host.width() - self.width()) // 2,
                  host.height() - self.height() - 22)
        self.show()
        self.raise_()
        self._t.start(ms)


# ------------------------------------------------------------ малюнок пада --

def _rrect(r, tl, tr, br, bl):
    """Прямокутник з різними радіусами кутів."""
    p = QPainterPath()
    p.moveTo(r.left() + tl, r.top())
    p.lineTo(r.right() - tr, r.top())
    p.arcTo(QRectF(r.right() - 2 * tr, r.top(), 2 * tr, 2 * tr), 90, -90)
    p.lineTo(r.right(), r.bottom() - br)
    p.arcTo(QRectF(r.right() - 2 * br, r.bottom() - 2 * br, 2 * br, 2 * br),
            0, -90)
    p.lineTo(r.left() + bl, r.bottom())
    p.arcTo(QRectF(r.left(), r.bottom() - 2 * bl, 2 * bl, 2 * bl), 270, -90)
    p.lineTo(r.left(), r.top() + tl)
    p.arcTo(QRectF(r.left(), r.top(), 2 * tl, 2 * tl), 180, -90)
    p.closeSubpath()
    return p


class PadView(QWidget):
    """Намальований пад: 3 клавіші + енкодер (◀ ⦿ ▶). clicked(action)."""

    clicked = Signal(int)
    W, H = 800, 196

    def __init__(self):
        super().__init__()
        self.items = {}           # {action: (summary, kind, code)}
        self.selected = None
        self._hover = None
        self.setMouseTracking(True)
        self.setMinimumSize(self.W, self.H)
        self.setMaximumHeight(self.H)

    def _zones(self):
        ox = (self.width() - self.W) / 2
        z = [(i + 1, QRectF(ox + 30 + i * 142, 28, 128, 140), "key")
             for i in range(3)]
        kx = ox + 462
        z += [(13, QRectF(kx, 28, 78, 140), "left"),
              (14, QRectF(kx + 86, 30, 136, 136), "push"),
              (15, QRectF(kx + 230, 28, 78, 140), "right")]
        return z

    def _hit(self, pos):
        for a, r, kind in self._zones():
            if kind == "push":
                c = r.center()
                if math.hypot(pos.x() - c.x(), pos.y() - c.y()) <= r.width() / 2:
                    return a
            elif r.contains(pos):
                return a
        return None

    def mouseMoveEvent(self, e):
        h = self._hit(e.position())
        if h != self._hover:
            self._hover = h
            self.setCursor(Qt.PointingHandCursor if h else Qt.ArrowCursor)
            self.update()

    def leaveEvent(self, _):
        self._hover = None
        self.update()

    def mousePressEvent(self, e):
        a = self._hit(e.position())
        if a and e.button() == Qt.LeftButton:
            self.clicked.emit(a)

    def event(self, e):
        if e.type() == QEvent.ToolTip:
            a = self._hit(QPointF(e.pos()))
            text = self.items.get(a, ("",))[0] if a else ""
            if text:
                QToolTip.showText(e.globalPos(), text, self)
            else:
                QToolTip.hideText()
            return True
        return super().event(e)

    def _font(self, pt, bold=False):
        f = QFont("Segoe UI")
        f.setPointSizeF(pt)
        f.setBold(bold)
        return f

    def _badge(self, p, text, cx=None, right=None, y=0):
        p.setFont(self._font(7.5, True))
        w = p.fontMetrics().horizontalAdvance(text) + 10
        x = (right - w) if right is not None else (cx - w / 2)
        r = QRectF(x, y, w, 17)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(C["border2"]))
        p.drawRoundedRect(r, 5, 5)
        p.setPen(QColor(C["text"]))
        p.drawText(r, Qt.AlignCenter, text)

    def _text(self, p, rect, text, pt, color, align):
        p.save()
        p.setClipRect(rect)
        p.setFont(self._font(pt, True))
        p.setPen(QColor(color))
        p.drawText(rect, align | Qt.TextWrapAnywhere, text)
        p.restore()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        ox = (self.width() - self.W) / 2
        p.setPen(QPen(QColor(C["border"]), 1))
        p.setBrush(QColor(C["card"]))
        p.drawRoundedRect(QRectF(ox + 0.5, 0.5, self.W - 1, self.H - 1), 26, 26)

        for a, r, kind in self._zones():
            summary, kind_lbl, code = self.items.get(a, ("", "Порожньо", ""))
            summary, kind_lbl = tr(summary), tr(kind_lbl)
            sel, hov = a == self.selected, a == self._hover
            fill = QColor(C["keyHi"] if (hov or sel) else C["key"])
            pen = QPen(QColor(C["accent2"] if sel else
                              (C["muted"] if hov else C["border2"])),
                       2 if sel else 1.4)
            if kind == "key":
                path = QPainterPath()
                path.addRoundedRect(r, 18, 18)
            elif kind == "left":
                path = _rrect(r, 38, 12, 12, 38)
            elif kind == "right":
                path = _rrect(r, 12, 38, 38, 12)
            else:
                ring = r.adjusted(-7, -7, 7, 7)
                p.setPen(QPen(QColor(C["border2"]), 1))
                p.setBrush(QColor(C["raised"]))
                p.drawEllipse(ring)
                path = QPainterPath()
                path.addEllipse(r)
            p.setPen(pen)
            p.setBrush(fill)
            p.drawPath(path)

            text = summary or tr("Не задано")
            tcol = C["text"] if summary else C["faint"]
            if kind == "key":
                p.setFont(self._font(14, True))
                p.setPen(QColor(C["muted"]))
                p.drawText(QRectF(r.x() + 12, r.y() + 8, 40, 26),
                           Qt.AlignLeft | Qt.AlignVCenter, str(a))
                if code:
                    self._badge(p, code, right=r.right() - 10, y=r.y() + 12)
                self._text(p, QRectF(r.x() + 12, r.y() + 40, r.width() - 24, 58),
                           text, 10, tcol, Qt.AlignLeft | Qt.AlignTop)
                p.setFont(self._font(8))
                p.setPen(QColor(C["muted"]))
                p.drawText(QRectF(r.x() + 12, r.bottom() - 28, r.width() - 20,
                                  20), Qt.AlignLeft | Qt.AlignVCenter, kind_lbl)
            elif kind in ("left", "right"):
                ic = icon("rotl" if kind == "left" else "rotr", C["muted"], 22)
                ic.paint(p, QRect(int(r.center().x() - 11), int(r.y() + 14),
                                  22, 22))
                self._text(p, QRectF(r.x() + 6, r.y() + 44, r.width() - 12, 60),
                           text, 8.5, tcol, Qt.AlignHCenter | Qt.AlignTop)
                if code:
                    self._badge(p, code, cx=r.center().x(), y=r.bottom() - 28)
            else:
                p.setFont(self._font(7.5, True))
                p.setPen(QColor(C["muted"]))
                p.drawText(QRectF(r.x(), r.y() + 22, r.width(), 16),
                           Qt.AlignHCenter, tr("НАТИСК"))
                self._text(p, QRectF(r.x() + 18, r.y() + 42, r.width() - 36, 48),
                           text, 9, tcol, Qt.AlignHCenter | Qt.AlignTop)
                if code:
                    self._badge(p, code, cx=r.center().x(), y=r.bottom() - 36)


# ------------------------------------------------------ поля захоплення --

def _qt_mods(e):
    m, qm = 0, e.modifiers()
    if qm & Qt.ControlModifier:
        m |= MOD_CTRL
    if qm & Qt.ShiftModifier:
        m |= MOD_SHIFT
    if qm & Qt.AltModifier:
        m |= MOD_ALT
    if qm & Qt.MetaModifier:
        m |= MOD_WIN
    return m


_MOD_KEYS = (Qt.Key_Control, Qt.Key_Shift, Qt.Key_Alt, Qt.Key_Meta,
             Qt.Key_AltGr)


class KeyCapture(QLineEdit):
    """Прошивка: ловить комбінацію → captured(модифікатори, HID-код)."""

    captured = Signal(int, int)

    def __init__(self):
        super().__init__()
        self.setObjectName("capture")
        self.setReadOnly(True)
        self.setPlaceholderText(tr("Клацніть тут і натисніть комбінацію, "
                                   "напр. Ctrl+Shift+S"))

    def keyPressEvent(self, e):
        if e.isAutoRepeat() or e.key() in _MOD_KEYS:
            return
        code = VK_TO_HID.get(e.nativeVirtualKey())
        if code is None:
            self.setText(tr("Ця клавіша не підтримується"))
            return
        self.clear()
        self.captured.emit(_qt_mods(e), code)


class HotkeyCapture(QLineEdit):
    """Фон: комбінація у форматі бібліотеки keyboard («ctrl+shift+s»).
    Поки поле у фокусі — ловить натискання; editingFinished після захоплення."""

    def __init__(self, placeholder="Клацніть і натисніть комбінацію (Backspace — стерти)"):
        super().__init__()
        self.setObjectName("capture")
        self.setPlaceholderText(tr(placeholder))
        self.capturing = True

    def keyPressEvent(self, e):
        if not self.capturing:
            return super().keyPressEvent(e)
        if e.isAutoRepeat() or e.key() in _MOD_KEYS:
            return
        name = VK_TO_NAME.get(e.nativeVirtualKey())
        if not name:
            return
        m = _qt_mods(e)
        if not m and name in ("backspace", "delete"):   # стерти комбінацію
            self.clear()
            self.editingFinished.emit()
            return
        parts = [n for bit, n in ((MOD_CTRL, "ctrl"), (MOD_SHIFT, "shift"),
                                  (MOD_ALT, "alt"), (MOD_WIN, "windows"))
                 if m & bit]
        self.setText("+".join(parts + [name]))
        self.editingFinished.emit()


# ------------------------------------------------------------------- OSD --

class Osd(QWidget):
    """Напівпрозоре сповіщення поверх усіх вікон."""

    _SIZES = {"small": (11, 8), "medium": (16, 10), "large": (24, 13)}

    def __init__(self):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint
                         | Qt.WindowStaysOnTopHint
                         | Qt.WindowTransparentForInput
                         | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.card = QLabel()
        self.card.setAlignment(Qt.AlignCenter)
        self.card.setTextFormat(Qt.RichText)
        self.setLayout(vbox(self.card))
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._fade)
        self._anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._anim.finished.connect(self._done)
        self.cfg = {}

    def configure(self, cfg):
        self.cfg = cfg
        b, br = QColor(cfg["bg"]), QColor(cfg["border"])
        bw = int(cfg["border_width"])
        border = (f"{bw}px solid rgba({br.red()},{br.green()},{br.blue()},200)"
                  if bw > 0 else "none")
        self.card.setStyleSheet(
            f"QLabel {{ background: rgba({b.red()},{b.green()},{b.blue()},"
            f"{int(float(cfg['opacity']) * 255)}); border: {border};"
            f" border-radius: {int(cfg['radius'])}px; padding: 14px 30px;"
            f" color: {cfg['fg']}; font-family: 'Segoe UI'; }}")

    def show_message(self, title, subtitle="", force=False):
        if not self.cfg or (not self.cfg.get("enabled", True) and not force):
            return
        title, subtitle = tr(title), tr(subtitle)
        t_pt, s_pt = self._SIZES.get(self.cfg["size"], self._SIZES["medium"])
        fg = QColor(self.cfg["fg"])
        sub = (f"<div style='font-size:{s_pt}pt;color:rgba({fg.red()},"
               f"{fg.green()},{fg.blue()},170);'>{subtitle}</div>"
               if subtitle else "")
        self.card.setText(f"<div style='font-size:{t_pt}pt;font-weight:600;'>"
                          f"{title}</div>{sub}")
        self.adjustSize()
        scr = QGuiApplication.primaryScreen()
        if scr:
            g, m, pos = scr.availableGeometry(), 50, self.cfg["position"]
            x = (g.left() + m if pos.endswith("left") else
                 g.right() - self.width() - m if pos.endswith("right") else
                 g.center().x() - self.width() // 2)
            y = (g.top() + m if pos.startswith("top") else
                 g.center().y() - self.height() // 2 if pos == "center" else
                 g.bottom() - self.height() - m)
            self.move(x, y)
        self._anim.stop()
        self.setWindowOpacity(1.0)
        self.show()
        self._timer.start(int(float(self.cfg["duration"]) * 1000))

    def _fade(self):
        self._anim.setDuration(450)
        self._anim.setStartValue(self.windowOpacity())
        self._anim.setEndValue(0.0)
        self._anim.start()

    def _done(self):
        if self.windowOpacity() < 0.05:
            self.hide()
