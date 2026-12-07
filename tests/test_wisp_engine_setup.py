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
if [ "$1 $2" = "plugins enable" ]; then
    [ -e "$HOME/enable-fails" ] && exit 1
    echo "# enabled: $3" >> "${HERMES_HOME:-$HOME/.hermes}/config.yaml"
fi
exit 0
"""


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


if __name__ == "__main__":
    unittest.main()
