"""Tests for wisp-extensions-setup: new default desktop add-ons reach users
who already changed their list of add-ons (BLD-33).

Run: python3 -m unittest discover -s tests

The helper runs with a stand-in for gsettings that keeps its values in a
JSON file: with GSETTINGS_BACKEND=memory it answers with the image's
defaults, otherwise with the user's own value when there is one.
"""

import json
import os
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "system_files/usr/libexec/wisp/wisp-extensions-setup"
UNIT = ROOT / "system_files/usr/lib/systemd/user/wisp-extensions.service"

FAKE_GSETTINGS = r'''
import json, os, sys
path = os.environ["FAKE_GS_DB"]
with open(path) as f:
    db = json.load(f)
if db.get("broken"):
    sys.exit("gsettings: something went wrong")
cmd, schema, key = sys.argv[1:4]
if cmd == "get":
    if os.environ.get("GSETTINGS_BACKEND") == "memory":
        print(db["defaults"][key])
    else:
        print(db["user"].get(key, db["defaults"][key]))
elif cmd == "set":
    db["user"][key] = sys.argv[4]
    db["writes"].append([key, sys.argv[4]])
    with open(path, "w") as f:
        json.dump(db, f)
'''

SPOTLIGHT = "wisp-spotlight@dinovlazar.github.io"
BLUR = "blur-my-shell@aunetx"
BURN = "burn-my-windows@schneegans.github.com"
LAMP = "compiz-alike-magic-lamp-effect@hermes83.github.com"


def strv(names):
    return "[" + ", ".join(f"'{n}'" for n in names) + "]" if names else "@as []"


class ExtensionsSetup(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.fake = t / "fake_gsettings.py"
        self.fake.write_text(FAKE_GSETTINGS)
        self.db = t / "gs.json"
        self.extensions = t / "extensions"
        for uuid in (SPOTLIGHT, BLUR, BURN, LAMP):
            (self.extensions / uuid).mkdir(parents=True)
        self.state = t / "home/.config/wisp/extensions-seen.json"
        self.image([SPOTLIGHT, BLUR])

    def tearDown(self):
        self.tmp.cleanup()

    def image(self, defaults):
        """The image's default list (a new image may add to it)."""
        db = json.loads(self.db.read_text()) if self.db.exists() else {"user": {}, "writes": []}
        db["defaults"] = {"enabled-extensions": strv(defaults), "disabled-extensions": "@as []"}
        self.db.write_text(json.dumps(db))

    def user(self, key, names):
        db = json.loads(self.db.read_text())
        db["user"][key] = strv(names)
        self.db.write_text(json.dumps(db))

    def db_value(self, name):
        return json.loads(self.db.read_text())[name]

    def run_setup(self):
        gs = f"{shlex.quote(sys.executable)} -I {shlex.quote(str(self.fake))}"
        p = subprocess.run([sys.executable, "-I", str(HELPER), "--gsettings", gs,
                            "--extensions-dir", str(self.extensions), "--state", str(self.state)],
                           env=dict(os.environ, FAKE_GS_DB=str(self.db)), capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        return p

    def seen(self):
        return json.loads(self.state.read_text())

    def test_a_user_on_the_default_list_is_never_pinned(self):
        self.run_setup()
        self.assertEqual(self.db_value("writes"), [], "writing the list would pin it")
        self.assertEqual(self.seen(), {"version": 1, "seen": [SPOTLIGHT, BLUR]})
        # A new image's default reaches them by itself: still nothing written.
        self.image([SPOTLIGHT, BLUR, BURN])
        self.run_setup()
        self.assertEqual(self.db_value("writes"), [])
        self.assertEqual(self.seen()["seen"], [SPOTLIGHT, BLUR, BURN])

    def test_a_new_default_is_added_once_to_a_changed_list(self):
        self.user("enabled-extensions", [BLUR, "mine@example.com", SPOTLIGHT])
        self.run_setup()
        self.assertEqual(self.db_value("writes"), [])
        self.image([SPOTLIGHT, BLUR, BURN, LAMP])
        out = self.run_setup().stdout
        self.assertIn(BURN, out)
        # Added at the end, in the default's order, in gsettings's own format;
        # the user's own order and add-ons stay.
        self.assertEqual(self.db_value("writes"),
                         [["enabled-extensions", strv([BLUR, "mine@example.com", SPOTLIGHT, BURN, LAMP])]])
        self.assertEqual(self.seen()["seen"], [SPOTLIGHT, BLUR, BURN, LAMP])
        # The user takes one out again: it stays out.
        self.user("enabled-extensions", [BLUR, "mine@example.com", SPOTLIGHT, LAMP])
        self.run_setup()
        self.assertEqual(len(self.db_value("writes")), 1)

    def test_an_add_on_the_user_turned_off_is_not_added(self):
        # GNOME Shell's disableExtension puts it in disabled-extensions.
        self.user("enabled-extensions", [SPOTLIGHT])
        self.user("disabled-extensions", [BLUR])
        self.run_setup()
        self.assertEqual(self.db_value("writes"), [])
        self.assertEqual(self.seen()["seen"], [SPOTLIGHT, BLUR])

    def test_an_add_on_not_in_the_image_is_not_added_but_is_seen(self):
        self.user("enabled-extensions", [SPOTLIGHT])
        self.image([SPOTLIGHT, "gone@example.com", BURN])
        self.run_setup()
        self.assertEqual(self.db_value("writes"), [["enabled-extensions", strv([SPOTLIGHT, BURN])]])
        self.assertEqual(self.seen()["seen"], [SPOTLIGHT, "gone@example.com", BURN])

    def test_a_second_run_changes_nothing(self):
        self.user("enabled-extensions", [SPOTLIGHT])
        self.run_setup()
        writes, before = self.db_value("writes"), self.state.read_bytes()
        mtime = self.state.stat().st_mtime_ns
        self.run_setup()
        self.assertEqual(self.db_value("writes"), writes)
        self.assertEqual(self.state.read_bytes(), before)
        self.assertEqual(self.state.stat().st_mtime_ns, mtime, "not even rewritten")

    def test_a_seen_file_that_cant_be_read_counts_as_none_seen(self):
        self.state.parent.mkdir(parents=True)
        for broken in ("not json", '["a list"]', '{"seen": "not a list"}'):
            with self.subTest(broken=broken):
                self.state.write_text(broken)
                self.run_setup()
                self.assertEqual(self.seen()["seen"], [SPOTLIGHT, BLUR])
        self.assertEqual(self.db_value("writes"), [])

    def test_errors_are_reported_and_the_login_goes_on(self):
        db = json.loads(self.db.read_text())
        db["broken"] = True
        self.db.write_text(json.dumps(db))
        p = self.run_setup()
        self.assertIn("wisp-extensions-setup:", p.stderr)
        self.assertFalse(self.state.exists())

    def test_the_unit_runs_for_people_before_gnome_shell(self):
        unit = UNIT.read_text()
        for line in ("Before=graphical-session-pre.target", "ConditionUser=!@system", "Type=oneshot",
                     "ExecCondition=/usr/bin/test %U -ge 1000 -a %U -lt 60000",
                     "ExecStart=/usr/libexec/wisp/wisp-extensions-setup", "WantedBy=graphical-session-pre.target"):
            self.assertIn(line + "\n", unit)
        self.assertTrue(os.access(HELPER, os.X_OK))


if __name__ == "__main__":
    unittest.main()
