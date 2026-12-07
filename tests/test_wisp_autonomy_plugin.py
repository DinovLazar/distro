"""Tests for the wisp-autonomy plugin's Hermes side: the approval key guard,
single-use rule keys, the clean-up of remembered answers and the marker
(D-2.05-5, D-4.03-7; SEC-05, SEC-07, BLD-V02).

Hermes itself isn't needed: small stand-ins for the modules the plugin
touches (gateway.platforms.api_server_runs, aiohttp.web, hermes_cli.config
and approval.*) are put in sys.modules for each test.

Run: python3 -m unittest discover -s tests
"""

import asyncio
import importlib.util
import json
import logging
import os
import re
import stat
import sys
import tempfile
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

PLUGIN = Path(__file__).resolve().parents[1] / "system_files/usr/share/wisp/hermes-plugins/wisp-autonomy"
PKG = "wisp_autonomy_plugin"
spec = importlib.util.spec_from_file_location(PKG, PLUGIN / "__init__.py",
                                              submodule_search_locations=[str(PLUGIN)])
plugin = importlib.util.module_from_spec(spec)
sys.modules[PKG] = plugin
spec.loader.exec_module(plugin)
guard = plugin.guard
# The plugin logs each refusal; keep the test output quiet (assertLogs still sees them).
logging.getLogger(PKG).addHandler(logging.NullHandler())

KEY = "ab" * 32
SINGLE_USE = re.compile(r"^wisp-always:(?P<category>[a-z]+):[0-9a-f]{12}$")


def module(name, **attrs):
    m = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(m, k, v)
    return m


class FakeRequest:
    def __init__(self, headers=None):
        self.headers = dict(headers or {})


class FakeResponse:
    def __init__(self, body, status):
        self.body, self.status = body, status


class Hermes:
    """Stand-ins for the parts of Hermes the plugin reaches into."""

    def __init__(self):
        self.calls = []
        self.config = {"approvals": {"mode": "manual"}, "command_allowlist": []}
        self.saved = []
        # approval.* state
        self.mode = "manual"
        self.yolo = False
        self.presence = (None, False, False, True)  # callback, is_cli, is_gateway, is_ask
        self.flagged = True
        self.pattern_key = "recursive delete"
        self.aliases = ()
        self.permanent = False
        self.approved = set()
        self.contexts = []
        self.local_viewer = False

        async def handle_run_approval(adapter, request, *, _api_server=None):
            self.calls.append(request)
            return FakeResponse({"ok": True}, 200)

        self.handler = handle_run_approval
        runs = module("gateway.platforms.api_server_runs", _handle_run_approval=handle_run_approval)
        platforms = module("gateway.platforms", api_server_runs=runs)
        web = module("aiohttp.web", BaseRequest=FakeRequest,
                     json_response=lambda body, status=200: FakeResponse(body, status))
        config = module("hermes_cli.config", load_config=lambda: self.config,
                        save_config=lambda c: self.saved.append(json.loads(json.dumps(c))))
        patterns = module("approval.detection.patterns",
                          detect_dangerous_command=lambda cmd: (self.flagged, self.pattern_key if self.flagged else None, "x"),
                          _approval_key_aliases=lambda key: self.aliases)
        context = module("approval.context", _get_approval_mode=lambda: self.mode,
                         get_current_session_key=lambda: "session-1")
        gate = module("approval.gate",
                      _yolo_active=lambda: self.yolo,
                      _presence=lambda: self.presence,
                      _command_matches_permanent_allowlist=lambda cmd: self.permanent,
                      is_approved=lambda session, key: key in self.approved,
                      _unattended_contexts=lambda: list(self.contexts),
                      _is_local_viewer_turn=lambda: self.local_viewer)
        detection = module("approval.detection", patterns=patterns)
        self.modules = {
            "gateway": module("gateway", platforms=platforms),
            "gateway.platforms": platforms,
            "gateway.platforms.api_server_runs": runs,
            "aiohttp": module("aiohttp", web=web),
            "aiohttp.web": web,
            "hermes_cli": module("hermes_cli", config=config),
            "hermes_cli.config": config,
            "approval": module("approval", context=context, gate=gate, detection=detection),
            "approval.context": context,
            "approval.gate": gate,
            "approval.detection": detection,
            "approval.detection.patterns": patterns,
        }
        self.runs = runs


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.runtime = Path(self.tmp.name) / "wisp"
        self.runtime.mkdir(mode=0o700)
        self.hermes = Hermes()
        patches = [
            mock.patch.dict(sys.modules, self.hermes.modules),
            mock.patch.object(guard, "RUNTIME_DIR", self.runtime),
            mock.patch.dict(os.environ, {"TERMINAL_ENV": "local"}),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        os.environ.pop("_HERMES_GATEWAY", None)  # put back by the patch above
        self.addCleanup(self.tmp.cleanup)

    def write_key(self, key=KEY):
        (self.runtime / "approval.key").write_text(key + "\n")

    def answer(self, headers=None):
        handler = self.hermes.runs._handle_run_approval
        return asyncio.run(handler(object(), FakeRequest(headers), _api_server=object()))


class ApprovalKey(Base):
    def setUp(self):
        super().setUp()
        self.write_key()
        self.assertTrue(guard.install_approval_guard())

    def test_an_answer_without_the_key_is_refused(self):
        r = self.answer()
        self.assertEqual(r.status, 403)
        self.assertEqual(r.body["error"]["message"], "This answer did not come from Wisp.")
        self.assertEqual(r.body["error"]["code"], "wisp_approval_key")
        self.assertEqual(self.hermes.calls, [])

    def test_a_wrong_key_is_refused(self):
        for given in ("cd" * 32, KEY[:-1], KEY + "0", "", "   "):
            self.assertEqual(self.answer({"X-Wisp-Approval": given}).status, 403, given)
        self.assertEqual(self.hermes.calls, [])

    def test_the_right_key_reaches_hermes(self):
        r = self.answer({"X-Wisp-Approval": KEY})
        self.assertEqual(r.status, 200)
        self.assertEqual(len(self.hermes.calls), 1)

    def test_no_key_file_refuses_everything(self):
        (self.runtime / "approval.key").unlink()
        self.assertEqual(self.answer({"X-Wisp-Approval": KEY}).status, 403)
        (self.runtime / "approval.key").write_text("\n")
        self.assertEqual(self.answer({"X-Wisp-Approval": ""}).status, 403)
        self.assertEqual(self.hermes.calls, [])

    def test_the_key_is_read_at_every_answer(self):
        # A new engine start makes a new key; the old one stops working.
        self.write_key("ef" * 32)
        self.assertEqual(self.answer({"X-Wisp-Approval": KEY}).status, 403)
        self.assertEqual(self.answer({"X-Wisp-Approval": "ef" * 32}).status, 200)

    def test_a_linked_key_file_is_not_followed(self):
        if not hasattr(os, "O_NOFOLLOW"):
            self.skipTest("no O_NOFOLLOW here")
        elsewhere = Path(self.tmp.name) / "elsewhere"
        elsewhere.write_text(KEY + "\n")
        (self.runtime / "approval.key").unlink()
        (self.runtime / "approval.key").symlink_to(elsewhere)
        self.assertEqual(self.answer({"X-Wisp-Approval": KEY}).status, 403)

    def test_installing_twice_wraps_once(self):
        first = self.hermes.runs._handle_run_approval
        self.assertTrue(guard.install_approval_guard())
        self.assertIs(self.hermes.runs._handle_run_approval, first)
        self.assertEqual(self.answer({"X-Wisp-Approval": KEY}).status, 200)
        self.assertEqual(len(self.hermes.calls), 1)


class NoHandler(Base):
    def test_a_hermes_without_the_handler_is_reported(self):
        del self.hermes.runs._handle_run_approval
        with self.assertLogs(guard.logger, "WARNING"):
            self.assertFalse(guard.install_approval_guard())


class RememberedAnswers(Base):
    def test_only_wisps_always_answers_go(self):
        self.hermes.config["command_allowlist"] = [
            "plugin_rule:wisp-always:delete:~/Projects",
            "plugin_rule:wisp-always:admin:5f2a9c3e1b7d",
            " plugin_rule:wisp-always:self",
            "plugin_rule:wisp-ask:write:~/Documents",
            "recursive delete",
            42,
        ]
        self.assertEqual(guard.purge_always_rules(), 3)
        self.assertEqual(len(self.hermes.saved), 1)
        self.assertEqual(self.hermes.saved[0]["command_allowlist"],
                         ["plugin_rule:wisp-ask:write:~/Documents", "recursive delete", 42])

    def test_nothing_to_clear_saves_nothing(self):
        self.hermes.config["command_allowlist"] = ["plugin_rule:wisp-ask:write:~/Documents"]
        self.assertEqual(guard.purge_always_rules(), 0)
        del self.hermes.config["command_allowlist"]
        self.assertEqual(guard.purge_always_rules(), 0)
        self.assertEqual(self.hermes.saved, [])

    def test_a_broken_config_is_not_fatal(self):
        def boom():
            raise OSError("no config")
        self.hermes.modules["hermes_cli.config"].load_config = boom
        with self.assertLogs(guard.logger, "WARNING"):
            self.assertEqual(guard.purge_always_rules(), 0)


class Marker(Base):
    def register(self, hook_ok=True):
        hooks = []

        def register_hook(name, fn):
            if not hook_ok:
                raise RuntimeError("no hooks here")
            hooks.append((name, fn))

        plugin.register(SimpleNamespace(register_hook=register_hook))
        return hooks

    def marker(self):
        path = self.runtime / "autonomy-loaded.json"
        return json.loads(path.read_text()) if path.exists() else None

    def test_the_engine_writes_its_marker(self):
        self.hermes.config["command_allowlist"] = ["plugin_rule:wisp-always:delete:x"]
        with mock.patch.object(sys, "argv", ["hermes", "gateway"]):
            hooks = self.register()
        self.assertEqual([name for name, _ in hooks], ["pre_tool_call"])
        self.assertEqual(self.marker(), {"version": 1, "pid": os.getpid(), "approvals_mode": "manual",
                                         "approval_guard": True, "purged": 1})
        mode = stat.S_IMODE((self.runtime / "autonomy-loaded.json").stat().st_mode)
        self.assertEqual(mode, 0o600)
        self.assertEqual(sorted(p.name for p in self.runtime.iterdir()), ["autonomy-loaded.json"])

    def test_other_hermes_commands_write_no_marker(self):
        with mock.patch.object(sys, "argv", ["hermes", "config", "get", "approvals.mode"]):
            self.register()
        self.assertIsNone(self.marker())

    def test_hermes_gateway_in_argv_counts(self):
        with mock.patch.object(sys, "argv", ["hermes", "gateway"]):
            self.register()
        self.assertIsNotNone(self.marker())

    def test_an_inherited_gateway_variable_is_not_the_engine(self):
        # SEC-05: a hermes command Will runs inherits _HERMES_GATEWAY=1.
        with mock.patch.object(sys, "argv", ["hermes", "gateway", "status"]), \
                mock.patch.dict(os.environ, {"_HERMES_GATEWAY": "1"}):
            self.register()
        self.assertIsNone(self.marker())

    def test_the_marker_says_when_the_guard_is_missing(self):
        del self.hermes.runs._handle_run_approval
        with mock.patch.object(sys, "argv", ["hermes", "gateway"]), self.assertLogs(guard.logger, "WARNING"):
            self.register()
        self.assertFalse(self.marker()["approval_guard"])

    def test_approvals_off_reads_as_off(self):
        self.hermes.config["approvals"]["mode"] = False  # YAML's bare `off`
        with mock.patch.object(sys, "argv", ["hermes", "gateway"]):
            self.register()
        self.assertEqual(self.marker()["approvals_mode"], "off")

    def test_no_rules_no_marker(self):
        with mock.patch.object(sys, "argv", ["hermes", "gateway"]), self.assertLogs(plugin.logger, "ERROR"):
            self.register(hook_ok=False)
        self.assertIsNone(self.marker())


def verdict(strength, category, scope=""):
    rule_key = f"wisp-{'always' if strength == 'always' else 'ask'}:{category}" + (f":{scope}" if scope else "")
    return SimpleNamespace(strength=strength, category=category, rule_key=rule_key,
                           message=f"Do a thing\nWhy\n[{rule_key}]")


class RuleKeys(Base):
    def decide(self, v):
        return mock.patch.multiple(plugin, decide=lambda tool, args, settings, task_id=None: v, load_settings=lambda: None)

    def call(self, tool="write_file", args=None):
        return plugin._on_pre_tool_call(tool_name=tool, args=args or {"path": "~/x"})

    def test_always_ask_keys_are_new_every_time(self):
        v = verdict("always", "delete")
        with self.decide(v):
            first, second = self.call(), self.call()
        for r in (first, second):
            self.assertEqual(r["action"], "approve")
            self.assertRegex(r["rule_key"], SINGLE_USE)
            self.assertEqual(SINGLE_USE.match(r["rule_key"])["category"], "delete")
            self.assertEqual(r["message"], v.message)
        self.assertNotEqual(first["rule_key"], second["rule_key"])

    def test_a_scoped_always_ask_key_keeps_its_scope_first(self):
        # The popups read the category up to the second colon.
        with self.decide(verdict("always", "delete", "~/Projects")):
            key = self.call()["rule_key"]
        self.assertRegex(key, r"^wisp-always:delete:~/Projects:[0-9a-f]{12}$")

    def test_ask_keys_stay_the_same(self):
        v = verdict("ask", "write", "~/Documents")
        with self.decide(v):
            self.assertEqual(self.call()["rule_key"], "wisp-ask:write:~/Documents")
            self.assertEqual(self.call()["rule_key"], "wisp-ask:write:~/Documents")

    def test_nothing_to_ask(self):
        with self.decide(None):
            self.assertIsNone(self.call())

    def test_a_broken_rule_asks_with_a_new_key(self):
        def boom(tool, args, settings):
            raise ValueError("bad rule")
        with mock.patch.multiple(plugin, decide=boom, load_settings=lambda: None), \
                self.assertLogs(plugin.logger, "ERROR"):
            first, second = self.call(), self.call()
        self.assertEqual(first["action"], "approve")
        self.assertRegex(first["rule_key"], SINGLE_USE)
        self.assertTrue(first["rule_key"].startswith("wisp-always:unknown:"))
        self.assertNotEqual(first["rule_key"], second["rule_key"])
        self.assertTrue(first["message"].endswith("[wisp-always:unknown]"))


class LeavingItToHermes(Base):
    """Wisp stays out of the way only when Hermes will really ask (SEC-07)."""

    def decide(self, v):
        return mock.patch.multiple(plugin, decide=lambda tool, args, settings, task_id=None: v, load_settings=lambda: None)

    def terminal(self, v=None, command="rm -rf build"):
        with self.decide(v or verdict("always", "delete")):
            return plugin._on_pre_tool_call(tool_name="terminal", args={"command": command})

    def code(self, v=None):
        with self.decide(v or verdict("always", "delete")):
            return plugin._on_pre_tool_call(tool_name="execute_code", args={"code": "import shutil"})

    def test_a_flagged_command_hermes_will_ask_about(self):
        self.assertIsNone(self.terminal())

    def test_a_remembered_answer_means_wisp_asks(self):
        self.hermes.approved.add("recursive delete")
        self.assertEqual(self.terminal()["action"], "approve")

    def test_a_remembered_alias_means_wisp_asks(self):
        self.hermes.aliases = ("rm -r",)
        self.hermes.approved.add("rm -r")
        self.assertEqual(self.terminal()["action"], "approve")

    def test_the_permanent_allowlist_means_wisp_asks(self):
        self.hermes.permanent = True
        self.assertEqual(self.terminal()["action"], "approve")

    def test_hermes_not_asking_means_wisp_asks(self):
        cases = [
            ("mode", "smart"), ("mode", "off"), ("yolo", True), ("flagged", False),
            ("presence", (None, False, False, False)),
        ]
        for attr, value in cases:
            old = getattr(self.hermes, attr)
            setattr(self.hermes, attr, value)
            try:
                self.assertEqual(self.terminal()["action"], "approve", attr)
            finally:
                setattr(self.hermes, attr, old)

    def test_a_sandboxed_backend_means_wisp_asks(self):
        with mock.patch.dict(os.environ, {"TERMINAL_ENV": "docker"}):
            self.assertEqual(self.terminal()["action"], "approve")

    def test_a_hermes_without_these_parts_means_wisp_asks(self):
        for name in ("approval", "approval.detection.patterns"):
            with mock.patch.dict(sys.modules, {name: None}):
                self.assertEqual(self.terminal()["action"], "approve", name)
        del self.hermes.modules["approval.gate"]._presence
        self.assertEqual(self.terminal()["action"], "approve")

    def test_wisps_own_rules_are_never_handed_over(self):
        self.assertEqual(self.terminal(verdict("always", "self"))["action"], "approve")

    def test_other_tools_are_never_handed_over(self):
        with self.decide(verdict("ask", "write")):
            r = plugin._on_pre_tool_call(tool_name="write_file", args={"path": "~/x"})
        self.assertEqual(r["action"], "approve")

    def test_code_hermes_will_ask_about(self):
        self.hermes.presence = (None, False, True, False)
        self.assertIsNone(self.code())

    def test_code_hermes_waves_through(self):
        self.hermes.presence = (None, False, True, False)
        self.hermes.approved.add("execute_code")
        self.assertEqual(self.code()["action"], "approve")
        self.hermes.approved.clear()
        self.hermes.local_viewer = True
        self.assertEqual(self.code()["action"], "approve")
        self.hermes.local_viewer = False
        self.hermes.contexts = [SimpleNamespace(name="cron")]
        self.assertEqual(self.code()["action"], "approve")
        self.hermes.presence = (None, True, False, False)  # the CLI: Hermes doesn't ask about code
        self.hermes.contexts = []
        self.assertEqual(self.code()["action"], "approve")

    def test_code_in_an_unattended_run_hermes_asks_about(self):
        self.hermes.contexts = [SimpleNamespace(name="unattended")]
        self.hermes.presence = (None, False, False, True)
        self.assertIsNone(self.code())


if __name__ == "__main__":
    unittest.main()
