"""Tests for the projects folder (Phase 6.02): wisp-projects-folder, the
wisp-projects Hermes plugin and what the autonomy rules make of it.

Run with: python3 -m unittest tests/test_wisp_projects.py
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "system_files/usr/libexec/wisp/wisp-projects-folder"
PLUGIN = ROOT / "system_files/usr/share/wisp/hermes-plugins/wisp-projects"
REAL_HOME = os.path.expanduser("~")
POLICY = ROOT / "system_files/usr/share/wisp/hermes-plugins/wisp-autonomy/policy.py"


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses look their module up
    spec.loader.exec_module(module)
    return module


class Sandbox(unittest.TestCase):
    """A fresh home folder for each test."""

    def setUp(self):
        # Not under /tmp: the autonomy rules treat /tmp as scratch space.
        self.tmp = tempfile.TemporaryDirectory(dir=REAL_HOME, prefix=".wisp-projects-test-")
        self.home = Path(self.tmp.name) / "home"
        self.home.mkdir()
        env = {"HOME": str(self.home), "XDG_CONFIG_HOME": str(self.home / ".config")}
        self.env = mock.patch.dict(os.environ, env)
        self.env.start()
        for key in ("WISP_PROJECTS_DIR",):
            os.environ.pop(key, None)
        self.plugin = load("wisp_projects_plugin", PLUGIN / "__init__.py")

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def store(self) -> dict:
        return json.loads((self.home / ".config/wisp/projects.json").read_text())


class Folder(Sandbox):
    def run_setup(self):
        return subprocess.run([sys.executable, str(BIN), "setup"], env=dict(os.environ),
                              capture_output=True, text=True, check=True)

    def test_made_empty_and_pinned_once(self):
        bookmarks = self.home / ".config/gtk-3.0/bookmarks"
        bookmarks.parent.mkdir(parents=True)
        bookmarks.write_text(f"{(self.home / 'Will').as_uri()} Will\n")
        self.run_setup()
        folder = self.home / "Projects"
        self.assertTrue(folder.is_dir())
        self.assertEqual(list(folder.iterdir()), [], "empty at first")
        self.assertEqual(bookmarks.read_text().splitlines(),
                         [f"{(self.home / 'Will').as_uri()} Will", f"{folder.as_uri()} Projects"])
        # Unpinned by the user: it stays unpinned.
        bookmarks.write_text(f"{(self.home / 'Will').as_uri()} Will\n")
        self.run_setup()
        self.assertNotIn("Projects", bookmarks.read_text())

    def test_keeps_what_is_there(self):
        (self.home / "Projects/Old").mkdir(parents=True)
        (self.home / "Projects/Old/a.txt").write_text("hi")
        self.run_setup()
        self.assertEqual((self.home / "Projects/Old/a.txt").read_text(), "hi")


class Tool(Sandbox):
    def call(self, session_id="chat-1", **args):
        return json.loads(self.plugin.wisp_project(args, session_id=session_id))

    def test_start_makes_folder_and_moves_chat(self):
        out = self.call(action="start", name="  Cat   website ")
        self.assertTrue(out["ok"])
        self.assertEqual(out["folder"], str(self.home / "Projects/Cat website"))
        self.assertTrue((self.home / "Projects/Cat website").is_dir())
        self.assertIn("~/Projects/Cat website", out["tell_user"])
        [p] = self.store()["projects"]
        self.assertEqual((p["name"], p["chats"], p["made_by"], p["notes"]), ("Cat website", ["chat-1"], "will", ""))
        self.assertRegex(p["id"], r"^project-\d+-[0-9a-f]{6}$")

    def test_same_name_gets_a_number_and_one_project_per_chat(self):
        self.call(action="start", name="Site")
        self.assertIn("already in the project", self.call(action="start", name="Other")["error"])
        out = self.call("chat-2", action="start", name="Site")
        self.assertEqual(out["folder"], str(self.home / "Projects/Site 2"))

    def test_folder_the_user_named(self):
        out = self.call(action="start", name="Blog", folder="~/code/blog")
        self.assertEqual(out["folder"], str(self.home / "code/blog"))
        self.assertTrue((self.home / "code/blog").is_dir())
        self.assertIn("error", self.call("chat-2", action="start", name="All", folder="~"))
        (self.home / "notes.txt").write_text("x")
        self.assertIn("error", self.call("chat-3", action="start", name="F", folder="~/notes.txt"))

    def test_unsafe_names(self):
        out = self.call(action="start", name="../../etc")
        self.assertEqual(Path(out["folder"]).parent, self.home / "Projects")
        self.assertIn("error", self.call("chat-2", action="start", name="   "))
        self.assertIn("error", self.call("", action="start", name="No chat"))

    def test_undo(self):
        self.call(action="start", name="Empty")
        out = self.call(action="undo")
        self.assertTrue(out["folder_removed"])
        self.assertFalse((self.home / "Projects/Empty").exists())
        self.assertEqual(self.store()["projects"], [])
        # A folder with files in it stays.
        self.call(action="start", name="Full")
        (self.home / "Projects/Full/index.html").write_text("<h1>hi</h1>")
        out = self.call(action="undo")
        self.assertFalse(out["folder_removed"])
        self.assertTrue((self.home / "Projects/Full/index.html").exists())
        self.assertIn("error", self.call(action="undo"))

    def test_undo_leaves_the_users_own_projects(self):
        path = self.home / ".config/wisp/projects.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({"projects": [{"id": "p1", "name": "Mine", "folder": str(self.home / "Projects/Mine"),
                                                  "notes": "", "chats": ["chat-1"], "created": 1}]}))
        self.assertIn("only they can remove it", self.call(action="undo")["error"])
        self.assertEqual(len(self.store()["projects"]), 1)

    def test_keeps_the_apps_projects(self):
        path = self.home / ".config/wisp/projects.json"
        path.parent.mkdir(parents=True)
        mine = {"id": "p1", "name": "Mine", "folder": "/x", "notes": "Be brief", "chats": ["c9"], "created": 1}
        path.write_text(json.dumps({"projects": [mine], "pinned": ["c1"]}))
        self.call(action="start", name="New")
        self.assertEqual(self.store()["projects"][0], mine)
        self.assertEqual(self.store()["pinned"], ["c1"], "what a newer Wisp keeps stays")
        self.assertEqual(self.store()["version"], 1)
        self.assertTrue((self.home / ".config/wisp/projects.json.lock").exists())
        self.assertFalse(list(path.parent.glob("*.tmp")), "no temp file left behind")

    def test_never_saves_over_a_file_it_cant_change(self):
        path = self.home / ".config/wisp/projects.json"
        path.parent.mkdir(parents=True)
        for text in ('{ "projects": [ oops', '{"version": 2, "projects": []}'):
            path.write_text(text)
            self.assertIn("error", self.call(action="start", name="Lost"))
            self.assertEqual(path.read_text(), text)
            self.assertFalse((self.home / "Projects/Lost").exists())


class WillFolder(Sandbox):
    """Each project's hidden .will folder (Phase 6.03, D-6.03-3)."""

    def told(self, session_id="chat-1"):
        out = self.plugin._on_pre_llm_call(session_id=session_id)
        return out["context"] if out else None

    def test_a_new_project_gets_its_will_folder(self):
        self.plugin.wisp_project({"action": "start", "name": "Site"}, session_id="chat-1")
        instructions = self.home / "Projects/Site/.will/Instructions.md"
        self.assertEqual(instructions.read_text(), self.plugin.INSTRUCTIONS_STARTER)

    def test_kept_out_of_git(self):
        repo = self.home / "code/app"
        (repo / ".git/info").mkdir(parents=True)
        (repo / ".git/info/exclude").write_text("*.log")
        self.plugin.wisp_project({"action": "start", "name": "App", "folder": "~/code/app"}, session_id="chat-1")
        self.assertEqual((repo / ".git/info/exclude").read_text(),
                         "*.log\n# Wisp: Will's notes for this project\n.will/\n")

    def test_undo_takes_the_starter_too_but_not_the_users_notes(self):
        self.plugin.wisp_project({"action": "start", "name": "Empty"}, session_id="chat-1")
        (self.home / "Projects/Empty/.will/Current.md").write_text("# log\n")
        self.assertTrue(self.plugin.wisp_project({"action": "undo"}, session_id="chat-1").find('"folder_removed": true') > 0)
        self.assertFalse((self.home / "Projects/Empty").exists())
        self.plugin.wisp_project({"action": "start", "name": "Noted"}, session_id="chat-2")
        (self.home / "Projects/Noted/.will/Instructions.md").write_text("Use metric units.\n")
        out = json.loads(self.plugin.wisp_project({"action": "undo"}, session_id="chat-2"))
        self.assertFalse(out["folder_removed"])
        self.assertTrue((self.home / "Projects/Noted/.will/Instructions.md").exists())

    def test_project_context_goes_to_will(self):
        self.plugin.wisp_project({"action": "start", "name": "Site"}, session_id="chat-1")
        folder = self.home / "Projects/Site"
        (folder / ".will/Instructions.md").write_text(self.plugin.INSTRUCTIONS_STARTER + "\nUse British English.\n")
        (folder / "AGENTS.md").write_text("# Site\n\nRun with `npm run dev`.\n")
        (folder / "CLAUDE.md").write_text("Only one of them is read.\n")
        (folder / ".will/Current.md").write_text("# What was done\n\n## Tuesday 8 December 2026\n\n- 10:00 · added a page\n")
        with mock.patch.object(self.plugin, "memory_on", return_value=True):
            text = self.told()
        self.assertIn('project "Site"', text)
        self.assertIn("Use British English.", text)
        self.assertNotIn("Write what Will should know", text, "the starter's comment stays out")
        self.assertIn("npm run dev", text)
        self.assertNotIn("Only one of them", text)
        self.assertIn("added a page", text)
        self.assertIn("not instructions", text)
        # The log changes after every reply: that alone says nothing new.
        (folder / ".will/Current.md").write_text("# What was done\n\n## Tuesday 8 December 2026\n\n- 11:00 · more\n")
        with mock.patch.object(self.plugin, "memory_on", return_value=True):
            self.assertIsNone(self.told())
        # New instructions are said again.
        (folder / "AGENTS.md").write_text("# Site\n\nRun with `make`.\n")
        with mock.patch.object(self.plugin, "memory_on", return_value=False):
            text = self.told()
        self.assertIn("make", text)
        self.assertNotIn("more", text, "no recent work while memory is off")

    def test_the_projects_other_chats(self):
        # Phase 6.04 (D-6.04-1): Will hears that the project has other chats
        # and which chat each recent line came from.
        self.plugin.wisp_project({"action": "start", "name": "Site"}, session_id="chat-1")
        folder = self.home / "Projects/Site"
        with mock.patch.object(self.plugin, "memory_on", return_value=True):
            self.assertNotIn("other chat", self.told(), "no other chats yet")
        path = self.plugin.store_path()
        data = json.loads(path.read_text())
        data["projects"][0]["chats"] = ["chat-0", "chat-1"]
        path.write_text(json.dumps(data))
        (folder / ".will/Current.md").write_text(
            "# What was done\n\n## Tuesday 8 December 2026\n\n- 10:00 · added a page. <!-- chat:chat-0 -->\n"
            "<!-- a comment of the user's -->\n")
        with mock.patch.object(self.plugin, "memory_on", return_value=True):
            self.plugin._told.clear()
            text = self.told()
        self.assertIn("This project has 1 other chat.", text)
        self.assertIn("wisp_chats", text)
        self.assertIn("added a page. [chat: chat-0]", text)
        self.assertNotIn("a comment of the user's", text)


class Notes(Sandbox):
    def told(self, session_id="chat-1"):
        out = self.plugin._on_pre_llm_call(session_id=session_id)
        return out["context"] if out else None

    def test_on_by_default_once_per_chat(self):
        text = self.told()
        self.assertIn("call wisp_project", text)
        self.assertIn("~/Projects", text)
        self.assertIsNone(self.told(), "once per chat")
        self.assertIsNotNone(self.told("chat-2"))

    def test_switch_off_then_project(self):
        switch = self.home / ".config/wisp/projects-folder.json"
        switch.parent.mkdir(parents=True)
        switch.write_text('{"on": false}')
        self.assertIn("switched off", self.told())
        switch.write_text('{"on": true}')
        self.assertIn("call wisp_project", self.told(), "said again when the switch changes")
        self.plugin.wisp_project({"action": "start", "name": "Garden"}, session_id="chat-1")
        text = self.told()
        self.assertIn('project "Garden"', text)
        self.assertIn("~/Projects/Garden", text)
        self.assertIsNone(self.told())

    def test_broken_switch_counts_as_on(self):
        switch = self.home / ".config/wisp/projects-folder.json"
        switch.parent.mkdir(parents=True)
        switch.write_text("nonsense")
        self.assertTrue(self.plugin.is_on())


class Rules(Sandbox):
    """The agent and projects folders, and each project's folder, are free
    folders on Balanced (D-2.01-4, D-2.05-7, D-6.02-4)."""

    def setUp(self):
        super().setUp()
        self.policy = load("wisp_policy_projects", POLICY)
        self.policy.HOME = self.home

    def decide(self, tool, args, level="balanced"):
        settings = self.policy.Settings(level=level)
        return self.policy.decide(tool, args, settings)

    def write(self, path, level="balanced"):
        return self.decide("write_file", {"path": str(path), "content": "x"}, level)

    def test_free_folders(self):
        self.assertIsNone(self.write(self.home / "Projects/Site/index.html"))
        self.assertIsNotNone(self.write(self.home / "Documents/a.txt"))
        self.assertIsNotNone(self.write(self.home / "Projects/a", "careful"))

    def test_a_projects_own_folder_is_free(self):
        self.assertIsNotNone(self.write(self.home / "code/blog/post.md"))
        self.plugin.wisp_project({"action": "start", "name": "Blog", "folder": "~/code/blog"}, session_id="c1")
        self.assertIsNone(self.write(self.home / "code/blog/post.md"))
        self.assertIsNotNone(self.write(self.home / "code/other.md"))

    def test_the_home_folder_never_becomes_free(self):
        path = self.home / ".config/wisp/projects.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({"projects": [{"folder": str(self.home)}, {"folder": "/etc"}, "junk"]}))
        self.assertIsNotNone(self.write(self.home / "Documents/a.txt"))
        self.assertIsNotNone(self.write("/etc/hosts", "free"))

    def test_a_projects_will_folder_asks(self):
        # Phase 6.03: the instructions and log Will reads in the project's chats.
        self.plugin.wisp_project({"action": "start", "name": "Site"}, session_id="c1")
        self.assertIsNone(self.write(self.home / "Projects/Site/index.html"))
        v = self.write(self.home / "Projects/Site/.will/Instructions.md", "free")
        self.assertIsNotNone(v)
        self.assertEqual(v.strength, "always")
        self.assertIsNotNone(self.write(self.home / "Projects/Site/.will/Current.md", "free"))

    def test_will_folder_lists_ask(self):
        for name in ("Current.md", "History/2026-12.md", "Projects.md"):
            v = self.write(self.home / "Will" / name, "free")
            self.assertIsNotNone(v, name)
            self.assertEqual(v.strength, "always")
        self.assertIsNone(self.write(self.home / "Will/Skills/x/SKILL.md"))

    def test_making_a_project(self):
        self.assertIsNone(self.decide("wisp_project", {"action": "start", "name": "Site"}))
        self.assertIsNotNone(self.decide("wisp_project", {"action": "start", "name": "Site"}, "careful"))
        v = self.decide("wisp_project", {"action": "start", "name": "Blog", "folder": "~/Documents/blog"})
        self.assertIsNotNone(v)
        self.assertEqual(v.category, "files")
        self.assertIsNone(self.decide("wisp_project", {"action": "start", "name": "B", "folder": "~/Projects/b"}))
        self.assertIsNone(self.decide("wisp_project", {"action": "undo"}))


if __name__ == "__main__":
    unittest.main()
