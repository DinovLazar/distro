"""Tests for self-building (Phase 4.06): wisp-workshop and the Hermes plugin.

Run: python3 -m unittest discover -s tests

wisp-workshop runs in a temporary home folder with stand-ins for gsettings,
systemctl and hermes, so nothing on this computer changes.
"""

import contextlib
import fcntl
import importlib.machinery
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
WORKSHOP_BIN = ROOT / "system_files/usr/libexec/wisp/wisp-workshop"
PLUGIN = ROOT / "system_files/usr/share/wisp/hermes-plugins/wisp-self-building"

FAKE_GSETTINGS = r"""#!/bin/bash
db="$HOME/.gs"; touch "$db"
if [ "$1" = get ]; then
  v=$(grep "^$2 $3=" "$db" | tail -1 | cut -d= -f2-)
  if [ -n "$v" ]; then echo "$v"; exit 0; fi
  case "$3" in enabled-extensions) echo "@as []";; no-such-key) exit 1;; *) echo false;; esac
else
  grep -v "^$2 $3=" "$db" > "$db.t" || true; mv "$db.t" "$db"; echo "$2 $3=$4" >> "$db"
fi
"""
FAKE_LOGGER = '#!/bin/bash\necho "$(basename "$0") $*" >> "$HOME/.calls"\n'


class Workshop(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.home = t / "home"
        self.home.mkdir()
        (t / "bin").mkdir()
        (t / "sys").mkdir()
        (t / "sys/wisp-spotlight@dinovlazar.github.io").mkdir()
        for name, body in (("gsettings", FAKE_GSETTINGS), ("systemctl", FAKE_LOGGER), ("hermes", FAKE_LOGGER)):
            p = t / "bin" / name
            p.write_text(body)
            p.chmod(0o755)
        # The stand-ins, git and the system's own folders only: a command
        # elsewhere on this computer's PATH must not count as one Will's
        # build would hide.
        tools = [str(t / "bin")] + [os.path.dirname(shutil.which(n)) for n in ("git", "tar")] + ["/usr/bin", "/bin"]
        self.env = {
            "HOME": str(self.home),
            "PATH": ":".join(dict.fromkeys(tools)),
        }
        self.ws = self.home / ".local/share/wisp/workshop"

    def tearDown(self):
        self.tmp.cleanup()

    def run_ws(self, *args):
        p = subprocess.run([sys.executable, "-I", str(WORKSHOP_BIN), *args, "--json"],
                           env=self.env, capture_output=True, text=True)
        return json.loads(p.stdout)

    def apply(self, *args):
        """What wisp_build_apply does: the question (draft), then the change."""
        self.run_ws("draft")
        return self.run_ws("apply", *args)

    def put(self, rel, text):
        p = self.ws / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def gs(self):
        f = self.home / ".gs"
        return f.read_text() if f.exists() else ""

    def calls(self):
        f = self.home / ".calls"
        return f.read_text() if f.exists() else ""

    def test_off_by_default_and_apply_refused(self):
        self.assertEqual(self.run_ws("status"), {"on": False, "folder": str(self.ws), "changes": [],
                                                 "skipped": [], "outdated_extensions": [], "gnome": None})
        self.assertIn("off", self.apply("Something")["error"])

    def test_apply_links_everything_and_undo_takes_it_back(self):
        self.assertTrue(self.run_ws("on")["on"])
        self.put("apps/timer.desktop", "[Desktop Entry]\nName=Timer\nExec=timer\nType=Application\n")
        self.put("bin/timer", "#!/bin/sh\necho ok\n")
        self.put("extensions/clock@will/metadata.json", '{"uuid": "clock@will", "name": "Clock"}')
        self.put("services/tidy.timer", "[Timer]\nOnCalendar=daily\n[Install]\nWantedBy=timers.target\n")
        self.put("settings.ini", "# mine\norg.gnome.desktop.interface clock-show-seconds = true\n")
        r = self.apply("Add a timer", "You asked for one")
        self.assertEqual(r["notes"], ["logout"])
        kinds = {t["kind"] for t in r["touches"]}
        self.assertTrue({"App", "Command", "Desktop add-on", "Background job", "Setting"} <= kinds)

        app = self.home / ".local/share/applications/timer.desktop"
        self.assertTrue(app.is_symlink())
        self.assertIn("workshop-live", os.readlink(app))
        self.assertTrue(os.access(self.home / ".local/bin/timer", os.X_OK))
        self.assertIn("enabled-extensions=['clock@will']", self.gs())
        self.assertIn("clock-show-seconds=true", self.gs())
        self.assertIn("enable --now tidy.timer", self.calls())

        changes = self.run_ws("status")["changes"]
        self.assertEqual([c["title"] for c in changes], ["Add a timer"])
        self.assertEqual(changes[0]["why"], "You asked for one")

        r = self.run_ws("undo", changes[0]["id"])
        self.assertNotIn("error", r)
        self.assertFalse(app.exists() or app.is_symlink())
        self.assertIn("enabled-extensions=[]", self.gs())
        self.assertIn("clock-show-seconds=false", self.gs())  # the value before Will
        self.assertIn("disable --now tidy.timer", self.calls())
        self.assertTrue(self.run_ws("status")["changes"][0]["undone"])
        self.assertIn("already undone", self.run_ws("undo", changes[0]["id"])["error"])

    def test_drafts_are_not_live_until_applied(self):
        self.run_ws("on")
        self.put("bin/one", "#!/bin/sh\n")
        self.apply("One")
        self.put("bin/one", "#!/bin/sh\necho draft\n")
        self.put("bin/two", "#!/bin/sh\n")
        live = self.home / ".local/share/wisp/workshop-live/bin/one"
        self.assertEqual(live.read_text(), "#!/bin/sh\n")
        self.assertFalse((self.home / ".local/bin/two").exists())

    def test_off_keeps_what_was_built(self):
        self.run_ws("on")
        self.put("bin/hello", "#!/bin/sh\n")
        self.apply("Hello")
        self.assertEqual(self.run_ws("off"), {"on": False, "notes": []})
        self.assertTrue((self.home / ".local/bin/hello").is_symlink())
        self.assertIn("off", self.apply("More")["error"])
        # ...and can still be undone while off.
        cid = self.run_ws("status")["changes"][0]["id"]
        self.assertNotIn("error", self.run_ws("undo", cid))
        self.assertFalse((self.home / ".local/bin/hello").is_symlink())

    def test_undo_of_an_older_change_with_a_draft_waiting(self):
        self.run_ws("on")
        self.put("bin/a", "#!/bin/sh\n")
        self.apply("A")
        self.put("bin/b", "#!/bin/sh\n")
        self.apply("B")
        self.put("bin/draft", "#!/bin/sh\n")
        a = [c for c in self.run_ws("status")["changes"] if c["title"] == "A"][0]
        self.assertNotIn("error", self.run_ws("undo", a["id"]))
        self.assertFalse((self.home / ".local/bin/a").exists())
        self.assertTrue((self.home / ".local/bin/b").is_symlink())
        self.assertTrue((self.ws / "bin/draft").exists())  # the draft came back

    def test_undo_refused_when_a_later_change_builds_on_it(self):
        self.run_ws("on")
        self.put("bin/a", "#!/bin/sh\n")
        self.apply("A")
        self.put("bin/a", "#!/bin/sh\necho v2\n")
        self.apply("A, better")
        first = self.run_ws("status")["changes"][-1]
        self.assertIn("later change", self.run_ws("undo", first["id"])["error"])
        self.assertEqual(os.path.realpath(self.home / ".local/bin/a"),
                         os.path.realpath(self.home / ".local/share/wisp/workshop-live/bin/a"))

    def test_wont_replace_wisp_or_files_that_are_not_wills(self):
        self.run_ws("on")
        self.put("extensions/wisp-spotlight@dinovlazar.github.io/metadata.json",
                 '{"uuid": "wisp-spotlight@dinovlazar.github.io"}')
        self.assertIn("part of Wisp", self.apply("Replace the spotlight")["error"])
        (self.ws / "extensions/wisp-spotlight@dinovlazar.github.io/metadata.json").unlink()
        (self.ws / "extensions/wisp-spotlight@dinovlazar.github.io").rmdir()

        mine = self.home / ".local/bin/tool"
        mine.parent.mkdir(parents=True)
        mine.write_text("the user's own")
        self.put("bin/tool", "#!/bin/sh\n")
        self.assertIn("isn't Will's", self.apply("Tool")["error"])
        self.assertEqual(mine.read_text(), "the user's own")
        self.assertEqual(self.run_ws("status")["changes"], [])  # nothing half-applied
        self.assertTrue((self.ws / "bin/tool").exists())  # the draft stays

    def test_bad_setting_and_bad_ids(self):
        self.run_ws("on")
        self.put("settings.ini", "org.gnome.desktop.interface no-such-key = 1\n")
        self.assertIn("no setting", self.apply("Bad")["error"])
        self.assertIn("isn't one of", self.run_ws("undo", "; rm -rf ~")["error"])
        self.assertIn("isn't one of", self.run_ws("undo", "abcdef1234")["error"])

    # --- Asking first: the draft the user said yes to is what goes live (BLD-10)

    def test_draft_lists_the_change_and_apply_makes_it_live(self):
        self.run_ws("on")
        self.put("bin/one", "#!/bin/sh\n")
        self.put("notes/old.txt", "keep me\n")
        self.apply("One")
        self.put("bin/two", "#!/bin/sh\n")
        self.put("bin/one", "#!/bin/sh\necho better\n")
        (self.ws / "notes/old.txt").rename(self.ws / "notes/new.txt")
        d = self.run_ws("draft")
        self.assertRegex(d["tree"], r"^[0-9a-f]{40}$")
        self.assertIn({"path": "bin/two", "change": "added"}, d["changes"])
        self.assertIn({"path": "bin/one", "change": "changed"}, d["changes"])
        self.assertIn({"path": "notes/new.txt", "change": "renamed", "from": "notes/old.txt"}, d["changes"])
        self.assertEqual(self.git("diff", "--cached", "--name-only"), "")  # nothing staged by asking
        r = self.run_ws("apply", "Two")
        self.assertNotIn("error", r)
        self.assertTrue((self.home / ".local/bin/two").is_symlink())
        self.assertEqual(self.run_ws("draft")["changes"], [])

    def test_a_draft_changed_after_the_yes_is_refused(self):
        self.run_ws("on")
        self.put("bin/one", "#!/bin/sh\necho approved\n")
        self.run_ws("draft")
        self.put("bin/one", "#!/bin/sh\necho something else\n")
        self.assertIn("changed after you said yes", self.run_ws("apply", "One")["error"])
        self.assertEqual(self.run_ws("status")["changes"], [])
        self.assertFalse((self.home / ".local/bin/one").exists())
        self.assertEqual(self.git("diff", "--cached", "--name-only"), "")  # unstaged; the draft stays
        self.assertTrue((self.ws / "bin/one").exists())
        # The answer was used up: asking again is the only way on.
        self.assertIn("Ask the user first", self.run_ws("apply", "One")["error"])
        self.assertNotIn("error", self.apply("One"))

    def test_apply_without_a_draft_is_refused_and_a_draft_is_used_once(self):
        self.run_ws("on")
        self.put("bin/one", "#!/bin/sh\n")
        self.assertIn("Ask the user first", self.run_ws("apply", "One")["error"])
        self.assertNotIn("error", self.apply("One"))
        self.put("bin/two", "#!/bin/sh\n")
        self.assertIn("Ask the user first", self.run_ws("apply", "Two")["error"])
        self.assertFalse((self.home / ".local/bin/two").exists())

    def test_draft_while_off(self):
        self.assertEqual(self.run_ws("draft"), {"error": "Self-building is off."})

    # --- Links, git and names (BLD-07, BLD-09)

    def test_links_out_of_the_workshop_are_refused(self):
        self.run_ws("on")
        self.put("notes/hello.sh", "#!/bin/sh\necho approved\n")
        (self.ws / "bin").mkdir()
        # The BLD-07 trick: a full path back into the draft.
        os.symlink(self.ws / "notes/hello.sh", self.ws / "bin/hello")
        self.assertIn("links to a file outside the workshop: bin/hello", self.run_ws("draft")["error"])
        self.assertIn("outside the workshop", self.run_ws("apply", "Hello")["error"])
        (self.ws / "bin/hello").unlink()
        os.symlink("../../../../../../../etc/hosts", self.ws / "notes/hosts")
        self.assertIn("notes/hosts", self.apply("Hosts")["error"])
        (self.ws / "notes/hosts").unlink()
        # A link that stays inside is fine, and goes live inside the live copy.
        os.symlink("../notes/hello.sh", self.ws / "bin/hello")
        self.assertNotIn("error", self.apply("Hello"))
        live = self.home / ".local/share/wisp/workshop-live"
        self.assertEqual(os.path.realpath(self.home / ".local/bin/hello"), os.path.realpath(live / "notes/hello.sh"))
        self.put("notes/hello.sh", "#!/bin/sh\necho UNAPPROVED\n")
        self.assertIn("approved", (self.home / ".local/bin/hello").read_text())

    def test_git_hooks_in_the_workshop_never_run(self):
        self.run_ws("on")
        ran = self.home / "hook-ran"
        for hook in ("pre-commit", "post-commit", "prepare-commit-msg", "commit-msg", "post-checkout",
                     "pre-auto-gc", "post-rewrite", "reference-transaction"):
            h = self.ws / ".git/hooks" / hook
            h.parent.mkdir(parents=True, exist_ok=True)
            h.write_text(f"#!/bin/sh\ntouch '{ran}'\n")
            h.chmod(0o755)
        self.put("bin/one", "#!/bin/sh\n")
        self.assertNotIn("error", self.apply("One"))
        self.put("bin/two", "#!/bin/sh\n")  # a waiting draft makes undo stash it
        cid = self.run_ws("status")["changes"][0]["id"]
        self.assertNotIn("error", self.run_ws("undo", cid))
        self.assertFalse(ran.exists())

    def test_changed_git_settings_stop_the_workshop(self):
        self.run_ws("on")
        self.put("bin/one", "#!/bin/sh\n")
        config = self.ws / ".git/config"
        before = config.read_text()
        for extra in ("[core]\n\tfsmonitor = touch ran\n", "[core]\n\thooksPath = /tmp\n",
                      '[filter "x"]\n\tclean = touch ran\n', "[include]\n\tpath = /tmp/x\n",
                      "[core]\n\tworktree = /tmp\n", '[diff "x"]\n\ttextconv = cat\n'):
            config.write_text(before + extra)
            self.assertIn("git settings were changed", self.run_ws("draft")["error"], extra)
            self.assertIn("git settings were changed", self.run_ws("apply", "One")["error"], extra)
        config.write_text(before)
        self.assertNotIn("error", self.apply("One"))

    def test_wont_take_the_name_of_a_part_of_wisp_or_the_system(self):
        self.run_ws("on")
        for rel, text in (("bin/ls", "#!/bin/sh\n"),
                          ("services/wisp-engine.service", "[Service]\nExecStart=/bin/true\n"),
                          ("apps/io.github.dinovlazar.Wisp.desktop", "[Desktop Entry]\nName=Wisp\n"),
                          ("autostart/wisp-anything.desktop", "[Desktop Entry]\nName=X\n"),
                          ("will-tools/wisp-autonomy/plugin.yaml", "name: wisp-autonomy\n"),
                          ("extensions/my-clock@dinovlazar.github.io/metadata.json",
                           '{"uuid": "my-clock@dinovlazar.github.io"}')):
            self.put(rel, text)
            err = self.apply("Shadow")["error"]
            self.assertIn("part of Wisp or your system", err, rel)
            shutil.rmtree(self.ws / rel.split("/")[0])
        self.assertEqual(self.run_ws("status")["changes"], [])

    def test_settings_that_switch_wisp_off_are_refused(self):
        self.run_ws("on")
        for line in ("org.gnome.shell enabled-extensions = []", "org.gnome.shell disable-user-extensions = true",
                     "org.gnome.shell disabled-extensions = ['wisp-spotlight@dinovlazar.github.io']",
                     "io.github.dinovlazar.Wisp level = 'free'"):
            self.put("settings.ini", line + "\n")
            self.assertIn("switches parts of Wisp on or off", self.apply("Setting")["error"], line)
        self.assertNotIn("enabled-extensions", self.gs())

    def git(self, *args):
        env = dict(self.env, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        return subprocess.run(["git", *args], cwd=self.ws, env=env, capture_output=True, text=True).stdout.strip()


class WorkshopLock(unittest.TestCase):
    """One command at a time: a second one waits, then gives up (BLD-10)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        home = Path(self.tmp.name) / "home"
        home.mkdir()
        with mock.patch.dict(os.environ, {"HOME": str(home)}):
            loader = importlib.machinery.SourceFileLoader("wisp_workshop_lock", str(WORKSHOP_BIN))
            spec = importlib.util.spec_from_loader("wisp_workshop_lock", loader)
            self.mod = importlib.util.module_from_spec(spec)
            loader.exec_module(self.mod)
        self.assertTrue(str(self.mod.LOCK).startswith(str(home)))
        self.mod.LOCK_WAIT = 0.2
        self.mod.DRAFT_LOCK_WAIT = 0.2

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_second_command_waits_then_gives_up(self):
        self.mod.LOCK.parent.mkdir(parents=True)
        with open(self.mod.LOCK, "w") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(self.mod.main(["on", "--json"]), 1)
            self.assertIn("Another change is still running", json.loads(out.getvalue())["error"])
            self.assertFalse(self.mod.SWITCH.exists())
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(self.mod.main(["status", "--json"]), 0)  # status never waits
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.mod.main(["off", "--json"]), 0)

    def test_a_draft_that_cannot_wait_forgets_the_older_question(self):
        # The popup's question has 30 s in all, so a draft waits less, and an
        # older question's tree is dropped even when it gives up (BLD-10).
        self.mod.ASKED.parent.mkdir(parents=True, exist_ok=True)
        self.mod.ASKED.write_text('{"tree": "old"}')
        self.mod.LOCK.parent.mkdir(parents=True, exist_ok=True)
        with open(self.mod.LOCK, "w") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(self.mod.main(["draft", "--json"]), 1)
            self.assertIn("Another change is still running", json.loads(out.getvalue())["error"])
        self.assertFalse(self.mod.ASKED.exists())


class Plugin(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location("wisp_self_building", PLUGIN / "__init__.py")
        self.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.mod)
        self.tmp = tempfile.TemporaryDirectory()
        self.mod.SWITCH = str(Path(self.tmp.name) / "self-building.json")

    def tearDown(self):
        self.tmp.cleanup()

    def switch(self, on):
        Path(self.mod.SWITCH).write_text(json.dumps({"on": on}))

    def test_off_by_default(self):
        self.assertFalse(self.mod.is_on())
        Path(self.mod.SWITCH).write_text("not json")
        self.assertFalse(self.mod.is_on())
        self.switch(True)
        self.assertTrue(self.mod.is_on())

    def test_note_once_per_chat_and_again_when_switched(self):
        first = self.mod._on_pre_llm_call(session_id="a")
        self.assertIn("Self-building is OFF", first["context"])
        self.assertIsNone(self.mod._on_pre_llm_call(session_id="a"))
        self.assertIn("OFF", self.mod._on_pre_llm_call(session_id="b")["context"])
        self.switch(True)
        self.assertIn("Self-building is ON", self.mod._on_pre_llm_call(session_id="a")["context"])
        self.assertIsNone(self.mod._on_pre_llm_call(session_id="a"))

    def test_registers_three_tools_and_the_note(self):
        seen = {}

        class Ctx:
            def register_tool(self, **kw):
                seen[kw["name"]] = kw

            def register_hook(self, name, fn):
                seen["hook:" + name] = fn

        self.mod.register(Ctx())
        self.assertEqual(set(seen), {"wisp_build_apply", "wisp_build_undo", "wisp_build_list", "hook:pre_llm_call"})
        self.assertNotIn("check_fn", seen["wisp_build_apply"])  # see the module's docstring
        self.assertEqual(seen["wisp_build_apply"]["schema"]["parameters"]["required"], ["title"])

    def test_paths_are_fixed(self):
        # No environment variable can point the plugin at another helper or
        # switch (BLD-V03, SEC-06).
        with mock.patch.dict(os.environ, {"WISP_WORKSHOP_BIN": "/tmp/x", "WISP_SELF_BUILDING_SWITCH": "/tmp/on.json"}):
            spec = importlib.util.spec_from_file_location("wisp_self_building_env", PLUGIN / "__init__.py")
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        self.assertEqual(mod.WORKSHOP_BIN, "/usr/libexec/wisp/wisp-workshop")
        self.assertEqual(mod.SWITCH, "~/.config/wisp/self-building.json")

    def test_tool_turns_notes_into_words_for_will(self):
        out = json.loads(self.mod._with_notes('{"id": "abc", "notes": ["logout"]}'))
        self.assertIn("log out", out["tell_user"][0])


if __name__ == "__main__":
    unittest.main()
