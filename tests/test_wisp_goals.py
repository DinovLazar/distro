"""Tests for goals and loops in Wisp's chats (D-3.01-9): the wisp-goals Hermes
plugin, the wisp-goals helper, the extension's auto-run list and the autonomy
rules for the two tools.

Run: python3 -m unittest discover -s tests

Hermes's GoalManager and LoopManager are stand-ins here, so no Hermes is
needed; the real ones were driven end to end against Hermes v0.23.6 by hand.
"""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "system_files/usr/share/wisp/hermes-plugins/wisp-goals/__init__.py"
HELPER = ROOT / "system_files/usr/libexec/wisp/wisp-goals"
EXT = ROOT / "system_files/usr/share/gnome-shell/extensions/wisp-spotlight@dinovlazar.github.io"
POLICY = ROOT / "system_files/usr/share/wisp/hermes-plugins/wisp-autonomy/policy.py"


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod  # dataclasses look their module up
    spec.loader.exec_module(mod)
    return mod


class State(types.SimpleNamespace):
    pass


class FakeGoals:
    """hermes_cli.goals with one shared store: key -> State."""

    def __init__(self):
        self.store = {}
        self.decision = {"should_continue": True, "continuation_prompt": "[Continuing toward your standing goal]"}
        self.mod = types.ModuleType("hermes_cli.goals")
        outer = self

        class GoalManager:
            def __init__(self, key, **_):
                self.key = key

            @property
            def state(self):
                return outer.store.get(self.key)

            def is_active(self):
                s = outer.store.get(self.key)
                return bool(s and s.status == "active")

            def set(self, goal, max_turns=None):
                outer.store[self.key] = State(goal=goal, status="active", max_turns=max_turns or 20)

            def pause(self, reason=""):
                outer.store[self.key].status = "paused"
                outer.store[self.key].reason = reason

            def resume(self):
                outer.store[self.key].status = "active"

            def clear(self):
                outer.store.pop(self.key, None)

            def status_line(self):
                s = outer.store.get(self.key)
                return f"{s.status}: {s.goal}" if s else "none"

            def evaluate_after_turn(self, answer, **_):
                outer.evaluated.append((self.key, answer))
                return dict(outer.decision)

        self.evaluated = []
        self.mod.GoalManager = GoalManager


class FakeLoops:
    def __init__(self):
        self.store = {}
        self.mod = types.ModuleType("hermes_cli.loops")
        outer = self
        self.completed = []

        class LoopManager:
            def __init__(self, key):
                self.key = key

            @property
            def state(self):
                return outer.store.get(self.key)

            def set(self, prompt, interval_seconds=None, times=0, until="", route=None, later=False):
                outer.store[self.key] = State(prompt=prompt, interval=interval_seconds, interval_seconds=interval_seconds or 0, times=times, until=until,
                                              route=dict(route or {}), status="active", awaiting_response=False,
                                              next_due_at=0, last_fired_at=0, mode="interval" if interval_seconds
                                              else "self_paced", later=later)

            def clear(self):
                outer.store.pop(self.key, None)

            def pause(self, reason=""):
                outer.store[self.key].status = "paused"

            def resume(self):
                outer.store[self.key].status = "active"

            def status_line(self):
                return "loop"

            def is_due(self, now=None):
                return True

            def fire_tick(self):
                s = outer.store[self.key]
                s.awaiting_response = True
                return f"[/loop wakeup #1]\n{s.prompt}"

            def abandon_tick(self):
                outer.store[self.key].awaiting_response = False
                outer.abandoned.append(self.key)

            def complete_tick(self, answer):
                outer.completed.append((self.key, answer))
                outer.store[self.key].awaiting_response = False

        self.abandoned = []
        self.mod.LoopManager = LoopManager
        self.mod.goal_blocks_loop_tick = lambda key: False
        self.mod.list_active_loops = lambda: [(k, v) for k, v in outer.store.items() if v.status == "active"]

        def parse_interval_token(token):
            units = {"s": 1, "m": 60, "h": 3600}
            try:
                return int(token[:-1]) * units[token[-1]] if token and token[-1] in units else None
            except ValueError:
                return None
        self.mod.parse_interval_token = parse_interval_token


class PluginTest(unittest.TestCase):
    def setUp(self):
        self.goals, self.loops = FakeGoals(), FakeLoops()
        pkg = types.ModuleType("hermes_cli")
        self.mods = mock.patch.dict(sys.modules, {"hermes_cli": pkg, "hermes_cli.goals": self.goals.mod,
                                                  "hermes_cli.loops": self.loops.mod})
        self.mods.start()
        self.p = load(PLUGIN, "wisp_goals_plugin")
        self.tmp = tempfile.mkdtemp()
        self.started = []
        self.p.start_run = lambda sid, text: self.started.append((sid, text)) or f"run_{len(self.started)}"
        self.p.runtime_dir = lambda: Path(self.tmp)
        self.p._platform["chat1"] = "api_server"

    def tearDown(self):
        self.mods.stop()
        shutil.rmtree(self.tmp)

    def test_goals_live_under_wisps_own_key(self):
        out = json.loads(self.p.wisp_goal({"action": "set", "goal": "tests pass"}, session_id="chat1"))
        self.assertTrue(out["ok"])
        self.assertIn("wisp:chat1", self.goals.store)
        self.assertNotIn("chat1", self.goals.store)  # Hermes's gateway step must not see it
        json.loads(self.p.wisp_goal({"action": "clear"}, session_id="chat1"))
        self.assertEqual(self.goals.store, {})

    def test_goal_needs_words(self):
        out = json.loads(self.p.wisp_goal({"action": "set", "goal": "  "}, session_id="chat1"))
        self.assertIn("error", out)

    def test_phone_chats_are_told_to_use_hermes_commands(self):
        self.p._on_pre_llm_call(session_id="tg", platform="telegram")
        out = json.loads(self.p.wisp_goal({"action": "set", "goal": "x"}, session_id="tg"))
        self.assertIn("/goal", out["error"])
        out = json.loads(self.p.wisp_loop({"action": "start", "prompt": "x"}, session_id="tg"))
        self.assertIn("/loop", out["error"])

    def test_the_note_goes_once_per_wisp_chat(self):
        self.assertIn("wisp_goal", self.p._on_pre_llm_call(session_id="c9", platform="api_server")["context"])
        self.assertIsNone(self.p._on_pre_llm_call(session_id="c9", platform="api_server"))
        self.assertIsNone(self.p._on_pre_llm_call(session_id="c10", platform="telegram"))

    def test_loop_start_reads_the_interval_and_marks_the_route(self):
        out = json.loads(self.p.wisp_loop({"action": "start", "prompt": "check it", "every": "every 10m"},
                                          session_id="chat1"))
        self.assertTrue(out["ok"])
        s = self.loops.store["wisp:chat1"]
        self.assertEqual((s.interval, s.route, s.later), (600, {"wisp": "api_server"}, True))
        self.assertIn("error", json.loads(self.p.wisp_loop({"action": "start", "prompt": "x", "every": "soonish"},
                                                           session_id="chat1")))
        self.assertIn("error", json.loads(self.p.wisp_loop({"action": "start", "prompt": "/recap"},
                                                           session_id="chat1")))
        json.loads(self.p.wisp_loop({"action": "stop"}, session_id="chat1"))
        self.assertEqual(self.loops.store, {})

    def test_a_goal_goes_on_with_a_new_run(self):
        self.goals.store["wisp:chat1"] = State(goal="ship it", status="active")
        self.p.wait_for_end = lambda run: "completed"
        self.p.latest_run = lambda sid: "run_0"
        self.p._goal_step("chat1", "run_0", "turn 1")
        self.assertEqual(self.goals.evaluated, [("wisp:chat1", "turn 1")])
        self.assertEqual(self.started, [("chat1", "[Continuing toward your standing goal]")])
        runs = json.loads((Path(self.tmp) / "auto-runs.json").read_text())["runs"]
        self.assertEqual((runs[-1]["session"], runs[-1]["run"], runs[-1]["title"]), ("chat1", "run_1", "Goal: ship it"))

    def test_a_stopped_run_pauses_the_goal(self):
        self.goals.store["wisp:chat1"] = State(goal="g", status="active")
        self.p.wait_for_end = lambda run: "cancelled"
        self.p._goal_step("chat1", "run_0", "")
        self.assertEqual(self.goals.store["wisp:chat1"].status, "paused")
        self.assertEqual(self.started, [])
        self.assertEqual(self.goals.evaluated, [])

    def test_the_users_own_message_goes_first(self):
        self.goals.store["wisp:chat1"] = State(goal="g", status="active")
        self.p.wait_for_end = lambda run: "completed"
        self.p.latest_run = lambda sid: "run_user"
        self.p._goal_step("chat1", "run_0", "answer")
        self.assertEqual(self.started, [])

    def test_a_met_goal_starts_nothing(self):
        self.goals.store["wisp:chat1"] = State(goal="g", status="active")
        self.goals.decision = {"should_continue": False, "continuation_prompt": None}
        self.p.wait_for_end = lambda run: "completed"
        self.p._goal_step("chat1", "run_0", "done")
        self.assertEqual(self.started, [])

    def test_a_due_loop_starts_its_run(self):
        self.loops.mod.LoopManager("wisp:chat1").set("check", 60, route={"wisp": "api_server"})
        self.loops.mod.LoopManager("hermes-own").set("other", 60, route={"platform": "telegram"})
        self.p.latest_run = lambda sid: ""
        self.assertEqual(self.p.loop_watch_once(now=100), ["run_1"])
        self.assertEqual(self.started, [("chat1", "[/loop wakeup #1]\ncheck")])
        # The answer completes the tick.
        self.p._loop_tick_done("chat1", "checked")
        self.assertEqual(self.loops.completed, [("wisp:chat1", "checked")])

    def test_a_loop_waits_while_will_answers(self):
        self.loops.mod.LoopManager("wisp:chat1").set("check", 60, route={"wisp": "api_server"})
        self.p.latest_run = lambda sid: "run_x"
        self.p.run_status = lambda run: "running"
        self.assertEqual(self.p.loop_watch_once(now=100), [])

    def test_a_failed_loop_run_gives_its_tick_back(self):
        self.loops.mod.LoopManager("wisp:chat1").set("check", 60, route={"wisp": "api_server"})
        self.p.latest_run = lambda sid: ""
        self.p.loop_watch_once(now=100)
        self.p.run_status = lambda run: "failed"
        self.loops.store["wisp:chat1"].next_due_at = 10**9  # not due again yet
        self.p.loop_watch_once(now=200)
        self.assertEqual(self.loops.abandoned, ["wisp:chat1"])

    def test_only_the_engine_runs_loops(self):
        with mock.patch.dict(os.environ, {"API_SERVER_ENABLED": "true"}):
            self.assertTrue(self.p.is_engine_process(["hermes", "gateway"]))
            self.assertTrue(self.p.is_engine_process(["hermes", "gateway", "run", "--replace"]))
            self.assertFalse(self.p.is_engine_process(["hermes", "chat", "-q", "x"]))
            self.assertFalse(self.p.is_engine_process(["hermes", "serve"]))
            self.assertFalse(self.p.is_engine_process(["hermes", "gateway", "stop"]))
        with mock.patch.dict(os.environ, {"API_SERVER_ENABLED": "", "HERMES_HOME": self.tmp}):
            self.assertFalse(self.p.is_engine_process(["hermes", "gateway"]))

    def test_the_api_key_comes_from_the_engine(self):
        Path(self.tmp, ".env").write_text('API_SERVER_KEY="abc"\nAPI_SERVER_PORT=9999\n')
        env = {k: v for k, v in os.environ.items() if not k.startswith("API_SERVER_")}
        with mock.patch.dict(os.environ, {**env, "HERMES_HOME": self.tmp}, clear=True):
            self.assertEqual(self.p.api(), ("http://127.0.0.1:9999", "abc"))

    def test_the_run_list_keeps_the_newest(self):
        for i in range(40):
            self.p.announce("chat1", f"run_{i}", "t")
        runs = json.loads((Path(self.tmp) / "auto-runs.json").read_text())["runs"]
        self.assertEqual(len(runs), self.p.AUTO_RUNS_KEPT)
        self.assertEqual(runs[-1]["run"], "run_39")
        self.assertEqual(oct((Path(self.tmp) / "auto-runs.json").stat().st_mode & 0o777), "0o600")


class HelperTest(unittest.TestCase):
    def test_refuses_odd_input(self):
        for args in ([], ["status"], ["explode", "goal", "c"], ["pause", "thing", "c"], ["status", "../x"]):
            out = subprocess.run([sys.executable, str(HELPER), *args], capture_output=True, text=True, timeout=30)
            self.assertEqual(out.returncode, 1, args)
            self.assertFalse(json.loads(out.stdout)["ok"])

    def test_reads_wisps_key(self):
        text = HELPER.read_text()
        self.assertIn('key = "wisp:" + session_id', text)
        plugin = PLUGIN.read_text()
        self.assertIn('KEY_PREFIX = "wisp:"', plugin)


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class AutoRunListTest(unittest.TestCase):
    def run_js(self, text, since, seen):
        code = (f"import {{newRuns}} from {json.dumps(str(EXT / 'autorunlist.js'))};"
                f"console.log(JSON.stringify(newRuns({json.dumps(text)}, {since}, new Set({json.dumps(seen)}))));")
        out = subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_new_plain_runs_only(self):
        text = json.dumps({"runs": [
            {"session": "a", "run": "r1", "title": "Goal: x", "at": 10},
            {"session": "a", "run": "r2", "title": "old", "at": 1},
            {"session": "a b", "run": "r3", "at": 20},
            {"session": "a", "run": "r4", "at": 20},
            "junk",
        ]})
        self.assertEqual(self.run_js(text, 5, ["r4"]), [{"session": "a", "run": "r1", "title": "Goal: x"}])
        self.assertEqual(self.run_js("not json", 0, []), [])

    def test_the_extension_follows_them_like_app_runs(self):
        text = (EXT / "extension.js").read_text()
        self.assertIn("import {AutoRunWatch} from './autoruns.js';", text)
        self.assertIn("new AutoRunWatch((session, run, title) => this.onAppStarted(session, run, title))", text)
        self.assertIn("this._autoRuns?.destroy();", text)


class AutonomyTest(unittest.TestCase):
    def test_goal_asks_on_careful_and_loop_like_a_cron(self):
        policy = load(POLICY, "wisp_policy_goals")
        settings = policy.Settings(level="balanced")
        v = policy.classify("wisp_goal", {"action": "set", "goal": "tests pass"}, settings)
        self.assertEqual((v.strength, v.category), ("careful", "settings"))
        v = policy.classify("wisp_loop", {"action": "start", "prompt": "check", "every": "10m"}, settings)
        self.assertEqual(v.strength, "ask")
        self.assertIn("every 10m", v.title)
        for name, action in (("wisp_goal", "clear"), ("wisp_goal", "status"), ("wisp_loop", "stop")):
            self.assertIsNone(policy.classify(name, {"action": action}, settings))


if __name__ == "__main__":
    unittest.main()
