# -*- coding: utf-8 -*-
"""Генерує icon.ico для exe (викликається з build.bat)."""

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter

app = QGuiApplication(sys.argv)

sizes = [16, 24, 32, 48, 64, 128, 256]
images = []
for s in sizes:
    img = QImage(s, s, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    m = max(1, s // 16)
    p.setBrush(QColor("#2f66cc"))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(m, m, s - 2 * m, s - 2 * m, s // 5, s // 5)
    p.setPen(QColor("#ffffff"))
    f = p.font()
    f.setPixelSize(int(s * 0.62))
    f.setBold(True)
    p.setFont(f)
    p.drawText(0, 0, s, s, Qt.AlignCenter, "M")
    p.end()
    images.append(img)

# Qt пише .ico з усіма розмірами, якщо зберігати найбільший з imageformats-плагіном
ok = images[-1].save("icon.ico", "ICO")
print("icon.ico:", "ok" if ok else "FAILED")
sys.exit(0 if ok else 1)
