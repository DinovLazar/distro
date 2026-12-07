"""Tests for Will's agent folder (Phase 6.01): wisp-agent-folder and its Hermes plugin.

Run: python3 -m unittest discover -s tests

wisp-agent-folder runs in a temporary home folder with a stand-in for gio,
so nothing on this computer changes.
"""

import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "system_files/usr/libexec/wisp/wisp-agent-folder"
PLUGIN = ROOT / "system_files/usr/share/wisp/hermes-plugins/wisp-agent-folder"
POLICY = ROOT / "system_files/usr/share/wisp/hermes-plugins/wisp-autonomy/policy.py"

loader = importlib.machinery.SourceFileLoader("wisp_agent_folder_bin", str(BIN))
spec = importlib.util.spec_from_loader("wisp_agent_folder_bin", loader)
folder_bin = importlib.util.module_from_spec(spec)
loader.exec_module(folder_bin)

FAKE_GIO = '#!/bin/bash\necho "gio $*" >> "$HOME/.calls"\n'
STOCK_SOUL = "You are Hermes Agent, built by Nous Research. Be direct."


def yaml_available() -> bool:
    try:
        import yaml  # noqa: F401
        return True
    except ImportError:
        return False


class Setup(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "home"
        self.home.mkdir()
        bindir = Path(self.tmp.name) / "bin"
        bindir.mkdir()
        (bindir / "gio").write_text(FAKE_GIO)
        (bindir / "gio").chmod(0o755)
        self.env = {"HOME": str(self.home), "PATH": f"{bindir}:{os.environ['PATH']}"}
        self.hermes = self.home / ".hermes"
        self.will = self.home / "Will"

    def tearDown(self):
        self.tmp.cleanup()

    def run_bin(self, *args):
        r = subprocess.run([sys.executable, str(BIN), *args], env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r

    def test_new_user_gets_the_whole_folder(self):
        self.run_bin("setup")
        for name in ("README.md", "Personality.md", "Instructions.md", "How I use Wisp.md",
                     "Crons.md", "Memory", "Skills", "Recordings"):
            self.assertTrue((self.will / name).exists(), name)
        self.assertTrue((self.hermes / "SOUL.md").is_symlink())
        self.assertEqual((self.hermes / "SOUL.md").resolve(), (self.will / "Personality.md").resolve())
        for hermes_name, name in (("memories", "Memory"), ("skills", "Skills")):
            self.assertTrue((self.hermes / hermes_name).is_symlink())
            self.assertEqual((self.hermes / hermes_name).resolve(), (self.will / name).resolve())
        self.assertFalse((self.home / ".local/share/wisp/recordings").exists())
        self.assertIn("You are Will", (self.will / "Personality.md").read_text())
        self.assertIn("USER.md.lock", (self.will / "Memory/.hidden").read_text())

    def test_pinned_in_files_once(self):
        self.run_bin("setup")
        bookmarks = self.home / ".config/gtk-3.0/bookmarks"
        self.assertEqual(bookmarks.read_text(), f"{self.will.as_uri()} Will\n")
        bookmarks.write_text("file:///tmp Tmp\n")  # the user unpins it
        self.run_bin("setup")
        self.assertEqual(bookmarks.read_text(), "file:///tmp Tmp\n")
        state = json.loads((self.home / ".config/wisp/agent-folder.json").read_text())
        self.assertEqual(state, {"pinned": True, "icon": True})
        self.assertIn("metadata::custom-icon-name io.github.dinovlazar.Wisp", (self.home / ".calls").read_text())

    def test_moves_what_hermes_already_had(self):
        (self.hermes / "memories").mkdir(parents=True)
        (self.hermes / "memories/USER.md").write_text("Name is Lazar")
        (self.hermes / "skills/note-taking/save-a-note").mkdir(parents=True)
        (self.hermes / "skills/note-taking/save-a-note/SKILL.md").write_text("---\nname: save-a-note\n---\n")
        (self.hermes / "SOUL.md").write_text(STOCK_SOUL)
        rec = self.home / ".local/share/wisp/recordings/abc"
        rec.mkdir(parents=True)
        (rec / "recording.json").write_text("{}")
        self.run_bin("setup")
        self.assertEqual((self.will / "Memory/USER.md").read_text(), "Name is Lazar")
        self.assertEqual((self.hermes / "memories/USER.md").read_text(), "Name is Lazar")
        self.assertTrue((self.will / "Skills/note-taking/save-a-note/SKILL.md").is_file())
        self.assertTrue((self.will / "Recordings/abc/recording.json").is_file())
        self.assertTrue((self.home / ".local/share/wisp/recordings").is_symlink())
        # Hermes's stock personality is swapped for Will's own
        self.assertIn("You are Will", (self.hermes / "SOUL.md").read_text())

    def test_a_personality_the_user_wrote_is_kept(self):
        self.hermes.mkdir()
        (self.hermes / "SOUL.md").write_text("You are a pirate.")
        self.run_bin("setup")
        self.assertEqual((self.will / "Personality.md").read_text(), "You are a pirate.")

    def test_clashing_folders_keep_both(self):
        (self.hermes / "memories").mkdir(parents=True)
        (self.hermes / "memories/USER.md").write_text("old")
        (self.hermes / "memories/MEMORY.md").write_text("notes")
        (self.will / "Memory").mkdir(parents=True)
        (self.will / "Memory/USER.md").write_text("new")
        self.run_bin("setup")
        self.assertEqual((self.will / "Memory/USER.md").read_text(), "new")
        self.assertEqual((self.will / "Memory/MEMORY.md").read_text(), "notes")
        aside = [p for p in self.hermes.iterdir() if p.name.startswith("memories.before-wisp-")]
        self.assertEqual(len(aside), 1)
        self.assertEqual((aside[0] / "USER.md").read_text(), "old")

    def test_edits_stay_and_deleted_files_come_back(self):
        self.run_bin("setup")
        (self.will / "Instructions.md").write_text("Answer in British English.")
        (self.will / "Personality.md").unlink()
        self.run_bin("setup")
        self.assertEqual((self.will / "Instructions.md").read_text(), "Answer in British English.")
        self.assertIn("You are Will", (self.hermes / "SOUL.md").read_text())
        self.assertTrue((self.hermes / "SOUL.md").is_symlink())

    def test_a_link_the_user_made_elsewhere_is_left_alone(self):
        elsewhere = Path(self.tmp.name) / "my-skills"
        elsewhere.mkdir()
        self.hermes.mkdir()
        (self.hermes / "skills").symlink_to(elsewhere)
        self.run_bin("setup")
        self.assertEqual((self.hermes / "skills").resolve(), elsewhere.resolve())

    def test_crons_list(self):
        (self.hermes / "cron").mkdir(parents=True)
        (self.hermes / "cron/jobs.json").write_text(json.dumps({"jobs": [
            {"name": "Morning news", "prompt": "Summarise the news", "schedule_display": "0 8 * * *",
             "state": "scheduled", "enabled": True, "next_run_at": "2026-12-07T08:00:00+00:00"},
            {"name": "Clean downloads", "prompt": "Tidy ~/Downloads", "schedule_display": "every 120m",
             "state": "paused", "enabled": False},
        ]}))
        self.run_bin("setup")
        text = (self.will / "Crons.md").read_text()
        self.assertIn("## Morning news", text)
        self.assertIn("When: Every day at 08:00", text)
        self.assertIn("When: Every 2 hours", text)
        self.assertIn("Status: Paused", text)
        self.assertIn("What Will does: Summarise the news", text)

    @unittest.skipUnless(yaml_available(), "needs PyYAML (Wisp runs it with Hermes's Python)")
    def test_mcp_list_has_no_keys(self):
        self.hermes.mkdir()
        (self.hermes / "config.yaml").write_text(
            "mcp_servers:\n"
            "  github:\n    url: https://api.example.com/mcp/?api_key=SECRET1\n"
            "  files:\n    command: npx\n    args: ['-y', 'server-files', '--token', 'SECRET2', 'API_KEY=SECRET3']\n"
            "    enabled: false\n")
        self.run_bin("setup")
        text = (self.will / "MCP apps.md").read_text()
        self.assertIn("**github**: on, online at https://api.example.com/mcp/", text)
        self.assertIn("**files**: off, runs on this computer: npx -y server-files --token … API_KEY=…", text)
        self.assertNotIn("SECRET", text)


class Words(unittest.TestCase):
    def test_when_text(self):
        w = folder_bin.when_text
        self.assertEqual(w("every 60m"), "Every hour")
        self.assertEqual(w("every 1440m"), "Every day")
        self.assertEqual(w("30 9 * * 1-5"), "Every weekday at 09:30")
        self.assertEqual(w("0 9 * * 1"), "Every Monday at 09:00")
        self.assertEqual(w("*/5 * * * *"), "Cron: */5 * * * *")


class Plugin(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name) / "Will"
        self.folder.mkdir()
        spec = importlib.util.spec_from_file_location("wisp_agent_folder_plugin", PLUGIN / "__init__.py")
        self.plugin = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.plugin)
        self.plugin.FOLDER = self.folder
        (self.folder / "Instructions.md").write_text(folder_bin.DEFAULT_INSTRUCTIONS)
        (self.folder / "How I use Wisp.md").write_text(folder_bin.DEFAULT_HOW_I_USE)

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_folder_is_always_home_will(self):
        # No environment variable can move it (BLD-V03): Will's instructions
        # must come from the folder wisp-autonomy protects.
        os.environ["WISP_AGENT_FOLDER"] = str(self.folder)
        try:
            spec = importlib.util.spec_from_file_location("wisp_agent_folder_env", PLUGIN / "__init__.py")
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        finally:
            os.environ.pop("WISP_AGENT_FOLDER", None)
        self.assertEqual(mod.FOLDER, Path(os.path.expanduser("~/Will")))
        env = dict(os.environ, HOME=self.tmp.name, WISP_AGENT_FOLDER=str(self.folder / "elsewhere"))
        r = subprocess.run([sys.executable, "-c", "import importlib.machinery as m, sys;"
                            "l = m.SourceFileLoader('b', sys.argv[1]); mod = l.load_module(); print(mod.FOLDER)",
                            str(BIN)], env=env, capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), str(Path(self.tmp.name) / "Will"), r.stderr)

    def test_starter_files_add_nothing_but_the_folder_note(self):
        out = self.plugin._on_pre_llm_call(session_id="a")["context"]
        self.assertIn("Your folder is", out)
        self.assertNotIn("instructions for you", out)
        self.assertNotIn("For example", out)

    def test_once_per_chat_and_again_after_a_change(self):
        self.assertIsNotNone(self.plugin._on_pre_llm_call(session_id="a"))
        self.assertIsNone(self.plugin._on_pre_llm_call(session_id="a"))
        (self.folder / "Instructions.md").write_text("# Instructions\n\nAnswer in British English.\n")
        out = self.plugin._on_pre_llm_call(session_id="a")["context"]
        self.assertIn("The user changed a file", out)
        self.assertIn("Answer in British English.", out)
        self.assertIsNotNone(self.plugin._on_pre_llm_call(session_id="b"))

    def test_long_files_are_cut(self):
        (self.folder / "How I use Wisp.md").write_text("x" * 20000)
        out = self.plugin._on_pre_llm_call(session_id="c")["context"]
        self.assertIn("[… cut", out)
        self.assertLess(len(out), 12000)


class Autonomy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("wisp_policy_af", POLICY)
        cls.policy = importlib.util.module_from_spec(spec)
        sys.modules["wisp_policy_af"] = cls.policy
        spec.loader.exec_module(cls.policy)

    def decide(self, tool, args, level="free"):
        p = self.policy
        return p.decide(tool, args, p.Settings(level=level, free_folders=("~/Projects",)))

    def test_will_asks_before_changing_what_steers_him(self):
        for path in ("~/Will/Personality.md", "~/Will/Instructions.md", "~/Will/How I use Wisp.md",
                     "~/Will/Memory/USER.md"):
            v = self.decide("write_file", {"path": path})
            self.assertIsNotNone(v, path)
            self.assertEqual(v.rule_key.split(":")[0:2], ["wisp-always", "self"], path)
        v = self.decide("terminal", {"command": "echo hi >> ~/Will/Instructions.md", "workdir": "~"})
        self.assertEqual(v.rule_key, "wisp-always:self")

    def test_reading_the_folder_is_free(self):
        self.assertIsNone(self.decide("read_file", {"path": "~/Will/Personality.md"}, "careful"))
        self.assertIsNone(self.decide("terminal", {"command": "cat ~/Will/Instructions.md", "workdir": "~"}))

    def test_skills_and_recordings_are_ordinary_files(self):
        # ~/Will is a free folder on Balanced (D-2.05-7); Careful still asks.
        v = self.decide("write_file", {"path": "~/Will/Skills/x/SKILL.md"}, "careful")
        self.assertEqual(v.category, "files")
        self.assertIsNone(self.decide("write_file", {"path": "~/Will/Skills/x/SKILL.md"}, "balanced"))


if __name__ == "__main__":
    unittest.main()
