"""Tests for self-building (Phase 4.06): wisp-workshop and the Hermes plugin.

Run: python3 -m unittest discover -s tests

wisp-workshop runs in a temporary home folder with stand-ins for gsettings,
systemctl and hermes, so nothing on this computer changes.
"""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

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
        self.env = {
            "HOME": str(self.home),
            "PATH": f"{t / 'bin'}:{os.environ['PATH']}",
            "WISP_SYSTEM_EXTENSIONS": str(t / "sys"),
        }
        self.ws = self.home / ".local/share/wisp/workshop"

    def tearDown(self):
        self.tmp.cleanup()

    def run_ws(self, *args):
        p = subprocess.run([sys.executable, "-I", str(WORKSHOP_BIN), *args, "--json"],
                           env=self.env, capture_output=True, text=True)
        return json.loads(p.stdout)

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
        self.assertEqual(self.run_ws("status"), {"on": False, "folder": str(self.ws), "changes": []})
        self.assertIn("off", self.run_ws("apply", "Something")["error"])

    def test_apply_links_everything_and_undo_takes_it_back(self):
        self.assertTrue(self.run_ws("on")["on"])
        self.put("apps/timer.desktop", "[Desktop Entry]\nName=Timer\nExec=timer\nType=Application\n")
        self.put("bin/timer", "#!/bin/sh\necho ok\n")
        self.put("extensions/clock@will/metadata.json", '{"uuid": "clock@will", "name": "Clock"}')
        self.put("services/tidy.timer", "[Timer]\nOnCalendar=daily\n[Install]\nWantedBy=timers.target\n")
        self.put("settings.ini", "# mine\norg.gnome.desktop.interface clock-show-seconds = true\n")
        r = self.run_ws("apply", "Add a timer", "You asked for one")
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
        self.run_ws("apply", "One")
        self.put("bin/one", "#!/bin/sh\necho draft\n")
        self.put("bin/two", "#!/bin/sh\n")
        live = self.home / ".local/share/wisp/workshop-live/bin/one"
        self.assertEqual(live.read_text(), "#!/bin/sh\n")
        self.assertFalse((self.home / ".local/bin/two").exists())

    def test_off_keeps_what_was_built(self):
        self.run_ws("on")
        self.put("bin/hello", "#!/bin/sh\n")
        self.run_ws("apply", "Hello")
        self.assertEqual(self.run_ws("off"), {"on": False, "notes": []})
        self.assertTrue((self.home / ".local/bin/hello").is_symlink())
        self.assertIn("off", self.run_ws("apply", "More")["error"])
        # ...and can still be undone while off.
        cid = self.run_ws("status")["changes"][0]["id"]
        self.assertNotIn("error", self.run_ws("undo", cid))
        self.assertFalse((self.home / ".local/bin/hello").is_symlink())

    def test_undo_of_an_older_change_with_a_draft_waiting(self):
        self.run_ws("on")
        self.put("bin/a", "#!/bin/sh\n")
        self.run_ws("apply", "A")
        self.put("bin/b", "#!/bin/sh\n")
        self.run_ws("apply", "B")
        self.put("bin/draft", "#!/bin/sh\n")
        a = [c for c in self.run_ws("status")["changes"] if c["title"] == "A"][0]
        self.assertNotIn("error", self.run_ws("undo", a["id"]))
        self.assertFalse((self.home / ".local/bin/a").exists())
        self.assertTrue((self.home / ".local/bin/b").is_symlink())
        self.assertTrue((self.ws / "bin/draft").exists())  # the draft came back

    def test_undo_refused_when_a_later_change_builds_on_it(self):
        self.run_ws("on")
        self.put("bin/a", "#!/bin/sh\n")
        self.run_ws("apply", "A")
        self.put("bin/a", "#!/bin/sh\necho v2\n")
        self.run_ws("apply", "A, better")
        first = self.run_ws("status")["changes"][-1]
        self.assertIn("later change", self.run_ws("undo", first["id"])["error"])
        self.assertEqual(os.path.realpath(self.home / ".local/bin/a"),
                         str(self.home / ".local/share/wisp/workshop-live/bin/a"))

    def test_wont_replace_wisp_or_files_that_are_not_wills(self):
        self.run_ws("on")
        self.put("extensions/wisp-spotlight@dinovlazar.github.io/metadata.json",
                 '{"uuid": "wisp-spotlight@dinovlazar.github.io"}')
        self.assertIn("part of Wisp", self.run_ws("apply", "Replace the spotlight")["error"])
        (self.ws / "extensions/wisp-spotlight@dinovlazar.github.io/metadata.json").unlink()
        (self.ws / "extensions/wisp-spotlight@dinovlazar.github.io").rmdir()

        mine = self.home / ".local/bin/tool"
        mine.parent.mkdir(parents=True)
        mine.write_text("the user's own")
        self.put("bin/tool", "#!/bin/sh\n")
        self.assertIn("isn't Will's", self.run_ws("apply", "Tool")["error"])
        self.assertEqual(mine.read_text(), "the user's own")
        self.assertEqual(self.run_ws("status")["changes"], [])  # nothing half-applied
        self.assertTrue((self.ws / "bin/tool").exists())  # the draft stays

    def test_bad_setting_and_bad_ids(self):
        self.run_ws("on")
        self.put("settings.ini", "org.gnome.desktop.interface no-such-key = 1\n")
        self.assertIn("no setting", self.run_ws("apply", "Bad")["error"])
        self.assertIn("isn't one of", self.run_ws("undo", "; rm -rf ~")["error"])
        self.assertIn("isn't one of", self.run_ws("undo", "abcdef1234")["error"])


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

    def test_tool_turns_notes_into_words_for_will(self):
        out = json.loads(self.mod._with_notes('{"id": "abc", "notes": ["logout"]}'))
        self.assertIn("log out", out["tell_user"][0])


if __name__ == "__main__":
    unittest.main()
