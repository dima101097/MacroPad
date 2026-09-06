# -*- coding: utf-8 -*-
"""Готові набори налаштувань для всієї клавіатури (прошивка, шар 1)."""

from .keycodes import MOD_ALT, MOD_CTRL, MOD_SHIFT, MOD_WIN

# HID-коди клавіш, що використовуються в наборах
A, C, D, E, F, L, N, S, T, V, W, X, Y, Z = 4, 6, 7, 8, 9, 15, 17, 22, 23, 25, 26, 27, 28, 29
F2, F5 = 59, 62
ENTER, TAB, DELETE, ESC = 40, 43, 76, 41
LEFT, RIGHT = 80, 79


def _keys(*steps):
    """steps: (модифікатори, код) -> опис дії типу «клавіші»."""
    return {"kind": "keys", "steps": [list(s) for s in steps], "delay": 0}


def _media(media_id):
    return {"kind": "media", "media_id": media_id}


# Дії енкодера: 13 — поворот вліво, 14 — натиск, 15 — поворот вправо
KNOB_L, KNOB_PUSH, KNOB_R = 13, 14, 15

_MEDIA_KNOB = {
    KNOB_L: _media("vol_down"),
    KNOB_PUSH: _media("mute"),
    KNOB_R: _media("vol_up"),
}


def _preset(name, desc, bindings, led=None):
    return {"name": name, "desc": desc, "bindings": bindings, "led": led}


# ---------------------------------------------- 3 кнопки + енкодер --------

_P3 = [
    _preset(
        "Мультимедіа", "Плеєр і гучність",
        {1: _media("prev"), 2: _media("play_pause"), 3: _media("next"),
         **_MEDIA_KNOB}),
    _preset(
        "Робота з текстом", "Копіювати / вставити / вирізати, скасування",
        {1: _keys((MOD_CTRL, C)), 2: _keys((MOD_CTRL, V)),
         3: _keys((MOD_CTRL, X)),
         KNOB_L: _keys((MOD_CTRL, Z)), KNOB_PUSH: _keys((MOD_CTRL, A)),
         KNOB_R: _keys((MOD_CTRL, Y))}),
    _preset(
        "Браузер", "Навігація та вкладки",
        {1: _keys((MOD_ALT, LEFT)), 2: _keys((0, F5)),
         3: _keys((MOD_ALT, RIGHT)),
         KNOB_L: _keys((MOD_CTRL | MOD_SHIFT, TAB)),
         KNOB_PUSH: _keys((MOD_CTRL, W)),
         KNOB_R: _keys((MOD_CTRL, TAB))}),
    _preset(
        "Провідник і файли", "Перейменування, видалення, навігація",
        {1: _keys((0, F2)), 2: _keys((0, DELETE)),
         3: _keys((MOD_SHIFT, DELETE)),
         KNOB_L: _keys((MOD_ALT, LEFT)), KNOB_PUSH: _keys((0, ENTER)),
         KNOB_R: _keys((MOD_ALT, RIGHT))}),
    _preset(
        "Windows", "Робочий стіл, скріншот, блокування",
        {1: _keys((MOD_WIN, D)), 2: _keys((MOD_WIN | MOD_SHIFT, S)),
         3: _keys((MOD_WIN, E)), **_MEDIA_KNOB}),
]

# ---------------------------------------------- 6 кнопок + енкодер --------

_P6 = [
    _preset(
        "Мультимедіа", "Плеєр, гучність, керування звуком",
        {1: _media("prev"), 2: _media("play_pause"), 3: _media("next"),
         4: _media("mute"), 5: _media("vol_down"), 6: _media("vol_up"),
         **_MEDIA_KNOB}),
    _preset(
        "Робота з текстом", "Буфер обміну, скасування, збереження",
        {1: _keys((MOD_CTRL, C)), 2: _keys((MOD_CTRL, V)),
         3: _keys((MOD_CTRL, X)), 4: _keys((MOD_CTRL, Z)),
         5: _keys((MOD_CTRL, Y)), 6: _keys((MOD_CTRL, S)),
         KNOB_L: _keys((MOD_CTRL, Z)), KNOB_PUSH: _keys((MOD_CTRL, A)),
         KNOB_R: _keys((MOD_CTRL, Y))}),
    _preset(
        "Браузер", "Вкладки та навігація",
        {1: _keys((MOD_ALT, LEFT)), 2: _keys((0, F5)),
         3: _keys((MOD_ALT, RIGHT)), 4: _keys((MOD_CTRL, T)),
         5: _keys((MOD_CTRL, W)), 6: _keys((MOD_CTRL | MOD_SHIFT, T)),
         KNOB_L: _keys((MOD_CTRL | MOD_SHIFT, TAB)),
         KNOB_PUSH: _keys((MOD_CTRL, L)),
         KNOB_R: _keys((MOD_CTRL, TAB))}),
    _preset(
        "Провідник і файли", "Файлові операції",
        {1: _keys((MOD_CTRL, C)), 2: _keys((MOD_CTRL, V)),
         3: _keys((0, F2)), 4: _keys((0, DELETE)),
         5: _keys((MOD_SHIFT, DELETE)), 6: _keys((MOD_WIN, E)),
         KNOB_L: _keys((MOD_ALT, LEFT)), KNOB_PUSH: _keys((0, ENTER)),
         KNOB_R: _keys((MOD_ALT, RIGHT))}),
    _preset(
        "Windows", "Системні дії та вікна",
        {1: _keys((MOD_WIN, D)), 2: _keys((MOD_WIN | MOD_SHIFT, S)),
         3: _keys((MOD_WIN, E)), 4: _keys((MOD_CTRL | MOD_SHIFT, ESC)),
         5: _keys((MOD_ALT, TAB)), 6: _keys((MOD_WIN, L)),
         **_MEDIA_KNOB}),
]

PROFILE_PRESETS = {
    "3btn_1knob": _P3,
    "6btn_1knob": _P6,
}


def for_layout(layout_id):
    return PROFILE_PRESETS.get(layout_id, [])
