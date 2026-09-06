# -*- coding: utf-8 -*-
"""Напівпрозоре сповіщення поверх усіх вікон (OSD)."""

from PySide6.QtCore import QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


class Osd(QWidget):
    def __init__(self):
        super().__init__(
            None,
            Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
            | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.card = QLabel()
        self.card.setAlignment(Qt.AlignCenter)
        self.card.setTextFormat(Qt.RichText)
        lay.addWidget(self.card)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._fade_out)
        self._anim = QPropertyAnimation(self, b"windowOpacity", self)

        # налаштування (керуються з вікна програми)
        self.enabled = True
        self.duration = 1.5       # секунди
        self.position = "bottom"  # bottom | center | top
        self.size = "medium"      # small | medium | large
        self.opacity = 0.85       # прозорість фону картки (0.2–1.0)
        self.bg = "#12141a"       # колір фону
        self.fg = "#e8eaf0"       # колір тексту
        self.border = "#4f8cff"   # колір рамки
        self.radius = 14          # заокруглення, px
        self.border_width = 1     # товщина рамки, px (0 — без рамки)
        self._apply_style()

    _SIZES = {"small": (11, 8), "medium": (16, 10), "large": (24, 13)}

    def configure(self, enabled=True, duration=1.5, position="bottom",
                  size="medium", opacity=0.85, bg="#12141a", fg="#e8eaf0",
                  border="#4f8cff", radius=14, border_width=1):
        self.enabled = enabled
        self.duration = max(0.5, float(duration))
        self.position = position
        self.size = size
        self.opacity = min(1.0, max(0.2, float(opacity)))
        self.bg = bg
        self.fg = fg
        self.border = border
        self.radius = int(radius)
        self.border_width = max(0, int(border_width))
        self._apply_style()

    def _apply_style(self):
        b = QColor(self.bg)
        br = QColor(self.border)
        border_css = (f"{self.border_width}px solid "
                      f"rgba({br.red()}, {br.green()}, {br.blue()}, 180)"
                      if self.border_width > 0 else "none")
        self.card.setStyleSheet(f"""
            QLabel {{
                background: rgba({b.red()}, {b.green()}, {b.blue()},
                                 {int(self.opacity * 255)});
                border: {border_css};
                border-radius: {self.radius}px;
                padding: 14px 30px;
                color: {self.fg};
                font-family: "Segoe UI";
            }}
        """)

    def show_message(self, title, subtitle="", force=False):
        if not self.enabled and not force:
            return
        t_pt, s_pt = self._SIZES.get(self.size, self._SIZES["medium"])
        fgc = QColor(self.fg)
        sub_color = (f"rgba({fgc.red()},{fgc.green()},{fgc.blue()},170)")
        sub = (f"<div style='font-size:{s_pt}pt;color:{sub_color};'>{subtitle}"
               f"</div>" if subtitle else "")
        self.card.setText(
            f"<div style='font-size:{t_pt}pt;font-weight:600;'>{title}"
            f"</div>{sub}")
        self.adjustSize()

        screen = QGuiApplication.primaryScreen()
        if screen:
            g = screen.availableGeometry()
            m = 50  # відступ від краю
            pos = self.position
            if pos.endswith("left"):
                x = g.left() + m
            elif pos.endswith("right"):
                x = g.right() - self.width() - m
            else:
                x = g.center().x() - self.width() // 2
            if pos.startswith("top"):
                y = g.top() + m
            elif pos == "center":
                y = g.center().y() - self.height() // 2
            else:  # bottom*
                y = g.bottom() - self.height() - m
            self.move(x, y)

        self._anim.stop()
        self.setWindowOpacity(1.0)
        self.show()
        self._hide_timer.start(int(self.duration * 1000))

    def _fade_out(self):
        self._anim.stop()
        try:
            self._anim.finished.disconnect(self.hide)
        except RuntimeError:
            pass
        self._anim.setDuration(450)
        self._anim.setStartValue(self.windowOpacity())
        self._anim.setEndValue(0.0)
        self._anim.finished.connect(self.hide)
        self._anim.start()
