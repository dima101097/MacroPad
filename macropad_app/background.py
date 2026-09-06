# -*- coding: utf-8 -*-
"""Фоновий режим: глобальне перехоплення «вільних» клавіш (F13–F24),
програмні профілі та виконання дій без перепрошивки клавіатури."""

import json
import os

from PySide6.QtCore import QObject, Signal

from .debuglog import logger

try:
    import keyboard
    KEYBOARD_OK = True
except Exception:  # бібліотеку не встановлено або система не підтримує
    keyboard = None
    KEYBOARD_OK = False

# «Вільні» клавіші: існують у HID, але відсутні на звичайних клавіатурах
FREE_KEYS = [f"f{i}" for i in range(13, 25)]
FREE_KEY_TO_HID = {f"f{i}": 104 + (i - 13) for i in range(13, 25)}

DOUBLE_PRESS_SEC = 0.45  # вікно подвійного натискання

DEFAULT_OSD = {"enabled": True, "duration": 1.5,
               "position": "bottom", "size": "medium",
               "opacity": 0.85, "bg": "#12141a", "fg": "#e8eaf0",
               "border": "#4f8cff", "radius": 14, "border_width": 1}

ACTION_KINDS = {
    "none": "— нічого —",
    "hotkey": "Комбінація клавіш",
    "text": "Ввести текст",
    "open": "Відкрити програму / файл / URL",
}


class BackgroundConfig:
    """Налаштування фонового режиму (profiles/_background.json)."""

    def __init__(self):
        self.enabled = False
        self.switch_action = 14        # подвійний натиск енкодера = зміна профілю
        self.codes = {}                # {код дії контрола: "f13"}
        self.profiles = [{"name": "Профіль 1", "bindings": {}, "app": ""}]
        self.active = 0
        self.auto_switch = True        # перемикати профіль за активним вікном
        self.osd = dict(DEFAULT_OSD)   # налаштування сповіщення на екрані
        self.require_device = False    # фоновий режим лише при підключеній клавіатурі
        self.notify_device = False     # сповіщення про підключення/відключення
        self.theme = "dark"            # тема інтерфейсу: dark | light
        self.debug = False             # дебаг-лог у файл macropad.log
        self.double_press = False      # обробляти подвійні натискання кнопок
        self.close_to_tray = True      # згортати у трей при закритті вікна
        self.flash_led = {"mode": 0, "color": "random"}  # підсвітка при прошивці
        # режим профільної прошивки: перепрошивка клавіатури за активним вікном
        self.flash_mode = {"enabled": False, "general": "", "notify": True,
                           "rules": []}

    # ------------------------------------------------------------- доступ --

    def active_profile(self):
        if not self.profiles:
            self.profiles = [{"name": "Профіль 1", "bindings": {},
                              "app": "", "enabled": True}]
        self.active = max(0, min(self.active, len(self.profiles) - 1))
        return self.profiles[self.active]

    @staticmethod
    def is_on(item) -> bool:
        """Чи задіяний профіль/правило (за замовчуванням — так)."""
        return bool(item.get("enabled", True))

    def binding_for(self, action_code):
        return self.active_profile()["bindings"].get(str(action_code))

    def set_binding(self, action_code, kind, value):
        b = self.active_profile()["bindings"]
        key = str(action_code)
        double = (b.get(key) or {}).get("double")
        if kind == "none":
            if double:                       # зберігаємо дію подвійного натиску
                b[key] = {"kind": "none", "value": "", "double": double}
            else:
                b.pop(key, None)
        else:
            entry = {"kind": kind, "value": value}
            if double:
                entry["double"] = double
            b[key] = entry

    def double_binding_for(self, action_code):
        return (self.binding_for(action_code) or {}).get("double")

    def set_double_binding(self, action_code, kind, value):
        b = self.active_profile()["bindings"]
        key = str(action_code)
        entry = b.get(key) or {"kind": "none", "value": ""}
        if kind == "none" or not (value or "").strip():
            entry.pop("double", None)
            if entry.get("kind") == "none":
                b.pop(key, None)
                return
        else:
            entry["double"] = {"kind": kind, "value": value}
        b[key] = entry

    def has_double(self, action_code) -> bool:
        d = self.double_binding_for(action_code)
        return bool(d and d.get("kind", "none") != "none")

    def next_profile(self):
        """Наступний задіяний профіль по колу."""
        n = len(self.profiles)
        for step in range(1, n + 1):
            idx = (self.active + step) % n
            if self.is_on(self.profiles[idx]):
                self.active = idx
                break
        return self.active_profile()["name"]

    def ensure_codes(self, action_codes):
        """Кожній дії поточної розкладки — свій вільний код за замовчуванням."""
        used = set(self.codes.values())
        for a in action_codes:
            if a not in self.codes:
                free = next((k for k in FREE_KEYS if k not in used), None)
                if free is None:
                    break
                self.codes[a] = free
                used.add(free)

    # -------------------------------------------------------------- файли --

    def match_profile_for_exe(self, exe):
        """Індекс профілю, прив'язаного до цієї програми, або None."""
        exe = (exe or "").lower()
        if not exe:
            return None
        for i, p in enumerate(self.profiles):
            if not self.is_on(p):
                continue
            app = (p.get("app") or "").strip().lower()
            if app and app in exe:
                return i
        return None

    def to_dict(self):
        return {
            "enabled": self.enabled,
            "switch_action": self.switch_action,
            "codes": {str(a): k for a, k in self.codes.items()},
            "profiles": self.profiles,
            "active": self.active,
            "auto_switch": self.auto_switch,
            "osd": self.osd,
            "require_device": self.require_device,
            "notify_device": self.notify_device,
            "theme": self.theme,
            "debug": self.debug,
            "double_press": self.double_press,
            "close_to_tray": self.close_to_tray,
            "flash_led": self.flash_led,
            "flash_mode": self.flash_mode,
        }

    def save(self, path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)

    @classmethod
    def load(cls, path):
        c = cls()
        if not os.path.exists(path):
            return c
        try:
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            return c
        c.enabled = bool(d.get("enabled", False))
        c.switch_action = int(d.get("switch_action", 14))
        c.codes = {int(a): k for a, k in d.get("codes", {}).items()
                   if k in FREE_KEY_TO_HID}
        c.profiles = d.get("profiles") or c.profiles
        c.active = int(d.get("active", 0))
        c.auto_switch = bool(d.get("auto_switch", True))
        c.osd = {**DEFAULT_OSD, **(d.get("osd") or {})}
        c.require_device = bool(d.get("require_device", False))
        c.notify_device = bool(d.get("notify_device", False))
        c.theme = d.get("theme", "dark")
        c.debug = bool(d.get("debug", False))
        c.double_press = bool(d.get("double_press", False))
        c.close_to_tray = bool(d.get("close_to_tray", True))
        fl = d.get("flash_led") or {}
        c.flash_led = {"mode": int(fl.get("mode", 0)),
                       "color": fl.get("color", "random")}
        fm = d.get("flash_mode") or {}
        c.flash_mode = {
            "enabled": bool(fm.get("enabled", False)),
            "general": fm.get("general", ""),
            "notify": bool(fm.get("notify", True)),
            "rules": [r for r in (fm.get("rules") or [])
                      if isinstance(r, dict)],
        }
        # старі конфіги могли мати перемикачем поворот енкодера — мігруємо
        if c.switch_action >= 13 and (c.switch_action - 13) % 3 != 1:
            c.switch_action = (c.switch_action - 13) // 3 * 3 + 14
        return c


class GlobalListener(QObject):
    """Глобальний хук клавіатури. Сигнал приходить у головний потік Qt."""

    pressed = Signal(str)  # ім'я клавіші, напр. "f13"

    def __init__(self, parent=None):
        super().__init__(parent)
        self._handles = []

    @property
    def running(self):
        return bool(self._handles)

    def start(self, keys):
        self.stop()
        if not KEYBOARD_OK:
            logger.error("Слухач: бібліотека keyboard недоступна")
            return False
        ok = True
        for k in keys:
            try:
                h = keyboard.add_hotkey(
                    k, lambda k=k: self.pressed.emit(k), suppress=True)
                self._handles.append(h)
            except Exception:
                logger.exception("Слухач: не вдалося перехопити %s", k)
                ok = False
        if self._handles:
            logger.info("Слухач: перехоплення %s", ", ".join(keys))
        return ok and bool(self._handles)

    def stop(self):
        if self._handles:
            logger.info("Слухач: зупинено")
        for h in self._handles:
            try:
                keyboard.remove_hotkey(h)
            except Exception:
                pass
        self._handles = []


def execute_action(kind, value):
    """Виконує дію активного профілю. Повертає (успіх, повідомлення)."""
    value = (value or "").strip()
    if kind == "none" or not value:
        return True, ""
    try:
        logger.info("Дія: %s -> %s", kind, value)
        if kind == "hotkey":
            keyboard.send(value)
            return True, value
        if kind == "text":
            keyboard.write(value)
            return True, value
        if kind == "open":
            os.startfile(value)  # шлях, програма або URL
            return True, value
    except Exception as e:
        logger.exception("Дія %s '%s' не виконалась", kind, value)
        return False, str(e)
    logger.error("Невідомий тип дії: %s", kind)
    return False, f"невідомий тип дії: {kind}"
