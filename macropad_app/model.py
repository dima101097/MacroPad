# -*- coding: utf-8 -*-
"""Біндинги та профілі (збереження у JSON)."""

import json
import os
import sys

from . import protocol
from .keycodes import step_text


class Binding:
    """Налаштування однієї дії (кнопки чи руху енкодера)."""

    def __init__(self, kind="keys", steps=None, delay=0, media_id="play_pause",
                 mouse_id="left", mouse_mods=0):
        self.kind = kind            # "keys" | "media" | "mouse"
        self.steps = steps or []    # [(mods, keycode), ...]
        self.delay = delay
        self.media_id = media_id
        self.mouse_id = mouse_id
        self.mouse_mods = mouse_mods

    def is_empty(self):
        return self.kind == "keys" and not self.steps

    def safe_mouse_id(self) -> str:
        """Старі профілі могли містити прибрані кнопки — не падаємо."""
        return (self.mouse_id if self.mouse_id in protocol.MOUSE_BUTTONS
                else "left")

    def summary(self) -> str:
        if self.kind == "media":
            return protocol.MEDIA_KEYS[self.media_id][0]
        if self.kind == "mouse":
            name = protocol.MOUSE_BUTTONS[self.safe_mouse_id()][0]
            from .keycodes import mods_to_text
            mt = mods_to_text(self.mouse_mods)
            return f"{mt}+{name}" if mt else name
        if not self.steps:
            return ""
        text = ", ".join(step_text(m, k) for m, k in self.steps[:2])
        if len(self.steps) > 2:
            text += f" (+{len(self.steps) - 2})"
        return text

    def to_dict(self):
        return {
            "kind": self.kind,
            "steps": [[m, k] for m, k in self.steps],
            "delay": self.delay,
            "media_id": self.media_id,
            "mouse_id": self.mouse_id,
            "mouse_mods": self.mouse_mods,
        }

    @classmethod
    def from_dict(cls, d):
        return cls(
            kind=d.get("kind", "keys"),
            steps=[tuple(s) for s in d.get("steps", [])],
            delay=d.get("delay", 0),
            media_id=d.get("media_id", "play_pause"),
            mouse_id=d.get("mouse_id", "left"),
            mouse_mods=d.get("mouse_mods", 0),
        )


class Profile:
    """Усі налаштування: bindings[шар][дія] = Binding, led[шар] = (mode, color)."""

    def __init__(self, layout_id="6btn_1knob"):
        self.layout_id = layout_id
        self.bindings = {}   # {layer: {action: Binding}}
        self.led = {}        # {layer: {"mode": int, "color": str}}

    def get(self, layer, action):
        return self.bindings.get(layer, {}).get(action)

    def set(self, layer, action, binding):
        if binding is None or binding.is_empty():
            self.bindings.get(layer, {}).pop(action, None)
        else:
            self.bindings.setdefault(layer, {})[action] = binding

    def to_dict(self):
        return {
            "layout": self.layout_id,
            "bindings": {
                str(layer): {str(a): b.to_dict() for a, b in acts.items()}
                for layer, acts in self.bindings.items()
            },
            "led": {str(layer): v for layer, v in self.led.items()},
        }

    @classmethod
    def from_dict(cls, d):
        p = cls(d.get("layout", "6btn_1knob"))
        for layer, acts in d.get("bindings", {}).items():
            for a, bd in acts.items():
                p.bindings.setdefault(int(layer), {})[int(a)] = Binding.from_dict(bd)
        for layer, v in d.get("led", {}).items():
            p.led[int(layer)] = v
        return p

    # ------------------------------------------------------------ файли --

    def save(self, path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)

    @classmethod
    def load(cls, path):
        with open(path, encoding="utf-8") as f:
            return cls.from_dict(json.load(f))


def base_dir():
    if getattr(sys, "frozen", False):
        # скомпільований exe: усе лежить поруч із програмою
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def profiles_dir():
    d = os.path.join(base_dir(), "profiles")
    os.makedirs(d, exist_ok=True)
    return d
