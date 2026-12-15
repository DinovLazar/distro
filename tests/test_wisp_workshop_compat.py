"""Tests for Will's workshop after a GNOME update (GAP1-13): a setting GNOME
took away is skipped, not a wedge, and Will hears which of his add-ons may
not load on the new GNOME.

Run: python3 -m unittest discover -s tests

Uses the harness of test_wisp_self_building (a temporary home folder and
stand-ins for gsettings, systemctl and hermes), with a gsettings stand-in
that can lose a key the way a GNOME update does, and a gnome-shell one.
"""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

import test_wisp_self_building as base

# Like the base stand-in, plus: a key listed in ~/.gone is not on this
# GNOME (get and set fail, as gsettings does for a missing key); one listed
# in ~/.read-only can be read but not written; one listed in ~/.retyped
# takes no true or false any more (a GNOME update made it a choice list).
FAKE_GSETTINGS = r"""#!/bin/bash
db="$HOME/.gs"; touch "$db"
if grep -qxF "$2 $3" "$HOME/.gone" 2>/dev/null; then echo "No such key “$3”" >&2; exit 1; fi
if [ "$1" = writable ]; then
  if grep -qxF "$2 $3" "$HOME/.read-only" 2>/dev/null; then echo false; else echo true; fi; exit 0
fi
if [ "$1" = reset ]; then
  if grep -qxF "$2 $3" "$HOME/.read-only" 2>/dev/null; then echo "The key is not writable" >&2; exit 1; fi
  grep -v "^$2 $3=" "$db" > "$db.t" || true; mv "$db.t" "$db"; echo "reset $2 $3" >> "$HOME/.resets"; exit 0
fi
if [ "$1" = set ] && grep -qxF "$2 $3" "$HOME/.retyped" 2>/dev/null; then
  case "$4" in true|false) echo "gsettings: “$4” isn’t a valid value" >&2; exit 1;; esac
fi
if [ "$1" = get ]; then
  v=$(grep "^$2 $3=" "$db" | tail -1 | cut -d= -f2-)
  if [ -n "$v" ]; then echo "$v"; exit 0; fi
  case "$3" in enabled-extensions) echo "@as []";; no-such-key) exit 1;; *) echo false;; esac
else
  if grep -qxF "$2 $3" "$HOME/.read-only" 2>/dev/null; then echo "The key is not writable" >&2; exit 1; fi
  grep -v "^$2 $3=" "$db" > "$db.t" || true; mv "$db.t" "$db"; echo "$2 $3=$4" >> "$db"
fi
"""
SECONDS = "org.gnome.desktop.interface clock-show-seconds"


class WorkshopAfterGnomeUpdate(unittest.TestCase):
    # The base harness, without running the base tests a second time.
    run_ws = base.Workshop.run_ws
    apply = base.Workshop.apply
    put = base.Workshop.put
    gs = base.Workshop.gs
    tearDown = base.Workshop.tearDown

    def setUp(self):
        base.Workshop.setUp(self)
        self.bin = Path(self.tmp.name) / "bin"
        (self.bin / "gsettings").write_text(FAKE_GSETTINGS)
        self.state_file = self.home / ".local/state/wisp/workshop.json"
        self.run_ws("on")

    def gnome(self, version):
        """A gnome-shell stand-in that says which GNOME this is."""
        p = self.bin / "gnome-shell"
        p.write_text(f'#!/bin/bash\necho "GNOME Shell {version}"\n')
        p.chmod(0o755)

    def take_away(self, key):
        """What a GNOME update does to a key it drops."""
        with open(self.home / ".gone", "a") as f:
            f.write(key + "\n")

    def state(self):
        return json.loads(self.state_file.read_text())

    def test_a_setting_gnome_took_away_is_skipped_and_noted(self):
        self.put("settings.ini", f"{SECONDS} = true\n")
        self.assertNotIn("error", self.apply("Seconds"))
        self.take_away(SECONDS)
        # Will takes the line out and adds a command in the same change.
        self.put("settings.ini", "")
        self.put("bin/hello", "#!/bin/sh\n")
        r = self.apply("No seconds, and hello")
        self.assertNotIn("error", r)
        self.assertTrue((self.home / ".local/bin/hello").is_symlink(), "the rest of the change went on")
        state = self.state()
        self.assertEqual((state["settings"], state["settings_before"]), ({}, {}))
        [entry] = state["skipped"]
        self.assertEqual((entry["key"], entry["why"], entry["before"]), (SECONDS, "not on this GNOME", "false"))
        self.assertRegex(entry["at"], r"^\d{4}-\d\d-\d\dT")
        self.assertTrue(any(l["dst"].endswith("/.local/bin/hello") for l in state["links"]))
        self.assertEqual([s["key"] for s in r["skipped"]], [SECONDS], "Will hears it in the answer")
        self.assertEqual([s["key"] for s in self.run_ws("status")["skipped"]], [SECONDS])
        # Every later sync goes through, and it is noted once.
        for _ in range(2):
            self.assertEqual(self.run_ws("sync"), {"notes": []})
        self.assertEqual(len(self.state()["skipped"]), 1)

    def test_a_changed_value_for_a_setting_gnome_took_away(self):
        self.put("settings.ini", f"{SECONDS} = true\n")
        self.apply("Seconds")
        self.take_away(SECONDS)
        self.put("settings.ini", f"{SECONDS} = 'maybe'\n")
        self.assertNotIn("error", self.apply("Seconds, maybe"))
        self.assertEqual([s["key"] for s in self.state()["skipped"]], [SECONDS])
        # The live line stays, and it isn't taken for a new one that names
        # no setting: the next syncs don't stop at it.
        self.assertNotIn("error", self.run_ws("sync"))
        self.put("bin/next", "#!/bin/sh\n")
        self.assertNotIn("error", self.apply("Next"))
        # A line that is new to Will still has to name a real setting.
        self.put("settings.ini", f"{SECONDS} = 'maybe'\norg.gnome.desktop.interface no-such-key = 1\n")
        self.assertIn("no setting", self.apply("Bad")["error"])
        self.assertNotIn("error", self.run_ws("sync"))

    def test_undo_of_a_change_whose_setting_is_gone_finishes(self):
        self.put("settings.ini", f"{SECONDS} = true\n")
        self.apply("Seconds")
        self.take_away(SECONDS)
        cid = self.run_ws("status")["changes"][0]["id"]
        r = self.run_ws("undo", cid)
        self.assertNotIn("error", r)
        self.assertEqual([s["key"] for s in r["skipped"]], [SECONDS])
        self.assertTrue(self.run_ws("status")["changes"][0]["undone"])
        self.assertEqual(self.state()["settings"], {})
        self.assertNotIn("error", self.run_ws("sync"))

    def retype(self, key):
        """What a GNOME update does to a key it keeps with other values."""
        with open(self.home / ".retyped", "a") as f:
            f.write(key + "\n")

    def test_undo_of_a_setting_gnome_changed_gets_gnomes_default(self):
        self.put("settings.ini", f"{SECONDS} = true\n")
        self.apply("Seconds")
        self.retype(SECONDS)
        r = self.run_ws("undo", self.run_ws("status")["changes"][0]["id"])
        self.assertNotIn("error", r)
        self.assertIn(f"reset {SECONDS}", (self.home / ".resets").read_text())
        [entry] = self.state()["skipped"]
        self.assertEqual((entry["key"], entry["why"], entry["before"]), (SECONDS, "changed in this GNOME", "false"))
        self.assertEqual(self.state()["settings"], {})
        self.assertNotIn("error", self.run_ws("sync"))

    def test_a_new_value_for_a_setting_gnome_changed_is_skipped(self):
        self.put("settings.ini", f"{SECONDS} = true\n")
        self.apply("Seconds")
        self.retype(SECONDS)
        self.put("settings.ini", f"{SECONDS} = false\n")
        self.assertNotIn("error", self.apply("No seconds"))
        self.assertEqual([(s["key"], s["why"]) for s in self.state()["skipped"]], [(SECONDS, "changed in this GNOME")])
        self.assertNotIn("error", self.run_ws("sync"))
        # A line that is new to Will still needs a value the setting takes.
        other = "org.gnome.desktop.interface show-battery-percentage"
        self.retype(other)
        self.put("settings.ini", f"{SECONDS} = false\n{other} = true\n")
        self.assertIn("valid value", self.apply("Battery")["error"])

    def test_a_skipped_setting_is_put_back_when_gnome_has_it_again(self):
        # Undone while this GNOME lacked it, then a rollback to a GNOME
        # that has it: the value from before Will goes back.
        self.put("settings.ini", f"{SECONDS} = true\n")
        self.apply("Seconds")
        self.take_away(SECONDS)
        self.run_ws("undo", self.run_ws("status")["changes"][0]["id"])
        self.assertIn(f"{SECONDS}=true", self.gs())
        (self.home / ".gone").unlink()
        self.assertNotIn("error", self.run_ws("sync"))
        self.assertIn("clock-show-seconds=false", self.gs())
        self.assertEqual(self.state()["skipped"], [])

    def test_a_failed_apply_keeps_what_its_sync_already_undid(self):
        # State is saved after each step: an apply that fails halfway is
        # put back as it was, links included.
        self.put("bin/a", "#!/bin/sh\n")
        self.put("settings.ini", f"{SECONDS} = true\n")
        self.apply("A and seconds")
        (self.home / ".read-only").write_text(SECONDS + "\n")  # there, but can't be written
        (self.ws / "bin/a").unlink()
        self.put("settings.ini", "")
        self.assertIn("not writable", self.apply("Neither")["error"])
        self.assertTrue((self.home / ".local/bin/a").is_symlink(), "linked again by the recovery")
        self.assertEqual(self.state()["settings"], {SECONDS: "true"})
        self.assertEqual(self.state()["skipped"], [])

    def test_outdated_extensions_name_the_ones_without_this_gnome(self):
        self.put("extensions/old@will/metadata.json", '{"uuid": "old@will", "shell-version": ["50", "51"]}')
        self.put("extensions/new@will/metadata.json", '{"uuid": "new@will", "shell-version": ["51", "52"]}')
        self.put("extensions/bad@will/metadata.json", '{"uuid": "bad@will"}')
        self.assertNotIn("error", self.apply("Add-ons"))
        self.gnome("52.1")
        s = self.run_ws("status")
        self.assertEqual((sorted(s["outdated_extensions"]), s["gnome"]), (["bad@will", "old@will"], 52))
        # GNOME's own reading: an entry that starts with the major.
        self.gnome("51.3")
        self.assertEqual(sorted(self.run_ws("status")["outdated_extensions"]), ["bad@will"])
        # Which GNOME this is can't be told: nothing to say.
        (self.bin / "gnome-shell").write_text("#!/bin/sh\nexit 1\n")
        self.assertEqual(self.run_ws("status")["outdated_extensions"], [])

    def test_status_keeps_its_old_keys(self):
        s = self.run_ws("status")
        self.assertTrue({"on", "folder", "changes", "skipped", "outdated_extensions"} <= set(s))
        self.assertEqual((s["on"], s["folder"], s["changes"], s["skipped"], s["outdated_extensions"]),
                         (True, str(self.ws), [], [], []))


class PluginHeadsUp(unittest.TestCase):
    """The self-building plugin tells Will what a GNOME update left him."""

    STATUS = {"on": True, "changes": [], "gnome": 52, "outdated_extensions": ["old@will"],
              "skipped": [{"key": SECONDS, "why": "not on this GNOME", "at": "2026-12-07T00:00:00+00:00"}]}

    def setUp(self):
        spec = importlib.util.spec_from_file_location("wisp_self_building_compat", base.PLUGIN / "__init__.py")
        self.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.mod)
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.mod.SWITCH = str(t / "self-building.json")
        self.mod.STATE = str(t / "workshop.json")
        self.ran = t / "ran"
        fake = t / "wisp-workshop"
        fake.write_text(f"#!/bin/sh\necho \"$@\" >> '{self.ran}'\ncat <<'EOF'\n{json.dumps(self.STATUS)}\nEOF\n")
        fake.chmod(0o755)
        self.mod.WORKSHOP_BIN = str(fake)

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_lines(self):
        lines = self.mod._compat_lines(self.STATUS)
        self.assertEqual(lines, [
            "These desktop add-ons you built may not work on GNOME 52: old@will. Offer to update them.",
            f"Some settings you changed are gone or work differently on this GNOME and were skipped: {SECONDS}.",
        ])
        self.assertEqual(self.mod._compat_lines({"on": True, "skipped": [], "outdated_extensions": []}), [])

    def test_tool_answers_carry_them(self):
        out = json.loads(self.mod.build_list({}))
        self.assertEqual(len(out["heads_up"]), 2)
        self.assertNotIn("heads_up", json.loads(self.mod._with_notes('{"id": "abc", "notes": []}')))

    def test_a_chat_hears_them_only_when_there_is_something_to_check(self):
        # Nothing built: the workshop isn't even asked.
        note = self.mod._on_pre_llm_call(session_id="a")["context"]
        self.assertNotIn("GNOME 52", note)
        self.assertFalse(self.ran.exists())
        Path(self.mod.STATE).write_text(json.dumps(
            {"links": [{"kind": "extensions", "src": "/x/old@will", "dst": "/y/old@will"}], "skipped": []}))
        note = self.mod._on_pre_llm_call(session_id="b")["context"]
        self.assertIn("Self-building is OFF", note)
        self.assertIn("may not work on GNOME 52: old@will", note)
        self.assertIn(f"were skipped: {SECONDS}", note)
        self.assertEqual(self.ran.read_text(), "status --json\n")


if __name__ == "__main__":
    unittest.main()
