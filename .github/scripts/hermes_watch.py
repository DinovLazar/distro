#!/usr/bin/env python3
"""Monthly watch on Will's engine and the runtimes it bundles (D-7.01-17, BLD-38).

Hermes Agent's package manager (pm) downloads its own CPython (with its own
OpenSSL), Node and ffmpeg into /usr/lib/wisp/hermes. Fedora's updates never
reach them: they only change when HERMES_TAG in the Containerfile is raised.
.github/workflows/hermes-watch.yml runs this once a month. It flags:

- a newer Hermes Agent release than HERMES_TAG;
- the bundled Python behind its 3.x line's latest patch or past end of life,
  or built more than 120 days ago (the build date stands in for OpenSSL);
- the bundled Node with a newer security release in its major line, or a
  major past end of life;
- the bundled ffmpeg behind its line's latest release or past end of life.

Chromium is shown for information only. The script only reads: it never
pushes, opens issues or PRs, or bumps anything. Exit 1 when anything is
flagged or a source can't be read (so an outage shows), 0 otherwise.

Standard library only. Run: python3 .github/scripts/hermes_watch.py [Containerfile]
"""

import datetime
import json
import os
import re
import socket
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import NamedTuple

USER_AGENT = "wisp-hermes-watch"
TIMEOUT = 30  # seconds, per request
MAX_BYTES = 16 * 1024 * 1024
BUILD_MAX_AGE_DAYS = 120

HERMES_REPO = "NousResearch/hermes-agent"
RELEASE_URL = f"https://api.github.com/repos/{HERMES_REPO}/releases/latest"
LOCK_URL = f"https://raw.githubusercontent.com/{HERMES_REPO}/{{ref}}/pm/lock.json"
PYTHON_EOL_URL = "https://endoflife.date/api/python.json"
NODE_EOL_URL = "https://endoflife.date/api/nodejs.json"
FFMPEG_EOL_URL = "https://endoflife.date/api/ffmpeg.json"
NODE_INDEX_URL = "https://nodejs.org/dist/index.json"
CHROME_URL = "https://googlechromelabs.github.io/chrome-for-testing/last-known-good-versions.json"

OK, INFO, FLAG, ERROR = "ok", "info", "flag", "error"
BUILD_ITEM = "Python build date"
CHROMIUM_ITEM = "Chromium (information only)"

_PYTHON = re.compile(r"(\d+)\.(\d+)\.(\d+)(?:\+(\d{8}))?")
_NODE_RELEASE = re.compile(r"v(\d+)\.(\d+)\.(\d+)")  # pre-releases don't match
_VERSION = re.compile(r"v?(\d+(?:\.\d+)*)")


class Row(NamedTuple):
    item: str
    pinned: str
    latest: str
    level: str  # OK, INFO, FLAG or ERROR
    status: str


# --- Reading the pins -------------------------------------------------------

def parse_containerfile(text):
    """HERMES_TAG and HERMES_COMMIT (None when there is none) from the ARG lines."""
    def arg(name):
        m = re.search(rf"^[ \t]*(?i:ARG)[ \t]+{name}=(\S+)", text, re.MULTILINE)
        return m.group(1).strip("\"'") if m else None

    tag = arg("HERMES_TAG")
    if not tag:
        raise ValueError("no 'ARG HERMES_TAG=' line")
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", tag):
        raise ValueError(f"HERMES_TAG {tag!r} isn't a tag")
    commit = arg("HERMES_COMMIT") or None
    if commit is not None and not re.fullmatch(r"[0-9a-fA-F]{7,64}", commit):
        raise ValueError(f"HERMES_COMMIT {commit!r} isn't a commit")
    return tag, commit


def parse_lock(text):
    """{package: version} from Hermes's pm/lock.json (schema 1)."""
    data = json.loads(text)
    schema = data.get("schema") if isinstance(data, dict) else None
    if schema != 1:
        raise ValueError(f"pm/lock.json schema is {schema!r}, expected 1")
    packages = data.get("packages")
    if not isinstance(packages, dict):
        raise ValueError("pm/lock.json has no packages")
    return {name: p["version"] for name, p in packages.items()
            if isinstance(p, dict) and isinstance(p.get("version"), str)}


# --- Versions and end-of-life dates -----------------------------------------

def version_tuple(text):
    """'v0.23.6' -> (0, 23, 6); None for anything else, pre-releases included."""
    m = _VERSION.fullmatch(str(text).strip())
    return tuple(int(p) for p in m.group(1).split(".")) if m else None


def _newer(a, b):
    """True when version tuple a is newer than b (missing parts count as 0)."""
    width = max(len(a), len(b))
    return a + (0,) * (width - len(a)) > b + (0,) * (width - len(b))


def _dotted(t):
    return ".".join(str(p) for p in t)


def newer_tag(pinned, latest):
    """True when Hermes's latest release tag is newer than the pinned one."""
    p, l = version_tuple(pinned), version_tuple(latest)
    if p is None:
        raise ValueError(f"HERMES_TAG {pinned!r} isn't vX.Y.Z")
    if l is None:
        raise ValueError(f"the latest release tag {latest!r} isn't vX.Y.Z")
    return _newer(l, p)


def _cycle(rows, cycle, source="endoflife.date"):
    """The endoflife.date entry for one release line, e.g. '3.14' or '26'."""
    if not isinstance(rows, list):
        raise ValueError(f"unexpected reply from {source}")
    for entry in rows:
        if isinstance(entry, dict) and str(entry.get("cycle")) == cycle:
            return entry
    raise ValueError(f"no {cycle} line on {source}")


def _past_eol(entry, today):
    """'' when the line is still supported, else a short reason."""
    eol = entry.get("eol")
    if eol is True:
        return "past end of life"
    if isinstance(eol, str):
        try:
            when = datetime.date.fromisoformat(eol)
        except ValueError:
            raise ValueError(f"unexpected end-of-life date {eol!r}") from None
        return f"past end of life ({eol})" if today >= when else ""
    return ""  # false or missing: no end date yet


def _latest_of(entry):
    latest = entry.get("latest")
    t = version_tuple(latest) if isinstance(latest, str) else None
    if t is None:
        raise ValueError(f"unexpected latest version {latest!r}")
    return latest, t


def _row(item, pinned, latest, problems, info=""):
    if problems:
        return Row(item, pinned, latest, FLAG, "Flagged: " + "; ".join(problems))
    if info:
        return Row(item, pinned, latest, INFO, info)
    return Row(item, pinned, latest, OK, "Up to date")


def error_row(item, pinned, reason, what=None):
    if isinstance(reason, BaseException):
        reason = _reason(reason)
    return Row(item, pinned or "-", "-", ERROR, f"Couldn't check {what or item}: {reason}")


def _checked(item, pinned, fn):
    """fn's row, or a "Couldn't check" row when its source can't be read."""
    try:
        return fn()
    except Exception as exc:  # any failure to read or understand a source
        return error_row(item, pinned, exc)


# --- The checks -------------------------------------------------------------

def compare_hermes(pinned, release):
    latest = release.get("tag_name") if isinstance(release, dict) else None
    if not isinstance(latest, str):
        raise ValueError("no tag_name in GitHub's reply")
    if newer_tag(pinned, latest):
        return Row("Hermes Agent", pinned, latest, FLAG, "Flagged: a newer release is out")
    return Row("Hermes Agent", pinned, latest, OK, "Up to date")


def compare_python(pinned, rows, today):
    """The bundled CPython against endoflife.date, plus its build date."""
    return [_checked("Python", pinned, lambda: _python_line(pinned, rows, today)),
            _checked(BUILD_ITEM, pinned, lambda: python_build_row(pinned, today))]


def _python_line(pinned, rows, today):
    m = _PYTHON.fullmatch(pinned)
    if not m:
        raise ValueError(f"unexpected version {pinned!r} in pm/lock.json")
    version = tuple(int(p) for p in m.group(1, 2, 3))
    cycle = f"{version[0]}.{version[1]}"
    entry = _cycle(rows, cycle)
    latest, latest_t = _latest_of(entry)
    problems = []
    if _newer(latest_t, version):
        problems.append(f"behind {cycle}'s latest patch")
    eol = _past_eol(entry, today)
    if eol:
        problems.append(f"{cycle} is {eol}")
    return _row("Python", _dotted(version), latest, problems)


def python_build_row(pinned, today):
    """python-build-standalone ships its own OpenSSL, so an old build means old
    OpenSSL fixes. Hermes's version string carries the build date (+YYYYMMDD)."""
    m = _PYTHON.fullmatch(pinned)
    if not m or not m.group(4):
        raise ValueError(f"no +YYYYMMDD build date in {pinned!r}")
    built = datetime.datetime.strptime(m.group(4), "%Y%m%d").date()
    age = (today - built).days
    if age > BUILD_MAX_AGE_DAYS:
        return Row(BUILD_ITEM, built.isoformat(), "-", FLAG,
                   f"Flagged: built {age} days ago, more than {BUILD_MAX_AGE_DAYS}")
    return Row(BUILD_ITEM, built.isoformat(), "-", OK, f"Built {age} days ago")


def compare_node(pinned, releases, rows, today):
    """Node against nodejs.org's release list and endoflife.date."""
    version = version_tuple(pinned)
    if version is None or len(version) != 3:
        raise ValueError(f"unexpected version {pinned!r} in pm/lock.json")
    if not isinstance(releases, list):
        raise ValueError("unexpected reply from nodejs.org")
    newer, security = [], []
    for release in releases:
        m = _NODE_RELEASE.fullmatch(str(release.get("version", ""))) if isinstance(release, dict) else None
        if not m:
            continue
        t = tuple(int(p) for p in m.groups())
        if t[0] == version[0] and _newer(t, version):
            newer.append(t)
            if release.get("security") is True:
                security.append(t)
    latest = _dotted(max(newer)) if newer else _dotted(version)
    entry = _cycle(rows, str(version[0]))
    problems = []
    if len(security) == 1:
        problems.append(f"security release {_dotted(security[0])} is out")
    elif security:
        problems.append(f"{len(security)} security releases are out (newest {_dotted(max(security))})")
    eol = _past_eol(entry, today)
    if eol:
        problems.append(f"Node {version[0]} is {eol}")
    info = ""
    if newer:
        info = f"Behind by {len(newer)} release{'s' if len(newer) != 1 else ''}, none of them security fixes"
    return _row("Node.js", pinned, latest, problems, info)


def compare_ffmpeg(pinned, rows, today):
    """ffmpeg against its X.Y line on endoflife.date."""
    version = version_tuple(pinned)
    if version is None or len(version) < 2:
        raise ValueError(f"unexpected version {pinned!r} in pm/lock.json")
    cycle = f"{version[0]}.{version[1]}"
    entry = _cycle(rows, cycle)
    latest, latest_t = _latest_of(entry)
    problems = []
    if _newer(latest_t, version):
        problems.append(f"behind {cycle}'s latest release")
    eol = _past_eol(entry, today)
    if eol:
        problems.append(f"{cycle} is {eol}")
    return _row("ffmpeg", pinned, latest, problems)


def compare_chromium(pinned, channels):
    """Information only: Hermes's Chrome for Testing build against Chrome stable."""
    m = re.fullmatch(r"(?:\d+\+)?(\d+(?:\.\d+){3})", pinned)
    chrome = m.group(1) if m else pinned
    try:
        stable = channels["channels"]["Stable"]["version"]
    except (KeyError, TypeError):
        stable = None
    ours = version_tuple(chrome)
    theirs = version_tuple(stable) if isinstance(stable, str) else None
    if ours is None or theirs is None:
        return Row(CHROMIUM_ITEM, pinned, "-", INFO, "Couldn't compare with Chrome stable")
    if _newer(theirs, ours):
        return Row(CHROMIUM_ITEM, pinned, stable, INFO,
                   "Behind Chrome stable; it updates with Hermes")
    return Row(CHROMIUM_ITEM, pinned, stable, OK, "Up to date")


# --- Output -----------------------------------------------------------------

def _clean(text, limit=160):
    """One table-safe line: values come from the network."""
    text = re.sub(r"[\x00-\x1f\x7f]+", " ", str(text)).strip()
    if len(text) > limit:
        text = text[:limit - 3] + "..."
    return text


def _cell(text):
    return _clean(text).replace("|", "\\|")


def render_summary(tag, commit, rows, today):
    lines = ["## Will's engine: Hermes Agent and its bundled runtimes", ""]
    if tag:
        pin = f"Hermes Agent {_clean(tag)}"
        pin += f" at commit `{_clean(commit)[:12]}`" if commit else " (no HERMES_COMMIT, so read at the tag)"
        lines.append(f"Pinned in the Containerfile: {pin}. Checked {today.isoformat()}.")
        lines.append("")
    lines += ["| Item | Pinned | Latest | Status |", "| --- | --- | --- | --- |"]
    for r in rows:
        lines.append("| " + " | ".join(_cell(v) for v in (r.item, r.pinned, r.latest, r.status)) + " |")
    lines.append("")
    if any(r.item == BUILD_ITEM for r in rows):
        lines.append("The Python build date stands in for the bundled OpenSSL: Hermes's Python "
                     "comes from python-build-standalone with its own OpenSSL, so an old build "
                     "means old OpenSSL fixes.")
        lines.append("")
    flagged = sum(r.level == FLAG for r in rows)
    unread = sum(r.level == ERROR for r in rows)
    if not (flagged or unread):
        lines.append("Nothing flagged.")
        return "\n".join(lines) + "\n"
    counts = [f"{flagged} flagged"] if flagged else []
    if unread:
        counts.append(f"{unread} couldn't be checked")
    notes = [f"**{', '.join(counts)}.**"]
    hermes = next((r.level for r in rows if r.item == "Hermes Agent"), None)
    if hermes == FLAG:
        notes.append("To pick up the newer Hermes, raise HERMES_TAG and HERMES_COMMIT in the "
                     "Containerfile and test the build in the VM.")
    elif any(r.level == FLAG for r in rows):
        notes.append("The bundled runtimes change only with a Hermes release"
                     + (", and there is no newer one yet." if hermes == OK else "."))
    if unread:
        notes.append("Run this again later; if a source keeps failing, its address or format "
                     "may have changed.")
    notes.append("This check never changes anything by itself.")
    lines.append(" ".join(notes))
    return "\n".join(lines) + "\n"


def _annotation(row):
    message = _clean(f"{row.item}: {row.status}", 300)
    message = message.replace("%", "%25")
    return f"::{'error' if row.level == ERROR else 'warning'}::{message}"


# --- Network ----------------------------------------------------------------

class _DropAuthOnNewHost(urllib.request.HTTPRedirectHandler):
    """urllib keeps every header on a redirect; the token stays with its host."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None and urllib.parse.urlsplit(newurl).hostname != urllib.parse.urlsplit(req.full_url).hostname:
            new.remove_header("Authorization")
        return new


def _request(url, token=None):
    headers = {"User-Agent": USER_AGENT}
    if urllib.parse.urlsplit(url).hostname == "api.github.com":
        headers["Accept"] = "application/vnd.github+json"
        headers["X-GitHub-Api-Version"] = "2022-11-28"
        if token:  # only for the rate limit; the token never leaves GitHub's API
            headers["Authorization"] = f"Bearer {token}"
    return urllib.request.Request(url, headers=headers)


def fetch(url, token=None):
    """GET url as text."""
    opener = urllib.request.build_opener(_DropAuthOnNewHost)
    with opener.open(_request(url, token), timeout=TIMEOUT) as resp:
        data = resp.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("the reply is too big")
    return data.decode("utf-8")


def _reason(exc):
    if isinstance(exc, urllib.error.HTTPError):
        return f"HTTP {exc.code}"
    if isinstance(exc, urllib.error.URLError):
        return _clean(exc.reason)
    if isinstance(exc, (socket.timeout, TimeoutError)):
        return "timed out"
    if isinstance(exc, json.JSONDecodeError):
        return "the reply isn't JSON"
    if isinstance(exc, UnicodeDecodeError):
        return "the reply isn't text"
    return _clean(exc) or type(exc).__name__


# --- Main -------------------------------------------------------------------

def main(argv=None, fetch=fetch, today=None, environ=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    environ = os.environ if environ is None else environ
    today = today or datetime.datetime.now(datetime.timezone.utc).date()
    containerfile = Path(argv[0]) if argv else Path(__file__).resolve().parents[2] / "Containerfile"
    token = environ.get("GITHUB_TOKEN") or None

    rows, tag, commit = [], None, None
    try:
        tag, commit = parse_containerfile(containerfile.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        rows.append(error_row("Containerfile", "-", exc, what="the Containerfile"))
    if tag:
        rows.append(_checked("Hermes Agent", tag,
                             lambda: compare_hermes(tag, json.loads(fetch(RELEASE_URL, token)))))
        rows += _runtime_rows(tag, commit, fetch, today)

    summary = render_summary(tag, commit, rows, today)
    print(summary)
    if environ.get("GITHUB_ACTIONS") == "true":
        for r in rows:
            if r.level in (FLAG, ERROR):
                print(_annotation(r))
    path = environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(summary)
    return 1 if any(r.level in (FLAG, ERROR) for r in rows) else 0


def _runtime_rows(tag, commit, fetch, today):
    """The runtimes in Hermes's pm/lock.json at the pinned commit (or the tag)."""
    def get_json(url):
        return json.loads(fetch(url))

    try:
        lock = parse_lock(fetch(LOCK_URL.format(ref=commit or tag)))
    except Exception as exc:
        return [error_row("Bundled runtimes", "-", exc, what="the bundled runtimes (pm/lock.json)")]

    def missing(item):
        return error_row(item, "-", "not in Hermes's pm/lock.json")

    rows = []
    python = lock.get("python")
    if python is None:
        rows.append(missing("Python"))
    else:
        try:
            eol = get_json(PYTHON_EOL_URL)
        except Exception as exc:
            rows += [error_row("Python", python, exc),
                     _checked(BUILD_ITEM, python, lambda: python_build_row(python, today))]
        else:
            rows += compare_python(python, eol, today)

    node = lock.get("node")
    if node is None:
        rows.append(missing("Node.js"))
    else:
        rows.append(_checked("Node.js", node, lambda: compare_node(
            node, get_json(NODE_INDEX_URL), get_json(NODE_EOL_URL), today)))

    ffmpeg = lock.get("ffmpeg")
    if ffmpeg is None:
        rows.append(missing("ffmpeg"))
    else:
        rows.append(_checked("ffmpeg", ffmpeg, lambda: compare_ffmpeg(ffmpeg, get_json(FFMPEG_EOL_URL), today)))

    chromium = lock.get("chromium")
    if chromium is not None:  # information only: never fails the check
        try:
            rows.append(compare_chromium(chromium, get_json(CHROME_URL)))
        except Exception as exc:
            rows.append(Row(CHROMIUM_ITEM, chromium, "-", INFO,
                            f"Couldn't read Chrome stable's version: {_reason(exc)}"))
    return rows


if __name__ == "__main__":
    sys.exit(main())
