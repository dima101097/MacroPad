# -*- coding: utf-8 -*-
"""Пошук та підключення макро-клавіатури через USB HID (бібліотека hidapi)."""

import time

import hid

from . import protocol
from .debuglog import logger

VENDOR_ID = 0x1189

# (VendorId, ProductId, фрагмент шляху інтерфейсу, протокол)
# Об'єднаний список з config.txt та DeviceSample.cs оригінального MacroPad
KNOWN_DEVICES = [
    (0x1189, 34880, "mi_01", "extended"),
    (0x1189, 34960, "mi_01", "legacy"),
    (0x1189, 34864, "mi_00", "extended"),
    (0x1189, 34865, "mi_00", "extended"),
    (0x1189, 34866, "mi_00", "extended"),
    (0x1189, 34867, "mi_00", "extended"),
    (0x1189, 34832, "mi_00", "extended"),
    (0x1189, 34967, "mi_00", "extended"),
    (0x1189, 34932, "mi_00", "extended"),
]

WRITE_PAUSE = 0.03  # пауза між звітами, щоб не заливати контролер


class MacroPadDevice:
    """Одне підключення до клавіатури. Протокол запису — тільки в пристрій."""

    def __init__(self):
        self._dev = None
        self.vid = 0
        self.pid = 0
        self.protocol = None   # "legacy" | "extended"
        self.version = None    # report id: 0, 2 або 3

    # ------------------------------------------------------------- пошук --

    @property
    def is_connected(self):
        return self._dev is not None

    def disconnect(self):
        if self._dev is not None:
            try:
                self._dev.close()
            except Exception:
                pass
        self._dev = None
        self.version = None

    def connect(self):
        """Шукає клавіатуру. Спершу відомі пристрої, потім будь-який інтерфейс
        цього виробника, що приймає конфігураційні звіти. True при успіху."""
        self.disconnect()
        known_protocols = {(vid, pid): proto
                           for vid, pid, _f, proto in KNOWN_DEVICES}
        tried = set()

        # 1. Відомі пристрої: збіг за PID та фрагментом шляху інтерфейсу
        for vid, pid, frag, proto in KNOWN_DEVICES:
            for info in hid.enumerate(vid, pid):
                path = info.get("path") or b""
                if frag.encode() not in path.lower():
                    continue
                tried.add(path)
                if self._try_open(info, proto, require_probe=False):
                    return True

        # 2. Запасний пошук: будь-який інтерфейс VID 0x1189, що відповідає
        #    на пробний запис (для клавіатур, яких немає у списку)
        for info in hid.enumerate(VENDOR_ID):
            path = info.get("path") or b""
            if path in tried:
                continue
            proto = known_protocols.get(
                (info["vendor_id"], info["product_id"]), "extended")
            if self._try_open(info, proto, require_probe=True):
                return True
        return False

    def _try_open(self, info, proto, require_probe):
        dev = hid.device()
        try:
            dev.open_path(info.get("path"))
        except (OSError, IOError, ValueError):
            return False
        self._dev = dev
        if require_probe:
            # невідомий інтерфейс: приймаємо лише якщо він реально
            # відповідає на пробний запис (0 -> 2 -> 3)
            version = self._probe_version((0, 2, 3))
            if version is None:
                self._dev = None
                dev.close()
                return False
        else:
            # відомий пристрій: точнісінько як оригінальний софт —
            # пробуємо 0 та 2, інакше вважаємо версію 3 без запису
            version = self._probe_version((0, 2))
            if version is None:
                version = 3
        self.vid = info["vendor_id"]
        self.pid = info["product_id"]
        self.protocol = proto
        self.version = version
        logger.info("HID: підключено VID %04X PID %04X, протокол %s, "
                    "report id %s", self.vid, self.pid, proto, version)
        return True

    def _raw_write(self, report: bytes) -> bool:
        if self._dev is None:
            return False
        try:
            return self._dev.write(report) > 0
        except (OSError, IOError, ValueError):
            return False

    def _probe_version(self, versions):
        """Перший report id зі списку, який пристрій реально приймає, або None."""
        for v in versions:
            if self._raw_write(protocol.version_check_report(v)):
                return v
        return None

    def still_present(self) -> bool:
        """Чи пристрій усе ще присутній у системі (для виявлення відключення)."""
        if not self.is_connected:
            return False
        try:
            return bool(hid.enumerate(self.vid, self.pid))
        except Exception:
            return False

    # ------------------------------------------------------------- запис --

    def write_reports(self, reports) -> bool:
        """Пише список звітів послідовно. False — з'єднання втрачено/помилка."""
        for i, r in enumerate(reports):
            if not self._raw_write(r):
                logger.error("HID: помилка запису звіту %d/%d (rid %d)",
                             i + 1, len(reports), r[0])
                self.disconnect()
                return False
            logger.debug("HID: звіт %d/%d записано: %s…",
                         i + 1, len(reports), r[:16].hex())
            time.sleep(WRITE_PAUSE)
        return True

    def describe(self) -> str:
        if not self.is_connected:
            return "не підключено"
        proto = "Extended" if self.protocol == "extended" else "Legacy"
        return (f"VID {self.vid:04X} / PID {self.pid:04X}, "
                f"протокол {proto}, версія {self.version}")
