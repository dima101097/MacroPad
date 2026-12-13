# -*- coding: utf-8 -*-
"""Системне: шляхи, дебаг-лог, автозапуск, активне вікно, оновлення, тема Windows."""

import ctypes
import json
import logging
import os
import re
import sys
import urllib.error
import urllib.request
import winreg
from ctypes import wintypes

from . import __version__

# ------------------------------------------------------------------ шляхи --


def base_dir():
    if getattr(sys, "frozen", False):          # exe: усе поруч із програмою
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def profiles_dir():
    d = os.path.join(base_dir(), "profiles")
    os.makedirs(d, exist_ok=True)
    return d


# -------------------------------------------------------------- дебаг-лог --

logger = logging.getLogger("macropad")
logger.setLevel(logging.DEBUG)
logger.propagate = False
logger.addHandler(logging.NullHandler())
_log_handler = None


def log_path():
    return os.path.join(base_dir(), "macropad.log")


def set_debug(on: bool):
    global _log_handler
    if on and _log_handler is None:
        _log_handler = logging.FileHandler(log_path(), encoding="utf-8-sig")
        _log_handler.setFormatter(logging.Formatter(
            "%(asctime)s  %(levelname)-7s  %(message)s"))
        logger.addHandler(_log_handler)
        sys.excepthook = lambda t, e, tb: logger.error(
            "НЕПЕРЕХОПЛЕНА ПОМИЛКА", exc_info=(t, e, tb))
        logger.info("=== Дебаг-лог увімкнено ===")
    elif not on and _log_handler is not None:
        logger.info("=== Дебаг-лог вимкнено ===")
        logger.removeHandler(_log_handler)
        _log_handler.close()
        _log_handler = None
        sys.excepthook = sys.__excepthook__


# ------------------------------------------------------------- автозапуск --

_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_APP_NAME = "MacroPad"


def _autostart_command():
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --minimized'
    pyw = sys.executable.replace("python.exe", "pythonw.exe")
    return f'"{pyw}" "{os.path.join(base_dir(), "app.py")}" --minimized'


def autostart_enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as k:
            winreg.QueryValueEx(k, _APP_NAME)
            return True
    except OSError:
        return False


def set_autostart(on: bool):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0,
                        winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, _APP_NAME, 0, winreg.REG_SZ,
                              _autostart_command())
        else:
            try:
                winreg.DeleteValue(k, _APP_NAME)
            except OSError:
                pass


def system_is_light() -> bool:
    try:
        key = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            return bool(winreg.QueryValueEx(k, "AppsUseLightTheme")[0])
    except OSError:
        return False


# ------------------------------------------------------ вікна та процеси --

_user32 = ctypes.windll.user32
_kernel32 = ctypes.windll.kernel32


def _exe_of_pid(pid):
    h = _kernel32.OpenProcess(0x1000, False, pid)  # QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(1024)
        if _kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return buf.value.replace("/", "\\").rsplit("\\", 1)[-1].lower()
        return ""
    finally:
        _kernel32.CloseHandle(h)


def foreground_exe():
    """(pid, exe) активного вікна або (None, '')."""
    hwnd = _user32.GetForegroundWindow()
    if not hwnd:
        return None, ""
    pid = wintypes.DWORD()
    _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return (pid.value, _exe_of_pid(pid.value)) if pid.value else (None, "")


def running_apps():
    """[(exe, заголовок)] видимих вікон."""
    out, seen = [], set()
    proc_t = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _):
        n = _user32.GetWindowTextLengthW(hwnd)
        if not _user32.IsWindowVisible(hwnd) or not n:
            return True
        buf = ctypes.create_unicode_buffer(n + 1)
        _user32.GetWindowTextW(hwnd, buf, n + 1)
        pid = wintypes.DWORD()
        _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        exe = _exe_of_pid(pid.value) if pid.value else ""
        if exe and exe not in seen:
            seen.add(exe)
            out.append((exe, buf.value))
        return True

    _user32.EnumWindows(proc_t(cb), 0)
    return sorted(out)


_LANGS = {0x09: "Англійська", 0x22: "Українська", 0x19: "Російська",
          0x15: "Польська", 0x07: "Німецька"}


def keyboard_layout():
    """(назва мови, чи латиниця) розкладки активного вікна."""
    hwnd = _user32.GetForegroundWindow()
    tid = _user32.GetWindowThreadProcessId(hwnd, None) if hwnd else 0
    primary = _user32.GetKeyboardLayout(tid) & 0x3FF
    return _LANGS.get(primary, f"код {primary:#x}"), primary == 0x09


# -------------------------------------------------------------- оновлення --

REPO = "dima101097/MacroPad"
REPO_URL = f"https://github.com/{REPO}"
RELEASES_URL = f"{REPO_URL}/releases"
PROTOCOL_URL = "https://github.com/rOzzy1987/MacroPad"


def _ver(v):
    return tuple(int(n) for n in re.findall(r"\d+", v or "")) or (0,)


def check_updates():
    """(є_оновлення: bool | None, текст)."""
    req = urllib.request.Request(
        f"https://api.github.com/repos/{REPO}/releases/latest",
        headers={"Accept": "application/vnd.github+json",
                 "User-Agent": f"MacroPad/{__version__}"})
    try:
        with urllib.request.urlopen(req, timeout=6) as r:
            tag = (json.loads(r.read().decode("utf-8")).get("tag_name") or "")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return False, "Релізів ще немає — у вас найновіша версія"
        return None, f"Не вдалося перевірити: {e}"
    except (OSError, ValueError) as e:
        return None, f"Не вдалося перевірити: {e}"
    if tag and _ver(tag) > _ver(__version__):
        return True, f"Доступна версія {tag}"
    return False, f"У вас найновіша версія ({__version__})"
