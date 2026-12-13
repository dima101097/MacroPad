# -*- coding: utf-8 -*-
"""Байти Legacy-протоколу зафіксовано: зміна тут = зламаний запис у пад.
Запуск: py -3 -m unittest discover tests"""

import sys
import types
import unittest

sys.modules.setdefault("hid", types.ModuleType("hid"))  # пад не потрібен

from macropad_app import pad  # noqa: E402
from macropad_app.store import HwProfile  # noqa: E402


def r(rid, *data):
    """Очікуваний звіт: [report id] + дані, доповнені нулями до 65 байт."""
    return bytes([rid, *data]) + bytes(64 - len(data))


class LegacyBytes(unittest.TestCase):
    def test_key_ctrl_c_on_button1(self):
        self.assertEqual(pad.key_reports(0, 1, [(1, 6)]), [
            r(0, 1, 1, 1, 0, 1, 0), r(0, 1, 1, 1, 1, 1, 6), r(0, 170, 170)])

    def test_key_with_layer_prefix_rid2(self):
        self.assertEqual(pad.key_reports(2, 13, [(0, 29)]), [
            r(2, 161, 1), r(2, 13, 17, 1, 0, 0, 0), r(2, 13, 17, 1, 1, 0, 29),
            r(2, 170, 170)])

    def test_clear_button(self):
        self.assertEqual(pad.key_reports(0, 2, []), [
            r(0, 2, 1, 1, 0, 0, 0), r(0, 2, 1, 1, 1, 0, 0), r(0, 170, 170)])

    def test_media_mute_on_knob(self):
        self.assertEqual(pad.media_reports(0, 14, "mute"),
                         [r(0, 14, 2, 4, 0), r(0, 170, 170)])

    def test_mouse_scroll_with_ctrl(self):
        self.assertEqual(pad.mouse_reports(0, 3, "scroll_down", 1),
                         [r(0, 3, 3, 0, 0, 0, 255, 1), r(0, 170, 170)])

    def test_led(self):
        self.assertEqual(pad.led_reports(0, 2), [r(0, 176, 8, 2),
                                                 r(0, 170, 161)])


class ProfileLed(unittest.TestCase):
    def test_profile_without_led_keeps_lighting(self):
        p = HwProfile.from_dict({"bindings": {"1": {}}})
        self.assertIsNone(p.led)
        self.assertEqual(p.to_dict()["led"], {})

    def test_led_round_trip(self):
        p = HwProfile.from_dict({"led": {"1": {"mode": 1}}})
        self.assertEqual(HwProfile.from_dict(p.to_dict()).led, 1)


if __name__ == "__main__":
    unittest.main()
