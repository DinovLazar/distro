"""Tests for the monthly watch on Hermes and its bundled runtimes
(.github/scripts/hermes_watch.py, D-7.01-17, BLD-38).

Run: python3 -m unittest discover -s tests

Inline fixtures only: nothing goes to the network.
"""

import copy
import datetime
import importlib.util
import io
import json
import sys
import tempfile
import unittest
import urllib.error
from contextlib import redirect_stdout
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / ".github/scripts/hermes_watch.py"

# The script isn't a package: load it by path, without leaving a __pycache__
# folder in .github/scripts.
_bytecode = sys.dont_write_bytecode
sys.dont_write_bytecode = True
try:
    spec = importlib.util.spec_from_file_location("hermes_watch", SCRIPT)
    hw = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hw)
finally:
    sys.dont_write_bytecode = _bytecode

TODAY = datetime.date(2026, 12, 7)
COMMIT = "a6d60eda2aa6d0bf59189a79647ca8e35600a141"

CONTAINERFILE = f"""FROM quay.io/fedora/fedora:45 AS hermes
ARG HERMES_TAG=v0.23.6
ARG HERMES_COMMIT={COMMIT}
RUN bash /hermes-build.sh "$HERMES_TAG" /usr/lib/wisp/hermes "$HERMES_COMMIT"
"""
CONTAINERFILE_TAG_ONLY = """FROM quay.io/fedora/fedora:45 AS hermes
ARG HERMES_TAG=v0.23.6
RUN bash /hermes-build.sh "$HERMES_TAG" /usr/lib/wisp/hermes
"""

# What v0.23.6's pm/lock.json pins, cut down to what the check reads
LOCK = {"schema": 1, "packages": {
    "python": {"version": "3.14.9+20261021", "artifacts": {}},
    "node": {"version": "26.12.1"},
    "ffmpeg": {"version": "9.0.1"},
    "chromium": {"version": "1254+158.0.8127.88"},
    "uv": {"version": "0.13.5"},
}}
RELEASE = {"tag_name": "v0.23.6", "prerelease": False}
PYTHON_EOL = [
    {"cycle": "3.15", "eol": "2031-10-31", "latest": "3.15.2"},
    {"cycle": "3.14", "eol": "2030-10-31", "latest": "3.14.9"},
]
NODE_EOL = [
    {"cycle": "26", "eol": "2029-04-30", "latest": "26.12.1"},
    {"cycle": "25", "eol": "2026-06-01", "latest": "25.9.0"},
]
NODE_INDEX = [
    {"version": "v27.0.0-alpha.0.2.0", "security": True},  # pre-release: ignored
    {"version": "v26.12.1", "security": True},
    {"version": "v26.12.0", "security": False},
    {"version": "v24.23.0", "security": True},  # another major: ignored
]
FFMPEG_EOL = [
    {"cycle": "9.1", "eol": False, "latest": "9.1.0"},
    {"cycle": "9.0", "eol": False, "latest": "9.0.1"},
]
CHROME = {"channels": {"Stable": {"channel": "Stable", "version": "158.0.8127.88"}}}


def sources(**changes):
    """URL -> reply for an all-up-to-date month, with some replies changed
    (keyword = the script's URL constant). A reply that is an exception is
    raised by the fake fetch."""
    replies = {
        hw.RELEASE_URL: RELEASE,
        hw.LOCK_URL.format(ref=COMMIT): LOCK,
        hw.PYTHON_EOL_URL: PYTHON_EOL,
        hw.NODE_EOL_URL: NODE_EOL,
        hw.NODE_INDEX_URL: NODE_INDEX,
        hw.FFMPEG_EOL_URL: FFMPEG_EOL,
        hw.CHROME_URL: CHROME,
    }
    replies = copy.deepcopy(replies)
    for name, value in changes.items():
        replies[getattr(hw, name)] = value
    return replies


class Watch(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.containerfile = Path(self.tmp.name) / "Containerfile"
        self.containerfile.write_text(CONTAINERFILE)
        self.summary = Path(self.tmp.name) / "summary.md"
        self.calls = []

    def run_watch(self, replies, environ=None):
        def fake_fetch(url, token=None):
            self.calls.append((url, token))
            if url not in replies:
                raise urllib.error.URLError(f"no fixture for {url}")
            reply = replies[url]
            if isinstance(reply, BaseException):
                raise reply
            return reply if isinstance(reply, str) else json.dumps(reply)

        env = {"GITHUB_STEP_SUMMARY": str(self.summary), "GITHUB_TOKEN": "t0ken"}
        env.update(environ or {})
        out = io.StringIO()
        with redirect_stdout(out):
            code = hw.main([str(self.containerfile)], fetch=fake_fetch, today=TODAY, environ=env)
        return code, out.getvalue()

    def row(self, text, item):
        line = next((l for l in text.splitlines() if l.startswith(f"| {item} |")), None)
        self.assertIsNotNone(line, f"no row for {item} in:\n{text}")
        return line

    def test_all_up_to_date_exits_0(self):
        code, out = self.run_watch(sources())
        self.assertEqual(code, 0, out)
        self.assertIn("Nothing flagged.", out)
        self.assertIn("| Hermes Agent | v0.23.6 | v0.23.6 | Up to date |", out)
        self.assertNotIn("Flagged", out)
        self.assertNotIn("Couldn't check", out)

    def test_newer_hermes_release_is_flagged(self):
        code, out = self.run_watch(sources(RELEASE_URL={"tag_name": "v0.24.0"}))
        self.assertEqual(code, 1)
        self.assertIn("| Hermes Agent | v0.23.6 | v0.24.0 | Flagged: a newer release is out |", out)
        self.assertIn("raise HERMES_TAG and HERMES_COMMIT", out)

    def test_hermes_versions_compare_as_numbers(self):
        self.assertTrue(hw.newer_tag("v0.23.6", "v0.23.10"))
        self.assertTrue(hw.newer_tag("v0.23.6", "v1.0"))
        self.assertFalse(hw.newer_tag("v0.23.6", "v0.23.6"))
        self.assertFalse(hw.newer_tag("v0.24.0", "v0.23.9"))
        with self.assertRaises(ValueError):
            hw.newer_tag("v0.23.6", "canary.20261204T064749Z-v0.23.6")

    def test_python_behind_on_patch(self):
        line, build = hw.compare_python("3.14.9+20261021", [{"cycle": "3.14", "eol": "2030-10-31", "latest": "3.14.10"}], TODAY)
        self.assertEqual(line.level, hw.FLAG)
        self.assertIn("behind 3.14's latest patch", line.status)
        self.assertEqual((line.pinned, line.latest), ("3.14.9", "3.14.10"))
        self.assertEqual(build.level, hw.OK)

    def test_python_past_end_of_life(self):
        line, _ = hw.compare_python("3.14.9+20261021", [{"cycle": "3.14", "eol": "2026-10-31", "latest": "3.14.9"}], TODAY)
        self.assertEqual(line.level, hw.FLAG)
        self.assertIn("3.14 is past end of life (2026-10-31)", line.status)
        line, _ = hw.compare_python("3.14.9+20261021", [{"cycle": "3.14", "eol": True, "latest": "3.14.9"}], TODAY)
        self.assertEqual(line.level, hw.FLAG)

    def test_python_old_build_date_is_flagged(self):
        _, build = hw.compare_python("3.14.9+20260701", PYTHON_EOL, TODAY)
        self.assertEqual(build.level, hw.FLAG)
        self.assertIn("built 159 days ago", build.status)
        _, build = hw.compare_python("3.14.9+20260809", PYTHON_EOL, TODAY)  # exactly 120 days
        self.assertEqual(build.level, hw.OK)
        _, build = hw.compare_python("3.14.9", PYTHON_EOL, TODAY)
        self.assertEqual(build.level, hw.ERROR)
        self.assertIn("Couldn't check", build.status)

    def test_old_build_fails_the_run_and_names_openssl(self):
        lock = copy.deepcopy(LOCK)
        lock["packages"]["python"]["version"] = "3.14.9+20260501"
        code, out = self.run_watch(self._with_lock(lock))
        self.assertEqual(code, 1)
        self.assertIn("Flagged: built 220 days ago", self.row(out, hw.BUILD_ITEM))
        self.assertIn("stands in for the bundled OpenSSL", out)
        self.assertIn("there is no newer one yet", out)

    def _with_lock(self, lock):
        replies = sources()
        replies[hw.LOCK_URL.format(ref=COMMIT)] = lock
        return replies

    def test_node_security_release_in_the_same_major(self):
        releases = NODE_INDEX + [{"version": "v26.14.0", "security": False},
                                 {"version": "v26.13.1", "security": True}]
        row = hw.compare_node("26.12.1", releases, NODE_EOL, TODAY)
        self.assertEqual(row.level, hw.FLAG)
        self.assertIn("security release 26.13.1 is out", row.status)
        self.assertEqual(row.latest, "26.14.0")

    def test_node_behind_without_security_fixes_is_information(self):
        releases = NODE_INDEX + [{"version": "v26.14.0", "security": False},
                                 {"version": "v26.13.0", "security": False}]
        row = hw.compare_node("26.12.1", releases, NODE_EOL, TODAY)
        self.assertEqual(row.level, hw.INFO)
        self.assertIn("Behind by 2 releases", row.status)
        code, out = self.run_watch(sources(NODE_INDEX_URL=releases))
        self.assertEqual(code, 0, out)

    def test_node_major_past_end_of_life(self):
        rows = [{"cycle": "26", "eol": "2026-12-01", "latest": "26.12.1"}]
        row = hw.compare_node("26.12.1", NODE_INDEX, rows, TODAY)
        self.assertEqual(row.level, hw.FLAG)
        self.assertIn("Node 26 is past end of life (2026-12-01)", row.status)

    def test_ffmpeg_past_end_of_life(self):
        row = hw.compare_ffmpeg("9.0.1", [{"cycle": "9.0", "eol": True, "latest": "9.0.1"}], TODAY)
        self.assertEqual(row.level, hw.FLAG)
        self.assertIn("9.0 is past end of life", row.status)
        code, out = self.run_watch(sources(FFMPEG_EOL_URL=[{"cycle": "9.0", "eol": "2026-11-30", "latest": "9.0.1"}]))
        self.assertEqual(code, 1)
        self.assertIn("past end of life (2026-11-30)", self.row(out, "ffmpeg"))

    def test_ffmpeg_behind_its_line(self):
        row = hw.compare_ffmpeg("9.0.1", [{"cycle": "9.0", "eol": False, "latest": "9.0.3"}], TODAY)
        self.assertEqual(row.level, hw.FLAG)
        self.assertIn("behind 9.0's latest release", row.status)

    def test_a_source_that_cant_be_read_fails_with_couldnt_check(self):
        code, out = self.run_watch(sources(PYTHON_EOL_URL=urllib.error.HTTPError(
            hw.PYTHON_EOL_URL, 503, "Service Unavailable", {}, None)))
        self.assertEqual(code, 1)
        self.assertIn("Couldn't check Python: HTTP 503", out)
        self.assertIn("| Python build date |", out)  # still checked: it needs no network
        self.assertIn("Run this again later", out)

    def test_an_unreadable_lock_file_fails(self):
        code, out = self.run_watch(self._with_lock(urllib.error.URLError("timed out")))
        self.assertEqual(code, 1)
        self.assertIn("Couldn't check the bundled runtimes (pm/lock.json): timed out", out)
        code, out = self.run_watch(self._with_lock("<html>not json</html>"))
        self.assertEqual(code, 1)
        self.assertIn("Couldn't check the bundled runtimes (pm/lock.json): the reply isn't JSON", out)
        lock = copy.deepcopy(LOCK)
        lock["schema"] = 2
        code, out = self.run_watch(self._with_lock(lock))
        self.assertEqual(code, 1)
        self.assertIn("schema is 2, expected 1", out)

    def test_a_runtime_missing_from_the_lock_file_fails(self):
        lock = copy.deepcopy(LOCK)
        del lock["packages"]["ffmpeg"]
        code, out = self.run_watch(self._with_lock(lock))
        self.assertEqual(code, 1)
        self.assertIn("Couldn't check ffmpeg: not in Hermes's pm/lock.json", out)

    def test_chromium_is_information_only(self):
        code, out = self.run_watch(sources(CHROME_URL={"channels": {"Stable": {"version": "160.0.1.2"}}}))
        self.assertEqual(code, 0, out)
        self.assertIn("Behind Chrome stable", self.row(out, hw.CHROMIUM_ITEM))
        code, out = self.run_watch(sources(CHROME_URL=urllib.error.URLError("down")))
        self.assertEqual(code, 0, out)
        self.assertIn("Couldn't read Chrome stable's version", out)

    def test_containerfile_with_commit_reads_the_lock_at_the_commit(self):
        self.assertEqual(hw.parse_containerfile(CONTAINERFILE), ("v0.23.6", COMMIT))
        self.run_watch(sources())
        self.assertIn(hw.LOCK_URL.format(ref=COMMIT), [u for u, _ in self.calls])

    def test_containerfile_without_commit_reads_the_lock_at_the_tag(self):
        self.assertEqual(hw.parse_containerfile(CONTAINERFILE_TAG_ONLY), ("v0.23.6", None))
        self.containerfile.write_text(CONTAINERFILE_TAG_ONLY)
        replies = sources()
        replies[hw.LOCK_URL.format(ref="v0.23.6")] = replies.pop(hw.LOCK_URL.format(ref=COMMIT))
        code, out = self.run_watch(replies)
        self.assertEqual(code, 0, out)
        self.assertIn("no HERMES_COMMIT, so read at the tag", out)

    def test_containerfile_problems_fail(self):
        with self.assertRaises(ValueError):
            hw.parse_containerfile("FROM scratch\n")
        with self.assertRaises(ValueError):
            hw.parse_containerfile("ARG HERMES_TAG=v1.0.0\nARG HERMES_COMMIT=main;rm\n")
        self.containerfile.write_text("FROM scratch\n")
        code, out = self.run_watch(sources())
        self.assertEqual(code, 1)
        self.assertIn("Couldn't check the Containerfile: no 'ARG HERMES_TAG=' line", out)
        self.assertEqual(self.calls, [])

    def test_summary_has_the_table_and_goes_to_the_step_summary(self):
        code, out = self.run_watch(sources())
        text = self.summary.read_text()
        self.assertEqual(text.strip(), out.strip())
        self.assertIn("| Item | Pinned | Latest | Status |", text)
        for item in ("Hermes Agent", "Python", hw.BUILD_ITEM, "Node.js", "ffmpeg", hw.CHROMIUM_ITEM):
            self.row(text, item)
        self.assertIn(f"at commit `{COMMIT[:12]}`", text)

    def test_summary_cells_stay_in_the_table(self):
        rows = [hw.Row("Hermes Agent", "v0.23.6", "v1|2\n::error::x", hw.OK, "Up to date")]
        text = hw.render_summary("v0.23.6", COMMIT, rows, TODAY)
        self.assertIn("| Hermes Agent | v0.23.6 | v1\\|2 ::error::x | Up to date |", text)
        self.assertFalse(any(l.startswith("::") for l in text.splitlines()))

    def test_annotations_only_in_actions_and_on_one_line(self):
        code, out = self.run_watch(sources(RELEASE_URL={"tag_name": "v0.24.0"}))
        self.assertNotIn("::warning::", out)
        code, out = self.run_watch(sources(RELEASE_URL={"tag_name": "v0.24.0"}), {"GITHUB_ACTIONS": "true"})
        self.assertIn("::warning::Hermes Agent: Flagged: a newer release is out", out.splitlines())

    def test_the_token_goes_only_to_githubs_api(self):
        self.run_watch(sources())
        for url, token in self.calls:
            self.assertEqual(token, "t0ken" if url == hw.RELEASE_URL else None, url)
        self.assertEqual(hw._request(hw.RELEASE_URL, "t0ken").get_header("Authorization"), "Bearer t0ken")
        self.assertIsNone(hw._request(hw.PYTHON_EOL_URL, "t0ken").get_header("Authorization"))
        self.assertEqual(hw._request(hw.NODE_INDEX_URL).get_header("User-agent"), "wisp-hermes-watch")

    def test_a_redirect_to_another_host_drops_the_token(self):
        handler = hw._DropAuthOnNewHost()
        req = hw._request(hw.RELEASE_URL, "t0ken")
        moved = handler.redirect_request(req, None, 302, "Found", {}, "https://example.com/elsewhere")
        self.assertFalse(moved.has_header("Authorization"))
        same = handler.redirect_request(req, None, 302, "Found", {}, "https://api.github.com/repositories/1/releases/latest")
        self.assertEqual(same.get_header("Authorization"), "Bearer t0ken")


if __name__ == "__main__":
    unittest.main()
