"""Tests for wisp-engine-setup's approval key and safety-rule steps and for
wisp-engine-check, the health check (D-2.05-5, D-4.03-7; SEC-05, BLD-04).

Both run with a temporary home and runtime folder and a stand-in `hermes`
that only writes down how it was called.

Run: python3 -m unittest discover -s tests
"""

import http.server
import json
import os
import re
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SETUP = ROOT / "system_files/usr/libexec/wisp/wisp-engine-setup"
CHECK = ROOT / "system_files/usr/libexec/wisp/wisp-engine-check"

FAKE_HERMES = """#!/bin/sh
echo "$*" >> "$HOME/hermes-calls.log"
if [ "$1 $2" = "config get" ]; then
    cat "$HOME/approvals-mode" 2>/dev/null || echo manual
fi
if [ "$1 $2" = "tools enable" ]; then
    [ -e "$HOME/tools-fail" ] && exit 1
fi
if [ "$1 $2" = "plugins enable" ]; then
    [ -e "$HOME/enable-fails" ] && exit 1
    echo "# enabled: $3" >> "${HERMES_HOME:-$HOME/.hermes}/config.yaml"
fi
exit 0
"""

# Default step 2 (wisp-engine-migrate phone-default) in a stand-in for
# Hermes's Python: its code runs for real, with a small reader in place of
# Hermes's hermes_yaml (block mappings, "- " items and comments; a key twice
# is an error, as in Hermes). Hermes's real reader is tested in
# test_wisp_engine_migrate.PhoneDefaultYaml and by build_files/hermes-contract.py.
RUN_PHONE_CODE = '''
import sys
import types


def run_phone_code(code, rest):
    def safe_load(text):
        root = {}
        stack = [(-1, root)]
        for line in text.split("\\n"):
            body = line.split(" #")[0].rstrip()
            if not body.strip() or body.lstrip().startswith(("#", "- ")):
                continue
            indent = len(body) - len(body.lstrip())
            key, colon, value = body.strip().partition(":")
            if not colon:
                raise ValueError("cannot read the line " + repr(line))
            while stack[-1][0] >= indent:
                stack.pop()
            parent = stack[-1][1]
            if key in parent:
                raise ValueError("found duplicate key " + repr(key))
            parent[key] = value.strip() or {}
            if not value.strip():
                stack.append((indent, parent[key]))
        return root or None
    module = types.ModuleType("hermes_yaml")
    module.safe_load = safe_load
    sys.modules["hermes_yaml"] = module
    sys.argv = ["-c", *rest]
    exec(compile(code, "<wisp-engine-migrate phone-default>", "exec"), {"__name__": "__main__"})
'''


def fake_python(body: str) -> str:
    """A stand-in for Hermes's Python: this Python, run_phone_code, then body."""
    return f"#!{sys.executable}\n{RUN_PHONE_CODE}\n{body}"


# Hermes's Python for wisp-engine-setup's default steps: step 1's
# computer-use rules come as a script on stdin, read and left; step 2 runs
# its code as above.
FAKE_HERMES_PYTHON = fake_python("""
args = sys.argv[1:]
if "-c" in args and "unauthorized_dm_behavior" in args[args.index("-c") + 1]:
    run_phone_code(args[args.index("-c") + 1], args[args.index("-c") + 2:])
elif "-" in args:
    sys.stdin.read()
""")


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Env(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.home = base / "home"
        self.home.mkdir()
        self.run_dir = base / "run"
        self.run_dir.mkdir()
        self.bin = base / "bin"
        self.bin.mkdir()
        hermes = self.bin / "hermes"
        hermes.write_text(FAKE_HERMES)
        hermes.chmod(0o755)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("HERMES_", "_HERMES", "MAINPID"))}
        self.env.update(HOME=str(self.home), PATH=f"{self.bin}:/usr/bin:/bin")

    def hermes_calls(self):
        log = self.home / "hermes-calls.log"
        return log.read_text().splitlines() if log.exists() else []

    def set_mode(self, mode):
        (self.home / "approvals-mode").write_text(mode + "\n")


@unittest.skipUnless(shutil.which("bash") and shutil.which("od"), "needs bash and od")
class Setup(Env):
    def setup(self, *extra):
        return subprocess.run(["bash", str(SETUP), "--runtime-dir", str(self.run_dir), *extra],
                              env=self.env, capture_output=True, text=True, timeout=60)

    def key_file(self):
        return self.run_dir / "wisp/approval.key"

    def test_a_new_private_key_at_every_start(self):
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        text = self.key_file().read_text()
        self.assertRegex(text, r"^[0-9a-f]{64}\n$")
        self.assertEqual(stat.S_IMODE(self.key_file().stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE((self.run_dir / "wisp").stat().st_mode), 0o700)
        self.assertEqual([p.name for p in (self.run_dir / "wisp").iterdir()], ["approval.key"])
        # The last start's proof goes, so the next check starts clean.
        (self.run_dir / "wisp/autonomy-loaded.json").write_text("{}")
        (self.run_dir / "wisp/engine-status.json").write_text("{}")
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotEqual(self.key_file().read_text(), text)
        self.assertEqual([p.name for p in (self.run_dir / "wisp").iterdir()], ["approval.key"])

    def test_a_linked_runtime_folder_is_replaced(self):
        elsewhere = Path(self.tmp.name) / "elsewhere"
        elsewhere.mkdir()
        (self.run_dir / "wisp").symlink_to(elsewhere)
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse((self.run_dir / "wisp").is_symlink())
        self.assertTrue(self.key_file().is_file())
        self.assertEqual(list(elsewhere.iterdir()), [])

    def test_no_runtime_folder_is_logged(self):
        r = subprocess.run(["bash", str(SETUP), "--runtime-dir", str(self.run_dir / "missing")],
                           env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("no approval key was made", r.stderr)

    def test_a_new_config_names_the_safety_rules(self):
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        config = (self.home / ".hermes/config.yaml").read_text()
        self.assertIn("wisp-autonomy", config)
        self.assertFalse(any(c.startswith("plugins enable wisp-autonomy") for c in self.hermes_calls()))
        self.assertTrue((self.home / ".config/wisp/.autonomy-enabled").exists())

    def test_an_older_config_gets_the_safety_rules_once(self):
        (self.home / ".hermes").mkdir()
        (self.home / ".hermes/config.yaml").write_text("approvals:\n  mode: manual\nplugins:\n  enabled: []\n")
        for _ in range(2):
            r = self.setup()
            self.assertEqual(r.returncode, 0, r.stderr)
        enables = [c for c in self.hermes_calls() if c.startswith("plugins enable wisp-autonomy")]
        # Once: after that, the user's own choice (on or off) stands.
        self.assertEqual(enables, ["plugins enable wisp-autonomy --no-allow-tool-override"])

    def test_a_failed_enable_is_tried_again(self):
        # BLD-04: no marker until the config names the rules.
        (self.home / ".hermes").mkdir()
        (self.home / ".hermes/config.yaml").write_text("approvals:\n  mode: manual\nplugins:\n  enabled: []\n")
        (self.home / "enable-fails").write_text("")
        self.assertEqual(self.setup().returncode, 0)
        self.assertFalse((self.home / ".config/wisp/.autonomy-enabled").exists())
        (self.home / "enable-fails").unlink()
        self.assertEqual(self.setup().returncode, 0)
        enables = [c for c in self.hermes_calls() if c.startswith("plugins enable wisp-autonomy")]
        self.assertEqual(len(enables), 2)
        self.assertTrue((self.home / ".config/wisp/.autonomy-enabled").exists())

    def test_approvals_not_manual_is_logged(self):
        r = self.setup()
        self.assertNotIn("approvals.mode is not manual", r.stderr)
        for mode in ("smart", "off", "false"):
            self.set_mode(mode)
            r = self.setup()
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("wisp: approvals.mode is not manual; Will’s safety questions are off", r.stderr, mode)


class Health(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200 if self.path == "/health" else 404)
        self.end_headers()
        self.wfile.write(b'{"status": "ok"}')

    def log_message(self, *args):
        pass


class Check(Env):
    def check(self, *extra, mainpid=None, timeout=60):
        env = dict(self.env)
        if mainpid is not None:
            env["MAINPID"] = str(mainpid)
        return subprocess.run([sys.executable, str(CHECK), "--runtime-dir", str(self.run_dir), *extra],
                              env=env, capture_output=True, text=True, timeout=timeout)

    def marker(self, **fields):
        data = {"version": 1, "pid": os.getpid(), "approvals_mode": "manual", "approval_guard": True, "purged": 0}
        data.update(fields)
        (self.run_dir / "wisp").mkdir(mode=0o700, exist_ok=True)
        (self.run_dir / "wisp/autonomy-loaded.json").write_text(json.dumps(data))

    def status(self):
        path = self.run_dir / "wisp/engine-status.json"
        if not path.exists():
            return None
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        data = json.loads(path.read_text())
        self.assertEqual(data["version"], 1)
        self.assertRegex(data["checked_at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+00:00$")
        return data

    def test_rules_loaded_in_the_engine(self):
        self.marker()
        r = self.check("--timeout", "5", mainpid=os.getpid())
        self.assertEqual(r.returncode, 0, r.stderr)
        s = self.status()
        self.assertEqual((s["safety"], s["problems"]), ("on", []))
        self.assertEqual((s["engine_pid"], s["approvals_mode"], s["approval_guard"]), (os.getpid(), "manual", True))
        self.assertIn("Will's safety rules: on", r.stdout)

    def test_approvals_not_manual(self):
        self.marker(approvals_mode="smart", approval_guard=False)
        r = self.check("--timeout", "5", mainpid=os.getpid())
        s = self.status()
        self.assertEqual((s["safety"], s["problems"], s["approval_guard"]),
                         ("off", ["approvals-not-manual", "approval-guard-off"], False))
        self.assertIn("Will's safety rules: off (approvals-not-manual, approval-guard-off)", r.stdout)

    def test_a_marker_from_another_process_does_not_count(self):
        self.marker(pid=1)
        r = self.check("--timeout", "1", "--port", str(free_port()), mainpid=os.getpid())
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.status()["safety"], "unknown")

    def test_engine_answers_without_the_rules(self):
        server = http.server.HTTPServer(("127.0.0.1", 0), Health)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        (self.home / ".hermes").mkdir()
        (self.home / ".hermes/.env").write_text(f"API_SERVER_ENABLED=true\nAPI_SERVER_PORT={server.server_port}\n"
                                                 "API_SERVER_KEY=test-only\n")
        self.set_mode("smart")
        started = time.monotonic()
        r = self.check("--timeout", "30", mainpid=os.getpid())
        self.assertEqual(r.returncode, 0, r.stderr)
        s = self.status()
        self.assertEqual((s["safety"], s["problems"]), ("off", ["autonomy-off", "approvals-not-manual"]))
        self.assertIsNone(s["approval_guard"])
        self.assertLess(time.monotonic() - started, 25)

    def test_nothing_answers(self):
        r = self.check("--timeout", "1", "--port", str(free_port()))
        self.assertEqual(r.returncode, 0, r.stderr)
        s = self.status()
        self.assertEqual((s["safety"], s["problems"], s["engine_pid"]), ("unknown", [], None))

    def test_an_engine_that_stopped_writes_nothing(self):
        p = subprocess.Popen([sys.executable, "-c", "pass"])
        p.wait()
        r = self.check("--timeout", "5", "--port", str(free_port()), mainpid=p.pid)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIsNone(self.status())

    def test_it_never_fails_the_engine(self):
        blocker = Path(self.tmp.name) / "not-a-folder"
        blocker.write_text("")
        r = subprocess.run([sys.executable, str(CHECK), "--runtime-dir", str(blocker), "--timeout", "1",
                            "--port", str(free_port())], env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0)
        self.assertTrue(re.search(r"^wisp-engine-check: ", r.stderr, re.M), r.stderr)


@unittest.skipUnless(shutil.which("bash") and shutil.which("od"), "needs bash and od")
class PhoneGate(Env):
    """Phone chat: only the people on an app's allow list reach Will, and
    strangers get no pairing code (D-4.04-8, SEC-15)."""

    def setup(self, *extra, python=None):
        # Not a subclass, so Setup's own tests don't run twice. The config
        # default is Wisp's default step 2 (GAP1-06), after step 1; both
        # need Hermes's Python: FAKE_HERMES_PYTHON.
        if python is None:
            python = self.home.parent / "hermes-python"
            if not python.exists():
                python.write_text(FAKE_HERMES_PYTHON)
                python.chmod(0o755)
        return Setup.setup(self, "--hermes-python", str(python), *extra)

    def env_lines(self):
        return (self.home / ".hermes/.env").read_text().splitlines()

    def config(self):
        return (self.home / ".hermes/config.yaml").read_text()

    def steps_done(self):
        stamp = self.home / ".hermes/.wisp-engine-stamp.json"
        return json.loads(stamp.read_text()).get("wisp_defaults") if stamp.exists() else None

    def write_env(self, text):
        (self.home / ".hermes").mkdir(exist_ok=True)
        (self.home / ".hermes/.env").write_text(text)

    def test_a_new_setup_refuses_strangers_once(self):
        for _ in range(2):
            r = self.setup()
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertNotIn("lets anyone message Will", r.stderr)
        self.assertEqual([l for l in self.env_lines() if l.startswith("GATEWAY_ALLOW_ALL_USERS")],
                         ["GATEWAY_ALLOW_ALL_USERS=false"])
        self.assertEqual(re.findall(r"^unauthorized_dm_behavior:.*$", self.config(), re.M),
                         ["unauthorized_dm_behavior: ignore"])
        self.assertTrue(self.config().endswith(
            "\n\n# Strangers who message Will on a phone app get no answer and no pairing\n"
            "# code: only the people on the app's allow list can talk to him.\n"
            "unauthorized_dm_behavior: ignore\n"))
        self.assertEqual(self.steps_done(), 4)

    def test_an_unreadable_config_is_left_as_it_is_and_tried_again(self):
        # Hermes refuses a key twice; adding a line would not fix that, and
        # the step must not count as done (SEC-15).
        (self.home / ".hermes").mkdir()
        config = self.home / ".hermes/config.yaml"
        config.write_text("approvals:\n  mode: manual\nplugins:\n  enabled: [wisp-autonomy]\n"
                          "model: first\nmodel: second\n")
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("config.yaml cannot be read", r.stderr)
        self.assertIn("nothing was written", r.stderr)
        self.assertIn("default step 2 for Will's engine did not finish", r.stderr)
        self.assertNotIn("unauthorized_dm_behavior", self.config())
        self.assertEqual(self.steps_done(), 1)
        before = config.read_bytes()
        r = self.setup()
        self.assertIn("default step 2 for Will's engine did not finish", r.stderr)
        self.assertEqual(config.read_bytes(), before)
        self.assertEqual(self.steps_done(), 1)
        # Mended by hand: the next start adds the line, once.
        config.write_text(config.read_text().replace("model: second\n", ""))
        for _ in range(2):
            r = self.setup()
            self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(re.findall(r"^unauthorized_dm_behavior:.*$", self.config(), re.M),
                         ["unauthorized_dm_behavior: ignore"])
        self.assertEqual(self.steps_done(), 4)

    def test_no_engine_python_writes_nothing_and_runs_again(self):
        (self.home / ".hermes").mkdir()
        config = self.home / ".hermes/config.yaml"
        config.write_text("approvals:\n  mode: manual\nplugins:\n  enabled: [wisp-autonomy]\n")
        (self.home / ".hermes/.wisp-engine-stamp.json").write_text(json.dumps({"version": 1, "wisp_defaults": 1}))
        before = config.read_bytes()
        r = self.setup(python=self.home.parent / "no-such-python")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("has no Python at", r.stderr)
        self.assertIn("default step 2 for Will's engine did not finish", r.stderr)
        self.assertEqual(config.read_bytes(), before)
        self.assertEqual(self.steps_done(), 1)
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("unauthorized_dm_behavior: ignore", self.config())
        self.assertEqual(self.steps_done(), 4)

    def test_memory_and_learning_are_turned_on_once(self):
        # Default step 3 (D-6.03-4): on in every account, once; after that
        # the Memory and Self-building pages are the user's choice.
        wanted = ["config set memory.memory_enabled true", "config set memory.user_profile_enabled true",
                  "config set skills.creation_nudge_interval 10", "config set curator.enabled true"]
        (self.home / ".hermes").mkdir()
        (self.home / ".hermes/config.yaml").write_text(
            "approvals:\n  mode: manual\nplugins:\n  enabled: [wisp-autonomy]\n")
        (self.home / ".hermes/.wisp-engine-stamp.json").write_text(json.dumps({"version": 1, "wisp_defaults": 2}))
        for _ in range(2):
            r = self.setup()
            self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([c for c in self.hermes_calls() if c.startswith("config set")], wanted)
        self.assertEqual(self.steps_done(), 4)

    def test_window_reading_is_turned_on_in_wisps_chats_once(self):
        # Default step 4 (D-2.06-5): computer_use on the API server's tools,
        # through Hermes's own `hermes tools enable`, once per account.
        (self.home / ".hermes").mkdir()
        (self.home / ".hermes/config.yaml").write_text(
            "approvals:\n  mode: manual\nplugins:\n  enabled: [wisp-autonomy]\n")
        (self.home / ".hermes/.wisp-engine-stamp.json").write_text(json.dumps({"version": 1, "wisp_defaults": 3}))
        for _ in range(2):
            r = self.setup()
            self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([c for c in self.hermes_calls() if c.startswith("tools ")],
                         ["tools enable --platform api_server computer_use"])
        self.assertEqual(self.steps_done(), 4)

    def test_a_failed_window_reading_step_runs_again(self):
        (self.home / ".hermes").mkdir()
        (self.home / ".hermes/config.yaml").write_text(
            "approvals:\n  mode: manual\nplugins:\n  enabled: [wisp-autonomy]\n")
        (self.home / ".hermes/.wisp-engine-stamp.json").write_text(json.dumps({"version": 1, "wisp_defaults": 3}))
        (self.home / "tools-fail").touch()
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("could not let Will read windows", r.stderr)
        self.assertEqual(self.steps_done(), 3)
        (self.home / "tools-fail").unlink()
        r = self.setup()
        self.assertEqual(self.steps_done(), 4)
        self.assertEqual(len([c for c in self.hermes_calls() if c.startswith("tools enable")]), 2)

    def test_an_allow_all_value_is_kept_and_logged(self):
        self.write_env("API_SERVER_ENABLED=true\nGATEWAY_ALLOW_ALL_USERS=true\n")
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("wisp: GATEWAY_ALLOW_ALL_USERS lets anyone message Will on phone apps", r.stderr)
        self.assertEqual([l for l in self.env_lines() if l.startswith("GATEWAY_ALLOW_ALL_USERS")],
                         ["GATEWAY_ALLOW_ALL_USERS=true"])

    def test_an_app_that_lets_anyone_in_is_logged(self):
        self.write_env("TELEGRAM_ALLOW_ALL_USERS=1\nSLACK_ALLOW_ALL_USERS=\"Yes\"\nDISCORD_ALLOW_ALL_USERS=false\n")
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("wisp: TELEGRAM_ALLOW_ALL_USERS lets anyone message Will on phone apps", r.stderr)
        self.assertIn("wisp: SLACK_ALLOW_ALL_USERS lets anyone message Will on phone apps", r.stderr)
        self.assertNotIn("DISCORD_ALLOW_ALL_USERS", r.stderr)
        self.assertNotIn("wisp: GATEWAY_ALLOW_ALL_USERS", r.stderr)
        self.assertIn("TELEGRAM_ALLOW_ALL_USERS=1", self.env_lines())
        self.assertIn("GATEWAY_ALLOW_ALL_USERS=false", self.env_lines())

    def test_a_last_line_without_a_newline_stays_whole(self):
        # A hand edit can leave .env without a final newline (SEC-15).
        self.write_env("API_SERVER_ENABLED=true\nAPI_SERVER_KEY=k\nTELEGRAM_BOT_TOKEN=123:abc")
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        lines = self.env_lines()
        self.assertIn("TELEGRAM_BOT_TOKEN=123:abc", lines)
        self.assertIn("GATEWAY_ALLOW_ALL_USERS=false", lines)
        self.assertTrue((self.home / ".hermes/.env").read_text().endswith("\n"))

    def test_a_new_env_without_a_newline_gets_its_keys_on_lines_of_their_own(self):
        self.write_env("TELEGRAM_ALLOWED_USERS=123")
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        lines = self.env_lines()
        self.assertIn("TELEGRAM_ALLOWED_USERS=123", lines)
        self.assertIn("API_SERVER_ENABLED=true", lines)
        self.assertIn("GATEWAY_ALLOW_ALL_USERS=false", lines)
        self.assertTrue(any(re.fullmatch(r"API_SERVER_KEY=[0-9a-f]{64}", l) for l in lines), lines)

    def test_every_form_hermes_reads_counts_as_a_choice(self):
        for line in ("export GATEWAY_ALLOW_ALL_USERS=true", " GATEWAY_ALLOW_ALL_USERS = true"):
            with self.subTest(line=line):
                self.write_env(f"API_SERVER_ENABLED=true\n{line}\n")
                r = self.setup()
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertIn("wisp: GATEWAY_ALLOW_ALL_USERS lets anyone message Will on phone apps", r.stderr)
                self.assertNotIn("GATEWAY_ALLOW_ALL_USERS=false", self.env_lines())

    def test_everyone_in_the_shared_list_is_logged(self):
        self.write_env('GATEWAY_ALLOWED_USERS="123,*"\nTELEGRAM_ALLOWED_USERS=456\n')
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('wisp: GATEWAY_ALLOWED_USERS has "*"', r.stderr)
        self.write_env("GATEWAY_ALLOWED_USERS=123\n")
        r = self.setup()
        self.assertNotIn("GATEWAY_ALLOWED_USERS", r.stderr)

    def test_taking_the_line_out_later_sticks(self):
        # It is default step 2 (GAP1-06): it runs once, and what the user
        # does with config.yaml after that is theirs.
        self.setup()
        config = self.home / ".hermes/config.yaml"
        config.write_text(re.sub(r"(?m)^unauthorized_dm_behavior: ignore\n", "", config.read_text()))
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotRegex(self.config(), r"(?m)^unauthorized_dm_behavior:")

    def test_a_choice_under_gateway_is_left_alone(self):
        (self.home / ".hermes").mkdir()
        (self.home / ".hermes/config.yaml").write_text(
            "approvals:\n  mode: manual\nplugins:\n  enabled: [wisp-autonomy]\n"
            "gateway:\n  unauthorized_dm_behavior: pair\n")
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(re.findall(r"^\s*unauthorized_dm_behavior:.*$", self.config(), re.M),
                         ["  unauthorized_dm_behavior: pair"])

    def test_one_apps_own_choice_still_gets_the_default(self):
        (self.home / ".hermes").mkdir()
        (self.home / ".hermes/config.yaml").write_text(
            "approvals:\n  mode: manual\nplugins:\n  enabled: [wisp-autonomy]\n"
            "platforms:\n  telegram:\n    unauthorized_dm_behavior: pair\n")
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(re.findall(r"^unauthorized_dm_behavior:.*$", self.config(), re.M),
                         ["unauthorized_dm_behavior: ignore"])

    def test_a_choice_in_the_config_is_left_alone(self):
        (self.home / ".hermes").mkdir()
        (self.home / ".hermes/config.yaml").write_text(
            "approvals:\n  mode: manual\nplugins:\n  enabled: [wisp-autonomy]\nunauthorized_dm_behavior: decline\n")
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(re.findall(r"^unauthorized_dm_behavior:.*$", self.config(), re.M),
                         ["unauthorized_dm_behavior: decline"])


if __name__ == "__main__":
    unittest.main()
