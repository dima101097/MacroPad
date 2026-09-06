# -*- coding: utf-8 -*-
"""WinAPI: визначення програми активного вікна та перелік запущених вікон."""

import ctypes
from ctypes import wintypes

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


def exe_of_pid(pid: int) -> str:
    """Ім'я exe-файлу процесу (маленькими літерами) або ''."""
    h = kernel32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(1024)
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return buf.value.replace("/", "\\").rsplit("\\", 1)[-1].lower()
        return ""
    finally:
        kernel32.CloseHandle(h)


def foreground_pid_exe():
    """(pid, exe) активного вікна; (None, '') якщо визначити не вдалося."""
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None, ""
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return None, ""
    return pid.value, exe_of_pid(pid.value)


LANG_NAMES = {
    0x09: "Англійська", 0x22: "Українська", 0x19: "Російська",
    0x15: "Польська", 0x1F: "Турецька", 0x07: "Німецька",
    0x0C: "Французька", 0x0A: "Іспанська",
}


def current_layout():
    """(код мови, назва, чи латиниця) поточної розкладки активного вікна."""
    hwnd = user32.GetForegroundWindow()
    tid = user32.GetWindowThreadProcessId(hwnd, None) if hwnd else 0
    hkl = user32.GetKeyboardLayout(tid)
    lang_id = hkl & 0xFFFF
    primary = lang_id & 0x3FF
    name = LANG_NAMES.get(primary, f"код {primary:#x}")
    return primary, name, primary == 0x09


def list_window_apps():
    """[(exe, заголовок вікна)] для видимих вікон — щоб вибрати програму."""
    results = []
    seen = set()

    proc_t = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        n = user32.GetWindowTextLengthW(hwnd)
        if n == 0:
            return True
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        exe = exe_of_pid(pid.value) if pid.value else ""
        if exe and exe not in seen:
            seen.add(exe)
            results.append((exe, buf.value))
        return True

    user32.EnumWindows(proc_t(cb), 0)
    return sorted(results)
