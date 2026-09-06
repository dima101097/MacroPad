# -*- coding: utf-8 -*-
"""Дебаг-лог: журнал роботи програми та всіх помилок (macropad.log)."""

import logging
import os
import sys

from .model import base_dir

logger = logging.getLogger("macropad")
logger.setLevel(logging.DEBUG)
logger.propagate = False
logger.addHandler(logging.NullHandler())  # без хендлера — тиша

_file_handler = None
_old_excepthook = None


def log_path() -> str:
    return os.path.join(base_dir(), "macropad.log")


def is_enabled() -> bool:
    return _file_handler is not None


def enable():
    global _file_handler, _old_excepthook
    if _file_handler is not None:
        return
    # utf-8-sig: щоб Блокнот та інші редактори правильно показували кирилицю
    _file_handler = logging.FileHandler(log_path(), encoding="utf-8-sig")
    _file_handler.setFormatter(logging.Formatter(
        "%(asctime)s  %(levelname)-7s  %(message)s"))
    logger.addHandler(_file_handler)

    # неперехоплені помилки — теж у лог
    _old_excepthook = sys.excepthook

    def _hook(exc_type, exc, tb):
        logger.error("НЕПЕРЕХОПЛЕНА ПОМИЛКА",
                     exc_info=(exc_type, exc, tb))
        if _old_excepthook:
            _old_excepthook(exc_type, exc, tb)

    sys.excepthook = _hook
    logger.info("=== Дебаг-лог увімкнено ===")


def disable():
    global _file_handler, _old_excepthook
    if _file_handler is None:
        return
    logger.info("=== Дебаг-лог вимкнено ===")
    logger.removeHandler(_file_handler)
    _file_handler.close()
    _file_handler = None
    if _old_excepthook is not None:
        sys.excepthook = _old_excepthook
        _old_excepthook = None
