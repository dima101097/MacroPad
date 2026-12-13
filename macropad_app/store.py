# -*- coding: utf-8 -*-
"""Дані: профіль прошивки, конфіг фонового режиму / автопрошивки (JSON).
Формати файлів сумісні з попередніми версіями програми."""

import copy
import json
import os

from . import i18n, pad
from .keys import mods_text, step_text
from .system import profiles_dir

FREE_KEYS = [f"f{i}" for i in range(13, 25)]       # «вільні» клавіші
FREE_KEY_TO_HID = {f"f{i}": 104 + i - 13 for i in range(13, 25)}
BG_KINDS = [("none", "Нічого"), ("hotkey", "Комбінація"), ("text", "Текст"),
            ("open", "Відкрити")]
DEFAULT_OSD = {"enabled": True, "duration": 1.5, "position": "bottom",
               "size": "medium", "opacity": 0.85, "bg": "#12141a",
               "fg": "#e8eaf0", "border": "#4f8cff", "radius": 14,
               "border_width": 1}
AUTOSAVE, BG_FILE = "_autosave.json", "_background.json"


def _read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _write_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ------------------------------------------------------- профіль прошивки --

class Binding:
    """Дія кнопки в пам'яті пада: клавіші (макрос), медіа або миша."""

    def __init__(self, kind="keys", steps=None, media_id="play_pause",
                 mouse_id="left", mouse_mods=0):
        self.kind = kind
        self.steps = list(steps or [])      # [(mods, hid)]
        self.media_id = media_id if media_id in pad.MEDIA else "play_pause"
        self.mouse_id = mouse_id if mouse_id in pad.MOUSE else "left"
        self.mouse_mods = mouse_mods

    def empty(self):
        return self.kind == "keys" and not self.steps

    def summary(self):
        if self.kind == "media":
            return pad.MEDIA[self.media_id][0]
        if self.kind == "mouse":
            m = mods_text(self.mouse_mods)
            name = pad.MOUSE[self.mouse_id][0]
            return f"{m}+{name}" if m else name
        text = ", ".join(step_text(m, k) for m, k in self.steps[:2])
        if len(self.steps) > 2:
            text += f" (+{len(self.steps) - 2})"
        return text

    def kind_label(self):
        if self.empty():
            return "Порожньо"
        if self.kind == "keys":
            n = len(self.steps)
            return f"Макрос · {n} кроки" if n > 1 else "Клавіші"
        return "Медіа" if self.kind == "media" else "Миша"

    def to_dict(self):
        return {"kind": self.kind, "steps": [list(s) for s in self.steps],
                "delay": 0, "media_id": self.media_id,
                "mouse_id": self.mouse_id, "mouse_mods": self.mouse_mods}

    @classmethod
    def from_dict(cls, d):
        return cls(d.get("kind", "keys"),
                   [tuple(s) for s in d.get("steps", [])][:pad.MAX_STEPS],
                   d.get("media_id", "play_pause"), d.get("mouse_id", "left"),
                   d.get("mouse_mods", 0))


class HwProfile:
    """Набір дій для пам'яті пада + режим підсвітки."""

    def __init__(self, name=""):
        self.name = name
        self.bindings = {}      # {action: Binding}
        self.led = None     # None — підсвітку не змінювати

    def get(self, action):
        return self.bindings.get(action) or Binding()

    def set(self, action, b):
        if b is None or b.empty():
            self.bindings.pop(action, None)
        else:
            self.bindings[action] = b

    def to_dict(self):
        return {"layout": "3btn_1knob",
                "bindings": {"1": {str(a): b.to_dict()
                                   for a, b in self.bindings.items()}},
                "led": ({} if self.led is None else
                        {"1": {"mode": self.led, "color": "random"}})}

    @classmethod
    def from_dict(cls, d, name=""):
        p = cls(name)
        for a, bd in (d.get("bindings", {}).get("1") or {}).items():
            if int(a) in pad.ACTIONS:
                p.set(int(a), Binding.from_dict(bd))
        led = (d.get("led") or {}).get("1")
        if led:
            mode = int(led.get("mode", 0))
            p.led = mode if 0 <= mode < len(pad.LED_MODES) else None
        return p

    def save(self, path):
        _write_json(path, self.to_dict())

    @classmethod
    def load(cls, path, name=""):
        return cls.from_dict(_read_json(path), name)


def saved_profile_names():
    return [f[:-5] for f in sorted(os.listdir(profiles_dir()))
            if f.endswith(".json") and not f.startswith("_")]


def profile_path(name):
    safe = "".join(c for c in name.strip() if c not in '\\/:*?"<>|')
    return os.path.join(profiles_dir(), f"{safe}.json")


# ------------------------------------------------- фоновий режим та інше --

class Config:
    """Налаштування програми, фонові профілі та автопрошивка."""

    def __init__(self):
        self.enabled = False                 # фоновий режим
        self.switch_action = pad.KNOB_PUSH   # подвійне натискання = профіль
        self.codes = {}                      # {дія: "f13"}
        self.profiles = [{"name": "Загальний", "bindings": {}, "app": "",
                          "enabled": True}]
        self.active = 0
        self.auto_switch = True
        self.osd = dict(DEFAULT_OSD)
        self.require_device = False
        self.notify_device = False
        self.theme = "dark"
        self.debug = False
        self.double_press = False
        self.double_ms = 450               # вікно подвійного натискання
        self.close_to_tray = True
        self.flash_led = 0
        self.flash_mode = {"enabled": False, "general": "", "notify": True,
                           "rules": []}
        self.hw_name = ""                    # назва поточного профілю прошивки
        self.lang = i18n.system_lang()       # мова інтерфейсу: uk | en
        self.ensure_codes()

    # ---- профілі
    def profile(self):
        if not self.profiles:
            self.profiles = [{"name": "Загальний", "bindings": {}, "app": ""}]
        self.active = max(0, min(self.active, len(self.profiles) - 1))
        return self.profiles[self.active]

    @staticmethod
    def is_on(item):
        return bool(item.get("enabled", True))

    def binding(self, action, profile=None):
        p = profile or self.profile()
        return p["bindings"].get(str(action)) or {"kind": "none", "value": ""}

    def set_binding(self, action, entry):
        b = self.profile()["bindings"]
        if entry.get("kind") == "none" and not entry.get("double"):
            b.pop(str(action), None)
        else:
            b[str(action)] = entry

    def next_profile(self):
        n = len(self.profiles)
        for step in range(1, n + 1):
            i = (self.active + step) % n
            if self.is_on(self.profiles[i]):
                self.active = i
                break
        return self.profile()["name"]

    def match_exe(self, exe):
        for i, p in enumerate(self.profiles):
            app = (p.get("app") or "").strip().lower()
            if self.is_on(p) and app and app in exe:
                return i
        return None

    def ensure_codes(self):
        used = set(self.codes.values())
        for a in pad.ACTIONS:
            if a not in self.codes:
                free = next((k for k in FREE_KEYS if k not in used), None)
                if free:
                    self.codes[a] = free
                    used.add(free)

    def copy_profile(self, i):
        p = copy.deepcopy(self.profiles[i])
        p["name"] += " (копія)"
        p["enabled"] = True
        return p

    # ---- файл
    def save(self):
        try:
            _write_json(os.path.join(profiles_dir(), BG_FILE), {
                "enabled": self.enabled, "switch_action": self.switch_action,
                "codes": {str(a): k for a, k in self.codes.items()},
                "profiles": self.profiles, "active": self.active,
                "auto_switch": self.auto_switch, "osd": self.osd,
                "require_device": self.require_device,
                "notify_device": self.notify_device, "theme": self.theme,
                "debug": self.debug, "double_press": self.double_press,
                "double_ms": self.double_ms,
                "close_to_tray": self.close_to_tray,
                "flash_led": {"mode": self.flash_led, "color": "random"},
                "flash_mode": self.flash_mode, "hw_name": self.hw_name,
                "lang": self.lang,
            })
        except OSError:
            pass

    @classmethod
    def load(cls):
        c = cls()
        try:
            d = _read_json(os.path.join(profiles_dir(), BG_FILE))
        except (OSError, ValueError):
            return c
        c.enabled = bool(d.get("enabled", False))
        sw = int(d.get("switch_action", pad.KNOB_PUSH))
        c.switch_action = sw if sw in (1, 2, 3, pad.KNOB_PUSH) else pad.KNOB_PUSH
        c.codes = {int(a): k for a, k in (d.get("codes") or {}).items()
                   if k in FREE_KEY_TO_HID and int(a) in pad.ACTIONS}
        c.profiles = d.get("profiles") or c.profiles
        c.active = int(d.get("active", 0))
        c.auto_switch = bool(d.get("auto_switch", True))
        c.osd = {**DEFAULT_OSD, **(d.get("osd") or {})}
        c.require_device = bool(d.get("require_device", False))
        c.notify_device = bool(d.get("notify_device", False))
        c.theme = d.get("theme", "dark")
        c.debug = bool(d.get("debug", False))
        c.double_press = bool(d.get("double_press", False))
        c.double_ms = max(150, min(1500, int(d.get("double_ms", 450))))
        c.close_to_tray = bool(d.get("close_to_tray", True))
        c.flash_led = min(2, int((d.get("flash_led") or {}).get("mode", 0)))
        fm = d.get("flash_mode") or {}
        c.flash_mode = {"enabled": bool(fm.get("enabled", False)),
                        "general": fm.get("general", ""),
                        "notify": bool(fm.get("notify", True)),
                        "rules": [r for r in fm.get("rules") or []
                                  if isinstance(r, dict)]}
        c.hw_name = d.get("hw_name", "")
        c.lang = d.get("lang") or c.lang
        c.ensure_codes()
        return c
