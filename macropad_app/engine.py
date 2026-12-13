# -*- coding: utf-8 -*-
"""Фоновий режим: глобальне перехоплення F13–F24 та виконання дій."""

import os
import subprocess

from PySide6.QtCore import QObject, Signal

from .system import logger

try:
    import keyboard
    KEYBOARD_OK = True
except Exception:
    keyboard = None
    KEYBOARD_OK = False

DOUBLE_PRESS_SEC = 0.45


class Listener(QObject):
    """Глобальний хук; сигнал приходить у головний потік Qt."""

    pressed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._handles = []

    @property
    def running(self):
        return bool(self._handles)

    def start(self, keys):
        self.stop()
        if not KEYBOARD_OK:
            return False
        for k in keys:
            try:
                self._handles.append(keyboard.add_hotkey(
                    k, lambda k=k: self.pressed.emit(k), suppress=True))
            except Exception:
                logger.exception("Не вдалося перехопити %s", k)
        logger.info("Слухач: %s", ", ".join(keys))
        return bool(self._handles)

    def stop(self):
        for h in self._handles:
            try:
                keyboard.remove_hotkey(h)
            except Exception:
                pass
        self._handles = []


def execute(entry):
    """Виконує дію {'kind','value'}. Повертає текст помилки або ''."""
    kind = entry.get("kind", "none")
    value = (entry.get("value") or "").strip()
    if kind == "none" or not value:
        return ""
    logger.info("Дія: %s -> %s", kind, value)
    try:
        if kind == "hotkey":
            keyboard.send(value)
        elif kind == "text":
            keyboard.write(value)
        elif kind == "open":
            if os.path.exists(value) or "://" in value:
                os.startfile(value)
            else:   # команда з аргументами, напр. «shutdown /s /t 0»
                subprocess.Popen(value, shell=True,
                                 creationflags=subprocess.CREATE_NO_WINDOW)
        return ""
    except Exception as e:
        logger.exception("Дія не виконалась")
        return str(e)
