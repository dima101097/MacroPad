# -*- coding: utf-8 -*-
"""Побудова HID-звітів для макро-клавіатур.

Портовано з RSoft.MacroPad.BLL (https://github.com/rOzzy1987/MacroPad, GPL-3.0).
Кожен звіт — 65 байт: [reportId] + 64 байти даних.
Підтримуються два протоколи: Legacy (найменша клавіатура) та Extended.
"""

REPORT_DATA_LEN = 64

# Дії (значення "на дроті"): кнопки 1..12, енкодери:
# енкодер N: вліво = 13 + 3*(N-1), натиск = 14 + 3*(N-1), вправо = 15 + 3*(N-1)
ACTION_KEY = {i: i for i in range(1, 13)}


def knob_actions(knob_no: int):
    base = 13 + 3 * (knob_no - 1)
    return base, base + 1, base + 2  # left, push, right


KEYTYPE_BASIC = 1
KEYTYPE_MULTIMEDIA = 2
KEYTYPE_MOUSE = 3
KEYTYPE_LED = 8

# Медіа-клавіші: id -> (назва, {версія: (B1, B2)})
MEDIA_KEYS = {
    "play_pause": ("Відтворити / Пауза", {0: (64, 0), 2: (0, 4), 3: (205, 0)}),
    "next": ("Наступний трек", {0: (0, 1), 2: (0, 10), 3: (181, 0)}),
    "prev": ("Попередній трек", {0: (128, 0), 2: (0, 11), 3: (182, 0)}),
    "mute": ("Без звуку", {0: (4, 0), 2: (0, 1), 3: (226, 0)}),
    "vol_up": ("Гучність +", {0: (2, 0), 2: (64, 0), 3: (233, 0)}),
    "vol_down": ("Гучність −", {0: (1, 0), 2: (128, 0), 3: (234, 0)}),
}

# Миша: id -> (назва, байт кнопки, байт прокрутки)
MOUSE_BUTTONS = {
    "left": ("Ліва кнопка", 1, 0),
    "middle": ("Середня кнопка", 4, 0),
    "right": ("Права кнопка", 2, 0),
    "scroll_up": ("Прокрутка вгору", 0, 1),
    "scroll_down": ("Прокрутка вниз", 0, 255),
}

LED_COLORS = {
    "random": ("Випадковий", 0x00),
    "red": ("Червоний", 0x10),
    "orange": ("Оранжевий", 0x20),
    "yellow": ("Жовтий", 0x30),
    "green": ("Зелений", 0x40),
    "cyan": ("Блакитний", 0x50),
    "blue": ("Синій", 0x60),
    "purple": ("Фіолетовий", 0x70),
}


def _report(report_id: int, data: bytes) -> bytes:
    buf = bytearray(REPORT_DATA_LEN + 1)
    buf[0] = report_id
    buf[1:1 + len(data)] = data
    return bytes(buf)


def version_check_report(version: int) -> bytes:
    return _report(version, b"")


# ---------------------------------------------------------------- Extended --

def _ext_create(report_id, action, layer, delay, key_type, payload) -> bytes:
    data = bytearray(REPORT_DATA_LEN)
    data[0] = 0xFE
    data[1] = action
    data[2] = layer
    data[3] = key_type
    data[4] = delay & 0xFF
    data[5] = (delay >> 8) & 0xFF
    count = 0
    for i, b in enumerate(payload[:REPORT_DATA_LEN - 10]):
        data[10 + i] = b
        if b != 0:
            count = (i >> 1) + 1
    data[9] = count
    return _report(report_id, bytes(data))


def ext_key(report_id, action, layer, sequence, delay=0):
    """sequence: список (modifiers, hid_keycode)."""
    payload = bytearray()
    for mods, key in sequence:
        payload += bytes([mods, key])
    return [_ext_create(report_id, action, layer, delay, KEYTYPE_BASIC, bytes(payload))]


def ext_media(report_id, action, layer, media_id):
    b1, b2 = MEDIA_KEYS[media_id][1][report_id]
    return [_ext_create(report_id, action, layer, 0, KEYTYPE_MULTIMEDIA,
                        bytes([0, b1, b2, 0]))]


def ext_mouse(report_id, action, layer, mouse_id, mods=0):
    _name, btn, scroll = MOUSE_BUTTONS[mouse_id]
    return [_ext_create(report_id, action, layer, 0, KEYTYPE_MULTIMEDIA,
                        bytes([btn, 0, 0, scroll, mods, 0]))]


def ext_led(report_id, layer, mode, color_code):
    return [_ext_create(report_id, 176, layer, 0, KEYTYPE_LED,
                        bytes([layer, mode | color_code]))]


# ------------------------------------------------------------------ Legacy --

def _legacy_type_byte(key_type, report_id, layer):
    b = key_type
    if report_id != 0:
        b |= (layer << 4) & 0xFF
    return b


def _legacy_prefix(report_id, layer):
    """Вибір шару (тільки для версій, що підтримують шари)."""
    if report_id != 0:
        return [_report(report_id, bytes([161, layer]))]
    return []


def _legacy_flash(report_id, led=False):
    return _report(report_id, bytes([170, 161 if led else 170]))


def legacy_key(report_id, action, layer, sequence, delay=0):
    if not sequence:
        sequence = [(0, 0)]
    reports = _legacy_prefix(report_id, layer)
    n = len(sequence)
    for index in range(n + 1):
        data = bytearray(REPORT_DATA_LEN)
        data[0] = action
        data[1] = _legacy_type_byte(KEYTYPE_BASIC, report_id, layer)
        data[2] = n
        data[3] = index
        if index == 0:
            data[4] = sequence[0][0]  # квірк протоколу: модифікатор першої клавіші
            data[5] = 0
        else:
            data[4] = sequence[index - 1][0]
            data[5] = sequence[index - 1][1]
        reports.append(_report(report_id, bytes(data)))
    reports.append(_legacy_flash(report_id))
    return reports


def legacy_media(report_id, action, layer, media_id):
    b1, b2 = MEDIA_KEYS[media_id][1][report_id]
    data = bytearray(REPORT_DATA_LEN)
    data[0] = action
    data[1] = _legacy_type_byte(KEYTYPE_MULTIMEDIA, report_id, layer)
    data[2] = b1
    data[3] = b2
    reports = _legacy_prefix(report_id, layer)
    reports.append(_report(report_id, bytes(data)))
    reports.append(_legacy_flash(report_id))
    return reports


def legacy_mouse(report_id, action, layer, mouse_id, mods=0):
    _name, btn, scroll = MOUSE_BUTTONS[mouse_id]
    data = bytearray(REPORT_DATA_LEN)
    data[0] = action
    data[1] = _legacy_type_byte(KEYTYPE_MOUSE, report_id, layer)
    data[2] = btn
    data[5] = scroll
    data[6] = mods
    reports = _legacy_prefix(report_id, layer)
    reports.append(_report(report_id, bytes(data)))
    reports.append(_legacy_flash(report_id))
    return reports


def legacy_led(report_id, layer, mode, color_code):
    if mode > 2 and report_id == 0:
        return []
    data = bytearray(REPORT_DATA_LEN)
    data[0] = 176
    data[1] = KEYTYPE_LED
    data[2] = mode | color_code
    return [_report(report_id, bytes(data)), _legacy_flash(report_id, led=True)]


# ------------------------------------------------------------- Універсально --

def compose(protocol, kind, report_id, action, layer, *, sequence=None,
            delay=0, media_id=None, mouse_id=None, mods=0):
    """Повертає список звітів для одного налаштування."""
    ext = protocol == "extended"
    if kind == "keys":
        fn = ext_key if ext else legacy_key
        return fn(report_id, action, layer, sequence or [], delay)
    if kind == "media":
        fn = ext_media if ext else legacy_media
        return fn(report_id, action, layer, media_id)
    if kind == "mouse":
        fn = ext_mouse if ext else legacy_mouse
        return fn(report_id, action, layer, mouse_id, mods)
    raise ValueError(kind)


def compose_led(protocol, report_id, layer, mode, color_code):
    fn = ext_led if protocol == "extended" else legacy_led
    return fn(report_id, layer, mode, color_code)
