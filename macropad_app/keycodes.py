# -*- coding: utf-8 -*-
"""Таблиці кодів клавіш (USB HID usage codes) та відповідність клавішам Qt."""

from PySide6.QtCore import Qt

# Модифікатори (бітові прапорці, як у протоколі)
MOD_CTRL = 1
MOD_SHIFT = 2
MOD_ALT = 4
MOD_WIN = 8

MOD_NAMES = [
    (MOD_CTRL, "Ctrl"),
    (MOD_SHIFT, "Shift"),
    (MOD_ALT, "Alt"),
    (MOD_WIN, "Win"),
]


def mods_to_text(mods: int) -> str:
    parts = [name for bit, name in MOD_NAMES if mods & bit]
    return "+".join(parts)


# Назва -> HID usage code (те, що очікує клавіатура)
HID_KEYS = {}


def _add(names, first_code):
    code = first_code
    for n in names:
        HID_KEYS[n] = code
        code += 1


_add([chr(c) for c in range(ord("A"), ord("Z") + 1)], 4)
_add([str(d) for d in "1234567890"], 30)
_add(["Enter", "Esc", "Backspace", "Tab", "Space"], 40)
_add(["- _", "= +", "[ {", "] }", "\\ |"], 45)
_add(["; :", "' \"", "` ~", ", <", ". >", "/ ?"], 51)
HID_KEYS["CapsLock"] = 57
_add([f"F{i}" for i in range(1, 13)], 58)
_add(["PrintScreen", "ScrollLock", "Pause", "Insert", "Home", "PageUp",
      "Delete", "End", "PageDown", "→", "←", "↓", "↑"], 70)
_add(["NumLock", "Num /", "Num *", "Num -", "Num +", "Num Enter"], 83)
_add([f"Num {d}" for d in "1234567890"], 89)
HID_KEYS["Num ."] = 99
_add([f"F{i}" for i in range(13, 25)], 104)

# Зворотна таблиця для показу назв
HID_NAMES = {}
for _n, _c in HID_KEYS.items():
    HID_NAMES.setdefault(_c, _n)


def key_name(code: int) -> str:
    return HID_NAMES.get(code, f"0x{code:02X}")


def step_text(mods: int, code: int) -> str:
    """Текст одного кроку послідовності, напр. 'Ctrl+Shift+S'."""
    mt = mods_to_text(mods)
    kn = key_name(code) if code else ""
    if mt and kn:
        return f"{mt}+{kn}"
    return mt or kn or "—"


# Готові комбінації: (назва, [(модифікатори, HID-код), ...])
PRESETS = [
    ("Виділити все (Ctrl+A)", [(MOD_CTRL, 4)]),
    ("Копіювати (Ctrl+C)", [(MOD_CTRL, 6)]),
    ("Вставити (Ctrl+V)", [(MOD_CTRL, 25)]),
    ("Вирізати (Ctrl+X)", [(MOD_CTRL, 27)]),
    ("Скасувати (Ctrl+Z)", [(MOD_CTRL, 29)]),
    ("Повторити (Ctrl+Y)", [(MOD_CTRL, 28)]),
    ("Зберегти (Ctrl+S)", [(MOD_CTRL, 22)]),
    ("Закрити вікно (Alt+F4)", [(MOD_ALT, 61)]),
    ("Закрити вкладку (Ctrl+W)", [(MOD_CTRL, 26)]),
    ("Згорнути все (Win+D)", [(MOD_WIN, 7)]),
    ("Заблокувати ПК (Win+L)", [(MOD_WIN, 15)]),
    ("Скріншот фрагмента (Win+Shift+S)", [(MOD_WIN | MOD_SHIFT, 22)]),
    ("Скріншот (PrintScreen)", [(0, 70)]),
    ("Провідник Windows (Win+E)", [(MOD_WIN, 8)]),
    ("Перейменувати (F2)", [(0, 59)]),
    ("Видалити (Delete)", [(0, 76)]),
    ("Видалити назавжди (Shift+Delete)", [(MOD_SHIFT, 76)]),
    ("Диспетчер задач (Ctrl+Shift+Esc)", [(MOD_CTRL | MOD_SHIFT, 41)]),
    ("Перемкнути вікно (Alt+Tab)", [(MOD_ALT, 43)]),
    ("Назад (Alt+←)", [(MOD_ALT, 80)]),
    ("Вперед (Alt+→)", [(MOD_ALT, 79)]),
]

# Готові комбінації для фонового режиму (формат бібліотеки keyboard)
HOTKEY_PRESETS = [
    ("Виділити все", "ctrl+a"),
    ("Копіювати", "ctrl+c"),
    ("Вставити", "ctrl+v"),
    ("Вирізати", "ctrl+x"),
    ("Скасувати", "ctrl+z"),
    ("Повторити", "ctrl+y"),
    ("Зберегти", "ctrl+s"),
    ("Закрити вікно", "alt+f4"),
    ("Закрити вкладку", "ctrl+w"),
    ("Згорнути все", "windows+d"),
    ("Заблокувати ПК", "windows+l"),
    ("Скріншот фрагмента", "windows+shift+s"),
    ("Скріншот", "print screen"),
    ("Провідник Windows", "windows+e"),
    ("Перейменувати", "f2"),
    ("Видалити", "delete"),
    ("Видалити назавжди", "shift+delete"),
    ("Диспетчер задач", "ctrl+shift+esc"),
    ("Перемкнути вікно", "alt+tab"),
    ("Назад", "alt+left"),
    ("Вперед", "alt+right"),
]

# Системні команди (тип дії «Відкрити»)
SYSTEM_PRESETS = [
    ("Заблокувати ПК", "rundll32.exe user32.dll,LockWorkStation"),
    ("Сон", "rundll32.exe powrprof.dll,SetSuspendState 0,1,0"),
    ("Вимкнути ПК", "shutdown /s /t 0"),
    ("Перезавантажити ПК", "shutdown /r /t 0"),
    ("Провідник", "explorer.exe"),
    ("Калькулятор", "calc.exe"),
    ("Блокнот", "notepad.exe"),
    ("Панель керування", "control.exe"),
]

# --- Захоплення незалежно від розкладки ---------------------------------
# Qt віддає символ поточної розкладки (укр. «С» замість «S»), тому клавішу
# визначаємо за віртуальним кодом Windows (VK) — він прив'язаний до фізичної
# клавіші й однаковий для будь-якої мови вводу.

VK_TO_HID = {}
VK_TO_NAME = {}   # назва для бібліотеки keyboard

for _i in range(26):                      # A..Z
    VK_TO_HID[0x41 + _i] = 4 + _i
    VK_TO_NAME[0x41 + _i] = chr(ord("a") + _i)
for _i, _d in enumerate("1234567890"):    # 1..9, 0
    VK_TO_HID[0x30 + (0 if _d == "0" else int(_d))] = 30 + _i
    VK_TO_NAME[0x30 + (0 if _d == "0" else int(_d))] = _d
for _i in range(12):                      # F1..F12
    VK_TO_HID[0x70 + _i] = 58 + _i
    VK_TO_NAME[0x70 + _i] = f"f{_i + 1}"
for _i in range(12):                      # F13..F24
    VK_TO_HID[0x7C + _i] = 104 + _i
    VK_TO_NAME[0x7C + _i] = f"f{_i + 13}"

# (VK, HID, назва для keyboard)
for _vk, _hid, _nm in (
        (0x0D, 40, "enter"), (0x1B, 41, "esc"), (0x08, 42, "backspace"),
        (0x09, 43, "tab"), (0x20, 44, "space"),
        (0xBD, 45, "-"), (0xBB, 46, "="), (0xDB, 47, "["),
        (0xDD, 48, "]"), (0xDC, 49, "\\"), (0xBA, 51, ";"),
        (0xDE, 52, "'"), (0xC0, 53, "`"), (0xBC, 54, ","),
        (0xBE, 55, "."), (0xBF, 56, "/"), (0x14, 57, "caps lock"),
        (0x2C, 70, "print screen"), (0x91, 71, "scroll lock"),
        (0x13, 72, "pause"), (0x2D, 73, "insert"), (0x24, 74, "home"),
        (0x21, 75, "page up"), (0x2E, 76, "delete"), (0x23, 77, "end"),
        (0x22, 78, "page down"), (0x27, 79, "right"), (0x25, 80, "left"),
        (0x28, 81, "down"), (0x26, 82, "up"), (0x90, 83, "num lock")):
    VK_TO_HID[_vk] = _hid
    VK_TO_NAME[_vk] = _nm


# Клавіша Qt -> HID usage code (запасний шлях, якщо VK недоступний)
QT_TO_HID = {}

for _i in range(26):
    QT_TO_HID[Qt.Key_A + _i] = 4 + _i
for _i, _d in enumerate("1234567890"):
    QT_TO_HID[getattr(Qt, f"Key_{_d}")] = 30 + _i
for _i in range(24):
    QT_TO_HID[Qt.Key_F1 + _i] = (58 + _i) if _i < 12 else (104 + _i - 12)

QT_TO_HID.update({
    Qt.Key_Return: 40, Qt.Key_Enter: 88,
    Qt.Key_Escape: 41, Qt.Key_Backspace: 42, Qt.Key_Tab: 43, Qt.Key_Space: 44,
    Qt.Key_Minus: 45, Qt.Key_Underscore: 45,
    Qt.Key_Equal: 46, Qt.Key_Plus: 46,
    Qt.Key_BracketLeft: 47, Qt.Key_BraceLeft: 47,
    Qt.Key_BracketRight: 48, Qt.Key_BraceRight: 48,
    Qt.Key_Backslash: 49, Qt.Key_Bar: 49,
    Qt.Key_Semicolon: 51, Qt.Key_Colon: 51,
    Qt.Key_Apostrophe: 52, Qt.Key_QuoteDbl: 52,
    Qt.Key_QuoteLeft: 53, Qt.Key_AsciiTilde: 53,
    Qt.Key_Comma: 54, Qt.Key_Less: 54,
    Qt.Key_Period: 55, Qt.Key_Greater: 55,
    Qt.Key_Slash: 56, Qt.Key_Question: 56,
    Qt.Key_CapsLock: 57,
    Qt.Key_Print: 70, Qt.Key_ScrollLock: 71, Qt.Key_Pause: 72,
    Qt.Key_Insert: 73, Qt.Key_Home: 74, Qt.Key_PageUp: 75,
    Qt.Key_Delete: 76, Qt.Key_End: 77, Qt.Key_PageDown: 78,
    Qt.Key_Right: 79, Qt.Key_Left: 80, Qt.Key_Down: 81, Qt.Key_Up: 82,
    Qt.Key_NumLock: 83,
})
