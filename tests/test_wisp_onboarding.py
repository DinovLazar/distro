"""Checks for the first-run setup and automatic dark mode (Phase 7.06,
D-7.06-2, D-7.06-4).

- wisp-first-run opens the setup until it is done, and marks people who
  used Wisp before it existed as done instead.
- The autostart entry starts it in GNOME.
- autodark.js's time sums (darkhours.js) pick the right style, run with
  Node when it is there.
- The extension's settings have the auto-dark key and extension.js starts
  and stops AutoDark.

Run: python3 -m unittest discover -s tests
"""

import configparser
import importlib.machinery
import importlib.util
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIRST_RUN = ROOT / "system_files/usr/libexec/wisp/wisp-first-run"
AUTOSTART = ROOT / "system_files/etc/xdg/autostart/io.github.dinovlazar.WispFirstRun.desktop"
EXTENSION = ROOT / "system_files/usr/share/gnome-shell/extensions/wisp-spotlight@dinovlazar.github.io"
SCHEMA = ROOT / "system_files/usr/share/glib-2.0/schemas/org.gnome.shell.extensions.wisp-spotlight.gschema.xml"


def load_first_run(home: Path):
    os.environ["HOME"] = str(home)
    os.environ.pop("XDG_CONFIG_HOME", None)
    os.environ.pop("HERMES_HOME", None)
    loader = importlib.machinery.SourceFileLoader("wisp_first_run", str(FIRST_RUN))
    spec = importlib.util.spec_from_loader("wisp_first_run", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


class FirstRun(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.old_home = os.environ.get("HOME")
        self.fr = load_first_run(self.home)

    def tearDown(self):
        if self.old_home is not None:
            os.environ["HOME"] = self.old_home
        shutil.rmtree(self.home, ignore_errors=True)

    def test_new_person_gets_the_setup(self):
        self.assertEqual(self.fr.decide(None, False), "open")

    def test_unfinished_setup_opens_again(self):
        self.assertEqual(self.fr.decide({"setup_done": False}, True), "open")

    def test_finished_setup_does_nothing(self):
        self.assertEqual(self.fr.decide({"setup_done": True, "intro_done": False}, False), "nothing")

    def test_earlier_user_is_marked_done(self):
        self.assertEqual(self.fr.decide(None, True), "mark")

    def test_nothing_in_hermes_is_a_new_person(self):
        self.assertFalse(self.fr.used_before(self.home / ".hermes"))

    def test_saved_key_is_an_earlier_user(self):
        hermes = self.home / ".hermes"
        hermes.mkdir()
        (hermes / ".env").write_text("GATEWAY_ALLOW_ALL_USERS=false\nOPENAI_API_KEY=\n")
        self.assertFalse(self.fr.used_before(hermes))
        (hermes / ".env").write_text("ANTHROPIC_API_KEY='sk-ant-x'\n")
        self.assertTrue(self.fr.used_before(hermes))

    def test_chats_are_an_earlier_user(self):
        hermes = self.home / ".hermes"
        hermes.mkdir()
        con = sqlite3.connect(hermes / "state.db")
        con.execute("CREATE TABLE sessions (id TEXT)")
        con.commit()
        self.assertFalse(self.fr.used_before(hermes))
        con.execute("INSERT INTO sessions VALUES ('a')")
        con.commit()
        con.close()
        self.assertTrue(self.fr.used_before(hermes))

    def test_broken_database_is_not_an_error(self):
        hermes = self.home / ".hermes"
        hermes.mkdir()
        (hermes / "state.db").write_text("not a database")
        self.assertFalse(self.fr.used_before(hermes))

    def test_state_file_matches_the_app(self):
        self.fr.write_state({"setup_done": True, "intro_done": True, "intro_chat": None, "ai_skipped": False})
        data = json.loads((self.home / ".config/wisp/onboarding.json").read_text())
        # The same field names as Progress in onboarding.rs
        rust = (ROOT / "apps/wisp-chat/src-tauri/src/onboarding.rs").read_text()
        for field in data:
            self.assertIn(f"pub {field}:", rust)

    def test_runs_for_real_with_a_fake_app(self):
        fake = self.home / "fake-app"
        out = self.home / "ran"
        fake.write_text(f"#!/bin/sh\necho \"$@\" > {out}\n")
        fake.chmod(0o755)
        env = dict(os.environ, HOME=str(self.home), WISP_CHAT=str(fake))
        env.pop("XDG_CONFIG_HOME", None)
        if os.getuid() < 1000:
            self.skipTest("runs only for people's accounts (uid 1000 up)")
        subprocess.run([sys.executable, str(FIRST_RUN)], env=env, check=True, timeout=10)
        self.assertEqual(out.read_text().strip(), "--setup")


class Autostart(unittest.TestCase):
    def test_entry(self):
        cp = configparser.ConfigParser(interpolation=None)
        cp.optionxform = str
        cp.read(AUTOSTART)
        entry = cp["Desktop Entry"]
        self.assertEqual(entry["Type"], "Application")
        self.assertEqual(entry["Exec"], "/usr/libexec/wisp/wisp-first-run")
        self.assertEqual(entry["OnlyShowIn"], "GNOME;")
        self.assertTrue(os.access(FIRST_RUN, os.X_OK))


class AutoDarkSettings(unittest.TestCase):
    def test_schema_key(self):
        keys = {k.get("name"): k for k in ET.parse(SCHEMA).getroot().iter("key")}
        self.assertIn("auto-dark", keys)
        self.assertEqual(keys["auto-dark"].get("type"), "b")
        self.assertEqual(keys["auto-dark"].findtext("default").strip(), "false")

    def test_extension_starts_and_stops_it(self):
        text = (EXTENSION / "extension.js").read_text()
        self.assertIn("import {AutoDark} from './autodark.js';", text)
        self.assertIn("this._autoDark = new AutoDark();", text)
        disable = text[text.index("    disable() {"):]
        self.assertIn("this._autoDark?.destroy();", disable[:400])

    def test_app_sets_the_same_key(self):
        rust = (ROOT / "apps/wisp-chat/src-tauri/src/onboarding.rs").read_text()
        self.assertIn('"org.gnome.shell.extensions.wisp-spotlight", "auto-dark"', rust)


NODE_CHECK = r"""
import {isDarkHour, darkHours, schemeFor} from '%s';
const eq = (a, b, what) => { if (JSON.stringify(a) !== JSON.stringify(b)) { console.error(what, a, b); process.exit(1); } };
eq(isDarkHour(21, 20, 6), true, 'evening');
eq(isDarkHour(3, 20, 6), true, 'night');
eq(isDarkHour(6, 20, 6), false, 'sunrise');
eq(isDarkHour(12, 20, 6), false, 'noon');
eq(isDarkHour(13, 12, 14), true, 'same-day hours');
eq(isDarkHour(13, 5, 5), false, 'no hours');
eq(darkHours({automatic: true, sunset: 19.5, sunrise: 7.25, from: 20, to: 6}), [19.5, 7.25], 'sun');
eq(darkHours({automatic: true, sunset: 0, sunrise: 0, from: 20, to: 6}), [20, 6], 'no sun yet');
eq(darkHours({automatic: false, sunset: 19.5, sunrise: 7, from: 22, to: 5}), [22, 5], 'manual');
eq(darkHours({automatic: false, sunset: NaN, sunrise: NaN, from: NaN, to: NaN}), [20, 6], 'nothing');
eq(schemeFor(23, [20, 6]), 'prefer-dark', 'dark');
eq(schemeFor(9, [20, 6]), 'default', 'light');
"""


@unittest.skipUnless(shutil.which("node"), "needs Node")
class DarkHours(unittest.TestCase):
    def test_sums(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "check.mjs"
            script.write_text(NODE_CHECK % (EXTENSION / "darkhours.js").as_uri())
            run = subprocess.run(["node", str(script)], capture_output=True, text=True, timeout=30)
            self.assertEqual(run.returncode, 0, run.stderr)

    def test_no_gnome_imports(self):
        self.assertNotIn("gi://", (EXTENSION / "darkhours.js").read_text())


if __name__ == "__main__":
    unittest.main()
