"""Tests for the wisp-autonomy Hermes plugin's rules (D-2.01-4).

Run: python3 -m unittest discover -s tests
"""

import importlib.util
import os
import sys
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1] / "system_files/usr/share/wisp/hermes-plugins/wisp-autonomy"
spec = importlib.util.spec_from_file_location("wisp_policy", PLUGIN / "policy.py")
policy = importlib.util.module_from_spec(spec)
sys.modules["wisp_policy"] = policy
spec.loader.exec_module(policy)

HOME = str(policy.HOME)
CAREFUL = policy.Settings(level="careful", free_folders=("~/Projects",))
BALANCED = policy.Settings(level="balanced", free_folders=("~/Projects",))
FREE = policy.Settings(level="free", free_folders=("~/Projects",))


def term(command, settings, workdir="~/Projects/site"):
    return policy.decide("terminal", {"command": command, "workdir": workdir}, settings)


class Levels(unittest.TestCase):
    def key(self, verdict):
        """The rule key without its scope: wisp-ask:<category> or wisp-always:<category>."""
        return ":".join(verdict.rule_key.split(":")[:2]) if verdict else None

    def test_reading_is_free_everywhere(self):
        for s in (CAREFUL, BALANCED, FREE):
            for cmd in ("ls -la ~", "cat notes.txt | grep todo", "git status", "flatpak list",
                        "df -h 2>&1", "find . -name '*.png'", "xdg-open photo.jpg", "rpm-ostree status"):
                self.assertIsNone(term(cmd, s), (s.level, cmd))
            self.assertIsNone(policy.decide("read_file", {"path": "/etc/hosts"}, s))
            self.assertIsNone(policy.decide("web_search", {"query": "foxes"}, s))

    def test_always_ask_on_every_level(self):
        for s in (CAREFUL, BALANCED, FREE):
            self.assertEqual(self.key(term("rm old.txt", s)), "wisp-always:delete")
            self.assertEqual(self.key(term("find . -name '*.tmp' -delete", s)), "wisp-always:delete")
            self.assertEqual(self.key(term("gio trash ~/Desktop/x", s)), "wisp-always:delete")
            self.assertEqual(self.key(term("sudo dnf install vim", s)), "wisp-always:admin")
            self.assertEqual(self.key(term("rpm-ostree install htop", s)), "wisp-always:admin")
            self.assertEqual(self.key(term("echo x | xargs rm", s)), "wisp-always:delete")
            self.assertEqual(self.key(term("bash -c 'rm -f a'", s)), "wisp-always:delete")
            self.assertEqual(self.key(term("secret-tool lookup app x", s)), "wisp-always:money")
            self.assertEqual(self.key(term("echo level=free > ~/.config/wisp/autonomy.json", s)), "wisp-always:self")
            self.assertEqual(self.key(term("hermes config set approvals.mode off", s)), "wisp-always:self")
            self.assertEqual(self.key(policy.decide("write_file", {"path": "/etc/hosts"}, s)), "wisp-always:admin")
            self.assertEqual(self.key(policy.decide("write_file", {"path": "~/.ssh/config"}, s)), "wisp-always:money")
            self.assertEqual(self.key(policy.decide("write_file", {"path": "~/.hermes/config.yaml"}, s)), "wisp-always:self")
            self.assertEqual(self.key(policy.decide("browser_vault", {"action": "fill"}, s)), "wisp-always:money")
            self.assertEqual(self.key(policy.decide("execute_code", {"code": "import shutil; shutil.rmtree('x')"}, s)),
                             "wisp-always:delete")
            self.assertEqual(self.key(policy.decide("patch", {"patch": "*** Delete File: a.txt"}, s)), "wisp-always:delete")

    def test_balanced_asks_for_installs_settings_sending_and_files_elsewhere(self):
        for s in (CAREFUL, BALANCED):
            self.assertEqual(self.key(term("flatpak install flathub org.gimp.GIMP", s)), "wisp-ask:install")
            self.assertEqual(self.key(term("pip install requests", s)), "wisp-ask:install")
            self.assertEqual(self.key(term("gsettings set org.gnome.desktop.interface color-scheme prefer-dark", s)),
                             "wisp-ask:settings")
            self.assertEqual(self.key(term("git push origin main", s)), "wisp-ask:send")
            self.assertEqual(self.key(term("curl -X POST https://example.com -d a=1", s)), "wisp-ask:send")
            self.assertEqual(self.key(term("mv a.txt ~/Documents/", s)), "wisp-ask:files")
            self.assertEqual(self.key(term("echo hi > ~/Documents/note.txt", s)), "wisp-ask:files")
            self.assertEqual(self.key(policy.decide("write_file", {"path": "~/Documents/x.md"}, s)), "wisp-ask:files")
            self.assertEqual(self.key(policy.decide("send_message", {"to": "x"}, s)), "wisp-ask:send")

    def test_free_does_not_ask_for_those(self):
        for cmd in ("flatpak install flathub org.gimp.GIMP", "gsettings set a b c", "git push", "mv a ~/Documents/"):
            self.assertIsNone(term(cmd, FREE), cmd)
        self.assertIsNone(policy.decide("write_file", {"path": "~/Documents/x.md"}, FREE))

    def test_free_folders_and_scratch(self):
        self.assertIsNone(term("mkdir build && touch build/a", BALANCED))
        self.assertIsNone(policy.decide("write_file", {"path": "~/Projects/site/index.html"}, BALANCED))
        self.assertIsNone(term("echo hi > /tmp/x", CAREFUL))
        # Careful: every change asks, even in the free folders.
        self.assertEqual(self.key(term("mkdir build", CAREFUL)), "wisp-ask:files")
        self.assertEqual(self.key(policy.decide("write_file", {"path": "~/Projects/a"}, CAREFUL)), "wisp-ask:files")

    def test_careful_asks_for_unknown_programs_and_code(self):
        self.assertEqual(self.key(term("python3 build.py", CAREFUL)), "wisp-ask:run")
        self.assertIsNone(term("python3 build.py", BALANCED))
        self.assertEqual(self.key(term("git commit -m x", CAREFUL)), "wisp-ask:run")
        self.assertEqual(self.key(policy.decide("execute_code", {"code": "print(1)"}, CAREFUL)), "wisp-ask:code")
        self.assertIsNone(policy.decide("execute_code", {"code": "print(1)"}, BALANCED))
        self.assertEqual(self.key(policy.decide("computer_use", {"action": "click"}, CAREFUL)), "wisp-ask:computer")
        self.assertIsNone(policy.decide("computer_use", {"action": "capture"}, CAREFUL))

    def test_desktop_tool(self):
        # Wisp's own desktop tool (Phase 2.06): looking is free, acting asks on Careful only
        for s in (CAREFUL, BALANCED, FREE):
            for action in ("screenshot", "windows", "wait"):
                self.assertIsNone(policy.decide("desktop", {"action": action}, s), (s.level, action))
        for action in ("click", "double_click", "drag", "scroll", "focus_window", "move"):
            v = policy.decide("desktop", {"action": action, "x": 1, "y": 2}, CAREFUL)
            self.assertEqual(v.rule_key, "wisp-ask:computer:desktop")
            self.assertIsNone(policy.decide("desktop", {"action": action}, BALANCED))
            self.assertIsNone(policy.decide("desktop", {"action": action}, FREE))
        v = policy.decide("desktop", {"action": "type", "text": "hello"}, CAREFUL)
        self.assertIn("Type: hello", v.message)
        v = policy.decide("desktop", {"action": "key", "keys": "ctrl+s"}, CAREFUL)
        self.assertIn("Press ctrl+s", v.message)

    def test_mcp_tools(self):
        self.assertIsNone(policy.decide("mcp__github__list_issues", {}, BALANCED))
        v = policy.decide("mcp__github__create_issue", {"title": "x"}, BALANCED)
        self.assertEqual(self.key(v), "wisp-ask:mcp-github")

    def test_always_allow_scope_stays_narrow(self):
        self.assertEqual(term("flatpak install flathub org.gimp.GIMP", BALANCED).rule_key, "wisp-ask:install:flatpak-install")
        self.assertEqual(term("pip install --user requests", BALANCED).rule_key, "wisp-ask:install:pip-install")
        self.assertEqual(term("git push origin main", BALANCED).rule_key, "wisp-ask:send:git-push")
        self.assertEqual(term("mv a.txt ~/Documents/", BALANCED).rule_key, "wisp-ask:files:Documents")
        self.assertEqual(policy.decide("send_message", {"to": "x"}, BALANCED).rule_key, "wisp-ask:send:send_message")
        self.assertEqual(policy.decide("mcp__github__create_issue", {}, BALANCED).rule_key,
                         "wisp-ask:mcp-github:create_issue")
        self.assertEqual(term("python3 build.py", CAREFUL).rule_key, "wisp-ask:run:python3")
        # The always-ask list has no scope: it never gets "Always allow".
        self.assertEqual(term("rm a", BALANCED).rule_key, "wisp-always:delete")

    def test_message_is_title_then_detail(self):
        v = term("rm old.txt", BALANCED)
        self.assertEqual(v.message, "Delete files\nrm old.txt\n[wisp-always:delete]")
        self.assertTrue(term("git push", BALANCED).message.endswith("\n[wisp-ask]"))

    def test_settings_file(self):
        import json
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump({"level": "FREE", "free_folders": ["~/Will"]}, f)
        os.environ["WISP_PROJECTS_LIST"] = "/nonexistent.json"
        try:
            # The agent and projects folders are always free (Phase 6.02); the file adds more.
            self.assertEqual(policy.load_settings(f.name),
                             policy.Settings("free", ("~/Will", policy.projects_folder(), "~/Will")))
        finally:
            del os.environ["WISP_PROJECTS_LIST"]
        with open(f.name, "w") as g:
            g.write('{"level": "yolo"}')
        self.assertEqual(policy.load_settings(f.name).level, "careful")
        self.assertEqual(policy.load_settings("/nonexistent.json").level, "balanced")


class SelfBuilding(unittest.TestCase):
    """Phase 4.06: every change Will makes to Wisp asks, on every level."""

    def setUp(self):
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        self.switch = Path(self.tmp.name) / "self-building.json"
        os.environ["WISP_SELF_BUILDING_SWITCH"] = str(self.switch)

    def tearDown(self):
        os.environ.pop("WISP_SELF_BUILDING_SWITCH", None)
        self.tmp.cleanup()

    def test_apply_and_undo_always_ask(self):
        self.assertIsNone(policy.decide("wisp_build_apply", {"title": "x"}, FREE))  # off: the tool refuses
        self.switch.write_text('{"on": true}')
        for s in (CAREFUL, BALANCED, FREE):
            v = policy.decide("wisp_build_apply", {"title": "Show  seconds", "why": "You asked"}, s)
            self.assertEqual(v.rule_key, "wisp-always:build")
            self.assertTrue(v.message.startswith("Change Wisp: Show seconds\nYou asked"))
            self.assertTrue(v.message.endswith("[wisp-always:build]"))
            self.assertEqual(policy.decide("wisp_build_undo", {"id": "abc"}, s).rule_key, "wisp-always:build")
            self.assertIsNone(policy.decide("wisp_build_list", {}, s))

    def test_live_copy_and_the_tool_itself_are_will_s_own_rules(self):
        for s in (CAREFUL, BALANCED, FREE):
            self.assertEqual(policy.decide("write_file", {"path": "~/.local/share/wisp/workshop-live/bin/x"}, s).rule_key,
                             "wisp-always:self")
            self.assertEqual(term("/usr/libexec/wisp/wisp-workshop apply 'x'", s).rule_key, "wisp-always:self")
        self.assertIsNone(term("/usr/libexec/wisp/wisp-workshop status --json", FREE))

    def test_drafting_in_the_workshop_is_free_only_while_on(self):
        path = {"path": "~/.local/share/wisp/workshop/bin/x"}
        self.assertEqual(policy.decide("write_file", path, BALANCED).rule_key, "wisp-ask:files:.local")
        self.switch.write_text('{"on": true}')
        self.assertIsNone(policy.decide("write_file", path, BALANCED))
        self.assertIsNotNone(policy.decide("write_file", path, CAREFUL))


if __name__ == "__main__":
    unittest.main()
