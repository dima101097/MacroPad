# -*- coding: utf-8 -*-
"""Описи фізичних розкладок клавіатур користувача."""

from dataclasses import dataclass, field


@dataclass
class Control:
    kind: str          # "button" | "knob"
    name: str
    x: float           # позиція у мм (як у layouts.txt оригіналу)
    y: float
    w: float = 20
    h: float = 20
    actions: tuple = field(default_factory=tuple)  # коди дій протоколу


@dataclass
class Layout:
    id: str
    name: str
    layers: int
    max_sequence: int
    delay_support: bool
    led_color_support: bool
    led_modes: int
    controls: list
    default_protocol: str  # який протокол очікується для цієї розкладки


def _button(n, x, y):
    return Control("button", f"{n}", x, y, actions=(n,))


def _knob(n, x, y, w=20, h=20):
    base = 13 + 3 * (n - 1)
    return Control("knob", f"E{n}", x, y, w, h,
                   actions=(base, base + 1, base + 2))


LAYOUTS = {
    "3btn_1knob": Layout(
        id="3btn_1knob",
        name="3 кнопки + енкодер",
        layers=1, max_sequence=5,
        delay_support=False, led_color_support=False, led_modes=3,
        controls=[
            _button(1, 5, 5), _button(2, 27, 5), _button(3, 49, 5),
            _knob(1, 76, 2, 26, 26),
        ],
        default_protocol="legacy",
    ),
    "6btn_1knob": Layout(
        id="6btn_1knob",
        name="6 кнопок + енкодер",
        layers=3, max_sequence=18,
        delay_support=True, led_color_support=True, led_modes=6,
        controls=[
            _button(1, 5, 5), _button(2, 27, 5), _button(3, 49, 5),
            _button(4, 5, 27), _button(5, 27, 27), _button(6, 49, 27),
            _knob(1, 76, 13, 26, 26),
        ],
        default_protocol="extended",
    ),
}

# Автовибір розкладки за ProductId
PID_TO_LAYOUT = {
    34960: "3btn_1knob",   # найменша клавіатура, legacy-протокол
    34865: "6btn_1knob",
}


def layout_for_pid(pid):
    lid = PID_TO_LAYOUT.get(pid)
    return LAYOUTS.get(lid) if lid else None


def action_label(action: int) -> str:
    """Людська назва дії."""
    if 1 <= action <= 12:
        return f"Кнопка {action}"
    knob = (action - 13) // 3 + 1
    part = (action - 13) % 3
    names = ["поворот вліво ◀", "натиск ⦿", "поворот вправо ▶"]
    prefix = f"Енкодер {knob}" if knob > 1 else "Енкодер"
    return f"{prefix}: {names[part]}"
