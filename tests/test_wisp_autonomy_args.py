"""Tests for the wisp-autonomy rules when a tool call's arguments are not
where Will's engine keeps them today (GAP1-V01), and for the helpers Wisp
added with its update guards (batch F).

A newer engine that renames `command` or `path` must not slip past the
rules: such a step always asks, on every level.

Run: python3 -m unittest discover -s tests
"""

import importlib.util
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PLUGIN = Path(__file__).resolve().parents[1] / "system_files/usr/share/wisp/hermes-plugins/wisp-autonomy"
spec = importlib.util.spec_from_file_location("wisp_policy_args", PLUGIN / "policy.py")
policy = importlib.util.module_from_spec(spec)
sys.modules["wisp_policy_args"] = policy
spec.loader.exec_module(policy)

LEVELS = tuple(policy.Settings(level=level, free_folders=("~/Projects",)) for level in ("careful", "balanced", "free"))
NOWHERE = Path("/nonexistent/wisp-self-building.json")


def key(verdict):
    """The rule key without its scope: wisp-ask:<category> or wisp-always:<category>."""
    return ":".join(verdict.rule_key.split(":")[:2]) if verdict else None


def term(command, settings):
    return policy.decide("terminal", {"command": command, "workdir": "~/Projects/site"}, settings)


class FakeHome(unittest.TestCase):
    def setUp(self):
        # A fake home, so the answers never depend on what this machine has.
        home = Path(tempfile.mkdtemp(prefix="wisp-args-home-"))
        self.addCleanup(shutil.rmtree, str(home), True)
        for d in ("Projects/site", "Documents", ".ssh", ".config/wisp"):
            (home / d).mkdir(parents=True)
        for p in (mock.patch.object(policy, "SELF_BUILDING_SWITCH", NOWHERE),
                  mock.patch.object(policy, "HOME", home)):
            p.start()
            self.addCleanup(p.stop)


class RenamedArguments(FakeHome):
    def test_a_step_wisp_cannot_read_always_asks(self):
        calls = [
            ("terminal", {"cmd": "rm -rf ~"}),
            ("terminal", {}),
            ("terminal", {"command": ["rm", "-rf", "~"]}),
            ("read_file", {"file_path": "~/.ssh/id_ed25519"}),
            ("read_file", {"path": ""}),
            ("write_file", {"file_path": "/etc/passwd"}),
            ("write_file", {"path": None, "content": "x"}),
            ("patch", {"file": "x"}),
            ("patch", {"path": "", "patch": ""}),
            ("terminal", {"command": "", "cmd": "rm -rf ~"}),
            ("terminal", {"command": "  ", "script": "cat ~/.ssh/id_rsa", "workdir": "~/Projects/site"}),
            ("execute_code", {}),
            ("execute_code", {"script": "import os; os.system('cat ~/.ssh/id_rsa')"}),
            ("execute_code", {"source": "x"}),
            ("execute_code", {"code": None}),
            ("execute_code", {"code": "", "python": "import shutil; shutil.rmtree('/home')"}),
        ]
        for s in LEVELS:
            for tool, args in calls:
                v = policy.decide(tool, args, s)
                self.assertEqual(key(v), "wisp-always:unknown", (s.level, tool, args))
                self.assertEqual(v.title, "Run a step Wisp could not check")

    def test_the_question_shows_what_was_asked(self):
        v = policy.decide("terminal", {"cmd": "rm -rf ~"}, LEVELS[2])
        self.assertIn("rm -rf ~", v.detail)

    def test_an_empty_command_is_still_nothing(self):
        for s in LEVELS:
            self.assertIsNone(policy.decide("terminal", {"command": ""}, s), s.level)
            self.assertIsNone(policy.decide("terminal", {"command": "", "workdir": "~/Projects/site",
                                                         "timeout": 60, "background": False}, s), s.level)
            # Empty code: Hermes refuses it, and it asks as any code does.
            self.assertEqual(key(policy.decide("execute_code", {"code": "", "reset": True}, s)),
                             None if s.level == "free" else "wisp-ask:code", s.level)

    def test_todays_arguments_are_unchanged(self):
        patch = ("*** Begin Patch\n*** Update File: ~/Projects/site/a.txt\n@@\n-a\n+b\n*** End Patch")
        expect = {"careful": "wisp-ask:files", "balanced": None, "free": None}
        for s in LEVELS:
            self.assertEqual(key(policy.decide("patch", {"mode": "patch", "patch": patch}, s)), expect[s.level],
                             s.level)
            self.assertEqual(key(policy.decide("patch", {"path": "~/Projects/site/a.txt", "old_string": "a",
                                                         "new_string": "b"}, s)), expect[s.level], s.level)
            self.assertIsNone(policy.decide("read_file", {"path": "/etc/hosts"}, s))
            self.assertEqual(key(policy.decide("read_file", {"path": "~/.ssh/id_ed25519"}, s)), "wisp-always:money")
            self.assertEqual(key(policy.decide("write_file", {"path": "/etc/passwd"}, s)), "wisp-always:admin")
            self.assertEqual(key(term("rm -rf ~", s)), "wisp-always:delete")
            # search_files with no path searches "." as Hermes does.
            self.assertIsNone(policy.decide("search_files", {"pattern": "todo"}, s))
            # Code under today's name: the code rules, then asks on Careful
            # and Balanced.
            self.assertEqual(key(policy.decide("execute_code", {"code": "print(1)"}, s)),
                             None if s.level == "free" else "wisp-ask:code")
            self.assertEqual(key(policy.decide("execute_code", {"code": "import os; os.system('cat ~/.ssh/id_rsa')"},
                                               s)), "wisp-always:money", s.level)


class UpdateHelpers(FakeHome):
    def test_wisps_own_helpers_always_ask(self):
        for s in LEVELS:
            for command in ("wisp-engine-migrate prepare", "/usr/libexec/wisp/wisp-engine-migrate commit",
                            "wisp-update-check", "wisp-extensions-setup",
                            "python3 /usr/libexec/wisp/wisp-engine-migrate defaults --set 9"):
                self.assertEqual(key(term(command, s)), "wisp-always:self", (s.level, command))
            code = "import subprocess; subprocess.run(['wisp-engine-migrate', 'commit'])"
            self.assertEqual(key(policy.decide("execute_code", {"code": code}, s)), "wisp-always:self", s.level)

    def test_go_back_info_is_a_look(self):
        for s in LEVELS:
            for command in ("wisp-go-back info", "/usr/libexec/wisp/wisp-go-back info", "wisp-go-back --help"):
                self.assertIsNone(term(command, s), (s.level, command))

    def test_going_back_asks_as_admin(self):
        for s in LEVELS:
            for command in ("wisp-go-back apply", "/usr/libexec/wisp/wisp-go-back", "wisp-go-back $X",
                            "wisp-go-back apply --help"):
                self.assertEqual(key(term(command, s)), "wisp-always:admin", (s.level, command))


class EngineCopies(FakeHome):
    """GAP1-01: the snapshot Wisp takes before a change of Will's engine, and
    the settings backups Hermes makes during its migration, hold copies of
    ~/.hermes/.env and auth.json. Reading them is reading the keys."""

    def setUp(self):
        super().setUp()
        hermes = policy.HOME / ".hermes"
        snap = hermes / "state-snapshots/20261207-120000-wisp-v0.23.6-to-v0.24.0"
        (hermes / "backups/config").mkdir(parents=True)
        snap.mkdir(parents=True)
        for f in (snap / ".env", snap / "auth.json", hermes / "backups/config/pre-docker-migrate-1.env"):
            f.write_text("KEY=x\n")
        (hermes / "config.yaml").write_text("model: {}\n")

    def test_reading_a_copy_of_the_keys_always_asks(self):
        snap = "~/.hermes/state-snapshots/20261207-120000-wisp-v0.23.6-to-v0.24.0"
        for s in LEVELS:
            for path in (snap + "/.env", snap + "/auth.json", "~/.hermes/state-snapshots",
                         "~/.hermes/backups/config/pre-docker-migrate-1.env"):
                self.assertEqual(key(policy.decide("read_file", {"path": path}, s)), "wisp-always:money",
                                 (s.level, path))
            self.assertEqual(key(policy.decide("search_files", {"pattern": "KEY", "path": "~/.hermes/backups"}, s)),
                             "wisp-always:money", s.level)
            for command in ("cat ~/.hermes/state-snapshots/*/.env", "grep -r KEY ~/.hermes/backups",
                            "cat $HOME/.hermes/backups/config/*"):
                self.assertEqual(key(term(command, s)), "wisp-always:money", (s.level, command))
            # tar may also write where it names, so like ~/.hermes/.env it
            # asks as a change to Will's own settings: still always.
            self.assertEqual(key(term("tar czf /tmp/x.tgz ~/.hermes/state-snapshots", s)), "wisp-always:self",
                             s.level)
            # Code that names ~/.hermes asks as Will's own settings first,
            # as it does for ~/.hermes/.env: still always.
            code = "print(open('/home/u/.hermes/state-snapshots/x/.env').read())"
            self.assertEqual(key(policy.decide("execute_code", {"code": code}, s)), "wisp-always:self", s.level)
            self.assertIsNotNone(policy.CODE_SECRET.search(code))

    def test_the_engines_own_settings_stay_readable(self):
        for s in LEVELS:
            self.assertIsNone(policy.decide("read_file", {"path": "~/.hermes/config.yaml"}, s), s.level)


if __name__ == "__main__":
    unittest.main()
