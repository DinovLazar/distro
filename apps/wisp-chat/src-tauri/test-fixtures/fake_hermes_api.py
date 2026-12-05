#!/usr/bin/env python3
"""Stand-in for Hermes Agent's API server cron routes, for the Phase 4.03
tests: /health, /api/jobs (list, create, pause, resume, run, delete) and
/api/sessions?source=cron. Shapes from gateway/platforms/api_server.py and
cron/jobs.py (hermes-agent, 5 Dec 2026). Usage: fake_hermes_api.py PORT KEY
"""
import json
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT, KEY = int(sys.argv[1]), sys.argv[2]
JOBS = {}
SESSIONS = [
    {"id": "cron_aaaaaaaaaaaa_20261205_080000", "source": "cron", "title": "Morning summary",
     "started_at": 1796457600.0, "last_active": 1796457660.0, "ended_at": 1796457660.0,
     "end_reason": "cron_complete", "preview": "Sum up my email", "pinned": False},
    {"id": "cron_bbbbbbbbbbbb_20261205_090000", "source": "cron", "title": "Other",
     "started_at": 1796461200.0, "ended_at": None, "preview": "x", "pinned": False},
]


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def authed(self):
        if self.headers.get("Authorization") != f"Bearer {KEY}":
            self.reply(401, {"error": "unauthorized"})
            return False
        return True

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}")

    def do_GET(self):
        if self.path == "/health":
            return self.reply(200, {"status": "ok"})
        if not self.authed():
            return
        if self.path.startswith("/api/jobs"):
            return self.reply(200, {"jobs": list(JOBS.values())})
        if self.path.startswith("/api/sessions?source=cron"):
            return self.reply(200, {"data": SESSIONS, "has_more": False})
        self.reply(404, {"error": "not found"})

    def do_POST(self):
        if not self.authed():
            return
        body = self.body()
        if self.path == "/api/jobs":
            if not body.get("schedule"):
                return self.reply(400, {"error": "Schedule is required"})
            if body["schedule"] == "whenever":
                return self.reply(400, {"error": "Invalid schedule 'whenever'"})
            job_id = "aaaaaaaaaaaa" if not JOBS else "c" * 12
            display = "every 60m" if body["schedule"] == "every 1h" else body["schedule"]
            JOBS[job_id] = {"id": job_id, "name": body["name"], "prompt": body["prompt"],
                            "schedule": {"kind": "cron", "display": display}, "schedule_display": display,
                            "enabled": True, "state": "scheduled", "next_run_at": "2026-12-06T08:00:00+01:00",
                            "last_run_at": None, "last_status": None, "last_error": None,
                            "deliver": body.get("deliver"), "latest_execution": None, "live_execution": None}
            return self.reply(200, {"job": JOBS[job_id]})
        m = re.fullmatch(r"/api/jobs/([a-f0-9]{12})/(pause|resume|run)", self.path)
        if m and m[1] in JOBS:
            job = JOBS[m[1]]
            if m[2] == "pause":
                job.update(enabled=False, state="paused", next_run_at=None)
            elif m[2] == "resume":
                job.update(enabled=True, state="scheduled", next_run_at="2026-12-06T08:00:00+01:00")
            else:
                job["live_execution"] = {"id": "x"}
            return self.reply(200, {"job": job})
        self.reply(404, {"error": "Job not found"})

    def do_DELETE(self):
        if not self.authed():
            return
        m = re.fullmatch(r"/api/jobs/([a-f0-9]{12})", self.path)
        if m and JOBS.pop(m[1], None):
            return self.reply(200, {"ok": True})
        self.reply(404, {"error": "Job not found"})


ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
