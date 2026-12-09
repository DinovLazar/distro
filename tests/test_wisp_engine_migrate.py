"""Tests for wisp-engine-migrate (a snapshot and Hermes's settings migration
when the Hermes in the image changes, GAP1-01, GAP1-02), for the stamp and
numbered default steps in wisp-engine-setup (GAP1-V02, GAP1-06), and for
wisp-engine-check's commit.

Everything runs with a temporary home and a stand-in for Hermes's Python
that only writes down how it was called: for a snapshot it makes the
snapshot's folder and prints its id, for the migration it adds a
_config_version line, and default step 2 (phone-default) runs its code with
a small YAML reader (test_wisp_engine_setup.RUN_PHONE_CODE). PhoneDefaultYaml
runs that code with ruamel.yaml, as Hermes does, where this Python has it.

Run: python3 -m unittest discover -s tests
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_wisp_engine_setup as engine_setup  # noqa: E402  (Env and FAKE_HERMES; its tests stay there)

ROOT = Path(__file__).resolve().parents[1]
LIBEXEC = ROOT / "system_files/usr/libexec/wisp"
MIGRATE = LIBEXEC / "wisp-engine-migrate"
SETUP = LIBEXEC / "wisp-engine-setup"
CHECK = LIBEXEC / "wisp-engine-check"

OLD_REV = "a6d60eda2aa6d0bf59189a79647ca8e35600a141"
NEW_REV = "0123456789abcdef0123456789abcdef01234567"

FAKE_PYTHON = """
import json, os, sys
from pathlib import Path
args = sys.argv[1:]
home = Path(os.environ["HOME"])
hermes_home = Path(os.environ.get("HERMES_HOME") or home / ".hermes")
with open(home / "python-calls.jsonl", "a") as f:
    f.write(json.dumps(args) + "\\n")
if "-c" in args:
    i = args.index("-c")
    code, rest = args[i + 1], args[i + 2:]
    if "unauthorized_dm_behavior" in code:  # default step 2
        run_phone_code(code, rest)
    elif "create_quick_snapshot" in code:
        if (home / "snapshot-fails").exists():
            sys.exit(1)
        snap = "20261207-120000-" + rest[0]
        (hermes_home / "state-snapshots" / snap).mkdir(parents=True)
        print("  a note from the engine")
        print(snap)
    elif "DEFAULT_CONFIG" in code and (home / "missing-keys").exists():
        print((home / "missing-keys").read_text())
    sys.exit(0)
if "-" in args:  # Wisp's computer-use rules, as a script on stdin
    sys.stdin.read()
    sys.exit(1 if (home / "cua-fails").exists() else 0)
if (home / "migrate-fails").exists():
    sys.exit(3)
config = hermes_home / "config.yaml"
text = config.read_text()
if "_config_version" not in text:
    config.write_text(text + "_config_version: 99\\n")
"""


def write_fake_python(path: Path) -> None:
    path.write_text(engine_setup.fake_python(FAKE_PYTHON))
    path.chmod(0o755)


def python_calls(home: Path) -> list:
    log = home / "python-calls.jsonl"
    return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []


def snapshot_calls(home: Path) -> list:
    return [c for c in python_calls(home) if "-c" in c and "create_quick_snapshot" in c[c.index("-c") + 1]]


def migrate_calls(home: Path) -> list:
    return [c for c in python_calls(home) if "-c" not in c and "-" not in c]


def stdin_calls(home: Path) -> list:
    return [c for c in python_calls(home) if "-" in c]


# Wisp's default step 3 (Phase 6.03, D-6.03-4): memory and learning on, once.
STEP3_CALLS = ["config set memory.memory_enabled true", "config set memory.user_profile_enabled true",
               "config set skills.creation_nudge_interval 10", "config set curator.enabled true"]

class Migrate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.home = base / "home"
        self.hermes_home = self.home / ".hermes"
        self.hermes_home.mkdir(parents=True)
        self.state = self.home / ".local/state/wisp"
        self.python = base / "python"
        write_fake_python(self.python)
        self.script = base / "docker_config_migrate.py"
        self.script.write_text("# stand-in\n")
        self.prov = base / "image-provenance.json"
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("HERMES_", "_HERMES"))}
        self.env["HOME"] = str(self.home)

    def provenance(self, version, revision=NEW_REV):
        self.prov.write_text(json.dumps({"schema": 1, "deployment_kind": "image", "manager": "bootc",
                                         "image": "ghcr.io/dinovlazar/distro", "version": version,
                                         "revision": revision}))

    def stamp_as(self, version, revision=OLD_REV, **extra):
        (self.hermes_home / ".wisp-engine-stamp.json").write_text(json.dumps(
            {"version": 1, "hermes_version": version, "hermes_revision": revision, **extra}))

    def existing_account(self):
        (self.hermes_home / "state.db").write_bytes(b"SQLite format 3\x00")
        (self.hermes_home / "config.yaml").write_text("approvals:\n  mode: manual\n")

    def run_migrate(self, command, *extra):
        r = subprocess.run([sys.executable, str(MIGRATE), command, "--home", str(self.home),
                            "--hermes-home", str(self.hermes_home), "--provenance", str(self.prov),
                            "--hermes-python", str(self.python), "--migrate-script", str(self.script),
                            "--state-dir", str(self.state), *extra],
                           env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r

    def change(self):
        path = self.state / "engine-change.json"
        return json.loads(path.read_text()) if path.exists() else None

    def stamp(self):
        path = self.hermes_home / ".wisp-engine-stamp.json"
        return json.loads(path.read_text()) if path.exists() else None

    def test_a_new_account_is_recorded_without_a_snapshot(self):
        self.provenance("0.23.6")
        (self.hermes_home / "config.yaml").write_text("_config_version: 56\n")
        self.run_migrate("prepare")
        self.assertEqual(snapshot_calls(self.home), [])
        c = self.change()
        self.assertEqual((c["state"], c["from"], c["direction"], c["snapshot"], c["noticed"], c["first_start"]),
                         ("pending", None, "unknown", None, False, True))
        self.assertEqual(c["to"], {"hermes_version": "0.23.6", "hermes_revision": NEW_REV})
        self.assertIsNone(self.stamp())
        self.run_migrate("commit")
        s = self.stamp()
        self.assertEqual((s["version"], s["hermes_version"], s["hermes_revision"]), (1, "0.23.6", NEW_REV))
        self.assertRegex(s["stamped_at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+00:00$")
        self.assertEqual(self.change()["state"], "done")
        # From now on a start with the same Hermes does nothing at all.
        calls = python_calls(self.home)
        self.run_migrate("prepare")
        self.assertEqual(python_calls(self.home), calls)
        self.assertEqual(self.change()["state"], "done")

    def test_the_same_hermes_does_nothing(self):
        self.provenance("0.23.6", OLD_REV)
        self.existing_account()
        self.stamp_as("0.23.6", OLD_REV)
        r = self.run_migrate("prepare")
        self.assertEqual(python_calls(self.home), [])
        self.assertIsNone(self.change())
        self.assertEqual((r.stdout, r.stderr), ("", ""))

    def test_an_update_takes_one_snapshot_and_migrates(self):
        self.provenance("0.24.0")
        self.existing_account()
        self.stamp_as("0.23.6", wisp_defaults=1)
        r = self.run_migrate("prepare")
        snaps = snapshot_calls(self.home)
        self.assertEqual(len(snaps), 1)
        self.assertEqual(snaps[0][-1], "wisp-v0.23.6-to-v0.24.0")
        self.assertEqual(snaps[0][:2], ["-I", "-B"])
        snap = "20261207-120000-wisp-v0.23.6-to-v0.24.0"
        self.assertTrue((self.hermes_home / "state-snapshots" / snap).is_dir())
        self.assertIn("a note from the engine", r.stdout)
        self.assertEqual(migrate_calls(self.home), [["-I", "-B", str(self.script)]])
        self.assertIn("_config_version: 99", (self.hermes_home / "config.yaml").read_text())
        c = self.change()
        self.assertEqual((c["direction"], c["snapshot"], c["state"], c["noticed"]), ("up", snap, "pending", False))
        self.assertEqual(c["from"], {"hermes_version": "0.23.6", "hermes_revision": OLD_REV})
        self.assertEqual(c["to"], {"hermes_version": "0.24.0", "hermes_revision": NEW_REV})
        self.assertNotIn("first_start", c)
        # No stamp for the new Hermes until it has answered.
        self.assertEqual(self.stamp()["hermes_version"], "0.23.6")
        self.run_migrate("commit")
        s = self.stamp()
        self.assertEqual((s["hermes_version"], s["hermes_revision"], s["wisp_defaults"]), ("0.24.0", NEW_REV, 1))
        self.assertEqual(self.change()["state"], "done")

    def test_going_back_takes_a_snapshot_and_still_starts(self):
        self.provenance("0.23.6", OLD_REV)
        self.existing_account()
        self.stamp_as("0.24.0", NEW_REV)
        self.run_migrate("prepare")
        snaps = snapshot_calls(self.home)
        self.assertEqual([c[-1] for c in snaps], ["wisp-v0.24.0-to-v0.23.6"])
        c = self.change()
        self.assertEqual((c["direction"], c["state"]), ("down", "pending"))
        self.assertTrue(c["snapshot"])
        # The older Hermes's migration runs too; on a newer config it does nothing (Hermes's rule).
        self.assertEqual(len(migrate_calls(self.home)), 1)

    def test_another_build_of_the_same_release(self):
        self.provenance("0.23.6", NEW_REV)
        self.existing_account()
        self.stamp_as("0.23.6", OLD_REV)
        self.run_migrate("prepare")
        self.assertEqual([c[-1] for c in snapshot_calls(self.home)], ["wisp-v0.23.6-a6d60ed-to-v0.23.6-0123456"])
        self.assertEqual(self.change()["direction"], "revision")

    def test_a_crash_loop_keeps_one_snapshot(self):
        self.provenance("0.24.0")
        self.existing_account()
        self.stamp_as("0.23.6")
        self.run_migrate("prepare")
        first = self.change()
        # wisp-update-check has told the user in the meantime.
        (self.state / "engine-change.json").write_text(json.dumps({**first, "noticed": True}))
        self.run_migrate("prepare")
        self.assertEqual(len(snapshot_calls(self.home)), 1)
        again = self.change()
        self.assertEqual((again["snapshot"], again["at"], again["noticed"]), (first["snapshot"], first["at"], True))

    def test_an_install_from_before_the_guard_gets_a_snapshot(self):
        self.provenance("0.23.6")
        self.existing_account()
        self.run_migrate("prepare")
        self.assertEqual([c[-1] for c in snapshot_calls(self.home)], ["wisp-unknown-to-v0.23.6"])
        c = self.change()
        self.assertEqual((c["from"], c["direction"], c["state"]), (None, "unknown", "pending"))
        self.assertTrue(c["snapshot"])
        self.assertNotIn("first_start", c)
        self.assertEqual(len(migrate_calls(self.home)), 1)

    def test_a_new_accounts_retry_takes_no_snapshot(self):
        # The first start made state.db and then failed: still a new account.
        self.provenance("0.23.6")
        self.run_migrate("prepare")
        (self.hermes_home / "state.db").write_bytes(b"SQLite format 3\x00")
        self.run_migrate("defaults", "--set", "1")  # wisp-engine-setup's step record
        self.run_migrate("prepare")
        self.assertEqual(snapshot_calls(self.home), [])
        self.assertTrue(self.change()["first_start"])

    def test_no_provenance_changes_nothing(self):
        self.existing_account()
        r = self.run_migrate("prepare")
        self.assertIn("cannot read", r.stderr)
        self.run_migrate("commit")
        self.assertEqual(python_calls(self.home), [])
        self.assertFalse(self.state.exists())
        self.assertIsNone(self.stamp())

    def test_a_failed_snapshot_goes_on_and_is_tried_again(self):
        self.provenance("0.24.0")
        self.existing_account()
        self.stamp_as("0.23.6")
        (self.home / "snapshot-fails").write_text("")
        r = self.run_migrate("prepare")
        self.assertIn("the snapshot failed", r.stderr)
        c = self.change()
        self.assertEqual((c["snapshot"], c["state"], c["direction"]), (None, "pending", "up"))
        self.assertEqual(len(migrate_calls(self.home)), 1)
        (self.home / "snapshot-fails").unlink()
        self.run_migrate("prepare")
        self.assertEqual(len(snapshot_calls(self.home)), 2)
        self.assertTrue(self.change()["snapshot"])

    def test_no_python_records_the_change_without_a_snapshot(self):
        self.provenance("0.24.0")
        self.existing_account()
        self.stamp_as("0.23.6")
        self.python.unlink()
        r = self.run_migrate("prepare")
        self.assertIn("no snapshot or settings migration", r.stderr)
        self.assertEqual((self.change()["snapshot"], self.change()["state"]), (None, "pending"))

    def test_a_missing_wisp_key_is_logged(self):
        self.provenance("0.24.0")
        self.existing_account()
        self.stamp_as("0.23.6")
        (self.home / "missing-keys").write_text("curator.enabled\nnot.wisps\n")
        r = self.run_migrate("prepare")
        self.assertIn("wisp: Will's engine no longer has curator.enabled; Wisp's default for it is not applied",
                      r.stderr)
        self.assertNotIn("not.wisps", r.stderr)
        # ...and recorded, so wisp-update-check tells the user (GAP1-02).
        self.assertEqual(self.change()["missing_keys"], ["curator.enabled"])
        self.assertNotIn("settings_failed", self.change())

    def test_a_failed_migration_is_recorded_until_a_retry_works(self):
        self.provenance("0.24.0")
        self.existing_account()
        self.stamp_as("0.23.6")
        (self.home / "migrate-fails").write_text("")
        r = self.run_migrate("prepare")
        self.assertIn("the settings migration failed (exit 3)", r.stderr)
        self.assertIs(self.change()["settings_failed"], True)
        self.assertIs(self.change()["noticed"], False)
        # The engine's start is retried and the migration works this time.
        (self.home / "migrate-fails").unlink()
        self.run_migrate("prepare")
        self.assertNotIn("settings_failed", self.change())
        self.assertEqual(len(snapshot_calls(self.home)), 1, "still one snapshot")

    def test_odd_versions_make_a_safe_label(self):
        self.provenance("0.24.0+local/build 2")
        self.existing_account()
        self.stamp_as("0.23.6")
        self.run_migrate("prepare")
        label = snapshot_calls(self.home)[0][-1]
        self.assertRegex(label, r"^[A-Za-z0-9._-]+$")
        self.assertEqual(self.change()["direction"], "unknown")

    def test_commit_with_nothing_pending_does_nothing(self):
        self.provenance("0.24.0")
        self.run_migrate("commit")
        self.assertIsNone(self.stamp())
        # A change for another Hermes (the user went back before it answered).
        self.state.mkdir(parents=True)
        other = {"version": 1, "from": None, "to": {"hermes_version": "0.25.0", "hermes_revision": NEW_REV},
                 "direction": "unknown", "snapshot": None, "at": "2026-12-07T00:00:00+00:00", "state": "pending",
                 "noticed": False}
        (self.state / "engine-change.json").write_text(json.dumps(other))
        self.run_migrate("commit")
        self.assertIsNone(self.stamp())
        self.assertEqual(self.change(), other)

    def test_default_steps_are_recorded_in_the_stamp(self):
        self.assertEqual(self.run_migrate("defaults").stdout, "0\n")
        self.run_migrate("defaults", "--set", "1")
        self.assertEqual(self.stamp(), {"version": 1, "wisp_defaults": 1})
        self.assertEqual(self.run_migrate("defaults").stdout, "1\n")
        # A broken stamp reads as none done.
        (self.hermes_home / ".wisp-engine-stamp.json").write_text("{not json")
        self.assertEqual(self.run_migrate("defaults").stdout, "0\n")


STRANGERS = ("# Strangers who message Will on a phone app get no answer and no pairing\n"
             "# code: only the people on the app's allow list can talk to him.\n"
             "unauthorized_dm_behavior: ignore\n")

# config.yaml without the key -> config.yaml after default step 2.
ADDED = (
    ("approvals:\n  mode: manual\n", "approvals:\n  mode: manual\n\n" + STRANGERS),
    ("approvals:\r\n  mode: manual\r\n", "approvals:\r\n  mode: manual\r\n\r\n" + STRANGERS.replace("\n", "\r\n")),
    ("approvals:\n  mode: manual", "approvals:\n  mode: manual\n\n" + STRANGERS),
    ("", STRANGERS),
    ("# only a comment\n", "# only a comment\n\n" + STRANGERS),
    ("﻿approvals:\n  mode: manual\n", "﻿approvals:\n  mode: manual\n\n" + STRANGERS),
    ("platforms:\n  telegram:\n    unauthorized_dm_behavior: pair\n",
     "platforms:\n  telegram:\n    unauthorized_dm_behavior: pair\n\n" + STRANGERS),
)


def ruamel_available() -> bool:
    """Whether this Python reads YAML as Hermes's does (the step runs it with -I)."""
    return subprocess.run([sys.executable, "-I", "-c", "import ruamel.yaml"], capture_output=True).returncode == 0


class PhoneDefault(unittest.TestCase):
    """wisp-engine-migrate phone-default, wisp-engine-setup's default step 2
    (D-4.04-8, SEC-15), with the stand-in's small YAML reader."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.home = base / "home"
        self.hermes_home = self.home / ".hermes"
        self.hermes_home.mkdir(parents=True)
        self.config = self.hermes_home / "config.yaml"
        self.python = self.engine_python(base)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("HERMES_", "_HERMES"))}
        self.env["HOME"] = str(self.home)

    def engine_python(self, base: Path) -> Path:
        python = base / "python"
        write_fake_python(python)
        return python

    def phone(self, text=None, python=None):
        if text is not None:
            self.config.write_bytes(text.encode("utf-8"))
        return subprocess.run([sys.executable, str(MIGRATE), "phone-default", "--home", str(self.home),
                               "--hermes-home", str(self.hermes_home), "--hermes-python",
                               str(python or self.python)], env=self.env, capture_output=True, text=True, timeout=60)

    def assert_left_alone(self, text, code):
        r = self.phone(text)
        self.assertEqual(r.returncode, code, r.stderr)
        self.assertEqual(self.config.read_bytes(), text.encode("utf-8"))
        self.assertEqual(sorted(p.name for p in self.hermes_home.iterdir()), ["config.yaml"], "no temp file left")
        return r

    def test_a_missing_key_is_added_once(self):
        for text, after in ADDED:
            with self.subTest(text=text):
                self.config.write_bytes(text.encode("utf-8"))
                self.config.chmod(0o640)
                r = self.phone()
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertIn("strangers who message Will on phone apps now get no answer", r.stdout)
                self.assertEqual(self.config.read_bytes(), after.encode("utf-8"))
                self.assertEqual(self.config.stat().st_mode & 0o777, 0o640)
                self.assertEqual(sorted(p.name for p in self.hermes_home.iterdir()), ["config.yaml"])
                # The next run finds it and leaves the file alone.
                r = self.assert_left_alone(after, 0)
                self.assertEqual(r.stdout, "")

    def test_a_choice_already_there_is_left_alone(self):
        for text in ("approvals:\n  mode: manual\nunauthorized_dm_behavior: pair\n",
                     "gateway:\n  unauthorized_dm_behavior: decline\n",
                     "unauthorized_dm_behavior:\n"):
            with self.subTest(text=text):
                self.assert_left_alone(text, 0)

    def test_an_unreadable_config_is_left_as_it_is(self):
        # A key twice: Hermes can't read it, and a line more would not help.
        r = self.assert_left_alone("model: first\nmodel: second\n", 1)
        self.assertIn("config.yaml cannot be read", r.stderr)
        self.assertIn("nothing was written", r.stderr)
        self.assertIn("strangers on phone apps are not ignored yet", r.stderr)

    def test_a_linked_config_stays_a_link(self):
        real = Path(self.tmp.name) / "dotfiles/config.yaml"
        real.parent.mkdir()
        real.write_text("approvals:\n  mode: manual\n")
        self.config.symlink_to(real)
        r = self.phone()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(self.config.is_symlink())
        self.assertEqual(real.read_text(), "approvals:\n  mode: manual\n\n" + STRANGERS)

    def test_no_engine_python_or_no_answer_writes_nothing(self):
        silent = Path(self.tmp.name) / "silent-python"
        silent.write_text("#!/bin/sh\nexit 0\n")
        silent.chmod(0o755)
        for python, said in ((Path(self.tmp.name) / "missing", "has no Python at"), (silent, "exit 0")):
            with self.subTest(python=python.name):
                self.config.write_text("approvals:\n  mode: manual\n")
                r = self.phone(python=python)
                self.assertEqual(r.returncode, 1, r.stderr)
                self.assertIn(said, r.stderr)
                self.assertEqual(self.config.read_text(), "approvals:\n  mode: manual\n")


@unittest.skipUnless(ruamel_available(), "needs ruamel.yaml (Wisp runs it with Hermes's Python)")
class PhoneDefaultYaml(PhoneDefault):
    """The same, and every spelling of the key, with a real YAML reader:
    ruamel.yaml, which Hermes's own reader (hermes_yaml) is built on."""

    def engine_python(self, base: Path) -> Path:
        return Path(sys.executable)

    def test_every_spelling_of_the_key_is_a_choice(self):
        for text in ('"unauthorized_dm_behavior": pair\n',
                     "'unauthorized_dm_behavior': pair\n",
                     "unauthorized_dm_behavior : pair\n",
                     "approvals:\n  mode: manual\ngateway:\n  unauthorized_dm_behavior: pair\n",
                     "gateway: {unauthorized_dm_behavior: pair}\n",
                     "gateway: {unauthorized_dm_behavior: pair}\r\nmodel: x\r\n"):
            with self.subTest(text=text):
                self.assert_left_alone(text, 0)

    def test_what_hermes_cannot_read_is_left_alone(self):
        for text in ("gateway:\n  a: 1\n  a: 2\n", "- approvals\n", "approvals: 1\n---\nmodel: 2\n",
                     "approvals: [manual\n", "just words\n"):
            with self.subTest(text=text):
                r = self.assert_left_alone(text, 1)
                self.assertIn("config.yaml cannot be read", r.stderr)

    def test_a_flow_style_top_level_is_not_spoiled(self):
        # The key can't be added after it, so nothing is.
        r = self.assert_left_alone("{approvals: {mode: manual}}\n", 1)
        self.assertIn("would change how it reads", r.stderr)

    def test_what_is_added_reads_as_ignore(self):
        from ruamel.yaml import YAML
        for text, after in ADDED:
            with self.subTest(text=text):
                self.phone(text)
                raw = self.config.read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
                yaml = YAML(typ="safe", pure=True)
                data = yaml.load(raw)
                self.assertEqual(data["unauthorized_dm_behavior"], "ignore")


def check_env(env: dict) -> dict:
    return {k: v for k, v in env.items() if k != "MAINPID"}


class CheckCommits(engine_setup.Env):
    """wisp-engine-check runs `wisp-engine-migrate commit` only once the engine answered."""

    def setUp(self):
        super().setUp()
        self.libexec = Path(self.tmp.name) / "libexec"
        self.libexec.mkdir()
        shutil.copy2(CHECK, self.libexec / "wisp-engine-check")
        fake = self.libexec / "wisp-engine-migrate"
        fake.write_text(f"#!{sys.executable}\nimport os, sys\n"
                        "with open(os.path.join(os.environ['HOME'], 'migrate-calls.log'), 'a') as f:\n"
                        "    f.write(' '.join(sys.argv[1:]) + '\\n')\n")
        fake.chmod(0o755)

    def check(self, *extra, mainpid=None):
        env = check_env(self.env)
        if mainpid is not None:
            env["MAINPID"] = str(mainpid)
        r = subprocess.run([sys.executable, str(self.libexec / "wisp-engine-check"), "--runtime-dir", str(self.run_dir),
                            *extra], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r

    def commits(self):
        log = self.home / "migrate-calls.log"
        return log.read_text().splitlines() if log.exists() else []

    def test_an_engine_that_answered_commits(self):
        (self.run_dir / "wisp").mkdir(mode=0o700)
        (self.run_dir / "wisp/autonomy-loaded.json").write_text(json.dumps(
            {"version": 1, "pid": os.getpid(), "approvals_mode": "manual", "approval_guard": True}))
        self.check("--timeout", "5", mainpid=os.getpid())
        self.assertEqual(self.commits(), ["commit"])

    def test_an_engine_that_never_answered_does_not(self):
        self.check("--timeout", "1", "--port", str(engine_setup.free_port()))
        self.assertEqual(json.loads((self.run_dir / "wisp/engine-status.json").read_text())["safety"], "unknown")
        self.assertEqual(self.commits(), [])


@unittest.skipUnless(shutil.which("bash") and shutil.which("od"), "needs bash and od")
class SetupSteps(engine_setup.Env):
    """wisp-engine-setup end to end, with FAKE_HERMES and the stand-in Python."""

    PLUGINS = ("wisp-autonomy", "wisp-self-building", "wisp-agent-folder", "wisp-desktop")

    def setUp(self):
        super().setUp()
        base = Path(self.tmp.name)
        self.plugins = base / "plugins"
        for name in self.PLUGINS:
            (self.plugins / name).mkdir(parents=True)
        self.version_file = base / "hermes-config-version"
        self.version_file.write_text("56\n")
        self.python = base / "python"
        write_fake_python(self.python)

    def setup(self):
        r = subprocess.run(["bash", str(SETUP), "--runtime-dir", str(self.run_dir), "--plugins-dir", str(self.plugins),
                            "--config-version-file", str(self.version_file), "--hermes-python", str(self.python)],
                           env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r

    def config(self):
        return (self.home / ".hermes/config.yaml").read_text()

    def wisp_defaults(self):
        path = self.home / ".hermes/.wisp-engine-stamp.json"
        return json.loads(path.read_text()).get("wisp_defaults") if path.exists() else None

    def enables(self):
        return [c for c in self.hermes_calls() if c.startswith("plugins enable")]

    def test_a_new_config_carries_the_settings_format(self):
        self.setup()
        self.assertRegex(self.config(), r"(?m)^_config_version: 56$")
        self.assertIn("wisp-autonomy", self.config())

    def test_no_plain_number_no_line(self):
        for text in ("56abc\n", "", "5 6\n", "-1\n"):
            with self.subTest(text=text):
                shutil.rmtree(self.home / ".hermes", ignore_errors=True)
                self.version_file.write_text(text)
                self.setup()
                self.assertNotIn("_config_version", self.config())
        shutil.rmtree(self.home / ".hermes")
        self.version_file.unlink()
        self.setup()
        self.assertNotIn("_config_version", self.config())

    def test_the_default_steps_run_once_and_are_recorded(self):
        for _ in range(2):
            self.setup()
        self.assertEqual(self.wisp_defaults(), 4)
        self.assertEqual(len(stdin_calls(self.home)), 1)
        config = self.config()
        for line in ("memory_enabled: false", "creation_nudge_interval: 0", "curator:", "native_wayland: true",
                     "unauthorized_dm_behavior: ignore"):
            self.assertEqual(config.count(line), 1, line)
        self.assertTrue((self.home / ".local/state/wisp/computer-use-rules").exists())

    def test_a_failed_step_runs_again(self):
        (self.home / "cua-fails").write_text("")
        r = self.setup()
        self.assertIn("default step 1 for Will's engine did not finish", r.stderr)
        self.assertIsNone(self.wisp_defaults())
        (self.home / "cua-fails").unlink()
        self.setup()
        self.assertEqual(self.wisp_defaults(), 4)
        self.assertEqual(len(stdin_calls(self.home)), 2)
        self.assertEqual(self.config().count("memory_enabled: false"), 1)

    def test_an_older_account_keeps_its_own_choices(self):
        (self.home / ".hermes").mkdir()
        (self.home / ".hermes/config.yaml").write_text(
            "approvals:\n  mode: manual\nplugins:\n  enabled: [wisp-autonomy]\nmemory:\n  memory_enabled: true\n"
            "skills:\n  creation_nudge_interval: 5\n")
        (self.home / ".local/state/wisp").mkdir(parents=True)
        (self.home / ".local/state/wisp/computer-use-rules").write_text("")
        self.setup()
        config = self.config()
        self.assertIn("memory_enabled: true", config)
        self.assertNotIn("memory_enabled: false", config)
        self.assertIn("creation_nudge_interval: 5", config)
        # Step 1 adds nothing over the user's values; step 3 (D-6.03-4)
        # turns memory and learning on once, on purpose, and nothing else.
        self.assertEqual([c for c in self.hermes_calls() if c.startswith("config set")], STEP3_CALLS)
        self.assertEqual(stdin_calls(self.home), [])  # its own marker said done
        self.assertEqual(self.wisp_defaults(), 4)

    def test_recorded_steps_are_not_run_again(self):
        # A newer Wisp already ran its steps here (then the user went back).
        (self.home / ".hermes").mkdir()
        (self.home / ".hermes/config.yaml").write_text("approvals:\n  mode: manual\nplugins:\n  enabled: []\n")
        (self.home / ".hermes/.wisp-engine-stamp.json").write_text(json.dumps({"version": 1, "wisp_defaults": 5}))
        self.setup()
        self.assertNotIn("memory:", self.config())
        self.assertEqual(self.wisp_defaults(), 5)

    def test_a_config_deleted_to_reset_gets_the_defaults_again(self):
        # GAP1-06: memory, the learning loop and the curator stay off in a
        # config.yaml Wisp writes new, though the stamp says step 1 ran.
        self.setup()
        (self.home / ".hermes/config.yaml").unlink()
        self.setup()
        config = self.config()
        for line in ("memory_enabled: false", "creation_nudge_interval: 0", "curator:", "native_wayland: true"):
            self.assertEqual(config.count(line), 1, line)
        self.assertEqual(self.wisp_defaults(), 4)
        self.assertEqual(len(stdin_calls(self.home)), 2, "the computer-use rules go into the new file too")

    def test_a_reset_whose_step_fails_runs_it_at_the_next_start(self):
        self.setup()
        (self.home / ".hermes/config.yaml").unlink()
        (self.home / "cua-fails").write_text("")
        self.setup()
        self.assertEqual(self.wisp_defaults(), 0)
        (self.home / "cua-fails").unlink()
        self.setup()
        self.assertEqual(self.wisp_defaults(), 4)
        self.assertEqual(self.config().count("memory_enabled: false"), 1)

    def test_a_new_plugin_is_enabled_once(self):
        (self.plugins / "wisp-new").mkdir()
        for _ in range(2):
            self.setup()
        self.assertEqual(self.enables(), ["plugins enable wisp-new"])
        link = self.home / ".hermes/plugins/wisp-new"
        self.assertTrue(link.is_symlink())
        self.assertEqual(Path(os.readlink(link)), self.plugins / "wisp-new")

    def test_a_plugin_the_config_names_is_left_alone(self):
        (self.plugins / "wisp-desk").mkdir()
        (self.home / ".hermes").mkdir()
        (self.home / ".hermes/config.yaml").write_text(
            "approvals:\n  mode: manual\nplugins:\n  enabled: [wisp-autonomy, wisp-agent-folder]\n"
            "  disabled:\n  - wisp-desktop\n  - wisp-self-building\n")
        self.setup()
        # wisp-desktop and wisp-self-building are the user's "off"; wisp-desk is a different name.
        self.assertEqual(self.enables(), ["plugins enable wisp-desk"])

    def test_a_failed_enable_is_logged_and_tried_again(self):
        (self.plugins / "wisp-new").mkdir()
        (self.home / "enable-fails").write_text("")
        r = self.setup()
        self.assertIn("could not turn on Wisp's wisp-new plugin", r.stderr)
        (self.home / "enable-fails").unlink()
        self.setup()
        self.assertEqual(self.enables(), ["plugins enable wisp-new"] * 2)

    def test_a_link_already_there_is_left_alone(self):
        (self.home / ".hermes/plugins").mkdir(parents=True)
        (self.home / ".hermes/plugins/wisp-desktop").symlink_to(Path(self.tmp.name) / "gone")
        self.setup()
        self.assertEqual(os.readlink(self.home / ".hermes/plugins/wisp-desktop"), str(Path(self.tmp.name) / "gone"))
        self.assertTrue((self.home / ".hermes/plugins/wisp-autonomy").is_symlink())


if __name__ == "__main__":
    unittest.main()
