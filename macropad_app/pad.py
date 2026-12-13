# -*- coding: utf-8 -*-
"""Макропад «3 кнопки + енкодер» (VID 1189 / PID 8890): підключення та
Legacy-протокол запису. Протокол портовано з rOzzy1987/MacroPad (GPL-3.0).
Кожен звіт — 65 байт: [report id] + 64 байти даних."""

import time

import hid

from .system import logger

VID, PID, INTERFACE = 0x1189, 0x8890, b"mi_01"

KNOB_L, KNOB_PUSH, KNOB_R = 13, 14, 15
ACTIONS = (1, 2, 3, KNOB_L, KNOB_PUSH, KNOB_R)
ACTION_NAMES = {
    1: "Кнопка 1", 2: "Кнопка 2", 3: "Кнопка 3",
    KNOB_L: "Енкодер · поворот вліво", KNOB_PUSH: "Енкодер · натиск",
    KNOB_R: "Енкодер · поворот вправо",
}
MAX_STEPS = 5
LED_MODES = ("Вимкнено", "Режим 2", "Режим 3")

# Медіа: id -> (назва, {report id: (B1, B2)})
MEDIA = {
    "play_pause": ("Відтворити / Пауза", {0: (64, 0), 2: (0, 4), 3: (205, 0)}),
    "prev": ("Попередній трек", {0: (128, 0), 2: (0, 11), 3: (182, 0)}),
    "next": ("Наступний трек", {0: (0, 1), 2: (0, 10), 3: (181, 0)}),
    "mute": ("Без звуку", {0: (4, 0), 2: (0, 1), 3: (226, 0)}),
    "vol_down": ("Гучність −", {0: (1, 0), 2: (128, 0), 3: (234, 0)}),
    "vol_up": ("Гучність +", {0: (2, 0), 2: (64, 0), 3: (233, 0)}),
}
# Миша: id -> (назва, байт кнопки, байт прокрутки)
MOUSE = {
    "left": ("Ліва кнопка", 1, 0),
    "middle": ("Середня кнопка", 4, 0),
    "right": ("Права кнопка", 2, 0),
    "scroll_up": ("Прокрутка вгору", 0, 1),
    "scroll_down": ("Прокрутка вниз", 0, 255),
}

_BASIC, _MEDIA, _MOUSE, _LED = 1, 2, 3, 8
_LAYER = 1


def _report(rid, data=b""):
    buf = bytearray(65)
    buf[0] = rid
    buf[1:1 + len(data)] = data
    return bytes(buf)


def _type(key_type, rid):
    return key_type | ((_LAYER << 4) & 0xFF if rid else 0)


def _prefix(rid):
    return [_report(rid, bytes([161, _LAYER]))] if rid else []


def _flash(rid, led=False):
    return _report(rid, bytes([170, 161 if led else 170]))


def key_reports(rid, action, steps):
    """steps: [(модифікатори, HID-код)]; порожній список = очистити кнопку."""
    steps = list(steps) or [(0, 0)]
    out = _prefix(rid)
    n = len(steps)
    for i in range(n + 1):
        d = bytearray(64)
        d[0], d[1], d[2], d[3] = action, _type(_BASIC, rid), n, i
        if i == 0:
            d[4] = steps[0][0]          # квірк протоколу
        else:
            d[4], d[5] = steps[i - 1]
        out.append(_report(rid, d))
    out.append(_flash(rid))
    return out


def media_reports(rid, action, media_id):
    b1, b2 = MEDIA[media_id][1][rid]
    d = bytearray(64)
    d[0], d[1], d[2], d[3] = action, _type(_MEDIA, rid), b1, b2
    return _prefix(rid) + [_report(rid, d), _flash(rid)]


def mouse_reports(rid, action, mouse_id, mods=0):
    _n, btn, scroll = MOUSE[mouse_id]
    d = bytearray(64)
    d[0], d[1], d[2], d[5], d[6] = action, _type(_MOUSE, rid), btn, scroll, mods
    return _prefix(rid) + [_report(rid, d), _flash(rid)]


def led_reports(rid, mode):
    d = bytearray(64)
    d[0], d[1], d[2] = 176, _LED, mode   # колір «випадковий» = 0
    return [_report(rid, d), _flash(rid, led=True)]


def binding_reports(rid, action, b):
    """Звіти для біндингу (store.Binding)."""
    if b.kind == "media":
        return media_reports(rid, action, b.media_id)
    if b.kind == "mouse":
        return mouse_reports(rid, action, b.mouse_id, b.mouse_mods)
    return key_reports(rid, action, b.steps)


class Pad:
    """Підключення до пада. Пам'ять пада не читається — лише запис."""

    def __init__(self):
        self._dev = None
        self.rid = 0

    @property
    def connected(self):
        return self._dev is not None

    def describe(self):
        return (f"VID {VID:04X} · PID {PID:04X} · протокол Legacy · "
                f"версія {self.rid}")

    def disconnect(self):
        if self._dev is not None:
            try:
                self._dev.close()
            except Exception:
                pass
        self._dev = None

    def connect(self):
        self.disconnect()
        for info in hid.enumerate(VID, PID):
            if INTERFACE not in (info.get("path") or b"").lower():
                continue
            dev = hid.device()
            try:
                dev.open_path(info["path"])
            except (OSError, IOError, ValueError):
                continue
            self._dev = dev
            # як оригінальний софт: пробуємо 0 та 2, інакше вважаємо 3
            self.rid = next((v for v in (0, 2) if self._write(_report(v))), 3)
            logger.info("HID: підключено, report id %s", self.rid)
            return True
        return False

    def still_present(self):
        try:
            return bool(hid.enumerate(VID, PID))
        except Exception:
            return False

    def _write(self, report):
        try:
            return self._dev.write(report) > 0
        except (OSError, IOError, ValueError, AttributeError):
            return False

    def write(self, reports):
        """Пише звіти по черзі. False — помилка (з'єднання закрито)."""
        for i, r in enumerate(reports):
            if not self._write(r):
                logger.error("HID: помилка запису звіту %d/%d", i + 1,
                             len(reports))
                self.disconnect()
                return False
            time.sleep(0.03)
        return True
