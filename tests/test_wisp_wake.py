"""Tests for "Hey Will", the wake word (D-2.02-4): /usr/libexec/wisp/wisp-wake
and its user service.

Run: python3 -m unittest discover -s tests

Hermes's listener, the microphone and the API server are stand-ins here. The
real sherpa keyword spotter was checked by hand against Hermes v0.23.6 with
the baked-in model: it fires for the phrase and stays quiet for others.
"""

import importlib.machinery
import importlib.util
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "system_files/usr/libexec/wisp/wisp-wake"
UNIT = ROOT / "system_files/usr/lib/systemd/user/wisp-wake.service"
BUILD = ROOT / "build_files/hermes-build.sh"


def load():
    loader = importlib.machinery.SourceFileLoader("wisp_wake", str(HELPER))
    spec = importlib.util.spec_from_loader("wisp_wake", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


class Phrase(unittest.TestCase):
    def setUp(self):
        self.w = load()

    def test_clean_phrase(self):
        self.assertEqual(self.w.clean_phrase("Hey Will"), "hey will")
        self.assertEqual(self.w.clean_phrase("  OK,  computer! "), "ok computer")
        self.assertEqual(self.w.clean_phrase("will"), "")  # one word fires too easily
        self.assertEqual(self.w.clean_phrase("a b c d e"), "")
        self.assertEqual(self.w.clean_phrase("héy wíll"), "h y w ll")  # only plain letters
        self.assertEqual(self.w.clean_phrase(""), "")

    def test_read_config(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": d}):
            self.assertEqual(self.w.read_config(), {"on": False, "phrase": "hey will", "sensitivity": 0.5})
            p = Path(d) / "wisp" / "wake.json"
            p.parent.mkdir()
            p.write_text(json.dumps({"on": True, "phrase": "Hello Fox", "sensitivity": 9}))
            self.assertEqual(self.w.read_config(), {"on": True, "phrase": "hello fox", "sensitivity": 1.0})
            p.write_text(json.dumps({"on": "yes", "phrase": "x"}))  # only true turns it on
            self.assertEqual(self.w.read_config()["on"], False)
            self.assertEqual(self.w.read_config()["phrase"], "hey will")
            p.write_text("not json")
            self.assertEqual(self.w.read_config()["on"], False)

    def test_engine_config_is_local_and_one_phrase(self):
        cfg = self.w.engine_config("hey will", 0.5)
        self.assertEqual(cfg["provider"], "sherpa")
        self.assertFalse(cfg["profile_routing"])  # Hermes's other profiles don't wake Wisp
        self.assertEqual(cfg["capture"], "local")
        self.assertTrue(cfg["sherpa"]["model_dir"].startswith("/usr/lib/wisp/hermes/wake-models/"))


class Recorder(unittest.TestCase):
    def setUp(self):
        self.w = load()

    def run_levels(self, levels):
        rec = self.w.Recorder()
        for i, level in enumerate(levels):
            state = rec.feed(level)
            if state in ("done", "nothing"):
                return state, i, rec
        return state, len(levels), rec

    def test_talking_then_a_pause_ends_it(self):
        levels = [100] * 3 + [3000] * 20 + [100] * 30
        state, i, rec = self.run_levels(levels)
        self.assertEqual(state, "done")
        self.assertTrue(rec.heard)
        self.assertEqual(i, 3 + 20 + 12 - 1)  # 1.2 s of quiet after the last word

    def test_silence_gives_up(self):
        state, i, rec = self.run_levels([100] * 200)
        self.assertEqual(state, "nothing")
        self.assertFalse(rec.heard)
        self.assertEqual(i + 1, 60)  # 6 s

    def test_never_more_than_twenty_seconds(self):
        state, i, _ = self.run_levels([100] + [5000] * 400)
        self.assertEqual(state, "done")
        self.assertEqual(i + 1, 200)

    def test_noisy_room_needs_louder_speech(self):
        state, _, rec = self.run_levels([900] * 3 + [1500] * 70)
        self.assertEqual(state, "nothing")  # under 3 times the room's noise


class AskWill(unittest.TestCase):
    def setUp(self):
        self.w = load()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        home = Path(self.tmp.name) / ".hermes"
        home.mkdir()
        (home / ".env").write_text("API_SERVER_PORT=8650\nAPI_SERVER_KEY='abc'\n")
        self.env = mock.patch.dict(os.environ, {"HERMES_HOME": str(home)})
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_api_from_env_file(self):
        self.assertEqual(self.w.api(), ("http://127.0.0.1:8650", "abc"))

    def test_new_chat_id_shape(self):
        import re
        self.assertRegex(self.w.new_chat_id(), re.compile(r"^wisp-\d{10}-[0-9a-f]{6}$"))

    def test_ask_will_starts_a_run_and_announces_it(self):
        sent = {}

        class Res:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return b'{"run_id": "run_1"}'

        def urlopen(req, timeout):
            sent["url"] = req.full_url
            sent["auth"] = req.get_header("Authorization")
            sent["body"] = json.loads(req.data)
            return Res()

        announced = []
        with mock.patch.object(self.w.urllib.request, "urlopen", urlopen), \
                mock.patch.object(self.w, "announce", lambda *a: announced.append(a)):
            session, run = self.w.ask_will("open my notes")
        self.assertEqual(sent["url"], "http://127.0.0.1:8650/v1/runs")
        self.assertEqual(sent["auth"], "Bearer abc")
        self.assertEqual(sent["body"], {"input": "open my notes", "session_id": session})
        self.assertEqual(run, "run_1")
        self.assertEqual(announced, [(session, "run_1", "open my notes")])

    def test_announce_keeps_the_newest_thirty(self):
        run_dir = Path(self.tmp.name) / "run"
        real = Path

        def fake_path(*parts):
            if parts and parts[0] == "/run/user":
                return real(run_dir, *parts[1:])
            return real(*parts)

        with mock.patch.object(self.w, "Path", fake_path):
            for i in range(35):
                self.w.announce(f"s{i}", f"r{i}", "x" * 100)
        f = run_dir / str(os.getuid()) / "wisp" / "auto-runs.json"
        data = json.loads(f.read_text())
        self.assertEqual(data["version"], 1)
        self.assertEqual(len(data["runs"]), 30)
        self.assertEqual(data["runs"][-1]["session"], "s34")
        self.assertEqual(len(data["runs"][-1]["title"]), 80)
        self.assertEqual(f.stat().st_mode & 0o777, 0o600)


class Heard(unittest.TestCase):
    """What happens after the phrase: each way it can end says so."""

    def setUp(self):
        self.w = load()
        self.notes = []
        self.w.notify = lambda summary, body="", replace="": (self.notes.append(summary), "7")[1]
        self.scratch = tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)

    def heard(self, recorded=True, text="hello", fail=None):
        asked = []

        def record(path):
            Path(path).write_bytes(b"wav")
            return recorded

        def ask(t):
            if fail:
                raise RuntimeError(fail)
            asked.append(t)

        with mock.patch.object(self.w, "record_command", record), \
                mock.patch.object(self.w, "transcribe", lambda p: text), \
                mock.patch.object(self.w, "ask_will", ask):
            self.w.heard(Path(self.scratch.name))
        self.assertEqual(list(Path(self.scratch.name).iterdir()), [])  # recording deleted
        return asked

    def test_asks_will(self):
        self.assertEqual(self.heard(text="what's on today"), ["what's on today"])
        self.assertEqual(self.notes, ["Listening…", "Asked Will"])

    def test_nothing_said(self):
        self.assertEqual(self.heard(recorded=False), [])
        self.assertEqual(self.notes[-1], "Didn’t hear anything")

    def test_no_words(self):
        self.assertEqual(self.heard(text=""), [])
        self.assertEqual(self.notes[-1], "Didn’t catch that")

    def test_engine_down(self):
        self.heard(fail="Will isn't set up yet")
        self.assertEqual(self.notes[-1], "Couldn’t ask Will")


class Listen(unittest.TestCase):
    def setUp(self):
        self.w = load()

    def test_off_does_nothing(self):
        fake = types.ModuleType("speech.wake_word.listener")
        fake._build_engine = mock.Mock()
        with mock.patch.dict(sys.modules, {"speech": types.ModuleType("speech"),
                                           "speech.wake_word": types.ModuleType("speech.wake_word"),
                                           "speech.wake_word.listener": fake}), \
                mock.patch.object(self.w, "read_config", lambda: {"on": False, "phrase": "hey will", "sensitivity": .5}):
            sys.modules["speech.wake_word"].listener = fake
            self.assertEqual(self.w.listen(), 0)
        fake._build_engine.assert_not_called()

    def test_check_refuses_a_bad_phrase(self):
        out = []
        with mock.patch("builtins.print", lambda s: out.append(s)):
            self.assertEqual(self.w.check("x"), 1)
        self.assertIn("two to four", json.loads(out[0])["error"])


class Image(unittest.TestCase):
    def test_service_is_not_enabled_by_default(self):
        unit = UNIT.read_text()
        self.assertIn("ExecStart=/usr/libexec/wisp/wisp-wake\n", unit)
        self.assertIn("WantedBy=default.target", unit)
        presets = list((ROOT / "system_files").rglob("*.preset"))
        for p in presets:
            self.assertNotIn("wisp-wake", p.read_text())
        self.assertNotIn("wisp-wake", (ROOT / "build_files/build.sh").read_text())

    def test_model_is_pinned_and_the_extra_is_built(self):
        build = BUILD.read_text()
        self.assertIn("wake-sherpa)", build)
        self.assertIn("WAKE_MODEL_SHA256=f170013b4716e41b62b9bfd809687c207cef798ef9bc6534d524e17af9b6561a", build)
        self.assertIn("sha256sum --check", build)
        self.assertIn('"$ROOT/wake-models"', build)

    def test_helper_is_executable(self):
        self.assertTrue(os.access(HELPER, os.X_OK))


if __name__ == "__main__":
    unittest.main()
