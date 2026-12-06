"""Tests for the wisp-desktop Hermes plugin (Phase 2.06), with the D-Bus side faked.

Run: python3 -m unittest discover -s tests
"""

import importlib.util
import json
import sys
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1] / "system_files/usr/share/wisp/hermes-plugins/wisp-desktop"
spec = importlib.util.spec_from_file_location("wisp_desktop", PLUGIN / "__init__.py")
wd = importlib.util.module_from_spec(spec)
sys.modules["wisp_desktop"] = wd
spec.loader.exec_module(wd)


class Desktop(unittest.TestCase):
    def setUp(self):
        self.calls = []

        def fake_call(method, signature="", *args):
            self.calls.append((method, signature, args))
            if method == "Windows":
                return json.dumps({"ok": True, "windows": [{"id": 7, "x": 200, "y": 100, "width": 800, "height": 600}]})
            if method == "Activate":
                return True
            return json.dumps({"ok": True})

        self._real = wd._call
        wd._call = fake_call
        with wd._lock:
            wd._scale["s"] = 2.0  # a 2560-wide screen seen as a 1280-wide screenshot

    def tearDown(self):
        wd._call = self._real
        with wd._lock:
            wd._scale.pop("s", None)

    def run_action(self, **args):
        return json.loads(wd.desktop(args, session_id="s"))

    def test_clicks_are_scaled_to_the_screen(self):
        self.assertTrue(self.run_action(action="click", x=100, y=50)["ok"])
        self.assertEqual(self.calls[-1], ("Click", "iiuu", (200, 100, 1, 1)))
        self.run_action(action="double_click", x=10, y=10)
        self.assertEqual(self.calls[-1], ("Click", "iiuu", (20, 20, 1, 2)))
        self.run_action(action="right_click", x=10, y=10)
        self.assertEqual(self.calls[-1][2][2], 3)
        self.run_action(action="drag", x=1, y=2, to_x=3, to_y=4)
        self.assertEqual(self.calls[-1], ("Drag", "iiii", (2, 4, 6, 8)))

    def test_scroll_defaults_down(self):
        self.run_action(action="scroll", x=5, y=5)
        self.assertEqual(self.calls[-1], ("Scroll", "iiii", (10, 10, 0, 3)))

    def test_windows_come_back_in_screenshot_pixels(self):
        win = self.run_action(action="windows")["windows"][0]
        self.assertEqual((win["x"], win["y"], win["width"], win["height"]), (100, 50, 400, 300))

    def test_type_key_and_focus(self):
        self.run_action(action="type", text="héllo")
        self.assertEqual(self.calls[-1], ("Type", "s", ("héllo",)))
        self.run_action(action="key", keys="ctrl+s")
        self.assertEqual(self.calls[-1], ("Key", "s", ("ctrl+s",)))
        self.assertTrue(self.run_action(action="focus_window", window_id=7)["ok"])

    def test_missing_values_and_unknown_actions(self):
        self.assertIn("Missing", self.run_action(action="click", x=1)["error"])
        self.assertIn("Unknown action", self.run_action(action="explode")["error"])
        self.assertEqual(self.calls, [])

    def test_note_once_per_chat(self):
        self.assertIn("desktop tool", wd._on_pre_llm_call(session_id="n1")["context"])
        self.assertIsNone(wd._on_pre_llm_call(session_id="n1"))


if __name__ == "__main__":
    unittest.main()
