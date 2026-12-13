# -*- coding: utf-8 -*-
"""Коди клавіш (USB HID), захоплення незалежно від розкладки, готові дії."""

MOD_CTRL, MOD_SHIFT, MOD_ALT, MOD_WIN = 1, 2, 4, 8
MOD_NAMES = [(MOD_CTRL, "Ctrl"), (MOD_SHIFT, "Shift"), (MOD_ALT, "Alt"),
             (MOD_WIN, "Win")]

# Назва -> HID usage code
HID_KEYS = {}


def _add(names, first):
    for i, n in enumerate(names):
        HID_KEYS[n] = first + i


_add([chr(c) for c in range(ord("A"), ord("Z") + 1)], 4)
_add(list("1234567890"), 30)
_add(["Enter", "Esc", "Backspace", "Tab", "Space"], 40)
_add(["-", "=", "[", "]", "\\"], 45)
_add([";", "'", "`", ",", ".", "/"], 51)
HID_KEYS["CapsLock"] = 57
_add([f"F{i}" for i in range(1, 13)], 58)
_add(["PrintScreen", "ScrollLock", "Pause", "Insert", "Home", "PageUp",
      "Delete", "End", "PageDown", "→", "←", "↓", "↑"], 70)
_add(["NumLock", "Num /", "Num *", "Num -", "Num +", "Num Enter"], 83)
_add([f"Num {d}" for d in "1234567890"], 89)
HID_KEYS["Num ."] = 99
_add([f"F{i}" for i in range(13, 25)], 104)
HID_KEYS["Menu"] = 101
HID_NAMES = {}
for _n, _c in HID_KEYS.items():
    HID_NAMES.setdefault(_c, _n)


def mods_text(mods):
    return "+".join(n for bit, n in MOD_NAMES if mods & bit)


def step_text(mods, code):
    parts = [mods_text(mods)] if mods else []
    if code:
        parts.append(HID_NAMES.get(code, f"0x{code:02X}"))
    return "+".join(parts) or "—"


def parse_step(text):
    """'Ctrl+Shift+S' -> (mods, code)."""
    mods, code = 0, 0
    for part in text.split("+") if text != "+" else [text]:
        bit = next((b for b, n in MOD_NAMES if n == part), None)
        if bit:
            mods |= bit
        else:
            code = HID_KEYS.get(part, 0)
    return mods, code


# Клавіші, які зазвичай не захоплюються з клавіатури
SPECIAL_KEYS = ["PrintScreen", "Pause", "ScrollLock", "Menu", "Insert",
                "CapsLock", "NumLock"] + [f"F{i}" for i in range(13, 25)]

# --- захоплення за віртуальним кодом Windows (не залежить від мови) -------
VK_TO_HID, VK_TO_NAME = {}, {}
for _i in range(26):
    VK_TO_HID[0x41 + _i] = 4 + _i
    VK_TO_NAME[0x41 + _i] = chr(ord("a") + _i)
for _i, _d in enumerate("1234567890"):
    _vk = 0x30 + (0 if _d == "0" else int(_d))
    VK_TO_HID[_vk] = 30 + _i
    VK_TO_NAME[_vk] = _d
for _i in range(24):
    VK_TO_HID[0x70 + _i] = 58 + _i if _i < 12 else 104 + _i - 12
    VK_TO_NAME[0x70 + _i] = f"f{_i + 1}"
for _vk, _hid, _nm in (
        (0x0D, 40, "enter"), (0x1B, 41, "esc"), (0x08, 42, "backspace"),
        (0x09, 43, "tab"), (0x20, 44, "space"), (0xBD, 45, "-"),
        (0xBB, 46, "="), (0xDB, 47, "["), (0xDD, 48, "]"), (0xDC, 49, "\\"),
        (0xBA, 51, ";"), (0xDE, 52, "'"), (0xC0, 53, "`"), (0xBC, 54, ","),
        (0xBE, 55, "."), (0xBF, 56, "/"), (0x14, 57, "caps lock"),
        (0x2C, 70, "print screen"), (0x91, 71, "scroll lock"),
        (0x13, 72, "pause"), (0x2D, 73, "insert"), (0x24, 74, "home"),
        (0x21, 75, "page up"), (0x2E, 76, "delete"), (0x23, 77, "end"),
        (0x22, 78, "page down"), (0x27, 79, "right"), (0x25, 80, "left"),
        (0x28, 81, "down"), (0x26, 82, "up"), (0x90, 83, "num lock"),
        (0x5D, 101, "menu")):
    VK_TO_HID[_vk] = _hid
    VK_TO_NAME[_vk] = _nm

# --- готові дії ------------------------------------------------------------

# Прошивка: (назва, 'Комбінація')
HW_PRESETS = [
    ("Виділити все", "Ctrl+A"), ("Копіювати", "Ctrl+C"),
    ("Вставити", "Ctrl+V"), ("Вирізати", "Ctrl+X"),
    ("Відмінити", "Ctrl+Z"), ("Повторити", "Ctrl+Y"),
    ("Зберегти", "Ctrl+S"), ("Закрити вікно", "Alt+F4"),
    ("Закрити вкладку", "Ctrl+W"), ("Згорнути все", "Win+D"),
    ("Заблокувати ПК", "Win+L"), ("Скріншот фрагмента", "Win+Shift+S"),
    ("Скріншот", "PrintScreen"), ("Провідник", "Win+E"),
    ("Перейменувати", "F2"), ("Видалити", "Delete"),
    ("Видалити назавжди", "Shift+Delete"),
    ("Диспетчер задач", "Ctrl+Shift+Esc"), ("Перемкнути вікно", "Alt+Tab"),
    ("Назад", "Alt+←"), ("Вперед", "Alt+→"),
]

# Фоновий режим (формат бібліотеки keyboard)
HOTKEY_PRESETS = [
    ("Виділити все", "ctrl+a"), ("Копіювати", "ctrl+c"),
    ("Вставити", "ctrl+v"), ("Вирізати", "ctrl+x"),
    ("Відмінити", "ctrl+z"), ("Повторити", "ctrl+y"),
    ("Зберегти", "ctrl+s"), ("Закрити вікно", "alt+f4"),
    ("Закрити вкладку", "ctrl+w"), ("Згорнути все", "windows+d"),
    ("Скріншот фрагмента", "windows+shift+s"), ("Скріншот", "print screen"),
    ("Провідник", "windows+e"), ("Диспетчер задач", "ctrl+shift+esc"),
    ("Гучність +", "volume up"), ("Гучність −", "volume down"),
    ("Без звуку", "volume mute"), ("Пауза", "play/pause media"),
    ("Наступний трек", "next track"), ("Попередній трек", "previous track"),
]

OPEN_PRESETS = [
    ("Заблокувати ПК", "rundll32.exe user32.dll,LockWorkStation"),
    ("Сон", "rundll32.exe powrprof.dll,SetSuspendState 0,1,0"),
    ("Вимкнути ПК", "shutdown /s /t 0"),
    ("Перезавантажити ПК", "shutdown /r /t 0"),
    ("Провідник", "explorer.exe"), ("Калькулятор", "calc.exe"),
    ("Блокнот", "notepad.exe"), ("Панель керування", "control.exe"),
]


def _k(*steps):
    return {"kind": "keys", "steps": [list(parse_step(s)) for s in steps]}


def _m(media_id):
    return {"kind": "media", "media_id": media_id}


_MEDIA_KNOB = {13: _m("vol_down"), 14: _m("mute"), 15: _m("vol_up")}

# Готові набори на весь пад
SETS = [
    ("Мультимедіа", "Плеєр і гучність",
     {1: _m("prev"), 2: _m("play_pause"), 3: _m("next"), **_MEDIA_KNOB}),
    ("Робота з текстом", "Копіювати, вставити, вирізати, скасування",
     {1: _k("Ctrl+C"), 2: _k("Ctrl+V"), 3: _k("Ctrl+X"),
      13: _k("Ctrl+Z"), 14: _k("Ctrl+A"), 15: _k("Ctrl+Y")}),
    ("Браузер", "Навігація та вкладки",
     {1: _k("Alt+←"), 2: _k("F5"), 3: _k("Alt+→"),
      13: _k("Ctrl+Shift+Tab"), 14: _k("Ctrl+W"), 15: _k("Ctrl+Tab")}),
    ("Провідник і файли", "Перейменування, видалення, навігація",
     {1: _k("F2"), 2: _k("Delete"), 3: _k("Shift+Delete"),
      13: _k("Alt+←"), 14: _k("Enter"), 15: _k("Alt+→")}),
    ("Windows", "Робочий стіл, скріншот, провідник",
     {1: _k("Win+D"), 2: _k("Win+Shift+S"), 3: _k("Win+E"), **_MEDIA_KNOB}),
]
