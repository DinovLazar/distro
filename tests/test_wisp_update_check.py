"""Tests for wisp-update-check: the "Wisp update ready" notice (D-1.02-3,
BLD-40) and the check after an update (D-1.02-4, GAP1-05).

Notifications go to a log file instead of the desktop, and gsettings,
gnome-extensions and systemctl are stand-ins that answer from a JSON file.

Run: python3 -m unittest discover -s tests
"""

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "system_files/usr/libexec/wisp/wisp-update-check"

SPOTLIGHT = "wisp-spotlight@dinovlazar.github.io"
BLUR = "blur-my-shell@aunetx"

# One stand-in for all three commands: it answers from $FAKE_STATE.
FAKE = """#!{python}
import json, os, sys
tool = os.path.basename(sys.argv[0])
args = sys.argv[1:]
state = json.load(open(os.environ["FAKE_STATE"]))
if tool == "gsettings":
    side = "defaults" if os.environ.get("GSETTINGS_BACKEND") == "memory" else "user"
    print(state["gsettings"][side].get(args[-1], "@as []"))
elif tool == "gnome-extensions":
    ext = state["extensions"].get(args[-1])
    if ext is None:
        sys.stderr.write("Extension \\u201c%s\\u201d doesn't exist\\n" % args[-1])
        sys.exit(2)
    print(args[-1])
    print("  Name: " + ext[0])
    print("  State: " + ext[1])
elif tool == "systemctl":
    print(state["systemctl"][args[1]])
"""


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat(timespec="seconds")


class Env(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.state = base / "state"
        self.runtime = base / "run"
        (self.runtime / "wisp").mkdir(parents=True)
        self.info = base / "image-info.json"
        self.log = base / "notify.log"
        self.status = base / "status.json"
        self.fake_state = base / "fake.json"
        self.bin = base / "bin"
        self.bin.mkdir()
        for tool in ("gsettings", "gnome-extensions", "systemctl"):
            path = self.bin / tool
            path.write_text(FAKE.format(python=sys.executable))
            path.chmod(0o755)
        self.boot = time.time() - 600
        self.fake = {
            "gsettings": {
                "defaults": {"enabled-extensions": f"['{SPOTLIGHT}', '{BLUR}']"},
                "user": {"enabled-extensions": f"['{SPOTLIGHT}', '{BLUR}', 'mine@example.com']",
                         "disabled-extensions": "@as []", "disable-user-extensions": "false"},
            },
            "extensions": {SPOTLIGHT: ["Wisp Spotlight", "ACTIVE"], BLUR: ["Blur my Shell", "ACTIVE"]},
            "systemctl": {"is-enabled": "enabled", "is-active": "active"},
        }
        self.set_build("2026-12-06")

    def set_build(self, date, **extra):
        self.info.write_text(json.dumps({"version": 1, "build_date": date, "commit": "0123456789abcdef",
                                         "base_digest": "sha256:" + "e" * 64, "hermes_version": "0.23.6",
                                         "hermes_revision": "f" * 40, **extra}))

    def set_engine(self, safety, checked_at=None):
        doc = {"version": 1, "checked_at": checked_at or iso(time.time()), "safety": safety, "problems": []}
        (self.runtime / "wisp/engine-status.json").write_text(json.dumps(doc))

    def run_check(self, *args):
        self.fake_state.write_text(json.dumps(self.fake))
        env = {**os.environ, "FAKE_STATE": str(self.fake_state)}
        r = subprocess.run([sys.executable, str(BIN), *args, "--state-dir", str(self.state),
                            "--notify-log", str(self.log), "--status-json", str(self.status),
                            "--image-info", str(self.info), "--runtime-dir", str(self.runtime),
                            "--wait", "0", "--boot-time", str(self.boot),
                            "--gsettings", str(self.bin / "gsettings"),
                            "--gnome-extensions", str(self.bin / "gnome-extensions"),
                            "--systemctl", str(self.bin / "systemctl")],
                           env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stderr, "")
        return r

    def notices(self):
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text().splitlines()]


class Ready(Env):
    def staged(self, checksum):
        deps = [{"checksum": "b" * 64, "booted": True, "staged": False}]
        if checksum:
            deps.insert(0, {"checksum": checksum, "booted": False, "staged": True})
        self.status.write_text(json.dumps({"deployments": deps}))

    def test_once_per_staged_update(self):
        self.staged("c" * 64)
        self.run_check("ready")
        self.run_check("ready")
        self.assertEqual(self.notices(), [{"summary": "Wisp update ready",
                                           "body": "It starts the next time you restart."}])
        self.staged("d" * 64)
        self.run_check("ready")
        self.assertEqual(len(self.notices()), 2)

    def test_again_after_going_back(self):
        self.staged("c" * 64)
        self.run_check("ready")
        self.state.mkdir(parents=True, exist_ok=True)
        (self.state / "went-back.json").write_text(json.dumps({"version": 1, "at": time.time()}))
        self.run_check("ready")  # the build gone back from, staged again
        self.run_check("ready")
        self.assertEqual(len(self.notices()), 2)

    def test_nothing_staged_says_nothing(self):
        self.staged(None)
        self.run_check("ready")
        self.assertEqual(self.notices(), [])

    def test_no_status_says_nothing(self):
        self.status.write_text("not json")
        self.run_check("ready")
        self.assertEqual(self.notices(), [])


class AfterUpdate(Env):
    def setUp(self):
        super().setUp()
        # This Wisp and the one before it, so there is one to go back to.
        self.deployments(previous=True)

    def deployments(self, previous):
        deps = [{"checksum": "b" * 64, "osname": "default", "booted": True, "staged": False}]
        if previous:
            deps.append({"checksum": "a" * 64, "osname": "default", "booted": False, "staged": False})
        self.status.write_text(json.dumps({"deployments": deps}))

    def last_build(self):
        return json.loads((self.state / "last-image.json").read_text())["build"]

    def body(self):
        notes = self.notices()
        self.assertEqual(len(notes), 1, notes)
        self.assertEqual(notes[0]["summary"], "Wisp needs a look")
        lines = notes[0]["body"].split("\n")
        self.assertEqual(lines[-1], "You can go back to the previous Wisp in Wisp > Settings.")
        return lines[:-1]

    def test_no_way_back_offered_without_a_previous_wisp(self):
        # A new install: Settings would say there is no previous Wisp yet.
        self.deployments(previous=False)
        self.set_engine("off")
        self.run_check("after-update")
        notes = self.notices()
        self.assertEqual(len(notes), 1, notes)
        self.assertEqual(notes[0]["body"], "Will’s safety rules are off.")

    def test_a_notice_not_shown_is_tried_again(self):
        self.set_engine("off")
        shown = self.log
        self.log = Path(self.tmp.name) / "no-such-folder/notify.log"  # the desktop isn't answering
        self.run_check("after-update")
        self.assertNotIn("build", json.loads((self.state / "last-image.json").read_text()),
                         "not recorded as checked")
        self.log = shown
        self.run_check("after-update")
        self.assertEqual(self.body(), ["Will’s safety rules are off."])
        self.assertEqual(self.last_build()["build_date"], "2026-12-06")

    def test_a_notice_is_tried_three_times_at_most(self):
        self.set_engine("off")
        self.log = Path(self.tmp.name) / "no-such-folder/notify.log"
        for _ in range(3):
            self.run_check("after-update")
        self.assertEqual(self.last_build()["build_date"], "2026-12-06", "no endless tries")

    def test_an_add_on_off_on_the_lock_screen_is_not_a_problem(self):
        self.set_engine("on")
        self.fake["extensions"][BLUR][1] = "INACTIVE"
        self.fake["extensions"][SPOTLIGHT][1] = "INITIALIZED"
        self.run_check("after-update")
        self.assertEqual(self.notices(), [])

    def test_all_well_says_nothing_and_remembers_the_build(self):
        self.set_engine("on")
        self.run_check("after-update")
        self.assertEqual(self.notices(), [])
        self.assertEqual(self.last_build()["build_date"], "2026-12-06")
        self.assertEqual(self.last_build()["commit"], "0123456789abcdef")

    def test_same_build_does_nothing(self):
        self.set_engine("on")
        self.run_check("after-update")
        self.set_engine("off")
        self.fake["extensions"][BLUR][1] = "ERROR"
        self.run_check("after-update")
        self.assertEqual(self.notices(), [], "checked once per build")

    def test_safety_off(self):
        self.set_engine("off")
        self.run_check("after-update")
        self.assertEqual(self.body(), ["Will’s safety rules are off."])
        self.assertEqual(self.last_build()["build_date"], "2026-12-06")

    def test_safety_unknown_after_the_wait(self):
        self.set_engine("unknown")
        self.run_check("after-update")
        self.assertEqual(self.body(), ["Wisp couldn’t check Will’s safety rules."])

    def test_a_status_from_before_this_boot_counts_as_unknown(self):
        self.set_engine("on", checked_at=iso(self.boot - 3600))
        self.run_check("after-update")
        self.assertEqual(self.body(), ["Wisp couldn’t check Will’s safety rules."])

    def test_engine_not_running(self):
        self.set_engine("on")
        self.fake["systemctl"]["is-active"] = "failed"
        self.run_check("after-update")
        self.assertEqual(self.body(), ["Will’s engine isn’t running."])

    def test_extension_in_error(self):
        self.set_engine("on")
        self.fake["extensions"][BLUR][1] = "ERROR"
        self.run_check("after-update")
        self.assertEqual(self.body(), ["A desktop add-on didn’t start: Blur my Shell."])

    def test_extensions_the_user_turned_off_are_not_checked(self):
        self.set_engine("on")
        self.fake["extensions"][BLUR][1] = "INACTIVE"
        self.fake["gsettings"]["user"]["disabled-extensions"] = f"['{BLUR}']"
        self.run_check("after-update")
        self.assertEqual(self.notices(), [])

    def test_a_missing_default_extension(self):
        self.set_engine("on")
        del self.fake["extensions"][SPOTLIGHT]
        self.fake["extensions"][BLUR][1] = "OUT OF DATE"
        self.run_check("after-update")
        self.assertEqual(self.body(), [f"Some desktop add-ons didn’t start: {SPOTLIGHT}, Blur my Shell."])

    def test_a_masked_engine_is_not_checked(self):
        self.fake["systemctl"]["is-enabled"] = "masked"
        self.fake["systemctl"]["is-active"] = "inactive"
        self.run_check("after-update")  # no engine status at all
        self.assertEqual(self.notices(), [])

    def write_change(self, **extra):
        self.state.mkdir(parents=True, exist_ok=True)
        change = {"version": 1, "from": {"hermes_version": "0.24.0"}, "to": {"hermes_version": "0.23.6"},
                  "direction": "down", "snapshot": "20261206-120000-wisp", "state": "done", "noticed": False,
                  **extra}
        (self.state / "engine-change.json").write_text(json.dumps(change))

    def change(self):
        return json.loads((self.state / "engine-change.json").read_text())

    def test_an_older_engine_is_said_once(self):
        self.set_engine("on")
        self.write_change()
        self.run_check("after-update")
        self.assertEqual(self.body(), ["Will’s engine is older than before. A copy of his settings was saved first."])
        self.assertTrue(self.change()["noticed"])
        self.assertEqual(self.change()["snapshot"], "20261206-120000-wisp", "the rest is kept")
        self.set_build("2026-12-07")
        self.run_check("after-update")
        self.assertEqual(len(self.notices()), 1)

    def test_not_after_going_back_from_settings(self):
        self.set_engine("on")
        self.write_change()
        (self.state / "went-back.json").write_text(json.dumps({"version": 1, "at": int(time.time()) - 600}))
        self.run_check("after-update")
        self.assertEqual(self.notices(), [])
        self.assertTrue(self.change()["noticed"])

    def test_going_back_long_ago_does_not_count(self):
        self.set_engine("on")
        self.write_change(snapshot=None)
        old = datetime.now(timezone.utc) - timedelta(days=3)
        (self.state / "went-back.json").write_text(json.dumps({"version": 1, "at": old.isoformat()}))
        self.run_check("after-update")
        self.assertEqual(self.body(), ["Will’s engine is older than before."])

    def test_an_upgrade_is_not_a_problem(self):
        self.set_engine("on")
        self.write_change(direction="up")
        self.run_check("after-update")
        self.assertEqual(self.notices(), [])
        self.assertFalse(self.change()["noticed"])

    def test_a_failed_settings_migration_is_said_once(self):
        self.set_engine("on")
        self.write_change(direction="up", settings_failed=True,
                          missing_keys=["memory.memory_enabled", "memory.user_profile_enabled", "curator.enabled"])
        self.run_check("after-update")
        self.assertEqual(self.body(), ["Will’s settings couldn’t be updated for his engine.",
                                       "Wisp couldn’t keep these off with Will’s engine: memory, tidying his skills."])
        self.assertTrue(self.change()["noticed"])
        self.set_build("2026-12-07")
        self.run_check("after-update")
        self.assertEqual(len(self.notices()), 1)

    def test_a_first_start_says_nothing(self):
        self.set_engine("on")
        self.write_change(direction="unknown", snapshot=None, first_start=True)
        self.run_check("after-update")
        self.assertEqual(self.notices(), [])

    def test_no_image_info_does_nothing(self):
        self.info.unlink()
        self.set_engine("off")
        self.run_check("after-update")
        self.assertEqual(self.notices(), [])
        self.assertFalse((self.state / "last-image.json").exists())


if __name__ == "__main__":
    unittest.main()
