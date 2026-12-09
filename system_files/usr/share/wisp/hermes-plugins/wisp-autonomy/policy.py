"""Which of Will's steps need the user's yes (D-2.01-4, D-2.05-4).

Three levels, picked by the user (Balanced by default):

- Careful: Will reads, searches and opens things freely; every change asks.
- Balanced: reading, searching, opening apps and working inside the free
  folders (~/Projects, Will's folder ~/Will and any the user adds) are free.
  Installing apps, changing settings, editing files elsewhere, sending email
  or messages, posting online, and running scripts, unknown programs or code
  that are not provably inside a free folder ask (D-2.05-4).
- Free: Will acts freely, except for the always-ask list.

Always asks, on every level: deleting files, admin or system changes (sudo,
rpm-ostree), anything with money or passwords (reading them too), and changes
to Will's own rules, Wisp's own parts and the engine's approval route.

``decide()`` returns ``None`` (go ahead) or a ``Verdict``. A verdict's rule key
tells the popup which buttons to show: ``wisp-ask:<category>:<scope>`` gets
Deny, Allow and Always allow; ``wisp-always:<category>`` gets Deny and Allow
once (the user, 5 Dec 2026). "Always allow" is remembered by Hermes for that
rule key, so the scope keeps it narrow: one program and what it does
(``flatpak-install``), one folder (``Documents``), one web host or one tool.

This is a best-effort reading of tool calls, not a sandbox (D-2.05-3): a
program can hide what it does. Hermes's own dangerous-command check and its
hard blocklist stay on underneath.
"""

from __future__ import annotations

import fnmatch
import glob
import hashlib
import itertools
import json
import os
import pwd
import re
import shlex
import stat
import subprocess
import urllib.parse
from dataclasses import dataclass, field, replace
from pathlib import Path

CAREFUL, BALANCED, FREE = "careful", "balanced", "free"
LEVELS = (CAREFUL, BALANCED, FREE)
DEFAULT_LEVEL = BALANCED

HOME = Path(os.path.expanduser("~"))

# Fixed places, whatever XDG_CONFIG_HOME or the environment say (SEC-06,
# BLD-V03): the Wisp app writes the same file, and Will cannot point the
# rules at a file of his own.
# {"level": "balanced", "free_folders": ["~/Music/Scores"]}
SETTINGS_PATH = HOME / ".config/wisp/autonomy.json"
SELF_BUILDING_SWITCH = HOME / ".config/wisp/self-building.json"
WORKSHOP_BIN = "/usr/libexec/wisp/wisp-workshop"

# Free on Balanced for everyone, before the user's own list (D-2.05-7, D-2.01-4):
# the projects folder (D-6.02-1) and Will's agent folder.
BUILTIN_FREE_FOLDERS = ("~/Projects", "~/Will")
# The Wisp app's project list (D-4.02-5): each project's folder is free too,
# since a project can use a folder of the user's choosing (D-6.02-3, D-6.02-4).
# It sits in ~/.config/wisp, one of Will's own places, so only the app, or
# Will's wisp_project tool after these rules checked the folder, adds to it.
PROJECTS_LIST = ".config/wisp/projects.json"
# Each project's own notes for Will and its recent work (Phase 6.03).
PROJECT_WILL = ".will"


def project_folders() -> tuple[str, ...]:
    """The folders of the user's projects, strictly inside the home folder."""
    try:
        with open(HOME / PROJECTS_LIST, encoding="utf-8") as f:
            projects = json.load(f).get("projects")
    except (OSError, ValueError, AttributeError):
        return ()
    if not isinstance(projects, list):
        return ()
    home = os.path.normpath(str(HOME))
    out = []
    for p in projects:
        folder = p.get("folder") if isinstance(p, dict) else None
        if not isinstance(folder, str) or not folder.startswith("/"):
            continue
        folder = os.path.normpath(folder)
        if folder.startswith(home + "/"):
            out.append(folder)
    return tuple(out)


@dataclass(frozen=True)
class Settings:
    level: str = DEFAULT_LEVEL
    # Free folders the user added; the built-in ones always count too.
    free_folders: tuple[str, ...] = ()


@dataclass(frozen=True)
class Verdict:
    strength: str  # "always" (every level), "ask" (Careful, Balanced) or "careful" (Careful only)
    category: str
    title: str
    detail: str = ""
    scope: str = ""  # what "Always allow" covers
    # The parts of a long command that made this verdict (BLD-13, SEC-14).
    focus: tuple = field(default=(), compare=False)

    @property
    def rule_key(self) -> str:
        if self.strength == "always":
            return f"wisp-always:{self.category}"
        # Careful-only steps get Always allow too.
        return f"wisp-ask:{self.category}:{self.scope}" if self.scope else f"wisp-ask:{self.category}"

    @property
    def message(self) -> str:
        """What the popup shows: a title line, the detail, then a tag line.

        Hermes does not always pass the rule key on to the popup (its newer
        run API sends only this text), so the last line repeats it as
        ``[wisp-ask]`` or ``[wisp-always:<category>]``. The popup reads the tag
        to pick its buttons and hides it.

        A long detail shows its start and then every part that needs the yes,
        so padding cannot push the risky part out of sight (BLD-13, SEC-14).
        A change to Wisp lists every file, however long (BLD-10).
        """
        detail = self.detail.strip()
        if len(detail) > 600 and self.category != "build":
            detail = _clip(detail, self.focus)
        tag = f"[wisp-always:{self.category}]" if self.strength == "always" else "[wisp-ask]"
        return "\n".join(part for part in (self.title, detail, tag) if part)


def _clip(detail: str, focus) -> str:
    head = detail[:200]
    lines = [head.rstrip() + "…"]
    shown = len(head)
    seen = set()
    for seg in focus:
        seg = str(seg).strip()
        if not seg or seg in seen:
            continue
        seen.add(seg)
        at = detail.find(seg)
        if 0 <= at and at + len(seg) <= 200:
            continue  # already in the first lines
        if len(lines) > 8:
            break
        if len(seg) > 300:
            seg = seg[:299] + "…"
            shown += 299
        else:
            shown += len(seg)
        lines.append(seg)
    lines.append(f"[{max(len(detail) - shown, 0)} characters not shown]")
    return "\n".join(lines)


def _no_constant(name):
    raise ValueError(name)


def _app_json(text: str):
    """json.loads, refusing what the app's JSON reader (serde_json) refuses:
    NaN and Infinity, lone surrogates, and nesting deeper than 127."""
    data = json.loads(text, parse_constant=_no_constant)
    stack = [(data, 1)]
    while stack:
        item, depth = stack.pop()
        if isinstance(item, (dict, list)):
            if depth > 127:
                raise ValueError("too deep")
            values = list(item.items()) if isinstance(item, dict) else [(None, v) for v in item]
            for key, value in values:
                if isinstance(key, str):
                    key.encode("utf-8")
                stack.append((value, depth + 1))
        elif isinstance(item, str):
            item.encode("utf-8")  # a lone surrogate raises (a ValueError)
    return data


def load_settings(path: str | Path | None = None) -> Settings:
    """The user's level, read exactly as the Wisp app reads it (B4 mirrors this).

    No file, an unreadable one or broken JSON: Balanced, the default. JSON that
    is not an object, or a level that is not careful, balanced or free:
    Careful, the safest. ``free_folders`` must be a list of strings.
    """
    path = Path(os.path.expanduser(str(path))) if path else SETTINGS_PATH
    try:
        with open(path, encoding="utf-8") as f:
            data = _app_json(f.read())
    except (OSError, ValueError):
        return Settings()
    if not isinstance(data, dict):
        return Settings(level=CAREFUL)
    level = data.get("level", DEFAULT_LEVEL)
    if isinstance(level, str):
        level = level.lower()
    if level not in LEVELS:
        level = CAREFUL  # an unreadable choice falls back to the safest level
    folders = data.get("free_folders")
    if not isinstance(folders, list) or not all(isinstance(f, str) for f in folders):
        folders = []
    return Settings(level=level, free_folders=tuple(folders))


def decide(tool_name: str, args: dict, settings: Settings, task_id=None) -> Verdict | None:
    """``task_id``: the engine's task, whose working folder relative paths
    are in. None outside the engine (tests and tools)."""
    verdict = classify(tool_name, args, settings, task_id)
    if verdict is None:
        return None
    if verdict.strength == "always":
        return verdict
    if verdict.strength == "ask" and settings.level in (CAREFUL, BALANCED):
        return verdict
    if verdict.strength == "careful" and settings.level == CAREFUL:
        return verdict
    return None


# ---------------------------------------------------------------------------
# Places

# Inside the home folder, but holding passwords, keys or payment details.
SECRET_PLACES = (
    ".ssh", ".gnupg", ".password-store", ".local/share/keyrings", ".pki",
    ".mozilla", ".config/google-chrome", ".config/chromium", ".config/BraveSoftware",
    ".netrc", ".git-credentials", ".docker/config.json",
    # Will's engine keys (BLD-03, SEC-04): provider API keys and logins.
    ".hermes/.env",
    # Copies of those keys and logins (GAP1-01): Hermes's snapshots, taken
    # before a change of Will's engine, and its settings backups.
    ".hermes/state-snapshots", ".hermes/backups",
    ".config/gh", ".config/rclone", ".aws", ".kube", ".config/Bitwarden", ".local/share/kwalletd",
    ".config/microsoft-edge", ".config/vivaldi", ".config/opera", ".local/share/epiphany",
    ".var/app/org.mozilla.firefox", ".var/app/com.google.Chrome", ".var/app/org.chromium.Chromium",
    ".var/app/com.brave.Browser", ".var/app/io.gitlab.librewolf-community", ".var/app/org.gnome.Epiphany",
    ".var/app/com.microsoft.Edge", ".var/app/com.vivaldi.Vivaldi", ".var/app/com.opera.Opera",
    # More logins and tokens (BLD-03, SEC-04).
    ".config/gcloud", ".azure", ".npmrc", ".pypirc", ".cargo/credentials", ".cargo/credentials.toml",
    ".config/hub", ".thunderbird", ".var/app/org.mozilla.Thunderbird", ".config/Signal",
    ".var/app/org.signal.Signal", ".config/discord", ".var/app/com.discordapp.Discord",
    ".local/share/TelegramDesktop", ".var/app/org.telegram.desktop", ".config/goa-1.0",
)
# Will's own rules and engine settings: only the user changes these.
SELF_PLACES = (
    ".hermes", ".config/wisp",
    # Any desktop add-on runs inside the Shell, next to Wisp's approval
    # popup, and the settings database says which ones are on (SEC-V04).
    ".local/share/gnome-shell/extensions", ".config/dconf/user",
    # What self-building made live and its record: only an approved change
    # (wisp_build_apply) may touch these (Phase 4.06). The workshop's own git
    # folder too: a hook or config there would run on the next apply.
    ".local/share/wisp/workshop-live", ".local/state/wisp", ".local/share/wisp/workshop/.git",
    # The engine's unit and anything that feeds it environment (SEC-06).
    ".config/systemd/user/wisp-engine.service", ".config/systemd/user/wisp-engine.service.d",
    ".config/environment.d", ".config/systemd/user.conf", ".config/systemd/user.conf.d",
    # Will's agent folder (Phase 6.01, D-6.01-4): the files that steer him.
    # His skills and recordings in it are ordinary files.
    "Will/Personality.md", "Will/Instructions.md", "Will/How I use Wisp.md", "Will/Memory",
    # His recent memory and the list of projects go into every new chat
    # (Phase 6.03, D-6.03-1): he sets his line with wisp_recent instead.
    "Will/Current.md", "Will/History", "Will/Projects.md",
    # The Undo for a skill Will saved from a recording (D-4.07-5): if he could
    # rewrite it, Undo would put back a skill he planted (SEC-25).
    ".local/share/wisp/skill-undo",
)
# The same places where an environment variable moves them. Added to the
# home-based ones, never instead of them (SEC-06).
_ENV_SELF = {
    "HERMES_HOME": ("",),
    "XDG_CONFIG_HOME": ("wisp", "systemd/user/wisp-engine.service", "systemd/user/wisp-engine.service.d",
                        "environment.d", "systemd/user.conf", "systemd/user.conf.d", "dconf/user"),
    "XDG_DATA_HOME": ("gnome-shell/extensions", "wisp/workshop-live", "wisp/workshop/.git", "wisp/skill-undo"),
    "XDG_STATE_HOME": ("wisp",),
}
_ENV_SECRET = {
    "HERMES_HOME": (".env", "state-snapshots", "backups"),
    "XDG_CONFIG_HOME": ("gh", "rclone", "Bitwarden", "google-chrome", "chromium", "BraveSoftware",
                        "microsoft-edge", "vivaldi", "opera", "gcloud", "hub", "Signal", "discord", "goa-1.0"),
    "XDG_DATA_HOME": ("keyrings", "kwalletd", "epiphany", "TelegramDesktop"),
}
# Will's workshop, where he drafts changes to Wisp (Phase 4.06). With
# self-building on, drafting there is like working in a free folder: nothing
# in it is live until you approve the change.
WORKSHOP = ".local/share/wisp/workshop"
# Places anyone may scribble in.
SCRATCH_PLACES = ("/tmp", "/var/tmp", "/dev/null", "/dev/stdout", "/dev/stderr", "/dev/tty", "/dev/fd")

SELF, SECRET, SYSTEM, HOME_PLACE, FREE_PLACE, SCRATCH, UNKNOWN = (
    "self", "secret", "system", "home", "free", "scratch", "unknown")
# Strongest first: self, secret and system beat home, which beats the free
# folders, which beat scratch. A place Wisp cannot work out counts as home.
_PLACE_RANK = {SELF: 6, SECRET: 5, SYSTEM: 4, HOME_PLACE: 3, UNKNOWN: 3, FREE_PLACE: 2, SCRATCH: 1, None: 0}


def self_building_on() -> bool:
    """Self-building is off unless the switch file says on (D-0.00-6)."""
    try:
        with open(SELF_BUILDING_SWITCH, encoding="utf-8") as f:
            return json.load(f).get("on") is True
    except (OSError, ValueError, AttributeError):
        return False


def _runtime_dir() -> str:
    # $XDG_RUNTIME_DIR is always this for the user's session; never trust the
    # variable itself, which a command can set (D-2.05-5).
    return f"/run/user/{os.getuid()}"


def _env_root(name: str) -> str | None:
    value = os.environ.get(name, "")
    return os.path.normpath(value) if value.startswith("/") else None


def _forms(path: str) -> tuple:
    """A path as written (normalised) and with its links followed."""
    a = os.path.normpath(path)
    if a.startswith(("/dev/", "/proc/")):
        return (a,)
    b = os.path.realpath(a)
    return (a,) if a == b else (a, b)


def _home_path(folder: str) -> str:
    folder = folder.strip()
    home = str(HOME)
    if folder == "~" or folder.startswith("~/"):
        folder = home + folder[1:]
    elif folder.startswith("$HOME/") or folder.startswith("${HOME}/"):
        folder = home + folder[folder.index("/"):]
    elif not folder.startswith("/"):
        folder = os.path.join(home, folder)
    return os.path.normpath(folder)


def _alternation(paths) -> str:
    alts = sorted({("" if p == "/" else re.escape(p)) for p in paths}, key=len, reverse=True)
    return "|".join(alts) if alts else "(?!)"


class _Bases:
    """Every protected or free place as strings, both as written and with
    links followed, for one decision (the home folder is read at call time)."""

    def __init__(self, settings: Settings, self_building: bool):
        home = os.path.normpath(str(HOME))
        homes = _forms(home)
        self.home = list(homes)

        def under_home(rels):
            out = []
            for rel in rels:
                for h in homes:
                    out.append(os.path.normpath(os.path.join(h, rel)))
                out.extend(_forms(os.path.join(home, rel)))
            return out

        def env_places(table):
            out = []
            for name, rels in table.items():
                root = _env_root(name)
                if root:
                    for rel in rels:
                        out.extend(_forms(os.path.join(root, rel) if rel else root))
            return out

        runtime = _forms(_runtime_dir() + "/wisp")
        # A project's .will folder: its instructions and recent work go into
        # every chat of the project (Phase 6.03, D-6.03-3), so they are Will's
        # own rules inside an otherwise free folder.
        project_will = []
        for folder in project_folders():
            project_will.extend(_forms(os.path.join(folder, PROJECT_WILL)))
        self.self_ = sorted(set(under_home(SELF_PLACES) + env_places(_ENV_SELF) + list(runtime) + project_will))
        self.secret = sorted(set(under_home(SECRET_PLACES) + env_places(_ENV_SECRET)))
        self.secret_read = sorted(set(self.secret) | set(runtime))
        auth = list(_forms(os.path.join(home, ".hermes")))
        if _env_root("HERMES_HOME"):
            auth.extend(_forms(_env_root("HERMES_HOME")))
        # ~/.hermes/auth*.json holds the logins Hermes made.
        self.auth = sorted(set(auth))
        free = []
        for folder in BUILTIN_FREE_FOLDERS + project_folders() + tuple(settings.free_folders):
            free.extend(_forms(_home_path(folder)))
        if self_building:
            free.extend(_forms(os.path.join(home, WORKSHOP)))
        self.free = sorted(set(free))
        scratch = []
        for p in SCRATCH_PLACES:
            scratch.extend(_forms(p))
        self.scratch = sorted(set(scratch))
        auth_alt = "|".join(re.escape(a) + r"/auth[^/]*\.json" for a in self.auth)
        secret_alt = _alternation(self.secret) + ("|" + auth_alt if auth_alt else "")
        # Self and secret places always win. Among free, scratch and home the
        # closest folder wins, so a home that sits inside /tmp still counts as
        # home, not scratch; for the same folder, free beats scratch beats home.
        self.root_place = {}
        for place, roots in ((HOME_PLACE, self.home), (SCRATCH, self.scratch), (FREE_PLACE, self.free)):
            for r in roots:
                self.root_place[r] = place
        self.write_re = re.compile(
            "(?:(?P<self>%s)|(?P<secret>%s)|(?P<root>%s))(?:/|$)" % (
                _alternation(self.self_), secret_alt, _alternation(self.root_place)))
        self.read_re = re.compile("(?:%s|%s)(?:/|$)" % (
            _alternation(self.secret_read), auth_alt or "(?!)"))
        # Folders that hold a place inside them: a path right inside any other
        # folder has the same place as that folder, so it is looked up once.
        self.write_prefixes = _ancestors(self.self_ + self.secret + self.free + self.scratch + self.home) | \
            set(self.auth)
        self.read_prefixes = _ancestors(self.secret_read) | set(self.auth)
        self.write_cache = {}
        self.read_cache = {}


def _ancestors(paths) -> set:
    out = set()
    for p in paths:
        while p not in ("/", ""):
            p = os.path.dirname(p)
            out.add(p)
    return out


def _norm(p: str) -> str:
    """os.path.normpath, skipped for a path that is already plain."""
    if "//" in p or "/." in p or (p.endswith("/") and p != "/") or not p.startswith("/"):
        return os.path.normpath(p)
    return p


def _under(p: str, base: str) -> bool:
    return base == "/" or p == base or p.startswith(base + "/")


def place_of(path: str, cwd: Path, settings: Settings) -> str:
    """'self', 'secret', 'system', 'scratch', 'free', 'home' or 'unknown' for
    a file Will would change."""
    ctx = _Ctx(settings)
    w = _tool_word(str(path))
    return _write_place(ctx, [str(cwd)], w)


# ---------------------------------------------------------------------------
# One decision's working state

class _Ctx:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.found = []  # (Verdict, the part of the command it came from)
        self.real = {}
        self._bases = None
        self.walked = 0
        self.nest = 0
        self.scripts = 0
        self.recipes = 0  # walking a makefile's recipes: a long walk is cut and asks
        self.truncated = False
        # Files this command writes before it may run them: path -> the text
        # written, or None when Wisp cannot tell (D-2.05-4, SEC-V01).
        self.written = {}

    @property
    def bases(self) -> _Bases:
        if self._bases is None:
            self._bases = _Bases(self.settings, self_building_on())
        return self._bases

    def add(self, verdict, text: str):
        if verdict is not None:
            self.found.append((verdict, text))


# SEC-V02: /proc/self/root/x is /x; /proc/<pid>/cwd and fd point anywhere.
_PROC_ROOT = re.compile(r"/proc/(?:self|thread-self|\d+)(?:/task/\d+)?/root(?=/|$)")
_PROC_ANY = re.compile(r"/proc/(?:self|thread-self|\d+)(?:/task/\d+)?/(?:cwd|fd|fdinfo|map_files|environ|mem|"
                       r"cmdline|exe)(?:/|$)")
# SEC-05: Wisp's runtime folder of any user, not only this one's.
_RUNTIME_WISP = re.compile(r"/run/user/\d+/wisp(?:/|$)")


def _real(ctx: _Ctx, raw: str) -> str:
    """os.path.realpath, remembered for this decision, '..' taken after links."""
    hit = ctx.real.get(raw)
    if hit is not None:
        return hit
    m = _PROC_ROOT.match(raw)
    if m:
        ctx.real[raw] = _real(ctx, "/" + raw[m.end():].lstrip("/"))
        return ctx.real[raw]
    if raw.startswith(("/dev/", "/proc/")):
        ctx.real[raw] = os.path.normpath(raw)
        return ctx.real[raw]
    cur = "/"
    for part in raw.split("/"):
        if not part or part == ".":
            continue
        if part == "..":
            cur = os.path.dirname(cur) or "/"
            continue
        nxt = "/" + part if cur == "/" else cur + "/" + part
        known = ctx.real.get(nxt)
        if known is None:
            try:
                link = stat.S_ISLNK(os.lstat(nxt).st_mode)
            except (OSError, ValueError):
                link = False
            known = os.path.realpath(nxt) if link else nxt
            ctx.real[nxt] = known
        cur = known
    ctx.real[raw] = cur
    return cur


_MISSING = object()


def _write_match(B, p: str):
    m = B.write_re.match(p)
    if not m:
        return None
    if m.lastgroup == "root":
        return B.root_place.get(m.group("root") or "/")
    return m.lastgroup


def _place1(ctx: _Ctx, p: str, allow_system: bool):
    B = ctx.bases
    if p.startswith("/run/user/") and _RUNTIME_WISP.match(p):
        return SELF
    d = os.path.dirname(p)
    if d in B.write_prefixes:
        place = _write_match(B, p)
    else:
        place = B.write_cache.get(d, _MISSING)
        if place is _MISSING:
            place = B.write_cache[d] = _write_match(B, p)
    if place:
        return place
    return SYSTEM if allow_system else None


def _secret_form(B, p: str) -> bool:
    if p.startswith(("/run/user/", "/proc/")) and (_RUNTIME_WISP.match(p) or _PROC_ANY.match(p)):
        return True
    d = os.path.dirname(p)
    if d in B.read_prefixes:
        return B.read_re.match(p) is not None
    hit = B.read_cache.get(d)
    if hit is None:
        hit = B.read_cache[d] = B.read_re.match(p) is not None
    return hit


def _strongest_place(places):
    return max(places, key=lambda p: _PLACE_RANK[p]) if places else None


# ---------------------------------------------------------------------------
# Words: a command's words after the shell has done its part

_SUB = "\x00"  # stands for an expansion the classifier cannot work out


class _W:
    """One expanded word. ``dyn`` is where the first part Wisp cannot know
    starts (a glob or an unresolved expansion), ``dk`` which of the two."""

    __slots__ = ("s", "dyn", "dk", "unres", "quoted")

    def __init__(self, s, dyn=-1, dk="", unres=False, quoted=False):
        self.s, self.dyn, self.dk, self.unres, self.quoted = s, dyn, dk, unres, quoted

    def tail(self, k: int) -> "_W":
        s = self.s[k:]
        dyn = self.dyn - k if self.dyn >= k else -1
        return _W(s, dyn, self.dk if dyn >= 0 else "", _SUB in s, self.quoted)

    @property
    def fixed(self) -> bool:
        return self.dyn < 0

    def __repr__(self):
        return f"_W({self.s!r})"


def _lit(text: str) -> _W:
    return _W(text)


def _tool_word(path: str) -> _W:
    """A path from a file tool: ~ and the known variables expand; anything
    else with $ or a backtick is unknown. Tools do not glob."""
    s = path.strip()
    if s == "~" or s.startswith("~/"):
        s = str(HOME) + s[1:]
    out, i, n = [], 0, len(s)
    env = _State.defaults()
    while i < n:
        c = s[i]
        if c == "$":
            m = re.match(r"\$(?:\{([A-Za-z_][A-Za-z0-9_]*)\}|([A-Za-z_][A-Za-z0-9_]*))", s[i:])
            if m:
                value = env.get(m.group(1) or m.group(2))
                out.append(value if value is not None else _SUB)
                i += m.end()
                continue
            out.append(_SUB)
        elif c == "`":
            out.append(_SUB)
        else:
            out.append(c)
        i += 1
    text = "".join(out)
    at = text.find(_SUB)
    return _W(text, at, "u" if at >= 0 else "", at >= 0)


def _is_pathlike(w: _W) -> bool:
    s = w.s
    return bool(s) and (w.unres or s.startswith(("/", "~", "./", "../")) or "/" in s or s in (".", ".."))


# ---------------------------------------------------------------------------
# Where a word points

def _cands(cwds, w: _W):
    """Absolute texts this word may mean, one per possible working folder.
    None: somewhere Wisp cannot work out."""
    s = w.s
    if not s:
        return []
    if w.dyn == 0 and w.dk == "u":
        return [None]  # starts with something unknown: could be anywhere
    if s.startswith("/"):
        return [s]
    out = []
    for cwd in cwds:
        if cwd is None:
            out.append(None)
        else:
            out.append(cwd.rstrip("/") + "/" + s if cwd != "/" else "/" + s)
    return out


def _dyn_at(text: str, w: _W) -> int:
    """Where the unknown part starts in an absolute candidate text."""
    i = text.find(_SUB)
    if w.dyn < 0:
        return i
    g = len(text) - (len(w.s) - w.dyn)
    return g if i < 0 else min(i, g)


def _prefix_dir(text: str, at: int) -> str:
    head = text[:at]
    cut = head.rfind("/")
    return head[:cut] if cut > 0 else "/"


def _glob_pattern(text: str, d: str, glob_only: bool):
    """The path part right after folder ``d`` when it is only a glob."""
    if not glob_only:
        return None
    return text[len(d) + 1 if d != "/" else 1:].split("/", 1)[0]


def _contains(d: str, bases, pattern) -> bool:
    """True when folder ``d`` is inside one of ``bases`` or holds one that the
    unknown part could reach (``pattern``: the glob that follows ``d``)."""
    for b in bases:
        if _under(d, b):
            return True
        if _under(b, d):
            if pattern is None:
                return True
            rel = b[len(d) + 1 if d != "/" else 1:]
            first = rel.split("/", 1)[0]
            # A glob matches a dot name only when it starts with a dot itself.
            if first.startswith(".") and not pattern.startswith("."):
                continue
            if fnmatch.fnmatchcase(first, pattern):
                return True
    return False


def _write_place(ctx: _Ctx, cwds, w: _W) -> str:
    best = None
    for text in _cands(cwds, w):
        if text is None:
            bare = w.s.replace(_SUB, "")
            place = SELF if _BARE_SELF.search(bare) else SECRET if _BARE_SECRET.search(bare) else UNKNOWN
        elif _PROC_ANY.match(text):
            place = UNKNOWN
        else:
            at = _dyn_at(text, w)
            if at < 0:
                place = _strongest_place([_place1(ctx, _norm(text), False), _place1(ctx, _real(ctx, text), True)])
            else:
                place = _dyn_place(ctx, text, at, w)
        if _PLACE_RANK[place] > _PLACE_RANK[best]:
            best = place
    return best


def _dyn_place(ctx: _Ctx, text: str, at: int, w: _W) -> str:
    """SEC-01, D-2.05-4: a path with a part Wisp cannot work out. Its fixed
    folder decides; it is never better than home, so it asks when unsure."""
    d = _prefix_dir(text, at)
    pattern = _glob_pattern(text, d, _SUB not in text and w.dk == "g")
    B = ctx.bases
    forms = {os.path.normpath(d), _real(ctx, d)}
    for f in forms:
        if _contains(f, B.self_, pattern):
            return SELF
    for f in forms:
        if _contains(f, B.secret, pattern):
            return SECRET
    place = _strongest_place([_place1(ctx, os.path.normpath(d), False), _place1(ctx, _real(ctx, d), True)])
    if _SUB not in text and w.dk == "g" and ".." not in text[len(d):].split("/"):
        # Only a pattern: look at what it matches now (a pattern never
        # climbs out of its folder by itself; links are followed).
        matches = list(itertools.islice(glob.iglob(text), 101))
        if len(matches) <= 100:
            places = [place] + [_strongest_place([_place1(ctx, os.path.normpath(m), False),
                                                  _place1(ctx, _real(ctx, m), True)]) for m in matches]
            return _strongest_place(places)
    if _PLACE_RANK[place] < _PLACE_RANK[HOME_PLACE]:
        place = HOME_PLACE
    return place


def _reads_secret(ctx: _Ctx, cwds, w: _W) -> bool:
    B = ctx.bases
    for text in _cands(cwds, w):
        if text is None:
            if _BARE_SECRET.search(w.s.replace(_SUB, "")):
                return True
            continue
        if _PROC_ANY.match(text):
            return True
        at = _dyn_at(text, w)
        if at >= 0:
            d = _prefix_dir(text, at)
            pattern = _glob_pattern(text, d, _SUB not in text and w.dk == "g")
            for f in {os.path.normpath(d), _real(ctx, d)}:
                if _contains(f, B.secret_read, pattern) or _may_reach_auth(f, B.auth, pattern):
                    return True
            continue
        for form in (_norm(text), _real(ctx, text)):
            # A public key is public.
            if _secret_form(B, form) and not form.endswith(".pub"):
                return True
    return False


def _may_reach_auth(d: str, auths, pattern) -> bool:
    """BLD-03: a path whose unknown part follows folder ``d`` may name one of
    Hermes's login files (auth*.json in ~/.hermes): ``cat ~/.hermes/*``."""
    for a in auths:
        if d == a:
            if pattern is None or fnmatch.fnmatchcase("auth.json", pattern):
                return True
            try:
                names = os.listdir(a)
            except OSError:
                names = []
            if any(re.fullmatch(r"auth[^/]*\.json", n) and fnmatch.fnmatchcase(n, pattern) for n in names):
                return True
        elif _under(a, d) and _contains(d, [a], pattern):
            return True
    return False


def _tree_place(ctx: _Ctx, cwds, w: _W, hidden: bool = True):
    """SELF or SECRET when folder ``w`` holds one of those places (a link to
    it, a recursive read or copy of it reaches them), else None."""
    B = ctx.bases
    best = None
    for text in _cands(cwds, w):
        if text is None:
            continue
        if _SUB in text or w.dyn >= 0:
            text = _prefix_dir(text, _dyn_at(text, w))
        for f in {_norm(text), _real(ctx, text)}:
            for place, bases in ((SELF, B.self_), (SECRET, B.secret_read + B.auth)):
                for b in bases:
                    if _under(b, f) and f != b and (hidden or not any(
                            part.startswith(".") for part in b[len(f):].split("/"))):
                        if _PLACE_RANK[place] > _PLACE_RANK[best]:
                            best = place
                        break
    return best


def _tree_reads_secret(ctx: _Ctx, cwds, w: _W, hidden: bool = True) -> bool:
    """BLD-03, SEC-04, D-2.05-5: a recursive search, copy or archive of a
    folder reads every secret in it."""
    return _reads_secret(ctx, cwds, w) or _tree_place(ctx, cwds, w, hidden) is not None


def _free_word(ctx: _Ctx, cwds, w: _W, scratch_ok: bool) -> bool:
    if w.dyn >= 0 or w.unres:
        return False
    for text in _cands(cwds, w):
        if text is None:
            return False
        place = _strongest_place([_place1(ctx, _norm(text), False), _place1(ctx, _real(ctx, text), True)])
        if place != FREE_PLACE and not (scratch_ok and place == SCRATCH):
            return False
    return True


def _resolved(cwds, w: _W) -> str:
    """One absolute path for a scope hash."""
    for text in _cands(cwds, w):
        if text is not None:
            return os.path.realpath(text) if _SUB not in text else text
    return w.s


def _hash8(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()[:8]


def _clean(text: str) -> str:
    """BLD-14: a scope never holds $ { } ` quotes, spaces or '/'."""
    return re.sub(r"[^A-Za-z0-9._+-]+", "-", text.replace(_SUB, "-")).strip("-")[:80]


def _hscope(name: str, text: str) -> str:
    return f"{_clean(os.path.basename(name)) or 'run'}-{_hash8(text)}"


def _folder_scope(ctx: _Ctx, cwds, words, place: str, name: str, text: str) -> str:
    """The top folder in the home folder these paths are in ("Documents")."""
    tops = set()
    homes = ctx.bases.home
    for w in words:
        if w.dyn >= 0 or w.unres:
            return _hscope(name, text)
        for cand in _cands(cwds, w):
            if cand is None:
                return _hscope(name, text)
            p = _norm(cand)
            for h in homes:
                if p.startswith(h + "/"):
                    parts = p[len(h) + 1:].split("/")
                    # BLD-14: a dot folder is too wide on its own (.config).
                    tops.add("/".join(parts[:2]) if parts[0].startswith(".") and len(parts) > 2 else parts[0])
                    break
            else:
                tops.add("home")
    scope = "+".join(sorted(_clean(t) or "home" for t in tops))
    return scope[:80] if scope else _hscope(name, text)


_STARTUP = (".config/autostart", ".config/systemd/user", ".local/bin", ".local/share/applications",
            ".bashrc", ".bash_profile", ".bash_login", ".profile", ".zshrc", ".zprofile", ".zshenv", ".zlogin",
            ".xprofile", ".xinitrc", ".xsessionrc", ".config/fish", ".config/bash", ".bashrc.d")


def _starts_programs(ctx: _Ctx, cwds, words) -> bool:
    for w in words:
        for cand in _cands(cwds, w):
            if cand is None:
                continue
            p = _norm(cand)
            if any(_under(p, os.path.join(h, rel)) for h in ctx.bases.home for rel in _STARTUP):
                return True
    return False


def _path_verdict(ctx: _Ctx, cwds, words, text: str, name: str = "files") -> Verdict | None:
    """What writing to these paths needs. ``text`` is shown as the detail."""
    by_place = {}
    for w in words:
        if not w.s or w.s == "-":
            continue
        place = _write_place(ctx, cwds, w)
        if place:
            by_place.setdefault(place, []).append(w)
    if not by_place:
        return None
    top = _strongest_place(list(by_place))
    if top == SELF:
        return Verdict("always", "self", "Change Will’s own rules or settings", text)
    if top == SECRET:
        return Verdict("always", "money", "Touch passwords or keys", text)
    if top == SYSTEM:
        return Verdict("always", "admin", "Change a system file", text)
    if top in (HOME_PLACE, UNKNOWN):
        words = by_place.get(HOME_PLACE, []) + by_place.get(UNKNOWN, [])
        scope = _folder_scope(ctx, cwds, words, top, name, text)
        if _starts_programs(ctx, cwds, words):
            # BLD-14: what runs when you log in or open a terminal.
            return Verdict("ask", "settings", "Change what runs when you log in", text, scope)
        return Verdict("ask", "files", "Change files outside Will’s folders", text, scope)
    if top == FREE_PLACE:
        for w in by_place[FREE_PLACE]:
            if re.search(r"(?:^|/)\.git(?:/|$)", w.s) or w.s == ".git":
                # SEC-V01: git runs hooks and config settings from here.
                return Verdict("ask", "run", "Change a project’s git hooks or settings", text,
                               f"git-folder-{_hash8(_resolved(cwds, w))}")
        scope = _folder_scope(ctx, cwds, by_place[FREE_PLACE], top, name, text)
        return Verdict("careful", "files", "Change files", text, scope)
    return None  # scratch space only


# ---------------------------------------------------------------------------
# Tools

READ_ONLY_TOOLS = {
    "read_file", "search_files", "web_search", "web_extract", "vision_analyze", "video_analyze",
    "skills_list", "skill_view", "session_search", "todo_list", "clarify", "read_terminal",
    "read_window_below", "show_tip", "annotate_preview", "drive_preview", "desktop_preview",
    "focus_pane", "gui_tour", "setup_beat", "close_terminal", "set_theme", "delegate_task",
    "image_generate", "video_generate", "text_to_speech", "desktop_project",
    "browser_snapshot", "browser_get_images", "wisp_build_list",
    # Phase 6.04 (D-6.04-2): the list of old chats; reading one is session_search.
    "wisp_chats",
}
SEND_TOOLS = {"send_message", "discord_tool", "react_to_message"}
READ_ONLY_COMPUTER_ACTIONS = {"capture", "wait", "list_apps", "list_windows"}
# Wisp's own desktop tool (Phase 2.06, wisp-desktop plugin): looking is free.
READ_ONLY_DESKTOP_ACTIONS = {"screenshot", "windows", "wait"}
# BLD-11, SEC-21: a tool is read-only only when its name starts with a read
# verb and no write verb appears anywhere in it.
READ_VERBS = {"get", "list", "search", "read", "view", "fetch", "find", "describe", "show", "lookup"}
WRITE_VERBS = {
    "create", "update", "delete", "remove", "set", "send", "post", "put", "patch", "write", "add", "move",
    "rename", "upload", "run", "exec", "execute", "apply", "merge", "push", "publish", "close", "archive",
    "invite", "share", "approve", "cancel", "kill", "start", "stop", "restart", "install", "uninstall",
    "enable", "disable", "edit", "modify", "reply", "comment", "submit", "transfer", "pay", "buy", "order",
    "book", "schedule", "insert", "drop", "save", "sync", "import", "export", "grant", "revoke", "assign",
    "trigger", "deploy",
    # BLD-11, SEC-21: more words that change things, and words that join two
    # actions in one name (get_and_purge).
    "purge", "wipe", "overwrite", "rm", "invoke", "call", "destroy", "erase", "clear", "reset", "query", "sql",
    "eval", "evaluate", "shell", "spawn", "launch", "press", "click", "fill", "mutate", "mutation", "truncate",
    "flush", "terminate", "abort", "revert", "rollback", "restore", "migrate", "toggle", "accept", "reject",
    "confirm", "sign", "authorize", "connect", "disconnect", "mount", "unmount", "and", "then", "also", "or",
}


def _tool_words(name: str) -> list:
    name = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name)
    return [w for w in re.split(r"[_\-.\s]+", name.lower()) if w]


def _read_only_name(name: str) -> bool:
    words = _tool_words(name)
    return bool(words) and words[0] in READ_VERBS and not any(w in WRITE_VERBS for w in words)


def classify(tool_name: str, args: dict, settings: Settings, task_id=None) -> Verdict | None:
    """The strongest rule this tool call falls under, before the level is applied."""
    args = args if isinstance(args, dict) else {}
    verdict = _classify(tool_name or "", args, settings, _task_cwds(task_id, tool_name == "terminal"))
    if verdict and verdict.strength != "always":
        scope = _clean(verdict.scope) if verdict.scope else ""
        if not scope:
            # Never an empty scope: that would make Always allow cover the
            # whole category (BLD-14).
            scope = _slug(tool_name or "tool") or _hscope("tool", _short(args))
        if scope != verdict.scope:
            verdict = replace(verdict, scope=scope)
    return verdict


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9.+_-]+", "-", text.lower()).strip("-")[:80]


def _terminal_cwd_key(task_id: str) -> str:
    """The key Hermes keeps the terminal's folder under (tools/terminal_tool.py,
    v0.23.6): the turn's approval session key, which for /v1/runs is the run
    id, not the task; a delegated child keeps its own task's folder."""
    try:
        try:
            from approval.context import get_current_session_key
        except ImportError:
            from tools.approval import get_current_session_key  # older engines
        key = get_current_session_key(default="") or task_id
    except Exception:  # noqa: BLE001 - no session key: the task's own
        return task_id
    try:
        from agent.delegation_context import is_delegated_child_context
        if is_delegated_child_context():
            return task_id
    except Exception:  # noqa: BLE001
        pass
    return key


def _task_cwds(task_id, terminal: bool = False) -> list:
    """BLD-01, SEC-01: the folder Hermes resolves this task's relative paths
    and runs its commands in. It follows ``cd``: the task's own record, then
    the configured terminal folder. The terminal keeps its record under the
    turn's session key, so its commands are read from there. [None]
    (unknown) when Wisp cannot ask Hermes; then a relative path asks and its
    name alone is checked."""
    if task_id is None:
        return [_cwd()]
    task_id = str(task_id) or "default"
    try:
        from terminal_backends.workspace_paths import _authoritative_workspace_root
        root = None
        if terminal:
            key = _terminal_cwd_key(task_id)
            if key != task_id:
                from tools.terminal_tool import get_session_cwd
                root = get_session_cwd(key)
        root = root or _authoritative_workspace_root(task_id)
    except Exception:  # noqa: BLE001 - any failure means: unknown
        return [None]
    if root:
        return [_start_dir(str(root))]
    return [_cwd()]


def _classify(name: str, args: dict, settings: Settings, cwds=None) -> Verdict | None:
    cwds = cwds if cwds is not None else [_cwd()]
    # GAP1-V01: the argument a rule reads is missing (a newer Will's engine
    # may have renamed it), so Wisp cannot check the step: it always asks,
    # on every level, instead of letting it through. An empty command or
    # code next to other text counts too (a renamed argument beside a
    # default-filled one). search_files without a path searches ".".
    if name == "terminal" and _renamed(args, "command", ("workdir",)):
        return _unchecked(_short(args))
    if name == "execute_code" and _renamed(args, "code"):
        return _unchecked(_short(args))
    if name in ("read_file", "write_file") and not _named(args, "path"):
        return _unchecked(_short(args))
    if name == "patch" and not (_named(args, "path") or _named(args, "patch")):
        return _unchecked(_short(args))
    if name == "read_file" or name == "search_files":
        # BLD-03, SEC-04: reading passwords or keys always asks.
        path = str(args.get("path") or "")
        if name == "search_files" and not path:
            path = "."
        if path:
            if APPROVAL_GUARD.search(path):
                # The approval key, for any user: the same answer as in the terminal (SEC-05).
                return Verdict("always", "self", "Change Will’s own rules or settings", path)
            ctx = _Ctx(settings)
            w = _tool_word(path)
            # Hermes searches hidden files too, so a folder that holds a
            # secret is a secret read (BLD-03, SEC-04, D-2.05-5).
            if _reads_secret(ctx, cwds, w) or (name == "search_files" and _tree_reads_secret(ctx, cwds, w, True)):
                return Verdict("always", "money", "Read passwords or keys", path)
        return None
    if name == "browser_console":
        code = next((str(args[k]) for k in ("expression", "script", "code") if str(args.get(k) or "").strip()), "")
        if code:
            return Verdict("careful", "browser", "Run code in a web page", code)
        return None
    if name in ("browser_exec", "browser_cdp"):
        # D-2.05-4: code in the browser asks; the code rules still apply.
        code = str(args.get("code") or "") if name == "browser_exec" else _short(args)
        hit = _code_rules(code)
        if hit:
            category, title, lines = hit
            return Verdict("always", category, title, code, focus=lines)
        if name == "browser_cdp" and re.search(r"cookie|storage|credential", str(args.get("method", "")), re.I):
            return Verdict("always", "money", "Read passwords or keys", code)
        return Verdict("ask", "browser", "Run code in a web page", code, f"{name}-{_hash8(code)}")
    if name == "browser_navigate":
        url = str(args.get("url") or "")
        if APPROVAL_GUARD.search(url) or re.search(r"(?:127\.0\.0\.1|localhost|\[::1\]|0\.0\.0\.0):8642", url):
            return Verdict("always", "self", "Change Will’s own rules or settings", url)
        if url.lower().startswith("file:"):
            path = re.sub(r"^file:(?://[^/]*)?", "", url)
            if _reads_secret(_Ctx(settings), cwds, _tool_word(urllib.parse.unquote(path))):
                return Verdict("always", "money", "Read passwords or keys", url)
    if name in READ_ONLY_TOOLS or name.startswith("kanban_"):
        return None
    if name == "terminal":
        workdir = str(args.get("workdir") or "")
        return classify_command(str(args.get("command", "")), [_start_dir(workdir)] if workdir else cwds, settings)
    if name == "execute_code":
        return classify_code(str(args.get("code", "")))
    if name == "write_file":
        path = str(args.get("path", ""))
        ctx = _Ctx(settings)
        return _path_verdict(ctx, cwds, [_tool_word(path)], path, "write_file")
    if name == "patch":
        return classify_patch(args, settings, cwds)
    if name == "browser_vault":
        return Verdict("always", "money", "Use a saved password", str(args.get("action", "")))
    if name.startswith("browser_"):
        return Verdict("careful", "browser", "Click or type in the browser", _short(args))
    if name == "computer_use":
        return _computer(args, settings, cwds)
    if name == "desktop":
        return _desktop(args, settings, cwds)
    if name in SEND_TOOLS:
        return Verdict("ask", "send", "Send a message", _short(args))
    if name == "cronjob_manage":
        if str(args.get("action", "")).lower() in ("list", "get", "show", "status"):
            return None
        return Verdict("ask", "settings", "Set up a repeating job", _short(args))
    if name == "wisp_build_apply":
        if not self_building_on():
            return None  # the tool refuses by itself; no question to ask
        title = " ".join(str(args.get("title", "")).split())[:120] or "A change"
        why = " ".join(str(args.get("why", "")).split())[:300]
        return Verdict("always", "build", f"Change Wisp: {title}", "\n".join(x for x in (why, draft_summary()) if x))
    if name == "wisp_project":
        # Making a project's folder (D-6.02-2): free like the projects folder
        # itself, unless the user named a folder elsewhere.
        action = str(args.get("action") or "start").strip().lower()
        title = " ".join(str(args.get("name", "")).split())[:80]
        if action == "undo":
            return Verdict("careful", "files", "Take back the project Will made", "", "projects")
        folder = str(args.get("folder") or "").strip()
        if folder:
            if not (folder.startswith("/") or folder.startswith("~")):
                folder = "~/" + folder
            ctx = _Ctx(settings)
            return _path_verdict(ctx, cwds, [_tool_word(folder)], f"Make the project “{title}” in {folder}", "write_file")
        return Verdict("careful", "files", "Make a project", f"“{title}” in ~/Projects", "projects")
    if name in ("wisp_goal", "wisp_loop"):
        # Goals and loops (D-3.01-9): Will keeps working on his own, each of
        # his steps still asking as usual. A goal asks on Careful only; a loop
        # repeats work on a timer like a cron job, so it asks like one.
        action = str(args.get("action") or "").strip().lower()
        what = " ".join(str(args.get("goal") or args.get("prompt") or "").split())[:200]
        if name == "wisp_goal" and action == "set":
            return Verdict("careful", "settings", "Keep working until a goal is met", what)
        if name == "wisp_loop" and action == "start":
            every = " ".join(str(args.get("every") or "").split())[:20]
            return Verdict("ask", "settings", "Repeat a task in this chat" + (f" every {every}" if every else ""), what)
        return None
    if name == "wisp_build_undo":
        return Verdict("always", "build", "Undo a change Will made to Wisp", str(args.get("id", "")))
    if name in ("memory", "skill_manage"):
        return Verdict("careful", "memory", "Save to Will’s memory" if name == "memory" else "Change Will’s skills",
                       _short(args))
    if name == "process_manage":
        action = str(args.get("action") or "").strip().lower()
        if action in ("list", "poll", "log", "wait"):
            return None
        if action in ("write", "submit"):
            # D-2.05-4: typing into a running program asks, and what is typed
            # is checked as a command and as code.
            data = str(args.get("data") or "")
            verdict = Verdict("ask", "run", "Type into a running program", data or _short(args),
                              f"process-{_hash8(str(args.get('session_id') or args.get('id') or ''))}")
            found = [verdict, classify_code(data) if data.strip() else None,
                     classify_command(data, cwds, settings) if data.strip() else None]
            top = _strongest([v for v in found if v is not None and (v is verdict or v.strength == "always")])
            return replace(top, detail=data or _short(args)) if top is not verdict else verdict
        return Verdict("careful", "run", "Stop or change a running program", _short(args))
    if name.startswith("mcp__"):
        parts = name.split("__")
        server, tool = (parts[1], "__".join(parts[2:])) if len(parts) > 2 else (name, name)
        if _read_only_name(tool):
            return None
        return Verdict("ask", f"mcp-{_slug(server) or 'server'}", f"Use {server}: {tool.replace('_', ' ')}",
                       _short(args), _slug(tool))
    # A tool Wisp does not know yet.
    if _read_only_name(name):
        return None
    return Verdict("ask", "other", f"Use the {name.replace('_', ' ')} tool", _short(args), _slug(name))


# Pointer-only actions of Hermes's computer_use (v0.23.6): Careful-only.
_POINTER_ACTIONS = {"click", "double_click", "right_click", "middle_click", "drag", "scroll", "focus_app", "move",
                    "zoom"}


def _computer(args: dict, settings: Settings, cwds) -> Verdict | None:
    """D-2.05-4: typing, keys and anything else ask on Balanced; pointing is
    Careful-only. Text that reads as a command is checked as one."""
    action = str(args.get("action") or "").strip().lower()  # as Hermes reads it
    if action in READ_ONLY_COMPUTER_ACTIONS:
        return None
    words = action.replace("_", " ")
    text = str(args.get("text") or args.get("keys") or args.get("key") or args.get("value") or
               args.get("command") or "")
    detail = f"{words}: {text}" if text else words
    scope = f"computer-{_slug(action) or 'action'}"
    if action in _POINTER_ACTIONS and not text:
        return Verdict("careful", "computer", "Use your mouse and keyboard", detail, scope)
    verdict = Verdict("ask", "computer", "Use your mouse and keyboard", detail, scope)
    if text.strip():
        inner = classify_command(text, cwds, settings)
        if inner is not None and inner.strength == "always":
            return replace(inner, detail=detail)
    return verdict


_DESKTOP_POINTER = {"click", "double_click", "right_click", "middle_click", "drag", "scroll", "move",
                    "focus_window"}


def _desktop(args: dict, settings: Settings, cwds) -> Verdict | None:
    """Wisp's own desktop tool (Phase 2.06, the wisp-desktop plugin), held to
    the same rules as computer_use: looking is free, pointing asks on Careful
    only (D-2.06-4), typing and keys ask on Balanced too (D-2.05-4), and any
    other action asks. Typed text that reads as a command is checked as one.
    Typing and keys get their own scope, so an "Always allow" given to a
    click never covers them."""
    action = str(args.get("action") or "").strip().lower()
    if action in READ_ONLY_DESKTOP_ACTIONS:
        return None
    if action in _DESKTOP_POINTER:
        return Verdict("careful", "computer", "Use your mouse and keyboard", action.replace("_", " "), "desktop")
    if action == "type":
        text = str(args.get("text") or "")
        detail = f"Type: {text[:200]}"
    elif action == "key":
        text = str(args.get("keys") or "")
        detail = f"Press {text}"
    else:
        text, detail = "", action.replace("_", " ") or "desktop"
    verdict = Verdict("ask", "computer", "Use your mouse and keyboard", detail, f"desktop-{_slug(action) or 'action'}")
    if text.strip():
        inner = classify_command(text, cwds, settings)
        if inner is not None and inner.strength == "always":
            return replace(inner, detail=detail)
    return verdict


_CHANGE_ORDER = ("services/", "autostart/", "will-tools/", "bin/", "settings.ini")


def _draft() -> dict:
    """The draft the user is asked about, from the workshop tool, which also
    records its tree so apply can refuse a draft that changed (BLD-10)."""
    try:
        # Under the engine's 30 s limit for this question; the workshop waits
        # at most 15 s for its lock (BLD-10).
        p = subprocess.run([WORKSHOP_BIN, "draft", "--json"], capture_output=True, text=True,
                           timeout=25, stdin=subprocess.DEVNULL)
        data = json.loads(p.stdout or "null")
    except (OSError, subprocess.SubprocessError, ValueError):
        return {"error": "no answer"}
    return data if isinstance(data, dict) else {"error": "no answer"}


def draft_summary() -> str:
    """What Will's draft in the workshop adds or changes, for the popup:
    every change, the ones that start programs first."""
    data = _draft()
    tree = data.get("tree")
    changes = data.get("changes")
    if data.get("error") or not isinstance(tree, str) or not re.fullmatch(r"[0-9a-f]{40,64}", tree) \
            or not isinstance(changes, list):
        return "Wisp could not list the changes."
    rows = []
    for c in changes:
        if not isinstance(c, dict) or not isinstance(c.get("path"), str):
            return "Wisp could not list the changes."
        path = " ".join(c["path"].split())
        kind = str(c.get("change") or "changed")
        if kind == "renamed" and isinstance(c.get("from"), str):
            row = f"Renames {' '.join(c['from'].split())} to {path}"
        else:
            row = f"{_CHANGE_WORDS.get(kind, 'Changes')} {path}"
        first = next((i for i, p in enumerate(_CHANGE_ORDER) if path.startswith(p) or path == p), len(_CHANGE_ORDER))
        rows.append((first, row))
    rows.sort(key=lambda r: r[0])
    # The tree the yes is for is recorded by the workshop, not shown (BLD-10).
    return "\n".join(r for _, r in rows)


_CHANGE_WORDS = {"added": "Adds", "changed": "Changes", "removed": "Removes", "renamed": "Renames"}


def _cwd() -> str:
    return _start_dir(os.environ.get("TERMINAL_CWD") or os.getcwd())


def _start_dir(workdir: str):
    w = _tool_word(workdir)
    if w.unres:
        return None
    s = w.s if w.s.startswith("/") else os.path.join(str(HOME), w.s)
    return os.path.normpath(s)


def _named(args: dict, key: str) -> bool:
    """The tool call carries a non-empty text under this argument name."""
    value = args.get(key)
    return isinstance(value, str) and value != ""


def _renamed(args: dict, key: str, also=()) -> bool:
    """GAP1-V01: the text a rule reads is not under this argument name: it
    is missing or not text, or it is empty while another argument (other
    than the ones in also) carries text."""
    value = args.get(key)
    if not isinstance(value, str):
        return True
    if value.strip():
        return False
    return any(isinstance(v, str) and v.strip() for k, v in args.items() if k != key and k not in also)


def _short(args: dict) -> str:
    try:
        text = json.dumps(args, ensure_ascii=False)
    except (TypeError, ValueError):
        text = str(args)
    return text if len(text) <= 300 else text[:299] + "…"


# The patch tool's file markers, as Hermes reads them (tools/patch_parser.py,
# v0.23.6): spaces are loose and a file can move (BLD-01, SEC-V03).
_PATCH_OP = re.compile(r"\*\*\*\s*(Update|Add|Delete)\s+File:\s*(.+)")
_PATCH_MOVE = re.compile(r"\*\*\*\s*Move\s+File:\s*(.+?)\s*->\s*(.+)")
_PATCH_MOVE_TO = re.compile(r"\*\*\*\s*Move\s+to:\s*(.+)")
_PATCH_LOOSE = re.compile(r"\s*\*\*\*.*(?:File|to:)", re.I)


def classify_patch(args: dict, settings: Settings, cwds=None) -> Verdict | None:
    cwds = cwds if cwds is not None else [_cwd()]
    paths = [str(args["path"])] if args.get("path") else []
    deleted, moved_out = [], []
    ops = loose = 0
    for line in str(args.get("patch", "")).split("\n"):
        line = line.rstrip("\r")
        if _PATCH_LOOSE.match(line):
            loose += 1
        m = _PATCH_OP.match(line)
        if m:
            ops += 1
            path = m.group(2).strip()
            paths.append(path)
            if m.group(1) == "Delete":
                deleted.append(path)
            continue
        m = _PATCH_MOVE.match(line) or _PATCH_MOVE_TO.match(line)
        if m:
            ops += 1
            for path in m.groups():
                paths.append(path.strip())
            if m.re is _PATCH_MOVE:
                moved_out.append((m.group(1).strip(), m.group(2).strip()))
    text = "\n".join(paths)
    if loose > ops:
        # A file marker Wisp could not read: Hermes may still act on it.
        return _unchecked(str(args.get("patch", "")))
    ctx = _Ctx(settings)
    for src, dst in moved_out:
        # SEC-02: moving a file into scratch space or a system folder is
        # losing it.
        if _write_place(ctx, cwds, _tool_word(dst)) in (SCRATCH, SYSTEM) and \
                _write_place(ctx, cwds, _tool_word(src)) not in (SCRATCH, None):
            deleted.append(src)
    if deleted:
        return Verdict("always", "delete", "Delete files", "\n".join(deleted))
    return _path_verdict(ctx, cwds, [_tool_word(p) for p in paths], text, "patch")


# ---------------------------------------------------------------------------
# Code (execute_code, one-liners, here-docs into interpreters, scripts)

_DOT = r"(?<![A-Za-z0-9_])"
_SELF_NAMES = (r"\.hermes(?![A-Za-z0-9_-])|\.config/wisp\b|\.config/environment\.d|"
               r"\.config/systemd/user(?:\.conf|/wisp-engine)|\.local/share/wisp/(?:workshop-live|workshop/\.git)|"
               r"\.local/state/wisp\b|\.local/share/gnome-shell/extensions\b|\.config/dconf/user\b|"
               r"Will/(?:Personality\.md|Instructions\.md|How I use Wisp\.md|Memory\b)")
_SECRET_NAMES = (r"\.ssh(?![A-Za-z0-9_-])|\.gnupg|\.password-store|\.local/share/(?:keyrings|kwalletd|epiphany)|"
                 r"\.pki(?![A-Za-z0-9_-])|\.mozilla|\.config/(?:google-chrome|chromium|BraveSoftware|gh\b|rclone|"
                 r"Bitwarden|microsoft-edge|vivaldi|opera)|\.netrc|\.git-credentials|\.docker/config\.json|"
                 r"\.aws(?![A-Za-z0-9_-])|\.kube(?![A-Za-z0-9_-])|\.var/app/(?:org\.mozilla\.firefox|"
                 r"com\.google\.Chrome|org\.chromium\.Chromium|com\.brave\.Browser|io\.gitlab\.librewolf-community|"
                 r"org\.gnome\.Epiphany|com\.microsoft\.Edge|com\.vivaldi\.Vivaldi|com\.opera\.Opera|"
                 r"org\.mozilla\.Thunderbird|org\.signal\.Signal|com\.discordapp\.Discord|org\.telegram\.desktop)"
                 r"|\.config/(?:gcloud|hub\b|Signal|discord\b|goa-1\.0)|\.azure(?![A-Za-z0-9_-])|\.npmrc|\.pypirc"
                 r"|\.cargo/credentials|\.thunderbird|\.local/share/TelegramDesktop"
                 r"|\.hermes/(?:state-snapshots|backups)(?![A-Za-z0-9_-])")
# BLD-01, SEC-01: when Wisp cannot tell the folder a path is in, these names
# alone count. Only used for such paths.
_BARE_SECRET = re.compile(
    r"(?:^|/)(?:" + _SECRET_NAMES + r"|id_(?:rsa|dsa|ecdsa|ed25519)(?:_sk)?(?:/|$)|[^/]*\.(?:pem|p12|pfx|kdbx)$"
    r"|\.env$|auth[^/]*\.json$|approval\.key$|credentials(?:\.json|\.toml)?$|key[34]\.db$|logins\.json$"
    r"|cookies\.sqlite$|Cookies$|Login Data$|secring\.gpg$|private-keys-v1\.d|hosts\.yml$|\.pgpass$)")
_BARE_SELF = re.compile(
    r"(?:^|/)(?:" + _SELF_NAMES + r"|autonomy\.json$|self-building\.json$|Personality\.md$|Instructions\.md$"
    r"|How I use Wisp\.md$|Memory(?:/|$)|config\.yaml$|approval\.key$|wisp-engine\.service|environment\.d(?:/|$)"
    r"|user\.conf$|dconf/user$|wisp/)")


# D-2.05-5: the engine's approval route and its key. Anything that talks to
# it, or names the key or its folder, is Will touching his own rules.
APPROVAL_GUARD = re.compile(
    r"(?:\b127(?:\.\d{1,3}){1,3}|\blocalhost|\[[0-9a-fA-F:.]*\]|\b0\.0\.0\.0|\b0):8642\b"
    r"|/v1/runs/[^\s'\"]*/approval|approval\.key|/run/user/\d+/wisp\b|\$\{?XDG_RUNTIME_DIR\}?[\"']?/wisp\b")
CODE_SELF = re.compile(
    _DOT + "(?:" + _SELF_NAMES + r")|\bwisp-workshop\b|\bwisp-engine-(?:setup|check|migrate)\b|\bwisp-agent-folder\b"
    r"|\bwisp-(?:update-check|go-back|extensions-setup)\b"
    r"|\bhermes_cli\b|\bhermes\s+(?:config|plugins|setup|update|uninstall|auth|login|profile|gateway|mcp|tools|"
    r"skills|model|cron)\b|\b(?:set|unset|import)-environment\b|\bdbus-update-activation-environment\b"
    r"|\b(?:UnsetAndSet|Set|Unset)Environment\b|\b(?:enabled|disabled)-extensions\b|\bdisable-user-extensions\b"
    r"|" + APPROVAL_GUARD.pattern)
CODE_SECRET = re.compile(
    _DOT + "(?:" + _SECRET_NAMES + r")|\.hermes/(?:\.env\b|auth[^/\s'\"]*\.json)|\bsecret-tool\b"
    r"|\b(?:import|from)\s+keyring\b|\bkeyring\.|\bsecretstorage\b|\blibsecret\b|\bgnome-keyring")
CODE_ADMIN = re.compile(
    r"\b(?:sudo|pkexec|run0|doas|rpm-ostree|bootc|dnf5?)\b"
    r"|open\(\s*[rbuf]*[\"'](?:/etc|/usr|/boot)/[^\"']*[\"']\s*,\s*[rbuf]*[\"'][^\"']*[wax+]"
    r"|(?:write_text|write_bytes|writeFile(?:Sync)?|appendFile(?:Sync)?|File\.write|IO\.write|file_put_contents)"
    r"\s*\(\s*[\"'](?:/etc|/usr|/boot)/"
    r"|Path\(\s*[\"'](?:/etc|/usr|/boot)/[^\"']*[\"']\s*\)\s*\.(?:write_text|write_bytes|touch|mkdir|unlink|chmod)"
    r"|\b(?:cp|mv|tee|install|ln)\s[^\"'\n]*\s(?:/etc|/usr|/boot)/|>\s*(?:/etc|/usr|/boot)/")
CODE_DELETE = re.compile(
    r"\bos\.(?:remove|unlink|rmdir|removedirs)\b|\bshutil\.rmtree\b|\.unlink\s*\(|\.rmdir\s*\(|\bsend2trash\b"
    r"|\bunlink\b|\brmdir\b|\brmtree\b|\bremove_tree\b|\brimraf\b|\bDeno\.remove\b"
    r"|\bfs(?:\.promises)?\.(?:rm|rmSync|unlink|unlinkSync|rmdir|rmdirSync)\b"
    r"|\.(?:rm|rmSync|rmdirSync|unlinkSync)\s*\("
    r"|\bFileUtils\.(?:rm\w*|remove\w*)|\bFile\.delete\b|\bFiles\.delete\w*|\bDir\.(?:delete|rmdir|unlink)\b"
    r"|[\"']rm[\"']\s*[,\]]|\brm\s+-|[\"'`]\s*rm\s|[;&|(]\s*rm\s|^\s*rm\s"
    r"|\bgit\s+(?:reset\s+--(?:hard|keep|merge)|clean\b|checkout\s+(?:-f|--force|--\s|\.)|restore\b"
    r"|stash\s+(?:drop|clear)|branch\s+(?:-D|--delete\s+--force)|worktree\s+remove|rm\b)"
    r"|\s-delete\b|\bdelete-(?:file|directory)\b|\bmv\s[^\n;&|]*\s[\"']?(?:/tmp|/var/tmp|/dev/shm|/dev/null)\b"
    r"|\b(?:shutil\.move|os\.rename|os\.replace|os\.renames|renameSync|fs\.rename|\.rename|File\.rename"
    r"|FileUtils\.mv)\s*\([^\n]*[\"'](?:/tmp|/var/tmp|/dev/shm)\b", re.M)

# Every match of a rule contains one of its anchor words. Long code is only
# searched near them, which keeps a 256 KiB script fast enough for the
# approval hook. Keep these in step with the patterns above.
_GUARD_ANCHORS = (":8642", "/approval", "approval.key", "/run/user/", "XDG_RUNTIME_DIR")
_CODE_RULES = (
    (CODE_SELF, "self", "Change Will’s own rules or settings",
     ("hermes", "wisp", "environment", "Environment", ".config/systemd/user", "Will/", "-extensions")
     + _GUARD_ANCHORS),
    (CODE_SECRET, "money", "Touch passwords or keys",
     (".ssh", ".gnupg", ".password-store", ".local/share/", ".pki", ".mozilla", ".config/", ".netrc",
      ".git-credentials", ".docker/", ".aws", ".kube", ".var/app/", ".hermes/", "secret-tool", "keyring",
      "secretstorage", "libsecret", ".azure", ".npmrc", ".pypirc", ".cargo/", ".thunderbird")),
    (CODE_ADMIN, "admin", "Run code that makes a system change",
     ("sudo", "pkexec", "run0", "doas", "rpm-ostree", "bootc", "dnf", "/etc/", "/usr/", "/boot/")),
    (CODE_DELETE, "delete", "Run code that deletes files",
     ("remove", "unlink", "rm", "send2trash", "rimraf", "delete", "git", "-delete", "mv", "move", "rename",
      "replace")),
)
_SHORT_CODE = 8192


def _near(code: str, anchors):
    """The stretches of ``code`` (a line either side) around its anchor
    words, or None when there are too many to be worth it."""
    hits = []
    for a in anchors:
        i = code.find(a)
        while i >= 0:
            hits.append(i)
            if len(hits) > 3000:
                return None
            i = code.find(a, i + 1)
    hits.sort()
    spans = []
    for i in hits:
        if spans and i < spans[-1][1]:
            continue
        start = code.rfind("\n", 0, i)
        start = code.rfind("\n", 0, start) + 1 if start > 0 else 0
        end = code.find("\n", i)
        end = code.find("\n", end + 1) if end >= 0 else -1
        end = len(code) if end < 0 else end
        if spans and start <= spans[-1][1]:
            spans[-1] = (spans[-1][0], end)
        else:
            spans.append((start, end))
    return spans


def _rule_matches(rx, anchors, code: str):
    if len(code) <= _SHORT_CODE:
        yield from rx.finditer(code)
        return
    spans = _near(code, anchors)
    if spans is None:
        yield from rx.finditer(code)
        return
    for start, end in spans:
        yield from rx.finditer(code, start, end)


def _code_rules(code: str):
    """The always-ask rules for a piece of code: (category, title, the lines
    that matched) or None. A mention is enough: code can do anything with a
    path it names, and a false alarm only asks."""
    for rx, category, title, anchors in _CODE_RULES:
        found = False
        lines = []
        for mm in _rule_matches(rx, anchors, code):
            found = True
            start = code.rfind("\n", 0, mm.start()) + 1
            end = code.find("\n", mm.end())
            line = code[start:end if end >= 0 else len(code)].strip()
            if line and line not in lines:
                lines.append(line)
            if len(lines) >= 6:
                break
        if found:
            return category, title, tuple(lines)
    return None


def classify_code(code: str, detail: str | None = None) -> Verdict:
    """execute_code and one-liners (D-2.05-4): the code rules give the
    always-ask verdicts; any other code asks on Careful and Balanced."""
    preview = (detail if detail is not None else code).strip()
    hit = _code_rules(code)
    if hit:
        category, title, lines = hit
        return Verdict("always", category, title, preview, focus=lines)
    return Verdict("ask", "code", "Run a piece of code", preview, f"code-{_hash8(code)}")


# ---------------------------------------------------------------------------
# Shell commands: the lexer

_PLAIN = re.compile(r"[^\s;&|()<>'\"\\$`*?\[{~#]+")
_DQ_PLAIN = re.compile(r"[^\"\\$`]+")
_NAME_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_PARAM = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)(?:(:?[-=])(.*))?\Z", re.S)
_TILDE_USER = re.compile(r"[A-Za-z0-9._+-]*")
_ASSIGN = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)(\+?)=")
_WORD_END = frozenset(" \t\r\n;&|()<>")
_UNKNOWN_IN = object()  # stdin from somewhere Wisp cannot read


class _Word:
    __slots__ = ("parts", "subs", "start", "end", "quoted")

    def __init__(self, start):
        self.parts = []
        self.subs = []
        self.start = start
        self.end = start
        self.quoted = False

    def plain(self):
        """The text of a word made only of unquoted plain characters."""
        if self.quoted or not self.parts:
            return None
        if all(p[0] == "l" for p in self.parts):
            return "".join(p[1] for p in self.parts)
        return None

    def assignment(self):
        """(name, value parts) for NAME=value, else None."""
        if not self.parts or self.parts[0][0] != "l":
            return None
        m = _ASSIGN.match(self.parts[0][1])
        if not m:
            return None
        rest = self.parts[0][1][m.end():]
        return m.group(1), ([("l", rest)] if rest else []) + self.parts[1:]


class _Op:
    __slots__ = ("op", "start", "end")

    def __init__(self, op, start, end):
        self.op, self.start, self.end = op, start, end


class _Redir:
    __slots__ = ("op", "fd", "target", "body", "subs", "start", "end")

    def __init__(self, op, fd, target, start, end):
        self.op, self.fd, self.target, self.start, self.end = op, fd, target, start, end
        self.body = None
        self.subs = []


def _backtick_end(s, i):
    n = len(s)
    while i < n:
        c = s[i]
        if c == "\\":
            i += 2
            continue
        if c == "`":
            return i
        i += 1
    return n


def _unescape_bt(body):
    return re.sub(r"\\([`$\\])", r"\1", body)


def _dq_skip(s, i):
    n = len(s)
    while i < n:
        c = s[i]
        if c == "\\":
            i += 2
            continue
        if c == '"':
            return i + 1
        if c == "$" and i + 1 < n and s[i + 1] == "(":
            i = _paren_end(s, i + 2) + 1
            continue
        if c == "`":
            i = _backtick_end(s, i + 1) + 1
            continue
        i += 1
    return n


def _paren_end(s, i):
    """Index of the ')' that closes a '(' opened just before ``i``."""
    n = len(s)
    depth = 1
    while i < n:
        c = s[i]
        if c == "\\":
            i += 2
            continue
        if c == "'":
            j = s.find("'", i + 1)
            i = n if j < 0 else j + 1
            continue
        if c == '"':
            i = _dq_skip(s, i + 1)
            continue
        if c == "`":
            i = _backtick_end(s, i + 1) + 1
            continue
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return n


def _dparen_end(s, i):
    """``s[i]`` is the first '(' of '((': index just after the closing '))'."""
    n = len(s)
    depth = 0
    while i < n:
        c = s[i]
        if c == "\\":
            i += 2
            continue
        if c in "'\"":
            j = s.find(c, i + 1)
            i = n if j < 0 else j + 1
            continue
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return n


def _brace_close(s, i):
    n = len(s)
    depth = 1
    while i < n:
        c = s[i]
        if c == "\\":
            i += 2
            continue
        if c == "'":
            j = s.find("'", i + 1)
            i = n if j < 0 else j + 1
            continue
        if c == '"':
            i = _dq_skip(s, i + 1)
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return n


_SCAN_MEMO = {}


def _bracket_scan(s):
    """One pass over s for _is_brace_expansion and _has_close_bracket.

    Both used to scan ahead from every '{' or '[', which made a line of
    thousands of them slow. This pass is linear and is kept per string."""
    memo = _SCAN_MEMO.get(id(s))
    if memo is not None and memo[0] is s:
        return memo[1], memo[2]
    n = len(s)
    braces = {}
    stack = []
    for k in range(n):
        c = s[k]
        if c in _WORD_END:
            stack.clear()
        elif c == "{":
            stack.append([k, False])
        elif c == "}":
            if stack:
                start, has = stack.pop()
                braces[start] = has
        elif stack and (c == "," or s.startswith("..", k)):
            stack[-1][1] = True
    closes = bytearray(n + 1)  # closes[k]: a ']' comes after k before the word ends
    seen = False
    for k in range(n - 1, -1, -1):
        closes[k] = seen
        c = s[k]
        if c in _WORD_END:
            seen = False
        elif c == "]":
            seen = True
    if len(_SCAN_MEMO) > 16:
        _SCAN_MEMO.clear()
    _SCAN_MEMO[id(s)] = (s, braces, closes)
    return braces, closes


def _is_brace_expansion(s, i):
    return _bracket_scan(s)[0].get(i, False)


def _has_close_bracket(s, i):
    return bool(_bracket_scan(s)[1][i])


_ANSI = {"n": "\n", "t": "\t", "r": "\r", "a": "\a", "b": "\b", "e": "\x1b", "E": "\x1b", "f": "\f",
         "v": "\v", "\\": "\\", "'": "'", '"': '"', "?": "?"}


def _ansi_c(s, i):
    n = len(s)
    out = []
    while i < n:
        c = s[i]
        if c == "'":
            return "".join(out), i + 1
        if c == "\\" and i + 1 < n:
            d = s[i + 1]
            if d in _ANSI:
                out.append(_ANSI[d])
                i += 2
                continue
            m = re.compile(r"x([0-9a-fA-F]{1,2})|u([0-9a-fA-F]{1,4})|U([0-9a-fA-F]{1,8})|([0-7]{1,3})").match(s, i + 1)
            if m:
                try:
                    out.append(chr(int(next(g for g in m.groups() if g), 8 if m.group(4) else 16)))
                except (ValueError, OverflowError):
                    out.append("?")
                i = m.end()
                continue
            out.append(d)
            i += 2
            continue
        out.append(c)
        i += 1
    return "".join(out), n


def _collect_subs(text):
    """The commands a here-doc body or ${...} runs through $( ) or backticks."""
    out = []
    i = 0
    while True:
        a = text.find("$(", i)
        b = text.find("`", i)
        if a < 0 and b < 0:
            return out
        if a >= 0 and (b < 0 or a < b):
            if text.startswith("$((", a):
                j = _dparen_end(text, a + 1)
                out.extend(_collect_subs(text[a + 3:max(j - 2, a + 3)]))
                i = j
            else:
                j = _paren_end(text, a + 2)
                out.append(text[a + 2:j])
                i = j + 1
        else:
            j = _backtick_end(text, b + 1)
            out.append(_unescape_bt(text[b + 1:j]))
            i = j + 1


def _dollar(s, i, w, dq):
    n = len(s)
    if i + 1 >= n:
        w.parts.append(("l", "$"))
        return i + 1
    d = s[i + 1]
    if d == "'" and not dq:
        text, j = _ansi_c(s, i + 2)
        w.parts.append(("q", text))
        w.quoted = True
        return j
    if d == '"' and not dq:
        return _dquote(s, i + 2, w)
    if d == "(":
        if i + 2 < n and s[i + 2] == "(":
            j = _dparen_end(s, i + 1)
            w.subs.extend(_collect_subs(s[i + 3:max(j - 2, i + 3)]))
            w.parts.append(("s",))
            return j
        j = _paren_end(s, i + 2)
        w.subs.append(s[i + 2:j])
        w.parts.append(("s", s[i + 2:j]))
        return j + 1
    if d == "{":
        j = _brace_close(s, i + 2)
        content = s[i + 2:j]
        m = _PARAM.match(content)
        # ${X:-w} and ${X:=w}: the default word is kept (SEC-01).
        w.parts.append(("v", m.group(1), m.group(2), m.group(3)) if m else ("s",))
        if "$" in content or "`" in content:
            w.subs.extend(_collect_subs(content))
        return j + 1
    m = _NAME_RE.match(s, i + 1)
    if m:
        w.parts.append(("v", m.group()))
        return m.end()
    if d in "0123456789@*#?$!-":
        w.parts.append(("s",))
        return i + 2
    w.parts.append(("l", "$"))
    return i + 1


def _dquote(s, i, w):
    w.quoted = True
    n = len(s)
    while i < n:
        c = s[i]
        if c == '"':
            return i + 1
        if c == "\\":
            if i + 1 < n and s[i + 1] in '$`"\\\n':
                if s[i + 1] != "\n":
                    w.parts.append(("q", s[i + 1]))
                i += 2
                continue
            w.parts.append(("q", "\\"))
            i += 1
            continue
        if c == "$":
            i = _dollar(s, i, w, True)
            continue
        if c == "`":
            j = _backtick_end(s, i + 1)
            w.subs.append(_unescape_bt(s[i + 1:j]))
            w.parts.append(("s", w.subs[-1]))
            i = j + 1
            continue
        m = _DQ_PLAIN.match(s, i)
        w.parts.append(("q", m.group()))
        i = m.end()
    return n


def _part(s, i, w):
    """Read one piece of a word; the index after it."""
    m = _PLAIN.match(s, i)
    if m:
        w.parts.append(("l", m.group()))
        return m.end()
    n = len(s)
    c = s[i]
    if c == "'":
        j = s.find("'", i + 1)
        if j < 0:
            j = n
        w.parts.append(("q", s[i + 1:j]))
        w.quoted = True
        return j + 1
    if c == '"':
        return _dquote(s, i + 1, w)
    if c == "\\":
        if i + 1 < n:
            if s[i + 1] == "\n":
                return i + 2
            w.parts.append(("q", s[i + 1]))
            w.quoted = True
            return i + 2
        w.parts.append(("l", "\\"))
        return i + 1
    if c == "$":
        return _dollar(s, i, w, False)
    if c == "`":
        j = _backtick_end(s, i + 1)
        w.subs.append(_unescape_bt(s[i + 1:j]))
        w.parts.append(("s", w.subs[-1]))
        return j + 1
    if c in "*?":
        w.parts.append(("g", c))
        return i + 1
    if c == "[":
        w.parts.append(("g" if _has_close_bracket(s, i) else "l", "["))
        return i + 1
    if c == "{":
        if _is_brace_expansion(s, i):
            w.parts.append(("s",))  # {a,b} can make any name, dot names too
        w.parts.append(("l", "{"))
        return i + 1
    if c == "~":
        if not w.parts or _tilde_ok(w):
            m = _TILDE_USER.match(s, i + 1)
            k = m.end()
            if k >= n or s[k] == "/" or s[k] in _WORD_END or s[k] == ":":
                w.parts.append(("t", m.group()))
                return k
        w.parts.append(("l", "~"))
        return i + 1
    if c in "<>" and i + 1 < n and s[i + 1] == "(":
        j = _paren_end(s, i + 2)
        w.subs.append(s[i + 2:j])
        w.parts.append(("s",))
        return j + 1
    w.parts.append(("l", c))
    return i + 1


def _tilde_ok(w):
    if w.quoted or not all(p[0] == "l" for p in w.parts):
        return False
    text = "".join(p[1] for p in w.parts)
    return bool(_ASSIGN.match(text)) and text[-1] in "=:"


def _heredoc_bodies(s, i, pending):
    n = len(s)
    for r in pending:
        delim = "".join(p[1] for p in r.target.parts if p[0] in "lq") if r.target else ""
        lines = []
        while i < n:
            j = s.find("\n", i)
            end = n if j < 0 else j
            line = s[i:end]
            i = end + 1 if j >= 0 else n
            cmp = line.lstrip("\t") if r.op == "<<-" else (line.strip() if r.op == "<<~" else line)
            if cmp == delim:
                break
            lines.append(line)
        r.body = "\n".join(lines)
        if r.target is None or not r.target.quoted:
            r.subs = _collect_subs(r.body)
    return i


def _redirect(s, i, cur, toks, pending):
    n = len(s)
    fd = None
    if cur is not None:
        t = cur.plain()
        if t is not None and t.isdigit():
            fd = t
        else:
            cur.end = i
            toks.append(cur)
    start = i
    for op in ("&>>", "&>", "<<<", "<<-", "<<~", "<<", ">>", ">|", ">&", "<&", "<>", ">", "<"):
        if s.startswith(op, i):
            break
    i += len(op)
    while i < n and s[i] in " \t":
        i += 1
    w = _Word(i)
    while i < n:
        c = s[i]
        if c in " \t\r\n;&|()":
            break
        if c in "<>" and not (i + 1 < n and s[i + 1] == "("):
            break
        i = _part(s, i, w)
    w.end = i
    r = _Redir(op, fd, w if w.parts else None, start, i)
    toks.append(r)
    if op in ("<<", "<<-", "<<~"):
        pending.append(r)
    return i


_KEYWORDS = {"{", "}", "!", "do", "done", "then", "else", "elif", "fi", "if", "while", "until", "time", "in"}


def _command_start(toks):
    if not toks:
        return True
    t = toks[-1]
    return isinstance(t, _Op) or (isinstance(t, _Word) and t.plain() in _KEYWORDS)


def _lex(s):
    toks = []
    n = len(s)
    i = 0
    cur = None
    pending = []
    while i < n:
        c = s[i]
        if c in " \t\r":
            if cur is not None:
                cur.end = i
                toks.append(cur)
                cur = None
            i += 1
            continue
        if c == "\n":
            if cur is not None:
                cur.end = i
                toks.append(cur)
                cur = None
            toks.append(_Op("\n", i, i + 1))
            i += 1
            if pending:
                i = _heredoc_bodies(s, i, pending)
                pending = []
            continue
        if c == "#" and cur is None:
            j = s.find("\n", i)
            i = n if j < 0 else j
            continue
        if c in "<>" and not (i + 1 < n and s[i + 1] == "("):
            i = _redirect(s, i, cur, toks, pending)
            cur = None
            continue
        if c in ";&|()":
            if c == "&" and i + 1 < n and s[i + 1] == ">":
                i = _redirect(s, i, cur, toks, pending)
                cur = None
                continue
            if cur is not None:
                cur.end = i
                toks.append(cur)
                cur = None
            if c == "(" and i + 1 < n and s[i + 1] == "(" and _command_start(toks):
                # (( arithmetic )): only what it runs through $( ) matters.
                j = _dparen_end(s, i)
                w = _Word(i)
                w.parts.append(("l", ":"))
                w.subs = _collect_subs(s[i + 2:max(j - 2, i + 2)])
                w.end = j
                toks.append(w)
                i = j
                continue
            for op in (";;&", ";;", ";&", "&&", "||", "|&", c):
                if s.startswith(op, i):
                    break
            toks.append(_Op(op, i, i + len(op)))
            i += len(op)
            continue
        if cur is None:
            cur = _Word(i)
        i = _part(s, i, cur)
    if cur is not None:
        cur.end = n
        toks.append(cur)
    for r in pending:
        r.body = ""
    return toks


class _Seg:
    __slots__ = ("words", "redirs", "start", "end", "before", "after", "funchead")

    def __init__(self, before=None):
        self.words, self.redirs = [], []
        self.start = self.end = None
        self.before, self.after = before, None
        self.funchead = False


def _segments(toks):
    segs = []
    cur = _Seg()
    for t in toks:
        if isinstance(t, _Op):
            cur.after = t.op
            segs.append(cur)
            cur = _Seg(t.op)
            continue
        if cur.start is None:
            cur.start = t.start
        cur.end = t.end
        if isinstance(t, _Redir):
            cur.redirs.append(t)
        else:
            cur.words.append(t)
    segs.append(cur)
    # name() { ...; }: the name is not a command.
    for k in range(len(segs) - 1):
        a, b = segs[k], segs[k + 1]
        if a.after == "(" and len(a.words) == 1 and not a.redirs and not b.words and b.after == ")":
            a.funchead = True
    return segs


# ---------------------------------------------------------------------------
# Shell commands: the state as Wisp follows a command along

_HIJACK = {"PATH", "LD_PRELOAD", "LD_LIBRARY_PATH", "LD_AUDIT", "BASH_ENV", "ENV", "PROMPT_COMMAND",
           "PYTHONPATH", "PYTHONSTARTUP", "PYTHONHOME", "NODE_OPTIONS", "NODE_PATH", "PERL5OPT", "PERL5LIB",
           "PERLLIB", "RUBYOPT", "RUBYLIB", "GIT_SSH_COMMAND", "GIT_SSH", "GIT_EXEC_PATH", "GIT_PAGER", "PAGER",
           "GIT_EDITOR", "EDITOR", "VISUAL", "GIT_EXTERNAL_DIFF", "GIT_ASKPASS", "SSH_ASKPASS", "GIT_CONFIG_GLOBAL",
           "GIT_CONFIG_SYSTEM", "GIT_CONFIG_COUNT", "GIT_DIR", "GIT_WORK_TREE", "LESSOPEN", "MANPAGER"}


class _State:
    __slots__ = ("cwds", "env", "restore", "hijack", "case", "shared")

    def __init__(self, cwds, env=None, shared=None):
        self.cwds = list(cwds)
        self.env = dict(env) if env is not None else _State.defaults()
        self.restore = None
        self.hijack = False
        self.case = 0
        # For the whole command: how much expanded text is left before Wisp
        # stops expanding (BLD-01), and whether any part stayed unknown.
        self.shared = shared if shared is not None else {"budget": _EXPAND_BUDGET, "unres": False}
        if env is None and len(self.cwds) == 1 and self.cwds[0] and _SUB not in self.cwds[0]:
            self.env["PWD"] = self.cwds[0]

    @staticmethod
    def defaults():
        home = str(HOME)
        env = {"HOME": home, "XDG_RUNTIME_DIR": _runtime_dir()}
        user = _user_name()
        if user:
            env["USER"] = env["LOGNAME"] = user
        if os.environ.get("CDPATH"):
            env["CDPATH"] = os.environ["CDPATH"]
        for name, rel in (("XDG_CONFIG_HOME", ".config"), ("XDG_DATA_HOME", ".local/share"),
                          ("XDG_STATE_HOME", ".local/state"), ("XDG_CACHE_HOME", ".cache"),
                          ("HERMES_HOME", ".hermes")):
            env[name] = _env_root(name) or os.path.join(home, rel)
        return env

    def child(self):
        s = _State(self.cwds, self.env, self.shared)
        s.hijack = self.hijack
        return s

    def set_cwds(self, new, certain):
        old = self.cwds
        merged = []
        for c in (new if certain else old + new):
            if c not in merged:
                merged.append(c)
        if len(merged) > 8:
            merged = [None]
        if certain:
            union = []
            for c in old + new:
                if c not in union:
                    union.append(c)
            self.restore = union if len(union) <= 8 else [None]
        self.cwds = merged


_SIMPLE_SUBS = {"echo", "pwd", "dirname", "basename", "realpath", "readlink", "mktemp"}
# BLD-01: no expanded word grows past 64 KiB, and one command expands at most
# 4 MiB in all; past that the rest is unknown (A1=$A0$A0 doubles each step).
_EXPAND_CAP = 64 * 1024
_EXPAND_BUDGET = 4 * 1024 * 1024
_USER_NAME = []


def _user_name() -> str:
    if not _USER_NAME:
        try:
            _USER_NAME.append(pwd.getpwuid(os.getuid()).pw_name)
        except (KeyError, OSError):
            _USER_NAME.append("")
    return _USER_NAME[0]


def _default_word(text: str, state):
    """The default of ${X:-text}, expanded; None when it is not one plain word."""
    toks = _lex(text)
    if len(toks) != 1 or not isinstance(toks[0], _Word):
        return None
    return _expand(toks[0], state)


def _mktemp_dir(words, env) -> str:
    """The folder mktemp makes its file in."""
    tmp = env.get("TMPDIR")
    folder = tmp if isinstance(tmp, str) and tmp.startswith("/") else "/tmp"
    pos = []
    i = 0
    while i < len(words):
        s = words[i]
        if s in ("-p", "--tmpdir") and i + 1 < len(words):
            folder = words[i + 1]
            i += 2
            continue
        if s.startswith("--tmpdir="):
            folder = s.split("=", 1)[1]
        elif not s.startswith("-"):
            pos.append(s)
        i += 1
    if pos and "/" in pos[0]:
        folder = os.path.dirname(pos[0]) or "/"
    return folder


def _simple_sub(text: str, state: _State):
    """The output of a plain $(echo ...), $(pwd), $(dirname ...) and the like,
    or None when Wisp cannot tell it before the command runs."""
    if len(text) > 500 or "\n" in text:
        return None
    toks = _lex(text)
    if not toks or not all(isinstance(t, _Word) for t in toks) or any(t.subs for t in toks):
        return None
    name = toks[0].plain()
    if name not in _SIMPLE_SUBS:
        return None
    words = []
    for t in toks[1:]:
        e = _expand(t, state)
        if e.unres or e.dyn >= 0:
            return None
        words.append(e.s)
    if name == "mktemp":
        # A new name right inside the folder: any name there has its place.
        return _mktemp_dir(words, state.env).rstrip("/") + "/tmp.wisp"
    if name == "pwd":
        cwd = state.cwds[0] if len(state.cwds) == 1 else None
        return cwd if cwd and _SUB not in cwd and not words else None
    if name == "echo":
        if words and words[0].startswith("-"):
            return None
        out = " ".join(words)
    else:
        if name == "readlink" and words[:1] == ["-f"]:
            words = words[1:]
        if len(words) != 1 or words[0].startswith("-"):
            return None
        arg = words[0]
        if name == "dirname":
            out = os.path.dirname(arg.rstrip("/")) or ("/" if arg.startswith("/") else ".")
        elif name == "basename":
            out = os.path.basename(arg.rstrip("/"))
        else:
            cwd = state.cwds[0] if len(state.cwds) == 1 else None
            if not arg.startswith("/") and (not cwd or _SUB in cwd):
                return None
            out = os.path.realpath(os.path.join(cwd or "/", arg))
    return out if out and not any(ch.isspace() for ch in out) else None


def _expand(w: _Word, state: _State) -> _W:
    out = []
    pos = 0
    dyn = -1
    dk = ""
    unres = False
    env = state.env
    for p in w.parts:
        k = p[0]
        if k == "l" or k == "q":
            out.append(p[1])
            pos += len(p[1])
            continue
        if k == "g":
            if dyn < 0:
                dyn, dk = pos, "g"
            out.append(p[1])
            pos += 1
            continue
        value = None
        if k == "v":
            value = env.get(p[1])
            if value is None and len(p) > 3 and p[3] is not None and p[1] not in env and \
                    p[1] not in os.environ:
                # ${X:-w} with X unset: the default word is what is used.
                value = _default_word(p[3], state)
                if value is not None and p[2] in ("=", ":="):
                    env[p[1]] = value if (value.unres or value.dyn >= 0) else value.s
                if value is not None and not (value.unres or value.dyn >= 0):
                    value = value.s
            if isinstance(value, _W):
                # A variable that holds a pattern or an unknown part.
                if value.dyn >= 0 and dyn < 0:
                    dyn, dk = pos + value.dyn, value.dk
                unres = unres or value.unres
                out.append(value.s)
                pos += len(value.s)
                continue
        elif k == "s" and len(p) > 1:
            value = _simple_sub(p[1], state)
        elif k == "t":
            user = p[1]
            if user == "":
                value = str(HOME)
            elif user == "+" and len(state.cwds) == 1 and state.cwds[0] and _SUB not in state.cwds[0]:
                value = state.cwds[0]
            elif user == "-" and isinstance(env.get("OLDPWD"), str):
                value = env["OLDPWD"]
            elif user not in ("+", "-"):
                guess = os.path.expanduser("~" + user)
                value = guess if not guess.startswith("~") else None
        if value is None:
            if dyn < 0:
                dyn, dk = pos, "u"
            unres = True
            out.append(_SUB)
            pos += 1
        else:
            out.append(value)
            pos += len(value)
        if pos > _EXPAND_CAP:
            break
    shared = state.shared
    shared["budget"] -= pos
    if pos > _EXPAND_CAP or shared["budget"] < 0:
        shared["unres"] = True
        return _W(_SUB, 0, "u", True, w.quoted)
    text = "".join(out)
    if not unres and _SUB in text:
        unres = True
        at = text.index(_SUB)
        if dyn < 0 or at < dyn:
            dyn, dk = at, "u"
    if unres:
        shared["unres"] = True
    return _W(text, dyn, dk, unres, w.quoted)


# ---------------------------------------------------------------------------
# Shell commands: the rules

ADMIN_COMMANDS = {
    "sudo", "pkexec", "su", "doas", "run0", "rpm-ostree", "bootc", "ostree", "dnf", "dnf5", "yum", "rpm",
    "usermod", "useradd", "userdel", "groupadd", "groupdel", "mount", "umount", "fdisk", "parted",
    "sfdisk", "wipefs", "firewall-cmd", "setenforce", "grubby", "reboot", "shutdown", "poweroff",
    "halt", "modprobe", "insmod", "rmmod", "sysctl", "authselect", "update-crypto-policies", "mkfs",
    "chpasswd", "visudo", "chroot", "losetup", "cryptsetup",
}
DELETE_COMMANDS = {"rm", "rmdir", "unlink", "shred", "trash", "trash-put", "trash-rm", "trash-empty", "gio-trash",
                   "srm", "wipe", "rimraf", "del-cli"}
SECRET_COMMANDS = {"passwd", "secret-tool", "pass", "gopass", "keepassxc-cli", "bw", "op", "gnome-keyring-daemon",
                   "ssh-keygen", "ssh-add"}
INSTALL_COMMANDS = {"pip", "pip3", "pipx", "npm", "pnpm", "yarn", "cargo", "brew", "gem", "go", "uv", "distrobox",
                    "toolbox"}
SEND_COMMANDS = {"mail", "mailx", "sendmail", "mutt", "neomutt", "msmtp", "ssh", "scp", "sftp", "ftp", "wormhole",
                 "rclone", "nc", "ncat", "netcat", "socat", "telnet", "websocat"}
OPEN_COMMANDS = {"xdg-open", "gtk-launch", "gnome-open", "kde-open", "open"}
READ_COMMANDS = {
    "ls", "cat", "head", "tail", "less", "more", "grep", "egrep", "fgrep", "rg", "locate", "which",
    "whereis", "type", "file", "stat", "wc", "cut", "tr", "jq", "yq", "echo", "printf", "pwd",
    "whoami", "id", "date", "cal", "uptime", "uname", "df", "du", "free", "lsblk", "lscpu", "lsusb", "lspci",
    "ps", "pgrep", "top", "htop", "printenv", "tree", "basename", "dirname", "realpath", "readlink",
    "md5sum", "sha1sum", "sha256sum", "sha512sum", "b2sum", "diff", "cmp", "column", "true", "false", "test",
    "[", "[[", "sleep", "man", "help", "journalctl", "ping", "ip", "ss", "nproc", "hostnamectl", "timedatectl",
    "localectl", "fastfetch", "neofetch", "inxi", "sensors", "fc-list", "wpctl", "pactl", "nl", "rev", "fold",
    "fmt", "comm", "join", "paste", "expand", "unexpand", "base64", "base32", "xxd", "od", "hexdump",
    "strings", "iconv", "getent", "groups", "hostname", "tty", "lsof", "pidof", "vmstat", "iostat",
    "history", "clear", "set", "unset", "shift", "return", "exit", "wait", "read", "ulimit", "umask", "hash",
    "shopt", "getopts", "let", ":", "export", "declare", "typeset", "local", "readonly", "seq", "yes",
    "zcat", "zless", "zgrep", "bzcat", "xzcat", "lsattr", "getfacl", "tac", "look", "dig", "host",
    "nslookup", "resolvectl", "uniq", "sort", "awk", "gawk", "mawk", "nawk", "sed", "find", "fd", "fdfind",
}
_LISTERS = {"ls", "stat", "find", "fd", "fdfind", "du", "tree", "test", "[", "[[", "realpath", "readlink",
            "basename", "dirname", "cd", "pushd", "popd", "echo", "printf", "exa", "eza", "lsd", "namei",
            "which", "type", "locate", "lsattr", "getfacl"}
_BUILTINS = {"cd", "pushd", "popd", "echo", "printf", "export", "declare", "typeset", "local", "readonly",
             "set", "unset", "test", "[", "[[", "true", "false", "pwd", "shift", "return", "exit", "wait",
             "read", "ulimit", "umask", "hash", "shopt", "getopts", "let", ":", "alias", "unalias", "trap",
             "type", "history", "eval", "source", ".", "exec", "command", "builtin", "time"}
GIT_READ = {"", "status", "log", "diff", "show", "rev-parse", "ls-files", "blame", "describe",
            "shortlog", "grep", "--version", "version", "help", "fetch", "ls-tree", "cat-file", "show-ref",
            "for-each-ref", "ls-remote", "rev-list", "merge-base", "name-rev", "count-objects", "check-ignore",
            "check-attr", "var", "whatchanged", "reflog"}
GIT_BUILTINS = GIT_READ | {
    "add", "am", "annotate", "apply", "archive", "bisect", "branch", "bundle", "checkout", "checkout-index",
    "cherry", "cherry-pick", "citool", "clean", "clone", "column", "commit", "commit-graph", "commit-tree",
    "config", "credential", "diff-files", "diff-index", "diff-tree", "difftool", "fast-export", "fast-import",
    "fetch-pack", "filter-branch", "fmt-merge-msg", "for-each-repo", "format-patch", "fsck", "gc", "gui",
    "hash-object", "index-pack", "init", "init-db", "instaweb", "interpret-trailers", "lfs", "mailinfo",
    "mailsplit", "maintenance", "merge", "merge-file", "merge-index", "merge-tree", "mergetool", "mktag",
    "mktree", "multi-pack-index", "mv", "notes", "pack-objects", "pack-refs", "patch-id", "prune", "pull",
    "push", "range-diff", "read-tree", "rebase", "remote", "repack", "replace", "request-pull", "rerere",
    "reset", "restore", "revert", "rm", "send-email", "show-branch", "sparse-checkout", "stage", "stash",
    "submodule", "switch", "symbolic-ref", "tag", "update-index", "update-ref", "worktree", "write-tree",
}
_SHELLS = {"bash", "sh", "zsh", "dash", "ksh", "mksh", "fish", "ash", "yash", "rbash"}
_INTERP = re.compile(r"(?:python|pypy|perl|ruby|php|lua|tclsh)[0-9.]*\Z|(?:node|nodejs|deno|bun|Rscript|julia|pwsh"
                     r"|ts-node|tsx)\Z")
_SEND_HOSTS = {"curl", "wget", "http", "xh", "https"}
_HERMES_VALUE = {"--profile", "-p", "--config", "--model", "-m", "--provider", "--reasoning", "--toolsets", "-t",
                 "--skills", "-s", "--continue", "-c", "--resume", "-r", "--oneshot", "-z", "--in", "--usage-file",
                 "--cpu-profile"}
_HERMES_READ = {"version", "help", "status", "doctor", "logs", "insights", "--version", "-V", "--help", "-h"}
_WISP_EXT = re.compile(r"(?:^wisp-|@dinovlazar\.github\.io$)")
_EXT_KEYS = {"enabled-extensions", "disabled-extensions", "disable-user-extensions"}

_RANK = {"always": 3, "ask": 2, "careful": 1}
_CAT_ORDER = {"self": 0, "money": 1, "admin": 2, "delete": 3, "build": 4, "unknown": 5}


def _strongest(verdicts):
    found = [v for v in verdicts if v is not None]
    if not found:
        return None
    best = found[0]
    for v in found[1:]:
        if _RANK[v.strength] > _RANK[best.strength] or (
                v.strength == best.strength == "always"
                and _CAT_ORDER.get(v.category, 9) < _CAT_ORDER.get(best.category, 9)):
            best = v
    return best


def _opts(words, value_opts=(), stop=False):
    """Split a program's words into (positionals, options). Options are
    (name, value) with value a _W or None. ``value_opts`` take a value; a
    short one may have it attached (-ofile). ``stop``: options end at the
    first positional (for programs whose rest is a command)."""
    pos, opts = [], []
    i, n = 0, len(words)
    ended = False
    while i < n:
        w = words[i]
        s = w.s
        if ended or not s.startswith("-") or s == "-" or (w.dyn == 0):
            pos.append(w)
            if stop:
                ended = True
            i += 1
            continue
        if s == "--":
            ended = True
            i += 1
            continue
        if s.startswith("--"):
            if "=" in s:
                k = s.index("=")
                opts.append((s[:k], w.tail(k + 1)))
            elif s in value_opts and i + 1 < n:
                opts.append((s, words[i + 1]))
                i += 1
            else:
                opts.append((s, None))
            i += 1
            continue
        # a cluster of short options
        j = 1
        took = False
        while j < len(s):
            name = "-" + s[j]
            if name in value_opts:
                if j + 1 < len(s):
                    opts.append((name, w.tail(j + 1)))
                elif i + 1 < n:
                    opts.append((name, words[i + 1]))
                    i += 1
                else:
                    opts.append((name, None))
                took = True
                break
            opts.append((name, None))
            j += 1
        if not took and len(s) > 2 and s[1:].isdigit():
            opts[-len(s) + 1:] = [(s, None)]
        i += 1
    return pos, opts


def _opt(opts, *names):
    for name, value in opts:
        if name in names:
            return value if value is not None else _lit("")
    return None


def _has(opts, *names):
    return any(name in names for name, _ in opts)


def _subcommand(words, value_opts=()):
    pos, opts = _opts(words, value_opts, stop=True)
    return (pos[0].s if pos else ""), pos[1:], opts


class _Cmd:
    """One simple command, after the shell's own words are taken off."""

    def __init__(self, ctx, state, words, text, stdin, hijack):
        self.ctx, self.state = ctx, state
        self.words = words
        self.text = text
        self.stdin = stdin
        self.hijack = hijack or state.hijack
        self.cwds = list(state.cwds)
        self.out = []
        self.writes = []
        self.reads = []
        self.no_read = set()
        # Folders read with everything in them: (word, hidden files too).
        self.trees = []
        self.lister = False
        self.literal = None
        self.name = ""
        self.args = []
        # Paths the commands before this one in a pipe name (BLD-03).
        self.pipe = ()

    # --- helpers

    def add(self, strength, category, title, scope=""):
        self.out.append(Verdict(strength, category, title, self.text, scope))

    def admin(self, title="Make a change to the system (admin)"):
        self.add("always", "admin", title)

    def delete(self):
        self.add("always", "delete", "Delete files")

    def me(self, title="Change Will’s own rules or settings"):
        self.add("always", "self", title)

    def money(self, title="Touch passwords or keys"):
        self.add("always", "money", title)

    def shell(self, text, cwds=None):
        state = self.state.child()
        if cwds is not None:
            state.cwds = list(cwds)
        _shell(self.ctx, text, state)

    def inner(self, words):
        """Classify words as a command of their own (find -exec, xargs, sudo)."""
        if not words:
            return
        sub = _Cmd(self.ctx, self.state, words, self.text, None, self.hijack)
        sub.cwds = self.cwds
        sub.run()
        self.out.extend(sub.out)

    def place(self, w):
        return _write_place(self.ctx, self.cwds, w)

    def always_only(self, fn, *a):
        """Run a check and keep only its always-ask verdicts: for text that
        may or may not be a command (BLD-01)."""
        ctx = self.ctx
        saved = ctx.found, self.out, self.writes
        ctx.found, self.out, self.writes = [], [], []
        try:
            fn(*a)
        finally:
            found, out = ctx.found, self.out
            ctx.found, self.out, self.writes = saved
        for v in out + [v for v, _ in found]:
            if v.strength == "always":
                self.out.append(replace(v, detail=self.text))

    def backstop(self, args):
        """BLD-01, D-2.05-4: a program Wisp does not know may run its
        arguments. A word that names a program Wisp knows, or that reads as a
        command line, is checked as one; only always-ask verdicts are kept."""
        if self.ctx.nest >= _MAX_NEST - 1:
            return
        for k, a in enumerate(args):
            s = a.s
            if not s or a.unres:
                continue
            base = os.path.basename(s)
            if base in _RISKY_NAMES or _INTERP.match(base):
                self.always_only(self.inner, args[k:])
                return
        for a in args:
            if not a.unres and len(a.s) < 4096 and re.search(r"\s|[;&|`]|\$\(", a.s):
                self.always_only(self.shell, a.s)

    def cwd_free(self):
        return bool(self.cwds) and all(
            c is not None and _SUB not in c and _strongest_place(
                [_place1(self.ctx, c, False), _place1(self.ctx, _real(self.ctx, c), True)]) == FREE_PLACE
            for c in self.cwds)

    def run_rule(self, prog=None, script=None, args=(), scope=None, title="Run a command", module=False):
        """D-2.05-4: careful only when the run is provably inside a free
        folder; anything Wisp cannot prove asks on Balanced too."""
        ctx = self.ctx
        ok = self.cwd_free()
        if ok and prog is not None and "/" in prog.s:
            ok = _free_word(ctx, self.cwds, prog, False)
        if ok and script is not None:
            ok = _free_word(ctx, self.cwds, script, False)
        if ok:
            for a in args:
                if a is script:
                    continue
                s = a.s
                if s.startswith("-"):
                    if "=" not in s:
                        continue
                    a = a.tail(s.index("=") + 1)
                    s = a.s
                    if s.startswith("~/"):
                        a = _W(str(HOME) + s[1:], -1 if a.dyn < 0 else a.dyn + len(str(HOME)) - 1, a.dk, a.unres)
                if a.unres:
                    ok = False
                    break
                if not _is_pathlike(a):
                    continue
                if not _free_word(ctx, self.cwds, a, True):
                    ok = False
                    break
        if scope is None:
            if script is not None:
                scope = f"{_clean(self.name)}-{_hash8(_resolved(self.cwds, script))}"
            elif prog is not None and "/" in prog.s:
                scope = f"{_clean(os.path.basename(prog.s))}-{_hash8(_resolved(self.cwds, prog))}"
            else:
                scope = _clean(self.name) or _hscope("run", self.text)
        self.add("careful" if ok else "ask", "run", title, scope)

    def code(self, code, unknown=False):
        """An interpreter one-liner or code on stdin (SEC-03, D-2.05-4)."""
        if unknown:
            self.add("ask", "code", "Run a piece of code", f"code-{_hash8(self.text)}")
            return
        hit = _code_rules(code)
        if hit:
            category, title, lines = hit
            self.out.append(Verdict("always", category, title, self.text, focus=lines))
        else:
            self.add("ask", "code", "Run a piece of code", f"code-{_hash8(code)}")

    def scan(self, script, lang=None):
        """Read a script Will is about to run and check what it does. A script
        Wisp cannot read, or one this command writes first without Wisp
        knowing the text, asks (D-2.05-4, SEC-V01)."""
        ctx = self.ctx
        if script is None or ctx.scripts >= 3:
            return
        scope = f"{_clean(self.name) or 'script'}-{_hash8(_resolved(self.cwds, script))}"
        unread = ("ask", "run", "Run a script Wisp could not read first", scope)
        if script.dyn >= 0 or script.unres:
            self.add(*unread)
            return
        for cand in _cands(self.cwds, script):
            if cand is None:
                self.add(*unread)
                return
            key = _norm(cand)
            if key in ctx.written or "" in ctx.written:
                text = ctx.written.get(key)
                if text is None:
                    self.add(*unread)
                    return
                path = key
            else:
                path = _real(ctx, cand)
                try:
                    st = os.stat(path)
                    if not stat.S_ISREG(st.st_mode) or st.st_size > _SCAN_BYTES:
                        self.add(*unread)
                        return
                    with open(path, "rb") as f:
                        data = f.read(_SCAN_BYTES)
                except OSError:
                    self.add(*unread)
                    return
                if b"\0" in data[:1024]:
                    self.add(*unread)  # a compiled program
                    return
                text = data.decode("utf-8", "replace")
            kind = lang or _script_lang(text)
            hit = _code_rules(text)
            if hit:
                category, title, lines = hit
                self.out.append(Verdict("always", category, title, self.text, focus=lines))
                return
            if kind == "shell":
                saved = ctx.found, ctx.truncated
                ctx.found, ctx.truncated = [], False
                ctx.scripts += 1
                cut = len(text) > _WALK_BYTES
                if cut:
                    text = text[:text.rfind("\n", 0, _WALK_BYTES) + 1]
                try:
                    _shell(ctx, text, _State(self.cwds))
                finally:
                    ctx.scripts -= 1
                    cut = cut or ctx.truncated
                    found = ctx.found
                    ctx.found, ctx.truncated = saved
                v = _strongest([v for v, _ in found])
                if v is not None:
                    self.out.append(replace(v, detail=self.text, focus=tuple(t for _, t in found)))
                if cut:
                    self.add("ask", "run", "Run a script too long for Wisp to check", scope)
                return
            # Code: careful only when it shows no reach outside the free
            # folders (D-2.05-4, BLD-02, SEC-V01).
            hit, reaches = _code_reach(ctx, path, text, self.cwds)
            if hit:
                category, title, lines = hit
                self.out.append(Verdict("always", category, title, self.text, focus=lines))
            elif reaches:
                self.add("ask", "run", "Run a script that reaches outside Will’s folders", scope)
            return

    # --- the command itself

    def run(self):
        words = self.unwrap(self.words)
        if words:
            self.program(words)
        self.finish()

    def unwrap(self, words):
        """Take off the words that only start the real command (BLD-01)."""
        while words:
            w = words[0]
            if w.unres or (w.dyn >= 0):
                return words
            name = os.path.basename(w.s)
            rest = words[1:]
            if name == "time":
                words = rest
                while words and words[0].s.startswith("-"):
                    words = words[1:]
                continue
            if name in ("nohup", "builtin"):
                words = rest
                continue
            if name == "command":
                pos, opts = _opts(rest, (), stop=True)
                if _has(opts, "-v", "-V"):
                    self.lister = True
                    return []
                words = pos
                continue
            if name == "exec":
                pos, _ = _opts(rest, ("-a",), stop=True)
                words = pos
                continue
            if name == "setsid":
                words = _opts(rest, (), stop=True)[0]
                continue
            if name == "nice":
                pos, _ = _opts(rest, ("-n", "--adjustment"), stop=True)
                words = pos
                continue
            if name == "ionice":
                pos, _ = _opts(rest, ("-c", "-n", "-p", "-P", "-u", "--class", "--classdata"), stop=True)
                words = pos
                continue
            if name == "stdbuf":
                words = _opts(rest, ("-i", "-o", "-e", "--input", "--output", "--error"), stop=True)[0]
                continue
            if name == "timeout":
                pos, _ = _opts(rest, ("-s", "-k", "--signal", "--kill-after"), stop=True)
                words = pos[1:]
                continue
            if name == "watch":
                pos, opts = _opts(rest, ("-n", "--interval", "-d", "-q", "--equexit", "--differences"), stop=True)
                if _has(opts, "-x", "--exec"):
                    words = pos
                    continue
                self.shell(" ".join(x.s for x in pos))
                return []
            if name == "busybox":
                words = rest
                continue
            if name == "flatpak-spawn":
                pos, opts = _opts(rest, ("--env", "--forward-fd", "--directory"), stop=True)
                d = _opt(opts, "--directory")
                if d is not None:
                    self.cwds = [self._dir(d)]
                words = pos
                continue
            if name == "env":
                pos, opts = _opts(rest, ("-u", "--unset", "-C", "--chdir", "-S", "--split-string"), stop=True)
                d = _opt(opts, "-C", "--chdir")
                if d is not None:
                    self.cwds = [self._dir(d)]
                while pos and _ASSIGN.match(pos[0].s):
                    if _ASSIGN.match(pos[0].s).group(1) in _HIJACK:
                        self.hijack = True
                    pos = pos[1:]
                split = _opt(opts, "-S", "--split-string")
                if split is not None:
                    self.shell(split.s + " " + " ".join(x.s for x in pos), self.cwds)
                    return []
                if not pos:
                    self.lister = True
                    return []  # prints the environment
                words = pos
                continue
            if name == "xargs":
                pos, opts = _opts(rest, ("-I", "-i", "-n", "-P", "-d", "-a", "-L", "-l", "-E", "-e", "-s",
                                         "--max-args", "--max-procs", "--delimiter", "--arg-file", "--replace",
                                         "--max-lines", "--eof", "--process-slot-var", "--max-chars"), stop=True)
                a = _opt(opts, "-a", "--arg-file")
                if a is not None:
                    self.reads.append(a)
                words = pos or [_lit("echo")]
                # The words xargs adds come from its input: the paths the
                # commands before the pipe name or print (BLD-03), and more
                # Wisp cannot know, last.
                fed = list(self.pipe)
                if isinstance(self.stdin, str):
                    fed += _literal_paths(self.stdin)
                words = words + fed + [_W(_SUB, 0, "u", True)]
                continue
            if name == "parallel":
                pos, _ = _opts(rest, ("-j", "--jobs", "-S", "--sshlogin", "-N", "-L", "-n", "--max-args", "-a",
                                      "--arg-file", "-d", "--delimiter", "-E", "-I", "--colsep", "-C",
                                      "--joblog", "--results", "--tmpdir", "--workdir"), stop=True)
                cmd, inputs, mode, unknown = [], [], None, False
                for x in pos:
                    if x.s in (":::", "::::", ":::+", "::::+"):
                        mode = x.s
                    elif mode is None:
                        cmd.append(x)
                    elif mode.startswith("::::"):
                        self.reads.append(x)  # a file of inputs
                        unknown = True
                    else:
                        inputs.append(x)
                if not cmd:
                    self.add("ask", "run", "Run a command", _hscope("parallel", self.text))
                    return []
                text = " ".join(x.s.replace("{}", _SUB) for x in cmd)
                if not any("{" in x.s for x in cmd):
                    # Like xargs, the inputs go after the command: those
                    # given, or the paths the commands before the pipe name
                    # (BLD-03), and more Wisp cannot know.
                    if mode is None:
                        inputs, unknown = list(self.pipe), True
                        if isinstance(self.stdin, str):
                            inputs += _literal_paths(self.stdin)
                    text += "".join(" " + (shlex.quote(w.s) if w.fixed and not w.unres else w.s)
                                    for w in inputs[:64]) + (" " + _SUB if unknown else "")
                self.shell(text)
                return []
            if name in ("sudo", "doas", "pkexec", "run0"):
                self.admin()
                pos, opts = _opts(rest, ("-u", "-g", "-C", "-D", "-h", "-p", "-r", "-t", "-T", "-U", "--user",
                                         "--group", "--chdir", "--prompt", "--role", "--type", "--close-from",
                                         "--host", "--other-user", "--unit", "--property", "--description",
                                         "--slice", "--setenv", "--nice", "--machine", "--background"),
                                  stop=True)
                d = _opt(opts, "-D", "--chdir")
                if d is not None:
                    self.cwds = [self._dir(d)]
                words = pos
                continue
            if name == "systemd-run":
                pos, opts = _opts(rest, ("-u", "--unit", "-p", "--property", "--description", "--slice",
                                         "-E", "--setenv", "-M", "--machine", "-H", "--host", "--uid", "--gid",
                                         "--nice", "--working-directory", "--on-active", "--on-boot",
                                         "--on-startup", "--on-unit-active", "--on-unit-inactive",
                                         "--on-calendar", "--on-timezone-change", "--on-clock-change",
                                         "--timer-property", "--path-property", "--socket-property"), stop=True)
                if any(o.startswith("--on-") for o, _ in opts):
                    self.add("ask", "settings", "Set up a repeating job", "systemd-run")
                else:
                    self.add("ask", "settings", "Change a background service", "systemd-run")
                if not _has(opts, "--user"):
                    self.admin()
                d = _opt(opts, "--working-directory")
                if d is not None:
                    self.cwds = [self._dir(d)]
                words = pos
                continue
            if name == "uv" and rest and rest[0].s == "run":
                pos, opts = _opts(rest[1:], ("--with", "--python", "-p", "--project", "--directory",
                                             "--env-file", "--extra", "--group", "--package", "--index",
                                             "--with-requirements", "--from"), stop=True)
                d = _opt(opts, "--directory")
                if d is not None:
                    self.cwds = [self._dir(d)]
                words = pos
                continue
            if name == "eval":
                self.shell(" ".join(x.s for x in rest))
                return []
            # BLD-01: programs that only start the command after them.
            wrap = _WRAPPERS.get(name)
            if wrap is not None:
                pos, opts = _opts(rest, wrap, stop=True)
                for o, v in opts:
                    if o in ("-c", "--command") and v is not None and name in ("flock", "script", "runuser"):
                        self.shell(v.s)
                if name in ("taskset",) and not _has(opts, "-c", "--cpu-list"):
                    pos = pos[1:]
                elif name in ("chrt", "flock", "cgexec") and pos and not (name == "cgexec" and _has(opts, "-g")):
                    pos = pos[1:]
                elif name == "perf":
                    sub = pos[0].s if pos else ""
                    pos = _opts(pos[1:], _PERF_VALUES, stop=True)[0] if sub in ("record", "stat", "trace",
                                                                               "mem", "c2c", "kvm") else []
                words = pos
                continue
            if name == "coproc":
                words = rest[1:] if len(rest) > 1 and _NAME_RE.fullmatch(rest[0].s) and rest[1].s == "{" else rest
                continue
            if name == "toolbox" and rest and rest[0].s == "run":
                words = _opts(rest[1:], ("-c", "--container", "-d", "--distro", "-r", "--release"), stop=True)[0]
                continue
            if name in ("distrobox", "distrobox-enter") and (name == "distrobox-enter" or
                                                            (rest and rest[0].s == "enter")):
                cut = next((k for k, x in enumerate(rest) if x.s in ("--", "-e", "--exec")), None)
                if cut is None:
                    return words
                words = rest[cut + 1:]
                continue
            if name in _TERMINALS:
                cut = next((k for k, x in enumerate(rest) if x.s in ("--", "-e", "-x", "--execute")), None)
                for k, x in enumerate(rest):
                    if x.s.startswith("--command=") or (x.s == "--command" and k + 1 < len(rest)):
                        self.shell(x.s.split("=", 1)[1] if "=" in x.s else rest[k + 1].s)
                if cut is None:
                    self.backstop(rest)
                    return []
                words = rest[cut + 1:]
                if name in ("gnome-terminal", "mate-terminal", "xfce4-terminal") and rest[cut].s == "-e" and words:
                    self.shell(words[0].s)
                    return []
                continue
            if name in ("source", "."):
                if rest:
                    self.name = "source"
                    self.run_rule(script=rest[0], args=rest[1:], title="Run a script")
                    self.scan(rest[0], "shell")
                self.args = rest
                return []
            if name in ("alias",):
                for x in rest:
                    if "=" in x.s:
                        self.shell(x.s.split("=", 1)[1])
                return []
            if name == "trap":
                pos, _ = _opts(rest, ())
                if pos and pos[0].s not in ("-", ""):
                    self.shell(pos[0].s)
                return []
            if name in ("export", "declare", "typeset", "local", "readonly"):
                for x in rest:
                    m = _ASSIGN.match(x.s)
                    if m:
                        value = x.s[m.end():]
                        self.state.env[m.group(1)] = x.tail(m.end()) if (x.unres or x.dyn >= 0) else value
                        if m.group(1) in _HIJACK:
                            self.state.hijack = True
                return []
            if name == "unset":
                for x in rest:
                    if not x.s.startswith("-"):
                        self.state.env[x.s] = None
                return []
            return words
        return words

    def _dir(self, w):
        cands = _cands(self.cwds, w)
        return cands[0] if len(cands) == 1 else None

    def program(self, words):
        prog = words[0]
        args = words[1:]
        self.args = args
        if prog.unres or prog.dyn >= 0:
            # A command word Wisp cannot work out (BLD-01): it asks, the plain
            # reading of $IFS and {a,b} is checked too, and with your files
            # among its words it always asks.
            self.name = "run"
            self.add("ask", "run", "Run a command", _hscope("run", self.text))
            alt = _alt_reading(self.text)
            if alt is not None and self.ctx.nest < _MAX_NEST - 1:
                self.always_only(self.shell, alt)
            if any(not a.unres and _is_pathlike(a) and self.place(a) in (HOME_PLACE, SELF, SECRET, SYSTEM)
                   for a in args):
                self.out.append(_unchecked(self.text))
            return
        name = os.path.basename(prog.s)
        self.name = name
        handler = _HANDLERS.get(name)
        if handler is None:
            if _INTERP.match(name) or name in _SHELLS:
                handler = _interpreter
            elif name.startswith("mkfs."):
                handler = _admin_cmd
        if handler is not None:
            handler(self, name, prog, args)
        elif name in DELETE_COMMANDS:
            self.delete()
        elif name in ADMIN_COMMANDS:
            self.admin()
        elif name in SECRET_COMMANDS:
            self.money()
        elif name in SEND_COMMANDS:
            _send(self, name, prog, args)
        elif name in OPEN_COMMANDS:
            pass
        elif name in READ_COMMANDS:
            if name in ("echo", "printf"):
                self.literal = _echo_literal(name, args)
            elif name == "cat" and isinstance(self.stdin, str) and all(a.s == "-" for a in args):
                self.literal = self.stdin  # cat <<EOF | sh: the here-doc is what runs
        else:
            # Any other program (D-2.05-4); a script named by its path is read.
            self.run_rule(prog=prog, args=args)
            if "/" in prog.s:
                self.scan(prog)
            self.backstop(args)
        if name in _LISTERS:
            self.lister = True
        if self.hijack and name not in _BUILTINS and not any(v.strength != "careful" for v in self.out):
            # PATH, LD_PRELOAD and friends: the name no longer says what runs,
            # so Wisp cannot show the run stays inside a free folder.
            self.add("ask", "run", "Run a command", _hscope(_clean(name) or "run", self.text))

    def finish(self):
        ctx = self.ctx
        if not self.lister:
            cands = list(self.reads)
            for a in self.args:
                if id(a) in self.no_read:
                    continue
                s = a.s
                if s.startswith("-"):
                    if "=" in s:
                        cands.append(a.tail(s.index("=") + 1))
                    continue
                if s.startswith("@"):
                    cands.append(a.tail(1))
                elif "=" in s and not s.startswith("/"):
                    cands.append(a.tail(s.index("=") + 1))
                cands.append(a)
            for a in cands:
                s = a.s
                if not s:
                    continue
                if s.startswith("~/"):
                    a = _W(str(HOME) + s[1:], -1 if a.dyn < 0 else a.dyn + len(str(HOME)) - 1, a.dk, a.unres)
                if _reads_secret(ctx, self.cwds, a):
                    self.money("Read passwords or keys")
                    break
        for w, hidden in self.trees:
            if _tree_reads_secret(ctx, self.cwds, w, hidden):
                self.money("Read passwords or keys")
                break
        v = _path_verdict(ctx, self.cwds, self.writes, self.text, self.name or "files")
        if v is not None:
            self.out.append(v)


_SCAN_BYTES = 256 * 1024
# Code that finds the home folder or names a path by itself (D-2.05-4).
_CODE_HOME = re.compile(
    r"expanduser|Path\.home\s*\(|\bhomedir\s*\(|get_home_dir|getpwuid|USERPROFILE|process\.env\.HOME\b"
    r"|(?:getenv|environ(?:\.get)?|ENV|env)\s*[\[(]\s*[\"']HOME[\"']|\$\{?HOME\b|[\"'`]~(?:/|[\"'`])")
_CODE_ABS = re.compile(r"[\"'`](/[^\"'`\s]*)")
_CODE_UP = re.compile(r"[\"'`/](\.\.(?:/[^\"'`\s]*)?)[\"'`]")
_CODE_IMPORT = re.compile(r"^\s*(?:from\s+(\.*[\w.]*)\s+import|import\s+([\w.]+))"
                          r"|(?:require\s*\(|from\s+|import\s*\(?)\s*[\"'](\.{1,2}/[^\"']+)[\"']", re.M)
_USER_DATA = ("/home", "/var/home", "/run/media", "/media", "/mnt", "/srv", "/run/user", "/root")


def _code_reach(ctx: _Ctx, path: str, text: str, cwds):
    """(the always rule a script or the local files it imports hit, whether
    the code reaches outside the free and scratch places)."""
    seen = {path}
    todo = [(path, text)]
    total = 0
    reaches = False
    while todo:
        path, text = todo.pop()
        hit = _code_rules(text)
        if hit:
            return hit, True
        here = os.path.dirname(path) or "/"
        if not reaches:
            reaches = bool(_CODE_HOME.search(text)) or _code_paths_out(ctx, text, [here] + list(cwds))
        for m in _CODE_IMPORT.finditer(text):
            name = m.group(1) or m.group(2) or m.group(3)
            if not name or len(seen) >= 20 or total > 2 * 1024 * 1024:
                continue
            if m.group(3):
                tries = [os.path.normpath(os.path.join(here, name))]
                tries += [tries[0] + ext for ext in (".js", ".mjs", ".cjs", ".ts", "/index.js")]
            else:
                dots = len(name) - len(name.lstrip("."))
                base = here
                for _ in range(max(dots - 1, 0)):
                    base = os.path.dirname(base)
                rel = name.lstrip(".").replace(".", "/")
                if not rel:
                    continue
                tries = [os.path.join(base, rel + ".py"), os.path.join(base, rel, "__init__.py")]
            for t in tries:
                if t in seen or not os.path.isfile(t):
                    continue
                seen.add(t)
                try:
                    with open(t, "rb") as f:
                        data = f.read(_SCAN_BYTES)
                except OSError:
                    break
                total += len(data)
                todo.append((t, data.decode("utf-8", "replace")))
                break
    return None, reaches


def _code_paths_out(ctx: _Ctx, text: str, bases) -> bool:
    for m in itertools.islice(_CODE_ABS.finditer(text), 2000):
        p = m.group(1)
        if len(p) < 2 or p.startswith("//"):
            continue
        place = _write_place(ctx, ["/"], _lit(p))
        if place in (HOME_PLACE, SELF, SECRET, UNKNOWN) or (place == SYSTEM and p.startswith(_USER_DATA)):
            return True
    for m in itertools.islice(_CODE_UP.finditer(text), 500):
        for b in bases:
            if b is None:
                return True
            if _write_place(ctx, [b], _lit(m.group(1))) not in (FREE_PLACE, SCRATCH):
                return True
    return False


# Programs that start the command after their own options (BLD-01).
_WRAPPERS = {
    "chronic": (), "unbuffer": (), "catchsegv": (), "host-spawn": (), "distrobox-host-exec": (),
    "dbus-run-session": ("--config-file", "--dbus-daemon"),
    "xvfb-run": ("-n", "--server-num", "-s", "--server-args", "-f", "--auth-file", "-e", "--error-file", "-p",
                 "--xauth-protocol"),
    "systemd-inhibit": ("--what", "--who", "--why", "--mode"), "firejail": (), "valgrind": (),
    "unshare": ("-S", "--setuid", "-G", "--setgid", "--map-user", "--map-group", "--propagation", "-R", "--root",
                "-w", "--wd", "--kill-child"),
    "nsenter": ("-t", "--target", "-S", "--setuid", "-G", "--setgid", "-r", "--root", "-w", "--wd", "--env"),
    "prlimit": ("-p", "--pid", "-o", "--output"), "cgexec": ("-g",),
    "numactl": ("-N", "--cpunodebind", "-m", "--membind", "-C", "--physcpubind", "-p", "--preferred", "-i",
                "--interleave"),
    "taskset": ("-c", "--cpu-list"), "chrt": ("-T", "-P", "-D", "--sched-runtime", "--sched-period",
                                              "--sched-deadline"),
    "strace": ("-o", "-e", "-p", "-s", "-u", "-a", "-b", "-E", "-I", "-O", "-P", "-S", "-X", "--output",
               "--trace"),
    "ltrace": ("-o", "-e", "-p", "-s", "-u", "-a", "-n", "-l", "-L", "-x", "-F", "--output"),
    "flock": ("-w", "--timeout", "-E", "--conflict-exit-code", "-c", "--command"),
    "script": ("-c", "--command", "-E", "--echo", "-I", "--log-in", "-O", "--log-out", "-B", "--log-io",
               "-T", "--log-timing", "-m", "--logging-format", "-o", "--output-limit"),
    "runuser": ("-u", "-g", "-G", "--user", "--group", "--supp-group", "-s", "--shell", "-c", "--command",
                "-w", "--whitelist-environment"),
    "fakeroot": ("-l", "--lib", "--faked", "-s", "-i"), "perf": (),
}
_PERF_VALUES = ("-o", "-e", "-p", "-t", "-F", "-c", "-C", "-u", "--output", "--event", "--pid", "--tid", "-r",
                "--repeat", "-G", "--cgroup", "-m", "--mmap-pages", "-I")
_TERMINALS = {"gnome-terminal", "kgx", "ptyxis", "konsole", "xterm", "uxterm", "alacritty", "kitty", "foot",
              "wezterm", "tilix", "terminator", "xfce4-terminal", "mate-terminal", "lxterminal", "st", "urxvt",
              "rxvt", "guake", "tilda", "blackbox", "contour"}
# Words that name a program with a rule of its own (the backstop above).
_RISKY_NAMES = DELETE_COMMANDS | ADMIN_COMMANDS | SECRET_COMMANDS | _SHELLS | {
    "mv", "cp", "ln", "dd", "rsync", "tar", "find", "git", "curl", "wget", "hermes", "wisp-workshop",
    "gsettings", "dconf", "gnome-extensions", "systemctl", "kill", "pkill", "killall", "chmod", "chown",
    "truncate", "tee", "eval", "xargs", "env", "nohup", "setsid", "sudo", "podman", "docker", "flatpak"}


def _alt_reading(text: str):
    """The plain reading of a command word built from $IFS or {a,b,c}."""
    alt = re.sub(r"\$\{IFS(?:[^}]*)\}|\$IFS\b", " ", text)
    m = re.match(r"\s*\{([^{}\s]*,[^{}\s]*)\}", alt)
    if m:
        alt = alt[:m.start()] + " ".join(m.group(1).split(",")) + alt[m.end():]
    return alt if alt != text else None


_ESCAPE = re.compile(r"\\(?:x([0-9a-fA-F]{1,2})|u([0-9a-fA-F]{1,4})|U([0-9a-fA-F]{1,8})|0?([0-7]{1,3})|(.))", re.S)
_SIMPLE_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "a": "\a", "b": "\b", "f": "\f", "v": "\v", "e": "\x1b",
                   "\\": "\\", "'": "'", '"': '"'}


def _decode_escapes(text: str) -> str:
    """printf and echo -e escapes (BLD-01: printf '\\x72m -rf src' | sh)."""
    def one(m):
        h, u, U, o, ch = m.groups()
        try:
            if h or u or U:
                return chr(int(h or u or U, 16))
            if o:
                return chr(int(o, 8))
        except (ValueError, OverflowError):
            return ""
        return _SIMPLE_ESCAPES.get(ch, "\\" + ch)
    return _ESCAPE.sub(one, text)


def _script_lang(text: str) -> str:
    first = text.split("\n", 1)[0]
    if first.startswith("#!"):
        parts = first[2:].split()
        prog = os.path.basename(parts[0]) if parts else ""
        if prog == "env":
            rest = [p for p in parts[1:] if not p.startswith("-") and "=" not in p]
            prog = os.path.basename(rest[0]) if rest else ""
        return "shell" if prog in _SHELLS else "code"
    return "shell"  # no #!: the shell runs it


def _echo_literal(name, args):
    if any(a.unres or a.dyn >= 0 for a in args):
        return None
    if name == "echo":
        words = [a.s for a in args]
        escapes = False
        while words and re.fullmatch(r"-[neE]+", words[0]):
            escapes = escapes or "e" in words[0]
            words = words[1:]
        text = " ".join(words)
        return _decode_escapes(text) if escapes else text
    words = [a.s for a in args]
    if words[:1] == ["--"]:
        words = words[1:]
    if not words or words[0].startswith("-"):
        return None
    fmt, rest = words[0], words[1:]
    if not rest:
        return _decode_escapes(fmt.replace("%%", "\x00")).replace("\x00", "%")
    if re.search(r"%(?![sb%])", fmt):
        return None
    out = []
    while True:
        parts = re.split(r"(%[sb%])", fmt)
        for part in parts:
            if part in ("%s", "%b"):
                value = rest.pop(0) if rest else ""
                out.append(_decode_escapes(value) if part == "%b" else value)
            elif part == "%%":
                out.append("%")
            else:
                out.append(_decode_escapes(part))
        if not rest or "%s" not in fmt and "%b" not in fmt:
            break
    return "".join(out)


# --- handlers, one per program family

def _admin_cmd(c, name, prog, args):
    c.admin()


def _wisp_workshop(c, name, prog, args):
    pos = [a for a in args if not a.s.startswith("-")]
    sub = pos[0].s if pos else "status"
    if sub != "status":
        c.me()


def _hermes(c, name, prog, args):
    i = 0
    pos = []
    while i < len(args):
        s = args[i].s
        if s.startswith("-") and s not in ("--version", "-V", "--help", "-h"):
            if "=" not in s and s in _HERMES_VALUE:
                i += 1
            i += 1
            continue
        pos.append(s)
        i += 1
    sub = pos[0] if pos else ""
    sub2 = pos[1] if len(pos) > 1 else ""
    if sub in _HERMES_READ and not any(a.s == "--fix" for a in args):
        return
    if sub == "config" and sub2 in ("get", "show"):
        # BLD-03, SEC-04: --raw (or any prefix of it) prints stored keys
        # unmasked, and a key's own name says it is one.
        if any(len(a.s) >= 3 and "--raw".startswith(a.s) for a in args) or \
                any(_SECRET_KEY.search(k) for k in pos[2:]) or any(a.unres for a in args):
            c.money("Read passwords or keys")
        return
    if (sub == "sessions" and sub2 == "list") or (sub == "plugins" and sub2 == "list") or \
            (sub == "config" and sub2 in ("path", "env-path", "check")):
        return
    c.me()


_SECRET_KEY = re.compile(r"(?:KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL|AUTH)", re.I)


def _wisp_self_tool(c, name, prog, args):
    if name == "wisp-agent-folder":
        pos = [a.s for a in args if not a.s.startswith("-")]
        if not pos or pos[0] in ("help",) or any(a.s in ("-h", "--help") for a in args):
            return  # prints its help
    c.me()


def _wisp_go_back(c, name, prog, args):
    """Settings > Updates' Go back to the previous Wisp (D-1.02-4): what going
    back would forget is a look; going back is a system change (bootc
    rollback through pkexec), like bootc itself."""
    sub = next((a for a in args if not a.s.startswith("-")), None)
    if sub is not None and sub.s == "info" and not sub.unres:
        return
    if sub is None and any(a.s in ("--help", "-h") for a in args):
        return
    c.admin()


def _rpm(c, name, prog, args):
    # rpm macros can run programs: %(...) and %{lua:...}.
    if any("%(" in a.s or "%{lua" in a.s for a in args):
        c.add("ask", "run", "Run a command", f"rpm-{_hash8(c.text)}")
        return
    query = False
    for a in args:
        s = a.s
        if s in ("--query", "--verify", "--checksig", "--eval", "--querytags", "--showrc", "--version", "--help"):
            query = True
        elif s.startswith("-") and not s.startswith("--") and s[1:2] in ("q", "V", "K", "E"):
            query = True  # -qi is query + info, not install
    flags = " ".join(a.s for a in args if a.s.startswith("-"))
    if re.search(r"--(?:install|upgrade|freshen|erase|import|reinstall|delete|setperms|setugids|restore|"
                 r"rebuilddb|initdb|addsign|resign|delsign)", flags) or \
            (not query and re.search(r"(?:^|\s)-[a-zA-Z]*[iUFe]", flags)):
        c.admin()


def _dnf(c, name, prog, args):
    sub, rest, _ = _subcommand(args, ("--setopt", "--repo", "--enablerepo", "--disablerepo", "--releasever",
                                      "--installroot", "-c", "--config", "--repofrompath", "--forcearch",
                                      "-x", "--exclude", "--use-host-config"))
    sub2 = next((a.s for a in rest if not a.s.startswith("-")), "")
    if sub in ("search", "info", "list", "repoquery", "rq", "provides", "repolist", "repoinfo", "check-update",
               "deplist", "help", "--version", "--help", "-h", "advisory", "updateinfo") or \
            (sub == "history" and sub2 in ("", "list", "info")) or (sub == "module" and sub2 in ("list", "info")):
        if sub not in ("advisory", "updateinfo") or sub2 in ("", "list", "info", "summary"):
            return
    c.admin()


def _rpm_ostree(c, name, prog, args):
    sub = next((a.s for a in args if not a.s.startswith("-")), "")
    if sub in ("status", "db") or (not sub and any(a.s in ("--version", "--help", "-h") for a in args)):
        return
    c.admin()


def _systemctl(c, name, prog, args):
    sub, rest, opts = _subcommand(args, ("-M", "-H", "-t", "-p", "-n", "-o", "-s", "--host", "--machine",
                                         "--type", "--state", "--property", "--lines", "--output", "--signal",
                                         "--kill-whom", "--kill-value", "--job-mode", "--root", "--image",
                                         "--preset-mode", "--what", "--timestamp", "--message", "--drop-in",
                                         "--when", "--check-inhibitors", "--boot-loader-entry"))
    user = _has(opts, "--user")
    if sub in ("", "status", "show", "cat", "help", "get-default", "show-environment", "--version", "--help") or \
            sub.startswith(("list-", "is-")):
        return
    if sub in ("set-environment", "unset-environment", "import-environment"):
        c.me()  # SEC-06: the engine would start with this environment
        return
    units = " ".join(a.s for a in rest)
    if sub in ("edit", "revert", "set-property", "link", "mask") and "wisp-" in units:
        c.me()
        return
    if sub in ("stop", "kill", "disable", "freeze", "clean") and ("wisp" in units or "gnome-shell" in units or
                                                                   any(a.unres for a in rest)):
        c.me("Stop Wisp, Will’s engine or your session")  # SEC-V04
        return
    if not user:
        c.admin()
        return
    c.add("ask", "settings", "Change a background service", f"systemctl-{_clean(sub)}")


def _bootc(c, name, prog, args):
    sub = next((a.s for a in args if not a.s.startswith("-")), "")
    if sub == "status" or (not sub and any(a.s in ("--version", "--help", "-h", "-V") for a in args)):
        return  # BLD-V03: a look
    c.admin()


def _loginctl(c, name, prog, args):
    sub, _, _ = _subcommand(args, ("-H", "-M", "-p", "--property", "-n", "--lines", "-o", "--output", "-s",
                                   "--signal", "--kill-whom", "--host", "--machine"))
    if sub in ("", "list-sessions", "show-session", "session-status", "list-users", "show-user", "user-status",
               "list-seats", "show-seat", "seat-status", "--help", "-h", "--version"):
        return
    if sub in ("terminate-session", "kill-session", "terminate-user", "kill-user", "terminate-seat"):
        c.me("Stop Wisp, Will’s engine or your session")  # SEC-V04
        return
    c.add("ask", "settings", "Change a setting", f"loginctl-{_clean(sub)}")


def _flatpak(c, name, prog, args):
    sub, rest, opts = _subcommand(args, ("--installation",))
    system = _has(opts, "--system") or any(a.s == "--system" for a in rest)
    if sub in ("", "list", "info", "search", "remotes", "remote-ls", "remote-info", "history", "ps", "documents",
               "document-info", "--version", "--help", "-h", "--default-arch", "--supported-arches"):
        return
    if sub == "run":
        rpos, ropts = _opts(rest, ("--command", "--branch", "--arch", "--cwd", "--runtime", "--runtime-version",
                                   "--commit", "--runtime-commit", "--app-path", "--usr-path", "--parent-pid",
                                   "--instance-id-fd"), stop=True)
        command = _opt(ropts, "--command")
        cwd = _opt(ropts, "--cwd")
        if cwd is not None:
            c.cwds = [c._dir(cwd)]
        if command is not None and command.s:
            # SEC-V03: a command inside an app goes to the run rules.
            inner = [command] + rpos[1:]
            c.inner(inner)
            c.name = os.path.basename(command.s)
            c.run_rule(prog=command, args=rpos[1:], title="Run a command inside an app")
        return
    if sub in ("install", "uninstall", "remove", "update", "upgrade", "remote-add", "remote-delete",
               "remote-modify", "override", "repair", "mask", "pin", "permission-set", "permission-remove",
               "permission-reset", "document-export", "document-unexport", "remote-delete"):
        if system:
            c.admin("Install or remove an app for every user (admin)")
        else:
            c.add("ask", "install", "Install, update or remove an app", f"flatpak-{_clean(sub)}")
        return
    if sub == "enter":
        c.add("ask", "run", "Run a command inside an app", f"flatpak-enter-{_hash8(c.text)}")
        return
    c.name = f"flatpak-{sub}"
    c.run_rule(args=rest, scope=f"flatpak-{_clean(sub)}")


def _pip(c, name, prog, args, scope_name=None):
    sub, _, _ = _subcommand(args, ("--python", "--log", "--proxy", "--retries", "--timeout", "--exists-action",
                                   "--trusted-host", "--cert", "--client-cert", "--cache-dir", "--src",
                                   "--keyring-provider", "--use-feature", "--use-deprecated"))
    if sub in ("install", "uninstall", "upgrade", "reinstall", "download", "wheel"):
        c.add("ask", "install", "Install, update or remove software", f"{scope_name or name}-{_clean(sub)}")
        return
    if sub in ("list", "show", "freeze", "check", "search", "help", "--version", "-V", "--help", "inspect",
               "debug", "config", "cache", "hash", "index", ""):
        if sub not in ("config", "cache") or not any(a.s in ("set", "unset", "edit", "purge", "remove")
                                                      for a in args):
            return
    c.run_rule(args=args, scope=f"{scope_name or name}-{_clean(sub)}")


_NPM_BUILTIN = {"install", "i", "ci", "add", "remove", "rm", "uninstall", "un", "update", "up", "upgrade", "link",
                "unlink", "init", "create", "publish", "pack", "login", "logout", "config", "set", "get",
                "cache", "audit", "outdated", "list", "ls", "view", "info", "why", "explain", "help", "version",
                "--version", "-v", "dedupe", "prune", "rebuild", "doctor", "whoami", "search", "fund", "ping",
                "owner", "team", "token", "profile", "access", "dist-tag", "deprecate", "star", "stars",
                "docs", "repo", "bugs", "edit", "explore", "query", "shrinkwrap", "pkg", "global", "workspace",
                "workspaces", "dlx", "exec", "x", "run", "run-script", "test", "t", "tst", "start", "stop",
                "restart", "node", "plugin", ""}


def _npm(c, name, sub, rest):
    """npm, pnpm and yarn run the scripts in package.json, and exec runs any
    command (BLD-01, SEC-V01)."""
    pos = [a for a in rest if not a.s.startswith("-")]
    if sub in ("exec", "x", "dlx") or (name == "npm" and sub == "exec"):
        cut = next((k for k, a in enumerate(rest) if a.s == "--"), None)
        words = rest[cut + 1:] if cut is not None else pos
        for k, a in enumerate(rest):
            if a.s in ("-c", "--call") and k + 1 < len(rest):
                c.shell(rest[k + 1].s)
        if words:
            c.inner(words)
        return
    names = []
    if sub in ("run", "run-script", "rs"):
        names = [pos[0].s] if pos else []
    elif sub in ("test", "t", "tst", "start", "stop", "restart"):
        names = [{"t": "test", "tst": "test"}.get(sub, sub)]
    elif sub in ("install", "i", "ci", "add") or (name == "yarn" and sub == ""):
        names = ["preinstall", "install", "postinstall", "prepare"]
    elif name in ("yarn", "pnpm") and sub not in _NPM_BUILTIN:
        names = [sub]
    if not names:
        return
    text = _project_file(c, [_lit("package.json")])
    if not text:
        return
    try:
        scripts = json.loads(text).get("scripts") or {}
    except (ValueError, AttributeError):
        c.add("ask", "run", "Run a script Wisp could not read first", _hscope(name, c.text))
        return
    if not isinstance(scripts, dict):
        return
    for n in names:
        for key in (f"pre{n}", n, f"post{n}"):
            v = scripts.get(key)
            if isinstance(v, str) and v.strip():
                c.always_only(c.shell, v)


def _npx(c, name, prog, args):
    pos, opts = _opts(args, ("-p", "--package", "-c", "--call", "--from", "--with", "--python"), stop=True)
    call = _opt(opts, "-c", "--call")
    if call is not None:
        c.shell(call.s)
    elif pos:
        c.inner(pos)
    c.run_rule(prog=prog, args=args, scope=f"{name}-{_hash8(c.text)}")


def _install_tools(c, name, prog, args):
    if name in ("pip", "pip3"):
        _pip(c, "pip" if name == "pip" else "pip3", prog, args)
        return
    sub, rest, opts = _subcommand(args, ("-C", "--prefix", "--registry", "--cwd", "--dir", "--manifest-path",
                                         "--python", "-p"))
    flags = [a.s for a in args]
    if name in ("npm", "pnpm", "yarn"):
        _npm(c, name, sub, rest)
    if (name in ("pipx", "gem", "brew", "cargo", "go") and sub in ("install", "uninstall", "upgrade",
                                                                    "reinstall", "upgrade-all", "inject")) or \
            (name in ("npm", "pnpm", "yarn") and ("-g" in flags or "--global" in flags or sub == "global")) or \
            (name == "uv" and sub in ("tool", "pip")) or \
            (name in ("distrobox", "toolbox") and sub in ("create", "rm", "remove", "assemble", "upgrade")):
        c.add("ask", "install", "Install, update or remove software", f"{name}-{_clean(sub)}")
        return
    c.run_rule(prog=prog, args=args, scope=f"{name}-{_clean(sub)}" if re.fullmatch(r"[a-z][a-z0-9-]*", sub)
               else None)


_BOX_TOOLS = {"apt", "apt-get", "apt-cache", "dpkg", "pacman", "yay", "paru", "makepkg"}
_APT_LOOK = {"", "search", "show", "list", "policy", "depends", "rdepends", "showsrc", "showpkg", "changelog",
             "madison", "help", "moo", "check", "update", "--version", "-v", "--help", "-h"}
_DPKG_LOOK = {"-l", "--list", "-L", "--listfiles", "-s", "--status", "-S", "--search", "-p", "--print-avail",
              "--get-selections", "-c", "--contents", "-I", "--info", "-f", "--field", "--version", "--help",
              "-?", "--print-architecture", "--print-foreign-architectures", "-C", "--audit", "-W", "--show"}
_PACMAN_LONG = {"sync": "S", "remove": "R", "upgrade": "U", "query": "Q", "database": "D", "files": "F",
                "deptest": "T", "version": "V", "help": "h", "getpkgbuild": "G", "show": "P"}


def _pacman_op(words):
    op, flags = "", ""
    for w in words:
        if w == "--":
            break
        if w.startswith("--"):
            long = w[2:].split("=", 1)[0]
            if long in _PACMAN_LONG and not op:
                op = _PACMAN_LONG[long]
            else:
                flags += {"search": "s", "info": "i", "list": "l", "groups": "g", "print": "p",
                          "sysupgrade": "u", "refresh": "y", "clean": "c"}.get(long, "")
        elif w.startswith("-") and len(w) > 1:
            for ch in w[1:]:
                if ch in "SRUQDFTVGPYWh" and not op:
                    op = ch
                else:
                    flags += ch
    return op, flags


def _wisp_box(c, name, prog, args):
    """apt and pacman through Wisp's Ubuntu and Arch boxes (D-1.05-1, D-1.05-2):
    /usr/libexec/wisp/wisp-box runs them inside a Distrobox container that
    shares the home folder. Looking things up is free; installing, updating
    or removing software asks like any install (it runs the packages'
    scripts, and the box can reach the home folder)."""
    words = [a.s for a in args]
    tool = name
    if name == "wisp-box":
        if not words or words[0] in ("status", "help", "--help", "-h", "sync", "tidy"):
            return  # looks, or only puts the boxes' own launchers back in line
        if words[0] == "sudo" and len(words) > 1:
            words = words[1:]
        tool, words = words[0], words[1:]
        if tool not in _BOX_TOOLS:
            c.run_rule(prog=prog, args=args, scope=f"wisp-box-{_clean(tool)}")
            return
    if tool == "apt-cache":
        return
    if tool in ("apt", "apt-get"):
        sub = ""
        skip = False
        for w in words:
            if skip:
                skip = False
            elif w in ("-o", "-c", "-t", "--option", "--config-file", "--target-release"):
                skip = True
            elif not w.startswith("-"):
                sub = w
                break
        if sub in _APT_LOOK:
            return
        c.add("ask", "install", "Install, update or remove software", f"box-{tool}-{_clean(sub)}")
        return
    if tool == "dpkg":
        if words and all(w.split("=", 1)[0] in _DPKG_LOOK or not w.startswith("-") for w in words) and \
                any(w.split("=", 1)[0] in _DPKG_LOOK for w in words):
            return
        c.add("ask", "install", "Install, update or remove software", "box-dpkg")
        return
    if tool == "makepkg":
        c.add("ask", "install", "Install, update or remove software", "box-makepkg")
        return
    op, flags = _pacman_op(words)
    if op in ("Q", "F", "T", "V", "h") or (op == "S" and any(f in flags for f in "silgp") and "u" not in flags):
        return
    if tool in ("yay", "paru") and op == "P":
        return  # statistics and the like
    what = {"S": "sync", "R": "remove", "U": "upgrade", "D": "database", "G": "getpkgbuild", "Y": "yay",
            "": "sync"}.get(op, _clean(op) or "sync")
    c.add("ask", "install", "Install, update or remove software", f"box-{tool}-{what}")


def _gsettings(c, name, prog, args):
    sub, rest, _ = _subcommand(args, ("--schemadir",))
    if sub not in ("set", "reset", "reset-recursively"):
        return
    schema = rest[0].s.split(":", 1)[0] if rest else ""
    key = rest[1].s if len(rest) > 1 else ""
    if schema == "org.gnome.shell" and (key in _EXT_KEYS or sub == "reset-recursively" or
                                        (rest and len(rest) > 1 and rest[1].unres)):
        c.me("Change which desktop add-ons are on")  # SEC-V04
        return
    if _WISP_SCHEMA.match(schema) or (rest and rest[0].unres):
        c.me()  # BLD-V03: Wisp's own settings, as the workshop blocks them
        return
    c.add("ask", "settings", "Change a setting", f"gsettings-{_clean(sub)}")


_WISP_SCHEMA = re.compile(r"(?:io\.github\.dinovlazar|org\.gnome\.shell\.extensions\.wisp)(?:[.-]|$)")
_WISP_DCONF = re.compile(r"/(?:io/github/dinovlazar|org/gnome/shell/extensions/wisp)")


def _dconf(c, name, prog, args):
    pos, opts = _opts(args, ())
    sub = pos[0].s if pos else ""
    if sub not in ("write", "reset", "load", "compile", "update"):
        return
    target = pos[1] if len(pos) > 1 else None
    shell = "/org/gnome/shell/"
    if target is not None and sub in ("write", "reset", "load"):
        t = target.s
        whole_dir = t.endswith("/") and (sub == "load" or _has(opts, "-f"))
        if target.unres or (whole_dir and shell.startswith(t)) or \
                (t.startswith(shell) and t[len(shell):] in _EXT_KEYS) or (whole_dir and t.startswith(shell) and
                                                                          t == shell):
            c.me("Change which desktop add-ons are on")  # SEC-V04
            return
        if _WISP_DCONF.match(t) or (whole_dir and any(x.startswith(t) for x in ("/io/github/dinovlazar/",
                                                                              "/org/gnome/shell/extensions/wisp"))):
            c.me()  # BLD-V03
            return
    if sub == "compile" and target is not None:
        c.writes.append(target)
    if sub == "update":
        c.admin()
        return
    c.add("ask", "settings", "Change a setting", f"dconf-{_clean(sub)}")


def _gnome_extensions(c, name, prog, args):
    pos, _ = _opts(args, ())
    sub = pos[0].s if pos else ""
    uuids = pos[1:]
    if sub in ("disable", "uninstall", "reset") and any(u.unres or _WISP_EXT.search(u.s) for u in uuids):
        c.me("Turn off Wisp’s own parts")
        return
    if sub in ("enable", "install", "reset"):
        # SEC-V04: an add-on runs inside the Shell, next to the approval popup.
        c.me("Change which desktop add-ons are on")
        return
    if sub in ("disable", "uninstall"):
        c.add("ask", "settings", "Change a setting", f"gnome-extensions-{_clean(sub)}")


def _dbus(c, name, prog, args):
    text = " ".join(a.s for a in args)
    if re.search(r"\b(?:UnsetAndSet|Set|Unset)Environment\b", text) or name == "dbus-update-activation-environment":
        c.me()  # SEC-06
        return
    if re.search(r"\b(?:Disable|Uninstall)Extension\b", text) and (
            _WISP_EXT.search(text) or "wisp-" in text or any(a.unres for a in args)):
        c.me("Turn off Wisp’s own parts")
        return
    c.run_rule(prog=prog, args=args)


def _nmcli(c, name, prog, args):
    pos, opts = _opts(args, ("-f", "-g", "--fields", "--get-values", "-m", "--mode", "-c", "--colors", "-e",
                             "--escape", "-w", "--wait"))
    if _has(opts, "-s", "--show-secrets"):
        c.money("Read passwords or keys")
        return
    if re.search(r"\b(up|down|modify|add|delete|connect|disconnect|radio|on|off|reload|import|clone|edit|"
                 r"set-hostname|reapply|hotspot|rescan)\b", " ".join(a.s for a in pos)):
        c.add("ask", "settings", "Change network settings", "nmcli")


def _datectl(c, name, prog, args):
    sub = next((a.s for a in args if not a.s.startswith("-")), "")
    if sub.startswith("set-"):
        c.admin()


def _crontab(c, name, prog, args):
    flags = [a.s for a in args]
    if flags in (["-l"],) or (flags and flags[0] == "-l"):
        return
    c.add("ask", "settings", "Set up a repeating job", "crontab")


def _xdg_settings(c, name, prog, args):
    sub = next((a.s for a in args if not a.s.startswith("-")), "")
    if sub in ("default", "set", "install", "uninstall"):
        c.add("ask", "settings", "Change a default app", f"{name}-{_clean(sub)}")


def _bluetoothctl(c, name, prog, args):
    if re.search(r"\b(pair|remove|connect|disconnect|trust|untrust|power|block|unblock|discoverable|pairable)\b",
                 " ".join(a.s for a in args)):
        c.add("ask", "settings", "Change Bluetooth settings", "bluetoothctl")


# SEC-V04: the desktop itself, Wisp's own programs and Will's engine.
_WISP_PROCS = re.compile(r"gnome-shell|gnome-session|Xwayland|wisp|hermes|gateway", re.I)


def _kill(c, name, prog, args):
    pos, opts = _opts(args, ("-s", "--signal", "-n", "-u", "-U", "--uid", "--euid", "--user", "-g", "-G", "-P",
                             "-t", "--terminal", "--ns", "--nslist", "-o", "--older-than", "-y", "--younger-than"))
    if _WISP_PROCS.search(c.text) or any(a.s in ("-1", "0") for a in pos) or \
            _has(opts, "-u", "-U", "--uid", "--euid", "--user") or (name == "killall" and not pos):
        c.me("Stop Wisp, Will’s engine or your session")
        return
    c.add("careful", "run", "Stop or change a running program", name)


def _end_session(c, name, prog, args):
    if any(a.s in ("--help", "-h") for a in args):
        return
    c.me("Stop Wisp, Will’s engine or your session")


def _secret_cmd(c, name, prog, args):
    c.money()


def _mktemp(c, name, prog, args):
    words = [a.s for a in args]
    if any(a.unres or a.dyn >= 0 for a in args):
        c.writes.append(_W(_SUB, 0, "u", True))
        return
    c.writes.append(_lit(_mktemp_dir(words, c.state.env).rstrip("/") + "/x"))


def _make(c, name, prog, args):
    """make -C DIR and friends run in DIR, so the run rule looks there."""
    makefiles, goals, cmdvars, evals = [], [], {}, []
    unsure = False
    k = 0
    while k < len(args):
        a = args[k]
        s = a.s
        nxt = args[k + 1] if k + 1 < len(args) else None
        if s in ("-C", "--directory") and nxt is not None:
            c.cwds = [c._dir(nxt)]
            k += 2
            continue
        if s in ("-f", "--file", "--makefile") and nxt is not None:
            makefiles.append(nxt)
            k += 2
            continue
        if s in ("-E", "--eval") and nxt is not None:
            evals.append(nxt.s)
            k += 2
            continue
        if s in _MAKE_VALUE_OPTS and nxt is not None:
            k += 2
            continue
        if s in ("-j", "--jobs", "-l", "--load-average", "--max-load") and nxt is not None and \
                re.fullmatch(r"[0-9.]+", nxt.s):
            k += 2
            continue
        if s.startswith("--directory="):
            c.cwds = [c._dir(a.tail(len("--directory=")))]
        elif s.startswith("-C") and len(s) > 2:
            c.cwds = [c._dir(a.tail(2))]
        elif s.startswith(("--file=", "--makefile=")):
            makefiles.append(a.tail(s.index("=") + 1))
        elif s.startswith("-f") and len(s) > 2:
            makefiles.append(a.tail(2))
        elif s.startswith("--eval="):
            evals.append(s.split("=", 1)[1])
        elif not s.startswith("-"):
            m = _MAKE_VAR_ARG.match(s)
            if m:
                cmdvars[m.group(1)] = None if (a.unres or a.dyn >= 0) else m.group(2)
            elif a.unres or a.dyn >= 0 or "make-var" in s:
                unsure = True  # a goal Wisp cannot work out
            else:
                goals.append(s)
        k += 1
    # A makefile named with -f is a script: outside the free folders it asks.
    c.run_rule(prog=prog, script=makefiles[-1] if makefiles else None, args=args)
    if "/" in prog.s:
        c.scan(prog)
    if name in ("make", "gmake"):
        # SEC-V01: the recipes are shell commands; their always-ask verdicts
        # count. A Makefile this command writes first, or one Wisp cannot
        # read, asks. --eval text is read before the makefiles.
        texts = list(evals)
        for mf in makefiles or [None]:
            if mf is None:
                text = _project_file(c, [_lit("GNUmakefile"), _lit("makefile"), _lit("Makefile")])
            elif mf.s in ("-", "/dev/stdin"):
                text = c.stdin if isinstance(c.stdin, str) else None
                if text is None:
                    c.add("ask", "run", "Run a script Wisp could not read first", _hscope(c.name, c.text))
            else:
                text = _project_file(c, [mf])
            if text is not None:
                texts.append(text)
        if texts:
            _make_recipes(c, "\n".join(texts), goals, cmdvars, unsure)


def _project_file(c, words):
    """The text of the first of these files that is there; None if none is.
    A file Wisp cannot read asks."""
    for w in words:
        for cand in _cands(c.cwds, w):
            if cand is None or w.unres or w.dyn >= 0:
                c.add("ask", "run", "Run a script Wisp could not read first", _hscope(c.name, c.text))
                return None
            key = _norm(cand)
            if key in c.ctx.written or "" in c.ctx.written:
                body = c.ctx.written.get(key)
                if body is None:
                    c.add("ask", "run", "Run a script Wisp could not read first", _hscope(c.name, c.text))
                return body
            if os.path.exists(cand):
                try:
                    with open(cand, encoding="utf-8", errors="replace") as f:
                        return f.read(_SCAN_BYTES)
                except OSError:
                    c.add("ask", "run", "Run a script Wisp could not read first", _hscope(c.name, c.text))
                    return None
    return None


def _make_recipes(c, text: str, goals=(), cmdvars=None, unsure=False):
    """SEC-V01: only the recipes of the goals and what they need run, and the
    $(shell ...) parts run while make reads the file: their always-ask
    steps count. A recipe Wisp cannot rule out (its target or a needed name
    Wisp cannot work out) asks instead, so `make` in a project with a
    deleting `clean:` rule stays free."""
    mk = _Makefile(c, text, cmdvars or {})
    run, maybe = mk.plan(list(goals), unsure)
    run, maybe = "\n".join(run), "\n".join(maybe)
    cut = mk.cut
    walk = []
    for text in (run, maybe):
        if len(text) > _WALK_BYTES:
            text, cut = text[:text.rfind("\n", 0, _WALK_BYTES) + 1], True
        walk.append(text)
    ctx = c.ctx
    saved = ctx.truncated
    ctx.truncated = False
    ctx.recipes += 1
    try:
        if walk[0]:
            c.always_only(c.shell, walk[0], c.cwds)
        before = len(c.out)
        if walk[1]:
            c.always_only(c.shell, walk[1], c.cwds)
    finally:
        ctx.recipes -= 1
        cut = cut or ctx.truncated
        ctx.truncated = saved
    if len(c.out) > before or cut:
        # Too long to follow, or a step Wisp cannot rule out: it asks.
        del c.out[before:]
        c.add("ask", "run", "Run a build step Wisp could not check", _hscope(c.name, c.text))
    if cut:
        # Past the walk limit the code rules still read every recipe that
        # runs, as they do for a long script (D-2.05-4).
        hit = _code_rules(run)
        if hit:
            category, title, lines = hit
            c.out.append(Verdict("always", category, title, c.text, focus=lines))


_MAKE_VALUE_OPTS = frozenset({"-I", "--include-dir", "-o", "--old-file", "--assume-old", "-W", "--what-if",
                              "--new-file", "--assume-new"})
_MAKE_VAR_ARG = re.compile(r"([A-Za-z_.][A-Za-z0-9_.-]*)\s*(?::{1,3}|\+|\?|!)?=(.*)", re.S)
_MAKE_SPECIAL = frozenset({".PHONY", ".SUFFIXES", ".DEFAULT", ".PRECIOUS", ".INTERMEDIATE", ".NOTINTERMEDIATE",
                           ".SECONDARY", ".SECONDEXPANSION", ".DELETE_ON_ERROR", ".IGNORE",
                           ".LOW_RESOLUTION_TIME", ".SILENT", ".EXPORT_ALL_VARIABLES", ".NOTPARALLEL",
                           ".ONESHELL", ".POSIX", ".WAIT", ".EXTRA_PREREQS"})
# make's own suffixes: a rule named like .c.o or .c is an old pattern rule.
_MAKE_SUFFIXES = frozenset(".out .a .ln .o .c .cc .C .cpp .p .f .F .m .r .y .l .ym .yl .s .S .mod .sym .def .h "
                           ".info .dvi .tex .texinfo .texi .txinfo .w .ch .web .sh .elc .el".split())
_MAKE_DEFAULTS = {"MAKE": "make", "RM": "rm -f", "CC": "cc", "CXX": "g++", "AR": "ar", "SHELL": "/bin/sh"}
# The functions Wisp works out; make's others leave a part unknown.
_MAKE_KNOWN = frozenset({"wildcard", "patsubst", "subst", "strip", "findstring", "filter", "filter-out", "sort",
                         "word", "wordlist", "words", "firstword", "lastword", "dir", "notdir", "suffix",
                         "basename", "addsuffix", "addprefix", "join", "foreach", "abspath", "realpath"})
_MAKE_FUNCS = _MAKE_KNOWN | {"shell", "eval", "call", "value", "origin", "flavor", "if", "or", "and", "info",
                             "warning", "error", "file", "guile", "let", "intcmp"}
_MAKE_DIRECTIVE = re.compile(r"(?:(?:export|override|private|unexport)\s+)*"
                             r"(ifeq|ifneq|ifdef|ifndef|else|endif|define|endef|include|-include|sinclude"
                             r"|vpath|undefine|export|unexport)(?:\s|$)")
# For one makefile: the characters Wisp expands and the references it
# follows, so the approval hook stays fast. Past them, a part is unknown.
_MAKE_BUDGET = 1 << 20
_MAKE_CALLS = 50000
_MAKE_LINES = 30000


def _make_split(text: str, seps: str):
    """Where the first of ``seps`` is outside $( ) and ${ }, or -1."""
    depth, i, n = 0, 0, len(text)
    while i < n:
        ch = text[i]
        if ch == "$" and i + 1 < n and text[i + 1] in "({":
            depth += 1
            i += 2
            continue
        if depth:
            if ch in ")}":
                depth -= 1
        elif ch in seps:
            return i
        i += 1
    return -1


def _make_args(text: str) -> list:
    """A function's arguments: split at commas outside parentheses."""
    out, depth, start = [], 0, 0
    for i, ch in enumerate(text):
        if ch in "({":
            depth += 1
        elif ch in ")}":
            depth -= 1
        elif ch == "," and depth == 0:
            out.append(text[start:i])
            start = i + 1
    out.append(text[start:])
    return out


def _make_pattern(pattern: str, word: str):
    """The stem when ``word`` matches a make pattern with one %, else None."""
    head, _, tail = pattern.partition("%")
    if len(word) >= len(head) + len(tail) and word.startswith(head) and word.endswith(tail):
        return word[len(head):len(word) - len(tail)]
    return None


class _Makefile:
    """What a makefile says, as far as Wisp can tell without running make."""

    def __init__(self, c, text: str, cmdvars: dict):
        self.c = c
        self.cmdvars = cmdvars
        self.vars = {}  # name -> raw value
        self.rules = []  # {"targets": [names] or None, "prereqs": raw, "static": (pat, raw) or None, "recipe": []}
        self.shells = []  # $(shell ...) and != commands: they run while make reads the file
        self.loose = []  # recipe lines with no rule Wisp could find
        self.includes = []  # included files: make also builds them
        self.defined = []  # recipe-like lines in define blocks, for $(eval) Wisp could not follow
        self.unsure = False
        self.budget = _MAKE_BUDGET
        self.calls = _MAKE_CALLS
        self.lines_left = _MAKE_LINES
        self.read = 0
        self.cut = False  # recipes past the limit, not checked
        self._parse(text, 0)

    # --- reading

    def _lines(self, text: str):
        raws = text.split("\n")
        if len(raws) > self.lines_left:
            raws, self.unsure = raws[:max(self.lines_left, 0)], True
        self.lines_left -= len(raws)
        out, cur = [], None
        for raw in raws:
            raw = raw.rstrip("\r")
            if cur is not None:
                cur = cur[:-1] + " " + (raw[1:] if raw.startswith("\t") else raw).lstrip()
            else:
                cur = raw
            if cur.endswith("\\") and not cur.endswith("\\\\"):
                continue
            out.append(cur)
            cur = None
        if cur is not None:
            out.append(cur[:-1])
        return out

    def _parse(self, text: str, depth: int):
        rule = None
        define = None
        for line in self._lines(text):
            if define is not None:
                if re.match(r"\s*endef\b", line):
                    self.vars[define[0]] = "\n".join(define[1])
                    define = None
                else:
                    define[1].append(line)
                    if line.startswith("\t"):
                        self.defined.append(line[1:])
                continue
            if line.startswith("\t"):
                (rule["recipe"] if rule is not None else self.loose).append(line[1:])
                continue
            hash_at = re.search(r"(?<!\\)#", line)
            line = (line[:hash_at.start()] if hash_at else line).strip()
            if not line:
                continue
            m = re.fullmatch(r"\$([({])eval[ \t].*", line)
            inner = self._balanced(line, 1) if m else None
            if inner is not None and len(inner) == len(line) - 3 and depth < 3:
                # $(eval TEXT): make reads TEXT as more makefile.
                text, ok = self.expand(inner[len("eval"):].strip(), mode="words")
                if ok:
                    self._parse(text, depth + 1)
                else:
                    self.unsure = True
                rule = None
                continue
            if re.search(r"\$[({]eval\b", line):
                self.unsure = True
            for m in re.finditer(r"\$([({])shell[ \t]", line):
                inner = self._balanced(line, m.start() + 1)
                if inner is not None:
                    self.shells.append(self.expand(inner[len("shell"):].strip(), mode="recipe")[0])
            d = _MAKE_DIRECTIVE.match(line)
            if d:
                kind = d.group(1)
                if kind in ("ifeq", "ifneq", "ifdef", "ifndef", "else", "endif"):
                    continue
                if kind == "define":
                    name = line[d.end():].strip().split()
                    define = (name[0] if name else "", [])
                    rule = None
                    continue
                if kind in ("include", "-include", "sinclude"):
                    self._include(line[d.end():], depth)
                rule = None
                if kind not in ("export", "unexport") or "=" not in line:
                    continue
            at = _make_split(line, ":=")
            if at < 0:
                rule = None  # a function call or a stray word
                continue
            if line[at] == "=" or re.match(r":{1,3}=", line[at:]):
                self._assign(line, at)
                rule = None
                continue
            rule = self._rule(line, at)

    def _balanced(self, text: str, at: int):
        """The text inside the brackets that open at ``at``."""
        open_, close = text[at], ")" if text[at] == "(" else "}"
        depth = 0
        for i in range(at, len(text)):
            if text[i] == open_:
                depth += 1
            elif text[i] == close:
                depth -= 1
                if depth == 0:
                    return text[at + 1:i]
        return None

    def _assign(self, line: str, at: int):
        if line[at] == ":":
            op = re.match(r":{1,3}=", line[at:]).group()
            name, value = line[:at], line[at + len(op):]
        else:
            op = "="
            name, value = line[:at], line[at + 1:]
            if name.endswith(("+", "?", "!")):
                op, name = name[-1] + "=", name[:-1]
        words = name.split()
        while words and words[0] in ("export", "override", "private"):
            words = words[1:]
        value = value.strip()
        if op == "!=":
            self.shells.append(self.expand(value, mode="recipe")[0])
        if len(words) != 1:
            return
        name, ok = self.expand(words[0], mode="words")
        if not ok:
            self.unsure = True  # a name Wisp cannot work out may be any name
            return
        name = name.strip()
        if op == "!=":
            self.vars[name] = None
        elif op == "?=":
            self.vars.setdefault(name, value)
        elif op == "+=":
            old = self.vars.get(name, "")
            self.vars[name] = None if old is None else (old + " " + value).strip()
        elif op in (":=", "::="):
            text, ok = self.expand(value, mode="words")
            # Worked out now, as make does; when Wisp cannot, read it later.
            self.vars[name] = text.replace("$", "$$") if ok else value
        else:
            self.vars[name] = value

    def _rule(self, line: str, at: int):
        targets_raw = line[:at]
        rest = line[at + 1:]
        if rest.startswith(":"):
            rest = rest[1:]  # a double-colon rule
        semi = _make_split(rest, ";")
        recipe = []
        if semi >= 0:
            recipe.append(rest[semi + 1:])
            rest = rest[:semi]
        static = None
        more = _make_split(rest, ":=")
        if more >= 0:
            if rest[more] == "=" or re.match(r":{1,3}=", rest[more:]):
                return None  # a variable for this target only
            static = (rest[:more].strip(), rest[more + 1:])
            rest = ""
        text, ok = self.expand(targets_raw, mode="words")
        rule = {"targets": text.split() if ok else None, "prereqs": rest, "static": static, "recipe": recipe}
        self.rules.append(rule)
        return rule

    def _include(self, words: str, depth: int):
        text, ok = self.expand(words, mode="words")
        if not ok:
            self.unsure = True
            return
        names = []
        cwd = self.c.cwds[0] if len(self.c.cwds) == 1 else None
        for name in text.split():
            if any(ch in name for ch in "*?[") and cwd is not None and _SUB not in cwd:
                base = name if name.startswith("/") else os.path.join(cwd, name)
                names.extend(itertools.islice(glob.iglob(base), 16))
            else:
                names.append(name)
        for name in names:
            self.includes.append(name)
            if depth >= 3 or self.read >= 16:
                self.unsure = True
                continue
            self.read += 1
            body = _project_file(self.c, [_lit(name)])
            if body is not None:
                self._parse(body, depth + 1)

    # --- expanding $( )

    def lookup(self, name: str):
        if name in self.cmdvars:
            return self.cmdvars[name]
        if name in self.vars:
            return self.vars[name]
        env = self.c.state.env
        if name in env:
            value = env[name]
            return value.replace("$", "$$") if isinstance(value, str) else None
        return _MAKE_DEFAULTS.get(name)

    def expand(self, text: str, mode: str = "words", depth: int = 0):
        """(text, whether every part was known). Unknown parts: their own text
        in "words" mode (so a name in them still counts), "make-var" in
        "recipe" mode."""
        out, ok, i, n = [], True, 0, len(text)
        while i < n:
            j = text.find("$", i)
            if j < 0 or j + 1 >= n:
                out.append(text[i:])
                break
            out.append(text[i:j])
            ch = text[j + 1]
            if ch == "$":
                out.append("$")
                i = j + 2
                continue
            if ch in "({":
                inner = self._balanced(text, j + 1)
                if inner is None:
                    return "".join(out) + text[j:], False
                i = j + 2 + len(inner) + 1
            else:
                inner = ch
                i = j + 2
            value, vok = self.ref(inner, mode, depth + 1)
            if not vok:
                ok = False
            self.budget -= len(value)
            if self.budget < 0:
                # Past the limit: the rest of the text is kept, only its
                # references stay unknown.
                value, ok = ("make-var" if mode == "recipe" else " "), False
            out.append(value)
        return "".join(out), ok

    def _unknown(self, inner: str, mode: str, depth: int):
        if mode == "recipe":
            return "make-var", False
        text, _ = self.expand(inner, mode, depth)
        return " " + text + " ", False

    def ref(self, inner: str, mode: str, depth: int):
        self.calls -= 1
        if depth > 16 or self.budget < 0 or self.calls < 0:
            return ("make-var" if mode == "recipe" else ""), False
        m = re.match(r"([a-z-]+)[ \t]", inner)
        if m and m.group(1) in _MAKE_FUNCS:
            return self.call(m.group(1), inner[m.end():], mode, depth)
        colon = _make_split(inner, ":")
        sub = None
        name_part = inner
        if colon >= 0 and "=" in inner[colon:]:
            name_part = inner[:colon]
            sub = inner[colon + 1:].split("=", 1)
        name, nok = self.expand(name_part, mode, depth)
        if not nok or len(inner) == 1 and inner in "@<^?*%+|":
            return self._unknown(inner, mode, depth)
        value = self.lookup(name.strip())
        if value is None:
            return self._unknown(inner, mode, depth)
        text, ok = self.expand(value, mode, depth)
        if sub is not None:
            a, b = sub
            if "%" not in a:
                a, b = "%" + a, "%" + b
            text = " ".join(self._patsubst(a, b, w) for w in text.split())
        return text, ok

    @staticmethod
    def _patsubst(pattern: str, replacement: str, word: str) -> str:
        stem = _make_pattern(pattern, word) if "%" in pattern else (word if word == pattern else None)
        if stem is None:
            return word
        return replacement.replace("%", stem, 1) if "%" in pattern else replacement

    def call(self, fn: str, rest: str, mode: str, depth: int):
        if fn == "shell":
            self.shells.append(self.expand(rest, "recipe", depth)[0])
        if fn not in _MAKE_KNOWN:
            return self._unknown(fn + " " + rest, mode, depth)
        raw = _make_args(rest)
        if fn == "foreach":
            if len(raw) < 3:
                return "", True
            var, vok = self.expand(raw[0], mode, depth)
            items, iok = self.expand(raw[1], mode, depth)
            if not (vok and iok):
                return self._unknown(fn + " " + rest, mode, depth)
            var, saved = var.strip(), self.vars.get(var.strip(), _MISSING)
            out, ok = [], True
            for item in items.split()[:500]:
                self.vars[var] = item.replace("$", "$$")
                text, tok = self.expand(",".join(raw[2:]), mode, depth)
                out.append(text)
                ok = ok and tok
            if saved is _MISSING:
                self.vars.pop(var, None)
            else:
                self.vars[var] = saved
            return " ".join(out), ok
        args, ok = [], True
        for r in raw:
            text, aok = self.expand(r, mode, depth)
            args.append(text)
            ok = ok and aok
        if not ok:
            return " ".join(args), False
        words = args[-1].split()
        if fn == "wildcard":
            cwd = self.c.cwds[0] if len(self.c.cwds) == 1 else None
            if cwd is None or _SUB in cwd:
                return " ".join(args), False
            found = []
            for pattern in args[0].split():
                base = pattern if pattern.startswith("/") else os.path.join(cwd, pattern)
                for hit in itertools.islice(glob.iglob(base), 500):
                    found.append(hit if pattern.startswith("/") else os.path.relpath(hit, cwd))
            return " ".join(found), True
        if fn == "patsubst" and len(args) >= 3:
            return " ".join(self._patsubst(args[0].strip(), args[1].strip(), w) for w in words), True
        if fn == "subst" and len(args) >= 3:
            return args[2].replace(args[0], args[1]) if args[0] else args[2], True
        if fn == "strip":
            return " ".join(args[0].split()), True
        if fn == "findstring" and len(args) >= 2:
            return (args[0] if args[0] in args[1] else ""), True
        if fn in ("filter", "filter-out") and len(args) >= 2:
            pats = args[0].split()
            keep = [w for w in words if any(_make_pattern(p, w) is not None if "%" in p else w == p for p in pats)]
            return " ".join(keep if fn == "filter" else [w for w in words if w not in keep]), True
        if fn == "sort":
            return " ".join(sorted(set(words))), True
        if fn == "word" and len(args) >= 2:
            k = int(args[0]) if args[0].strip().isdigit() else 0
            return (words[k - 1] if 0 < k <= len(words) else ""), True
        if fn == "wordlist" and len(args) >= 3:
            a = int(args[0]) if args[0].strip().isdigit() else 1
            b = int(args[1]) if args[1].strip().isdigit() else 0
            return " ".join(words[max(a, 1) - 1:b]), True
        if fn == "words":
            return str(len(words)), True
        if fn == "firstword":
            return (words[0] if words else ""), True
        if fn == "lastword":
            return (words[-1] if words else ""), True
        if fn == "dir":
            return " ".join((w[:w.rfind("/") + 1] if "/" in w else "./") for w in words), True
        if fn == "notdir":
            return " ".join(w.rsplit("/", 1)[-1] for w in words), True
        if fn in ("suffix", "basename"):
            out = []
            for w in words:
                dot = w.rfind(".")
                has = dot > w.rfind("/")
                out.append((w[dot:] if has else "") if fn == "suffix" else (w[:dot] if has else w))
            return " ".join(x for x in out if x), True
        if fn in ("addsuffix", "addprefix") and len(args) >= 2:
            fix = args[0].strip()
            return " ".join((w + fix) if fn == "addsuffix" else (fix + w) for w in words), True
        if fn == "join" and len(args) >= 2:
            a, b = args[0].split(), args[1].split()
            return " ".join(x + y for x, y in itertools.zip_longest(a, b, fillvalue="")), True
        return " ".join(words), True  # abspath, realpath: the same names

    # --- what runs

    def _default_goal(self):
        value = self.lookup(".DEFAULT_GOAL")
        if value:
            text, ok = self.expand(value)
            return text.split()[:1] if ok else None
        for rule in self.rules:
            if rule["targets"] is None:
                return None  # the first target may be any name
            for t in rule["targets"]:
                if "%" in t or (t.startswith(".") and "/" not in t):
                    continue
                return [t]
        return []

    def _pattern(self, rule, name: str):
        """The stem when this pattern or suffix rule makes ``name``, else None."""
        targets = rule["targets"]
        if not targets:
            return None
        for t in targets:
            if "%" in t:
                stem = _make_pattern(t, name)
                if stem is not None and stem:
                    return stem
            elif re.fullmatch(r"\.[^./%\s]+(\.[^./%\s]+)?", t) and not rule["prereqs"].strip() and \
                    all("." + x in _MAKE_SUFFIXES for x in t[1:].split(".")):
                # An old suffix rule: .c.o is %.o: %.c and .c is %: %.c.
                parts = t[1:].split(".")
                out = "." + parts[1] if len(parts) > 1 else ""
                stem = _make_pattern("%" + out, name)
                if stem:
                    rule["suffix_in"] = "." + parts[0]
                    return stem
        return None

    def plan(self, goals: list, unsure: bool):
        """(recipe lines that run, recipe lines Wisp cannot rule out)."""
        unsure = unsure or self.unsure
        if not goals:
            goals = self._default_goal()
            if goals is None:
                unsure, goals = True, []
        explicit, patterns = {}, []
        for idx, rule in enumerate(self.rules):
            for t in rule["targets"] or ():
                if "%" in t or (t.startswith(".") and "/" not in t and t not in _MAKE_SPECIAL):
                    if not patterns or patterns[-1] != idx:
                        patterns.append(idx)
                if "%" not in t:
                    explicit.setdefault(t, []).append(idx)
        if len(patterns) > 300:
            patterns, unsure = patterns[:300], True  # speed: past this, Wisp cannot rule recipes out
        todo = [(g, 0) for g in goals + self.includes]
        seen, reached, steps = set(), set(), 0
        no_rule = False
        while todo:
            # ``deep``: how many pattern rules made this name; pattern rules
            # can make names without end (a.c, a.c.c, ...).
            name, deep = todo.pop()
            if name in seen:
                continue
            seen.add(name)
            steps += 1
            if steps > 20000:
                unsure = True
                break
            found = [(i, None) for i in explicit.get(name, ())]
            for i in patterns if deep < 8 else ():
                if name not in self.rules[i]["targets"]:
                    stem = self._pattern(self.rules[i], name)
                    if stem is not None:
                        found.append((i, stem))
            if not found:
                no_rule = True
            for idx, stem in found:
                rule = self.rules[idx]
                reached.add(idx)
                if rule["static"] is not None:
                    pat, raw = rule["static"]
                    stem = _make_pattern(pat, name) if "%" in pat else None
                    raw = " ".join(w.replace("%", stem) for w in raw.split()) if stem is not None else ""
                elif stem is not None:
                    raw = " ".join(w.replace("%", stem) for w in rule["prereqs"].split())
                    if rule.get("suffix_in"):
                        raw += " " + stem + rule["suffix_in"]
                else:
                    raw = rule["prereqs"]
                text, ok = self.expand(raw)
                if not ok:
                    unsure = True
                    # A name Wisp cannot work out: any target it spells out
                    # still counts as needed.
                    for t in explicit:
                        if t in text and re.search(r"(?<![\w./-])" + re.escape(t) + r"(?![\w./-])", text):
                            todo.append((t, deep))
                step = deep + (stem is not None)
                for w in text.split():
                    if w != "|":
                        todo.append((w, step))
        run, maybe = [], []
        if no_rule:
            reached.update(i for i, r in enumerate(self.rules) if ".DEFAULT" in (r["targets"] or ()))
        sure = [r for i, r in enumerate(self.rules) if i in reached]
        unsure_rules = [r for i, r in enumerate(self.rules) if i not in reached and (r["targets"] is None or unsure)]
        loose = self.loose + (self.defined if unsure else [])
        # The recipes that run first, then the ones Wisp cannot rule out.
        for dest, lines in ((run, [line for r in sure for line in r["recipe"]]),
                            (maybe, loose + [line for r in unsure_rules for line in r["recipe"]])):
            for line in lines:
                if len(run) + len(maybe) >= _MAKE_LINES:
                    self.cut = True  # too long to check
                    break
                n0 = len(self.shells)
                body = self.expand(line.lstrip("@-+ \t"), mode="recipe")[0]
                # $(shell ...) in a recipe runs with it.
                dest.extend(self.shells[n0:])
                del self.shells[n0:]
                if body.strip():
                    dest.append(body)
        run = list(dict.fromkeys(self.shells + run))
        return run, maybe


def _ssh_keygen(c, name, prog, args):
    """Showing a key's fingerprint is a look; anything else makes or changes
    keys. Reading a private key is still caught by the read rule."""
    letters = set()
    for a in args:
        if a.s.startswith("-") and not a.s.startswith("--"):
            letters |= set(a.s[1:])
    if letters & set("lFBL") and letters <= set("lFBLvEfq"):
        return
    c.money()


def _gpg(c, name, prog, args):
    flags = " ".join(a.s for a in args)
    if re.search(r"--export-secret|--decrypt|-d\b|--delete-secret|--gen-key|--full-gen|--quick-gen|--edit-key|"
                 r"--passwd|--import|--delete-key|--sign|-s\b|--clearsign|--detach-sign", flags):
        c.money()
        return
    c.run_rule(prog=prog, args=args)


def _gh(c, name, prog, args):
    sub, rest, opts = _subcommand(args, ("-R", "--repo", "--hostname"))
    sub2 = next((a.s for a in rest if not a.s.startswith("-")), "")
    flags = " ".join(a.s for a in args)
    if sub == "auth" and (sub2 == "token" or re.search(r"(^|\s)(-t|--show-token)\b", flags)):
        c.money()
        return
    if sub == "api":
        if re.search(r"(^|\s)(-f|-F|--field|--raw-field|--input)(\s|=|$)|(^|\s)(-X|--method)[\s=]*"
                     r"(POST|PUT|PATCH|DELETE)", flags, re.I):
            c.add("ask", "send", "Post something on GitHub", "gh-api")
        return
    if sub in ("secret", "variable", "workflow") or (sub == "pr" and sub2 == "review") or \
            (sub == "repo" and sub2 not in ("view", "list", "clone", "")) or \
            re.search(r"\b(create|merge|close|comment|edit|delete|release|upload|reopen|lock|transfer|archive|"
                      r"rename|fork|sync|set|enable|disable|run|cancel|rerun)\b", " ".join(a.s for a in rest)):
        c.add("ask", "send", "Post something on GitHub", f"gh-{_clean(sub)}")
        return
    if sub in ("auth", "config", "extension", "alias", "ssh-key", "gpg-key"):
        c.add("ask", "settings", "Change a setting", f"gh-{_clean(sub)}")


_GIT_GLOBAL = ("-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env",
               "--super-prefix", "--list-cmds", "--attr-source")
_GIT_RISKY_KEYS = re.compile(r"^(?:core\.(?:pager|editor|sshcommand|hookspath|fsmonitor|gitproxy|askpass|"
                             r"worktree)|alias\..*|credential\..*|diff\..*\.(?:textconv|command)|diff\.external|"
                             r"filter\..*|include\..*|includeif\..*|merge\..*\.driver|sequence\.editor|"
                             r"gpg\.program|ssh\.variant|uploadpack\..*|receivepack\..*|remote\..*\.(?:uploadpack|"
                             r"receivepack|proxy)|http\..*proxy|protocol\..*)$", re.I)


def _git(c, name, prog, args):
    i = 0
    unsafe = False
    risky = False
    while i < len(args):
        s = args[i].s
        if not s.startswith("-"):
            break
        key = s.split("=", 1)[0]
        if key in ("-C",) and i + 1 < len(args):
            c.cwds = [c._dir(args[i + 1])]
            i += 2
            continue
        if key in ("-c", "--exec-path", "--config-env"):
            unsafe = True
            value = s.split("=", 1)[1] if key == "--config-env" and "=" in s else \
                (args[i + 1].s if i + 1 < len(args) else "")
            # core.pager, alias.* and the like name a program git will run.
            risky = risky or key == "--exec-path" or bool(_GIT_RISKY_KEYS.match(value.split("=", 1)[0]))
            if key == "-c" and "=" in value and _GIT_RISKY_KEYS.match(value.split("=", 1)[0]):
                _git_value(c, value.split("=", 1)[1])
        if key == "--output" and "=" in s:
            c.writes.append(args[i].tail(len("--output=")))
        if key in _GIT_GLOBAL and "=" not in s and key not in ("--exec-path", "--list-cmds") and i + 1 < len(args):
            i += 2
            continue
        i += 1
    rest = args[i:]
    sub = rest[0].s if rest else ""
    sargs = rest[1:]
    flags = [a.s for a in sargs]
    joined = " ".join(flags)
    repo = _git_repo(c)
    if repo is not None and sub not in ("init", "clone", "--version", "version", "help"):
        # SEC-V01: a repo's own config and hooks run programs; Will may have
        # written them in a free folder (D-2.05-4).
        values = _git_config_risks(c, repo)
        if values:
            risky = True
            for v in values:
                _git_value(c, v)
        if sub not in GIT_READ or sub == "reflog":
            _git_hooks(c, repo)
    if risky:
        c.add("ask", "run", "Run a command", f"git-{_hash8(c.text)}")
    # BLD-01: subcommands that run a command line of their own.
    for k, a in enumerate(sargs):
        if sub == "rebase" and (a.s in ("-x", "--exec") and k + 1 < len(sargs)):
            c.shell(sargs[k + 1].s)
        elif sub == "rebase" and a.s.startswith("--exec="):
            c.shell(a.s.split("=", 1)[1])
        elif sub == "filter-branch" and a.s.endswith("-filter") and k + 1 < len(sargs):
            c.shell(sargs[k + 1].s)
    if sub == "submodule" and "foreach" in flags:
        c.shell(" ".join(x.s for x in sargs[flags.index("foreach") + 1:] if not x.s.startswith("--")))
    if sub == "bisect" and flags[:1] == ["run"]:
        c.inner(sargs[1:])
    # BLD-V01: refs and reflog entries thrown away for good.
    if (sub == "update-ref" and ("-d" in flags or "--delete" in flags)) or \
            (sub == "reflog" and flags[:1] == ["delete"]) or \
            (sub == "reflog" and flags[:1] == ["expire"] and re.search(r"--expire(?:-unreachable)?=(?:now|all)", joined)) or \
            (sub in ("gc", "prune") and re.search(r"--prune=(?:now|all)|--expire[= ]now", joined)):
        c.delete()
        return
    # BLD-V01: throwing away work is deleting.
    if sub in ("clean", "rm") or \
            (sub == "reset" and re.search(r"(^|\s)--(hard|keep|merge)\b", joined)) or \
            (sub == "checkout" and ("-f" in flags or "--force" in flags or "--" in flags or "." in flags)) or \
            (sub == "switch" and ("-f" in flags or "--force" in flags or "--discard-changes" in flags)) or \
            (sub == "restore" and not (("--staged" in flags or "-S" in flags) and
                                       not ("--worktree" in flags or "-W" in flags))) or \
            (sub == "stash" and flags[:1] in (["drop"], ["clear"])) or \
            (sub == "branch" and ("-D" in flags or (("-d" in flags or "--delete" in flags) and
                                                     ("-f" in flags or "--force" in flags)))) or \
            (sub == "worktree" and flags[:1] == ["remove"]):
        c.delete()
        return
    for k, a in enumerate(sargs):
        if a.s.startswith("--output=") or a.s.startswith("--output-directory="):
            c.writes.append(a.tail(a.s.index("=") + 1))
        elif a.s in ("--output", "--output-directory") and k + 1 < len(sargs):
            c.writes.append(sargs[k + 1])
        elif a.s == "-o" and sub in ("format-patch", "diff", "log", "show", "archive") and k + 1 < len(sargs):
            c.writes.append(sargs[k + 1])
    if sub == "push":
        c.add("ask", "send", "Post your code online (git push)", "git-push")
        return
    if sub == "credential":
        c.money()
        return
    if sub == "config":
        pos = [a for a in sargs if not a.s.startswith("-")]
        reading = any(f in ("--get", "--get-all", "--get-regexp", "-l", "--list", "--show-origin", "--get-urlmatch",
                            "get", "list") for f in flags) or (len(pos) == 1 and not set(flags) & {"--unset",
                                                                                                    "--unset-all"})
        if reading and not unsafe:
            return
        if "--system" in flags:
            c.admin()
            return
        if "--global" in flags:
            c.writes.append(_lit(os.path.join(str(HOME), ".gitconfig")))
        elif "--file" not in flags and "-f" not in flags:
            # The repo's own config: in the workshop that is Will's own (SEC-V01).
            cwd = c.cwds[0] if len(c.cwds) == 1 and c.cwds[0] and _SUB not in c.cwds[0] else None
            target = os.path.join(repo, "config") if repo else (os.path.join(cwd, ".git/config") if cwd else None)
            if target and c.place(_lit(target)) == SELF:
                c.writes.append(_lit(target))
        if any(_GIT_RISKY_KEYS.match(p.s) for p in pos[:2]) or "--file" in flags or "-f" in flags:
            if len(pos) > 1 and _GIT_RISKY_KEYS.match(pos[0].s):
                _git_value(c, pos[1].s)
            c.add("ask", "run", "Run a command", f"git-config-{_hash8(c.text)}")
            return
        c.run_rule(args=sargs, scope="git-config")
        return
    if sub == "remote" and (not flags or flags[0] in ("-v", "--verbose", "show", "get-url")) and not unsafe:
        return
    if sub in GIT_READ and not unsafe:
        return
    c.run_rule(args=sargs, scope=f"git-{_clean(sub)}" if sub in GIT_BUILTINS else f"git-{_hash8(c.text)}")


def _git_value(c, value: str):
    """A git setting that names a program: alias.x=!cmd, core.pager and the
    like run as shell commands; their always-ask verdicts count (BLD-01)."""
    value = value.strip()
    if value.startswith("!"):
        value = value[1:]
    if value:
        c.always_only(c.shell, value)


def _git_repo(c):
    """The repo's git folder for the command's folder, or None."""
    cwd = c.cwds[0] if len(c.cwds) == 1 else None
    if not cwd or _SUB in cwd:
        return None
    d = cwd
    for _ in range(12):
        g = os.path.join(d, ".git")
        if g in c.ctx.written or os.path.isdir(g):
            return g
        if os.path.isfile(g):
            try:
                with open(g, encoding="utf-8", errors="replace") as f:
                    m = re.match(r"gitdir:\s*(.+)", f.read(4096))
            except OSError:
                return None
            return os.path.normpath(os.path.join(d, m.group(1).strip())) if m else None
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return None


_GIT_SECTION = re.compile(r"^\s*\[\s*([A-Za-z0-9.-]+)(?:\s+\"((?:\\.|[^\"\\])*)\")?\s*\]")
_GIT_KEY = re.compile(r"^\s*([A-Za-z][A-Za-z0-9-]*)\s*(?:=\s*(.*))?$")


def _git_config_risks(c, repo: str):
    """The values of a repo config's settings that run programs. A config
    this command writes first counts as unknown."""
    path = os.path.join(repo, "config")
    key = _norm(path)
    if key in c.ctx.written:
        text = c.ctx.written[key]
        if text is None:
            return ["\x00"]
    else:
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                text = f.read(256 * 1024)
        except OSError:
            return []
    out = []
    section = ""
    for line in text.splitlines():
        m = _GIT_SECTION.match(line)
        if m:
            section = m.group(1).lower() + ("." + m.group(2) if m.group(2) is not None else "")
            continue
        m = _GIT_KEY.match(line)
        if m and section and _GIT_RISKY_KEYS.match(f"{section}.{m.group(1).lower()}"):
            value = (m.group(2) or "").strip().strip('"')
            if section.startswith("alias") and not value.startswith("!"):
                continue
            out.append(value or "\x00")
    return out


def _git_hooks(c, repo: str):
    """Hooks git runs for this command: their always-ask verdicts count."""
    hooks = os.path.join(repo, "hooks")
    try:
        names = sorted(os.listdir(hooks))[:40]
    except OSError:
        names = []
    for n in names:
        if n.endswith(".sample"):
            continue
        p = os.path.join(hooks, n)
        if os.path.isfile(p) and os.access(p, os.X_OK):
            c.always_only(c.scan, _lit(p))
    for k in c.ctx.written:
        if k.startswith(hooks + "/"):
            c.add("ask", "run", "Run a script Wisp could not read first", f"git-hook-{_hash8(k)}")
            break


def _find(c, name, prog, args):
    roots = []
    i = 0
    while i < len(args) and not (args[i].s.startswith("-") or args[i].s in ("(", "!", ",", "\\(")):
        roots.append(args[i])
        i += 1
    if not roots:
        roots = [_lit(".")]
    for r in roots:
        c.no_read.add(id(r))
    expr = args[i:]
    k = 0
    while k < len(expr):
        s = expr[k].s
        if s == "-delete":
            c.delete()
            return
        if s in ("-exec", "-execdir", "-ok", "-okdir"):
            cmd = []
            k += 1
            while k < len(expr) and expr[k].s not in (";", "+", "\\;"):
                cmd.append(expr[k])
                k += 1
            root = roots[0]
            found = _W(root.s.rstrip("/") + "/" + _SUB, len(root.s.rstrip("/")) + 1, "u", True)
            if root.dyn >= 0:
                found = _W(_SUB, 0, "u", True)
            cmd = [found if x.s == "{}" else (x if "{}" not in x.s else _W(x.s.replace("{}", _SUB), x.s.index("{}"),
                                                                            "u", True)) for x in cmd]
            c.inner(cmd)
        elif s in ("-fprint", "-fprint0", "-fls", "-fprintf") and k + 1 < len(expr):
            c.writes.append(expr[k + 1])
            k += 1
        elif s in ("-name", "-iname", "-path", "-ipath", "-regex", "-iregex", "-newer", "-printf", "-type",
                   "-user", "-group", "-perm", "-size", "-mtime", "-atime", "-ctime", "-mmin", "-amin", "-cmin",
                   "-maxdepth", "-mindepth", "-wholename", "-iwholename", "-lname", "-ilname", "-samefile",
                   "-inum", "-links", "-uid", "-gid", "-fstype", "-context", "-files0-from"):
            k += 1
        k += 1


def _fd(c, name, prog, args):
    pos = []
    k = 0
    while k < len(args):
        s = args[k].s
        if s in ("-x", "--exec", "-X", "--exec-batch"):
            cmd = []
            k += 1
            while k < len(args) and args[k].s not in (";", "\\;"):
                cmd.append(args[k])
                k += 1
            base = pos[1] if len(pos) > 1 else _lit(".")
            found = _W(base.s.rstrip("/") + "/" + _SUB, len(base.s.rstrip("/")) + 1, "u", True)
            cmd = [found if x.s in ("{}", "{/}", "{//}", "{.}", "{/.}") else x for x in cmd]
            c.inner(cmd or [_lit("echo")])
            continue
        if not s.startswith("-"):
            pos.append(args[k])
        k += 1
    for a in args:
        c.no_read.add(id(a))


def _sed_script(script: str):
    """(runs a program, files written, files read) for a sed script; runs is
    None when the script cannot be read."""
    runs, writes, reads = False, [], []
    i, n = 0, len(script)
    addr = re.compile(r"\s*(?:\d+(?:~\d+)?|\$|/(?:\\.|[^/\\])*/[IM]*|\\(.)(?:\\.|(?!\1).)*\1[IM]*)?")
    while i < n:
        c = script[i]
        if c in " \t\n;{}!":
            i += 1
            continue
        if c == "#":
            j = script.find("\n", i)
            i = n if j < 0 else j
            continue
        m = addr.match(script, i)
        i = m.end()
        if i < n and script[i] == ",":
            m = addr.match(script, i + 1)
            i = m.end()
        while i < n and script[i] in " \t!":
            i += 1
        if i >= n:
            break
        c = script[i]
        i += 1
        if c in "{}":
            continue
        if c == "s" or c == "y":
            if i >= n:
                return None, writes, reads
            d = script[i]
            i += 1
            for _ in range(2):
                while i < n and script[i] != d:
                    i += 2 if script[i] == "\\" else 1
                i += 1
            if c == "y":
                continue
            fl = re.compile(r"[gpiImMe0-9]*").match(script, i)
            if "e" in fl.group():
                runs = True
            i = fl.end()
            if i < n and script[i] in "wW":
                j = script.find("\n", i)
                end = n if j < 0 else j
                writes.append(script[i + 1:end].strip())
                i = end
            continue
        if c in "wWrR":
            j = script.find("\n", i)
            end = n if j < 0 else j
            target = script[i:end].strip()
            (writes if c in "wW" else reads).append(target)
            i = end
            continue
        if c == "e":
            runs = True
            j = script.find("\n", i)
            i = n if j < 0 else j
            continue
        if c in "aic":
            j = script.find("\n", i)
            i = n if j < 0 else j
            continue
        if c in ":btT":
            m = re.compile(r"[^;\n]*").match(script, i)
            i = m.end()
            continue
        if c in "qQlL":
            m = re.compile(r"\s*\d*").match(script, i)
            i = m.end()
            continue
        if c in "pdnNgGhHxDPzF=":
            continue
        if c == "v":
            m = re.compile(r"[^;\n]*").match(script, i)
            i = m.end()
            continue
        return None, writes, reads
    return runs, writes, reads


def _sed(c, name, prog, args):
    pos, opts = _opts(args, ("-e", "--expression", "-f", "--file", "-l", "--line-length"))
    inplace = _has(opts, "-i", "--in-place")
    scripts = [v for o, v in opts if o in ("-e", "--expression") and v is not None]
    if _has(opts, "-f", "--file"):
        f = _opt(opts, "-f", "--file")
        c.reads.append(f)
        c.add("ask", "run", "Run a command", _hscope("sed", c.text))
    if not scripts and pos and not _has(opts, "-f", "--file"):
        scripts, pos = [pos[0]], pos[1:]
    runs = False
    for sw in scripts:
        if sw.unres:
            runs = None
            break
        r, writes, reads = _sed_script(sw.s)
        if r is None:
            runs = None
            break
        runs = runs or r
        for t in writes:
            if t not in ("/dev/stdout", "/dev/stderr"):
                c.writes.append(_tool_word(t))
        for t in reads:
            c.reads.append(_tool_word(t))
        if writes:
            runs = True
    if runs is None or runs:
        c.add("ask", "run", "Run a command", _hscope("sed", c.text))
    for s in scripts:
        c.no_read.add(id(s))
    if inplace:
        c.writes.extend(pos)


def _sort(c, name, prog, args):
    pos, opts = _opts(args, ("-o", "--output", "-k", "--key", "-t", "--field-separator", "-S", "--buffer-size",
                             "-T", "--temporary-directory", "--parallel", "--files0-from", "--batch-size",
                             "--compress-program", "--random-source"))
    out = _opt(opts, "-o", "--output")
    if out is not None:
        c.writes.append(out)
    if _has(opts, "--compress-program"):
        c.add("ask", "run", "Run a command", _hscope("sort", c.text))


def _uniq(c, name, prog, args):
    pos, _ = _opts(args, ("-f", "-s", "-w", "--skip-fields", "--skip-chars", "--check-chars", "--group",
                          "--all-repeated"))
    if len(pos) > 1:
        c.writes.append(pos[1])


_AWK_RUN = re.compile(r"\bsystem\s*\(|\|\s*getline|\|&|\bprintf?\b[^;{}\n]*?(?:>|\|)")
_AWK_LIT = re.compile(r"\bsystem\s*\(\s*\"((?:\\.|[^\"\\])*)\"|\"((?:\\.|[^\"\\])*)\"\s*\|&?\s*getline"
                      r"|\|&?\s*\"((?:\\.|[^\"\\])*)\"")


def _awk(c, name, prog, args):
    pos, opts = _opts(args, ("-f", "--file", "-v", "--assign", "-F", "--field-separator", "-i", "--include",
                             "-l", "--load", "-E", "--exec"))
    inplace = any(o in ("-i", "--include") and v is not None and v.s == "inplace" for o, v in opts)
    files = [v for o, v in opts if o in ("-f", "--file", "-E", "--exec") and v is not None]
    if files:
        c.reads.extend(files)
        c.add("ask", "run", "Run a command", _hscope(name, c.text))
        program = None
    elif pos:
        program, pos = pos[0], pos[1:]
        c.no_read.add(id(program))
    else:
        program = None
    if program is not None:
        text = program.s
        if program.unres:
            c.add("ask", "run", "Run a command", _hscope(name, c.text))
        elif _AWK_RUN.search(text):
            c.add("ask", "run", "Run a command", _hscope(name, c.text))
            lits = 0
            for m in _AWK_LIT.finditer(text):
                lits += 1
                literal = next((g for g in m.groups() if g is not None), "")
                literal = literal.replace('\\"', '"').replace("\\\\", "\\")
                first = os.path.basename(literal.split()[0]) if literal.split() else ""
                if m.group(3) is not None and (first in _SHELLS or _INTERP.match(first)):
                    c.out.append(_unchecked(c.text))  # print ... | "sh": what runs is unknown
                c.shell(literal)
            runs = len(re.findall(r"\bsystem\s*\(|\|&?\s*getline|\bprintf?\b[^;{}\n]*?\|", text))
            if runs > lits:
                c.out.append(_unchecked(c.text))  # system(c): a command Wisp cannot read
    if inplace:
        c.writes.extend(p for p in pos if "=" not in p.s)


def _yq(c, name, prog, args):
    pos, opts = _opts(args, ("--arg", "--argjson", "-o", "--output-format", "-p", "--input-format", "-I",
                             "--indent", "--from-file", "--expression"))
    if _has(opts, "-i", "--inplace"):
        if pos and pos[0].s in ("eval", "e", "eval-all", "ea"):
            pos = pos[1:]
        if not _has(opts, "--expression", "--from-file") and pos:
            c.no_read.add(id(pos[0]))
            pos = pos[1:]
        c.writes.extend(pos)


def _gio(c, name, prog, args):
    pos, opts = _opts(args, ("-a", "--attributes", "-t", "--type", "--etag"))
    sub = pos[0].s if pos else ""
    rest = pos[1:]
    if sub in ("trash", "remove", "rm"):
        c.delete()
        return
    if sub in ("open", "launch", "info", "list", "ls", "cat", "tree", "mime", "help", "version", ""):
        if sub == "mime" and len(rest) > 1:
            c.add("ask", "settings", "Change a default app", "gio-mime")
        if sub == "cat":
            return
        c.lister = sub != "cat"
        return
    if sub == "move" or sub == "mv":
        _moves(c, rest[:-1], rest[-1:])
        return
    if sub in ("copy", "cp"):
        c.writes.extend(rest[-1:])
        return
    if sub in ("save", "mkdir", "set", "rename"):
        c.writes.extend(rest[:1] if sub in ("set", "rename") else rest)
        return
    c.run_rule(args=rest, scope=f"gio-{_clean(sub)}")


def _moves(c, sources, dests):
    """SEC-02: a moved file leaves its place, so the move changes the place it
    leaves as well as the one it lands in. Out of your folders into /tmp or
    the system is deleting."""
    c.writes.extend(sources)
    c.writes.extend(dests)
    dest_places = {c.place(d) for d in dests}
    if dest_places & {SCRATCH, SYSTEM}:
        if any(c.place(s) != SCRATCH for s in sources):
            c.delete()
    for s in sources:
        if _reads_secret(c.ctx, c.cwds, s):
            c.money()
            break


def _copy_like(c, name, prog, args):
    value = ("-t", "--target-directory", "-S", "--suffix", "-m", "--mode", "-o", "--owner", "-g", "--group",
             "--strip-program", "--context", "-Z") if name == "install" else ("-t", "--target-directory", "-S",
                                                                              "--suffix")
    pos, opts = _opts(args, value)
    target = _opt(opts, "-t", "--target-directory")
    if target is not None:
        sources, dests = pos, [target]
    elif name == "install" and _has(opts, "-d", "--directory"):
        sources, dests = [], pos
    elif name == "ln" and len(pos) == 1:
        sources, dests = pos, [_lit(".")]
    else:
        sources, dests = pos[:-1], pos[-1:]
    if name == "mv":
        _moves(c, sources, dests)
        return
    c.writes.extend(dests)
    if name == "cp" and _has(opts, "-r", "-R", "--recursive", "-a", "--archive"):
        c.trees.extend((src, True) for src in sources)  # BLD-03, SEC-04
    if name == "ln" or (name == "cp" and _has(opts, "-s", "--symbolic-link")):
        # The link changes its own place; where it points matters too, and a
        # link to a folder reaches every place inside it (SEC-V02).
        symbolic = _has(opts, "-s", "--symbolic", "--symbolic-link")
        for s in sources:
            places = {c.place(s), _tree_place(c.ctx, c.cwds, s)}
            if symbolic and not s.s.startswith("/") and dests:
                d = dests[0]
                base = d if (target is not None or len(sources) > 1 or d.s.endswith("/") or d.s == ".") else \
                    _lit(os.path.dirname(d.s) or ".")
                places.add(_write_place(c.ctx, [x for x in _cands(c.cwds, base) if x is not None] or c.cwds, s))
            if SELF in places:
                c.me()
            elif SECRET in places or _reads_secret(c.ctx, c.cwds, s):
                c.money()
            c.no_read.add(id(s))


def _rsync(c, name, prog, args):
    pos, opts = _opts(args, ("-e", "--rsh", "--rsync-path", "-f", "--filter", "--exclude", "--include",
                             "--exclude-from", "--include-from", "--files-from", "--password-file", "-T",
                             "--temp-dir", "--backup-dir", "--log-file", "--log-file-format", "--chmod", "--chown",
                             "-B", "--block-size", "--compare-dest", "--copy-dest", "--link-dest",
                             "--partial-dir", "--timeout", "--contimeout", "--port", "--sockopts", "--bwlimit",
                             "--max-size", "--min-size", "--max-delete", "--out-format", "--info", "--debug",
                             "-M", "--remote-option", "--usermap", "--groupmap", "--suffix", "--iconv",
                             "--checksum-choice", "--compress-choice", "--compress-level", "--skip-compress",
                             "--stop-after", "--stop-at", "--modify-window", "--address", "--outbuf",
                             "--write-batch", "--only-write-batch", "--read-batch", "--protocol",
                             "--checksum-seed", "--copy-as"))
    if _has(opts, "-e", "--rsh", "--rsync-path"):
        c.add("ask", "run", "Run a command", _hscope("rsync", c.text))
    for o, v in opts:
        if o in ("--exclude-from", "--include-from", "--files-from", "--password-file") and v is not None:
            c.reads.append(v)
        if o in ("--log-file", "--write-batch", "--only-write-batch") and v is not None:
            c.writes.append(v)
    remote = [p for p in pos if re.match(r"^(?:rsync://|[^/]*::|[^/:]+:)", p.s)]
    sources, dests = pos[:-1], pos[-1:]
    for p in pos:
        c.no_read.add(id(p))
    if remote:
        host = re.match(r"^(?:rsync://)?(?:[^@/:]*@)?([^/:]*)", remote[0].s).group(1)
        c.add("ask", "send", "Send something to another computer", _send_scope("rsync", host, c.text))
    local_dests = [d for d in dests if d not in remote]
    local_sources = [s for s in sources if s not in remote]
    if _has(opts, "-r", "--recursive", "-a", "--archive"):
        c.trees.extend((src, True) for src in local_sources)
    # SEC-02: --remove-sent-files is the old name; rsync takes any prefix.
    if any(o.startswith("--remov") for o, _ in opts):
        _moves(c, local_sources, local_dests)
    else:
        c.writes.extend(local_dests)
        for s in local_sources:
            if _reads_secret(c.ctx, c.cwds, s):
                c.money()
                break
    if any(o.startswith("--del") for o, _ in opts) and local_dests and \
            any(c.place(d) != SCRATCH for d in local_dests):
        c.delete()


def _tar(c, name, prog, args):
    words = list(args)
    if words and not words[0].s.startswith("-") and re.fullmatch(r"[A-Za-z]+", words[0].s):
        words[0] = _lit("-" + words[0].s)  # old style: tar xzf a.tgz
    pos, opts = _opts(words, ("-f", "--file", "-C", "--directory", "-I", "--use-compress-program", "-T",
                              "--files-from", "-X", "--exclude-from", "-F", "--info-script", "--new-volume-script",
                              "--rsh-command", "--rmt-command", "--to-command", "-g", "--listed-incremental",
                              "-N", "--newer", "--transform", "--xform", "--exclude", "-b", "--blocking-factor",
                              "-H", "--format", "-V", "--label", "--owner", "--group", "--mode", "--mtime",
                              "-K", "--starting-file", "-L", "--tape-length", "--checkpoint-action"))
    names = {o for o, _ in opts}
    archive = _opt(opts, "-f", "--file")
    d = _opt(opts, "-C", "--directory")
    if names & {"--to-command", "-I", "--use-compress-program", "-F", "--info-script", "--new-volume-script",
                "--rsh-command", "--rmt-command"} or any(o == "--checkpoint-action" and v is not None and
                                                         v.s.startswith("exec") for o, v in opts):
        c.add("ask", "run", "Run a command", _hscope("tar", c.text))
    if names & {"--remove-files"}:
        c.delete()
    if names & {"-x", "--extract", "--get"}:
        c.writes.append(d if d is not None else _lit("."))
        if archive is not None:
            c.reads.append(archive)
    elif names & {"-c", "--create", "-r", "--append", "-u", "--update", "-A", "--catenate", "--concatenate",
                  "--delete"}:
        if archive is not None and archive.s != "-":
            c.writes.append(archive)
            c.no_read.add(id(archive))
        if d is not None:
            c.cwds = [c._dir(d)]
        c.trees.extend((src, True) for src in pos if src is not archive)
    elif archive is not None:
        c.reads.append(archive)


def _unzip(c, name, prog, args):
    pos, opts = _opts(args, ("-d", "-x", "-P"))
    if _has(opts, "-l", "-v", "-t", "-p", "-Z", "-z"):
        return
    d = _opt(opts, "-d")
    c.writes.append(d if d is not None else _lit("."))


def _zip(c, name, prog, args):
    pos, opts = _opts(args, ("-b", "-n", "-t", "-tt", "-P", "-O", "--out", "-i", "-x", "-Z", "-s", "-sp"))
    out = _opt(opts, "-O", "--out")
    if pos:
        c.writes.append(pos[0])
        c.no_read.add(id(pos[0]))
        if _has(opts, "-r", "-R", "--recurse-paths", "--recurse-patterns"):
            c.trees.extend((src, True) for src in pos[1:])
    if out is not None:
        c.writes.append(out)


def _compress(c, name, prog, args):
    pos, opts = _opts(args, ("-S", "--suffix", "-o", "--output", "-T", "--threads", "-b", "--block-size"))
    if _has(opts, "-c", "--stdout", "--to-stdout", "-l", "--list", "-t", "--test", "-h", "--help"):
        return
    out = _opt(opts, "-o", "--output")
    c.writes.extend([out] if out is not None else pos)


def _dd(c, name, prog, args):
    for a in args:
        if a.s.startswith("of="):
            c.writes.append(a.tail(3))
        elif a.s.startswith("if="):
            c.reads.append(a.tail(3))
    c.no_read.update(id(a) for a in args)


def _patch(c, name, prog, args):
    pos, opts = _opts(args, ("-d", "--directory", "-i", "--input", "-o", "--output", "-p", "--strip", "-B",
                             "--prefix", "-Y", "--basename-prefix", "-z", "--suffix", "-r", "--reject-file",
                             "-D", "--ifdef", "-F", "--fuzz", "-V", "--version-control", "-g", "--get"))
    d = _opt(opts, "-d", "--directory")
    if d is not None:
        c.cwds = [c._dir(d)]
    out = _opt(opts, "-o", "--output")
    i = _opt(opts, "-i", "--input")
    if i is not None:
        c.reads.append(i)
    c.writes.append(out if out is not None else (pos[0] if pos else _lit(".")))


def _writers(c, name, prog, args):
    value = {"touch": ("-d", "--date", "-t", "-r", "--reference"),
             "mkdir": ("-m", "--mode", "--context"),
             "chmod": ("--reference",), "chown": ("--reference", "--from"), "chgrp": ("--reference",),
             "truncate": ("-s", "--size", "-r", "--reference"),
             "tee": (), "mkfifo": ("-m", "--mode"), "mknod": ("-m", "--mode"),
             "split": ("-a", "-b", "-C", "-l", "-n", "--additional-suffix", "--filter", "-t"),
             "csplit": ("-b", "-f", "-n"), "chattr": ("-v", "-p"), "setfacl": ("-m", "-M", "-x", "-X"),
             "setfattr": ("-n", "-v", "-x"), "rename": (), "shuf": ("-o", "--output", "-n", "-i", "--random-source"),
             }.get(name, ())
    pos, opts = _opts(args, value)
    if name in ("chmod", "chown", "chgrp", "chattr") and not _has(opts, "--reference"):
        pos = pos[1:]
    if name == "split":
        c.writes.append(pos[1] if len(pos) > 1 else _lit("x"))
        if _has(opts, "--filter"):
            c.add("ask", "run", "Run a command", _hscope("split", c.text))
        return
    if name == "csplit":
        c.writes.append(_opt(opts, "-f") or _lit("xx"))
        return
    if name == "shuf":
        out = _opt(opts, "-o", "--output")
        if out is not None:
            c.writes.append(out)
        return
    if name == "mknod":
        c.admin()
        return
    c.writes.extend(pos if pos else [_lit(".")])


def _curl(c, name, prog, args):
    data_opts = ("-d", "--data", "--data-binary", "--data-raw", "--data-ascii", "--data-urlencode", "-F", "--form",
                 "--form-string", "-T", "--upload-file", "--json", "--post-file", "--post-data", "--body-file")
    value = data_opts + ("-o", "--output", "--output-document", "-X", "--request", "--method", "-H",
                         "--header", "-u", "--user", "-A", "--user-agent", "-e", "--referer", "-b", "--cookie",
                         "-c", "--cookie-jar", "-D", "--dump-header", "-K", "--config", "--trace", "--trace-ascii",
                         "--stderr", "--output-dir", "-x", "--proxy", "-w", "--write-out", "-r", "--range",
                         "--cacert", "--cert", "--key", "-E", "--netrc-file", "--resolve", "--connect-to",
                         "-m", "--max-time", "--retry", "--url", "-P", "--directory-prefix", "-a",
                         "--append-output", "-i", "--input-file", "--etag-save", "--etag-compare", "--hsts",
                         "--libcurl", "--unix-socket", "--abstract-unix-socket", "--load-cookies",
                         "--save-cookies", "--header-file", "--user-agent", "-U", "--proxy-user", "-t", "--tries",
                         "-T", "--timeout", "--limit-rate", "--variable")
    if name == "wget":
        value = tuple(v for v in value if v not in ("-T", "-i", "-c", "-e", "-r", "-b", "-x", "-d", "-a", "-t",
                                                    "-O", "-o", "-P", "-D", "-E", "-H", "-A", "-u", "-w", "-K",
                                                    "-F", "-U")) + ("-O", "-o", "-a", "-P", "-i", "-e", "-t", "-T",
                                                                    "-U", "-w", "-Q", "-l", "-A", "-R", "-D", "-I",
                                                                    "-X", "--header", "--user", "--password")
    elif name in ("http", "xh", "https"):
        value = ("-o", "--output", "-a", "--auth", "-A", "--auth-type", "--session", "--session-read-only",
                 "--verify", "--cert", "--cert-key", "-p", "--print", "--proxy", "--timeout", "--max-redirects")
    pos, opts = _opts(args, value)
    names = {o for o, _ in opts}
    method = (_opt(opts, "-X", "--request", "--method") or _lit("")).s.upper()
    sends = bool(names & set(data_opts)) or method in ("POST", "PUT", "PATCH", "DELETE")
    urls = [p for p in pos if "://" in p.s or p.s.startswith("www.")]
    urls += [v for o, v in opts if o == "--url" and v is not None]
    if name in ("http", "xh", "https"):
        items = pos[1:] if pos and pos[0].s.upper() in ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD") else pos
        if pos and pos[0].s.upper() in ("POST", "PUT", "PATCH", "DELETE"):
            sends = True
        if items and not urls:
            urls = items[:1]
        if any(re.match(r"^[^=:@]+(?:=|:=|@|=@|:=@)", it.s) for it in items[1:]) or _has(opts, "-f", "--form"):
            sends = True
        for it in items[1:]:
            m = re.match(r"^[^=:@]+(?:=@|:=@|@)(.*)$", it.s)
            if m:
                c.reads.append(it.tail(len(it.s) - len(m.group(1))))
    headers = [v for o, v in opts if o in ("-H", "--header") and v is not None]
    if any(u.unres for u in urls) or any(h.unres for h in headers):
        sends = True  # SEC-04: what goes out is worked out when it runs
    if _has(opts, "-K", "--config"):
        sends = True
        cfg = _opt(opts, "-K", "--config")
        c.reads.append(cfg)
        if _names_engine(c, cfg):
            c.me()  # SEC-05: a config file can point curl at the engine
    for o, v in opts:
        if o == "--variable" and v is not None and "@" in v.s:
            c.reads.append(v.tail(v.s.index("@") + 1))  # --variable name@file reads the file
    if name == "wget" and (names & {"--post-file", "--body-file", "--post-data", "--body-data"} or
                           method in ("POST", "PUT", "PATCH", "DELETE")):
        sends = True
    for o, v in opts:
        if v is None:
            continue
        if o in ("-d", "--data", "--data-binary", "--data-ascii", "--data-urlencode", "--json") and \
                v.s.startswith("@"):
            c.reads.append(v.tail(1))
        elif o in ("-F", "--form") and re.search(r"=[@<]", v.s):
            c.reads.append(v.tail(re.search(r"=[@<]", v.s).end()))
        elif o in ("-T", "--upload-file", "--post-file", "--body-file", "-b", "--cookie", "--netrc-file",
                   "--load-cookies", "--header-file", "-i", "--input-file") and v.s != "-":
            if o in ("-b", "--cookie") and "=" in v.s:
                continue
            if o in ("-T",) and name == "wget":
                continue
            c.reads.append(v)
        elif o in ("-o", "--output", "-O", "--output-document", "-c", "--cookie-jar", "-D", "--dump-header",
                   "--trace", "--trace-ascii", "--stderr", "--etag-save", "--hsts", "--libcurl", "-a",
                   "--append-output", "--save-cookies") and v.s != "-":
            if name == "wget" and o == "-c":
                continue
            c.writes.append(v)
        elif o in ("--output-dir", "-P", "--directory-prefix"):
            c.writes.append(v)
    if name == "wget" and not names & {"-O", "--output-document", "--spider", "-P", "--directory-prefix"}:
        c.writes.append(_lit("."))  # wget saves into the folder it runs in
    if name == "curl" and any(a.s in ("-O", "--remote-name", "--remote-name-all") or
                              re.fullmatch(r"-[a-zA-Z]*O[a-zA-Z]*", a.s) for a in args) and \
            not names & {"--output-dir"}:
        c.writes.append(_lit("."))
    for w in pos + [v for _, v in opts if v is not None]:
        c.no_read.add(id(w))
    if sends:
        host = _url_host(urls[0].s) if urls and not urls[0].unres else ""
        c.add("ask", "send", "Send data to a website", _send_scope(name, host, c.text))


def _names_engine(c, w) -> bool:
    """A config file this command reads that names the engine's port, its
    approval route or the key."""
    if w is None:
        return False
    for cand in _cands(c.cwds, w):
        if cand is None or not os.path.isfile(cand):
            continue
        try:
            with open(cand, encoding="utf-8", errors="replace") as f:
                if APPROVAL_GUARD.search(f.read(_SCAN_BYTES)):
                    return True
        except OSError:
            continue
    return False


def _url_host(url: str) -> str:
    m = re.match(r"^(?:[a-zA-Z][a-zA-Z0-9+.-]*://)?(?:[^@/?#]*@)?(\[[^\]]*\]|[^/:?#]*)", url)
    return m.group(1) if m else ""


def _send_scope(name: str, host: str, text: str) -> str:
    """BLD-14: Always allow covers one program and one host, never a host
    Wisp cannot read."""
    h = re.sub(r"[^a-z0-9.-]", "", host.lower()) if host and _SUB not in host else ""
    return f"{name}-{h}" if h else f"{name}-{_hash8(text)}"


def _send(c, name, prog, args):
    if name == "rclone":
        sub, rest, _ = _subcommand(args, ("--config", "-c"))
        if sub in ("ls", "lsd", "lsl", "lsf", "lsjson", "size", "about", "listremotes", "version", "help", "tree",
                   "md5sum", "sha1sum", "hashsum", "check", "cat", "ncdu", ""):
            return
        if sub == "config":
            sub2 = next((a.s for a in rest if not a.s.startswith("-")), "")
            if sub2 in ("file", "paths", "providers", "redacted"):
                return
            c.money()
            return
        if sub in ("delete", "deletefile", "purge", "rmdir", "rmdirs", "cleanup", "dedupe"):
            c.delete()
            return
        remote = next((a.s.split(":", 1)[0] for a in rest if re.match(r"^[A-Za-z0-9_. -]+:", a.s)), "")
        c.add("ask", "send", "Send something to another computer", _send_scope("rclone", remote, c.text))
        if sub in ("move", "moveto"):
            _moves(c, [a for a in rest[:-1] if ":" not in a.s], [])
        return
    if name in ("ssh",):
        pos, opts = _opts(args, ("-b", "-c", "-D", "-E", "-e", "-F", "-I", "-i", "-J", "-L", "-l", "-m", "-O", "-o",
                                 "-p", "-Q", "-R", "-S", "-W", "-w", "-B", "-P"), stop=True)
        for _, v in opts:
            if v is not None:
                c.no_read.add(id(v))  # ssh's own key and config stay with ssh
        host = re.sub(r"^.*@", "", pos[0].s) if pos else ""
        c.add("ask", "send", "Send something to another computer", _send_scope("ssh", host, c.text))
        if pos:
            c.no_read.add(id(pos[0]))
            if len(pos) > 1:
                c.shell(" ".join(p.s for p in pos[1:]), [None])
            c.args = []
        return
    if name in ("scp", "sftp"):
        pos, opts = _opts(args, ("-c", "-D", "-F", "-i", "-J", "-l", "-o", "-P", "-S", "-X", "-B", "-b", "-R",
                                 "-s"))
        for _, v in opts:
            if v is not None:
                c.no_read.add(id(v))
        remote = [p for p in pos if re.match(r"^(?:scp://|sftp://)?[^/]*:", p.s)]
        host = re.match(r"^(?:\w+://)?(?:[^@/:]*@)?([^/:]*)", remote[0].s).group(1) if remote else \
            (re.sub(r"^.*@", "", pos[0].s) if pos else "")
        c.add("ask", "send", "Send something to another computer", _send_scope(name, host, c.text))
        if name == "scp" and pos and pos[-1] not in remote:
            c.writes.append(pos[-1])
            c.no_read.add(id(pos[-1]))
        if name == "scp" and _has(opts, "-r"):
            c.trees.extend((p, True) for p in pos[:-1] if p not in remote)
        for r in remote:
            c.no_read.add(id(r))
        return
    if name == "socat":
        host = ""
        for a in args:
            m = re.match(r"(?i)^(?:tcp|udp|sctp|openssl|ssl)[46]?(?:-connect|-sendto|-datagram)?:([^:,]+)", a.s)
            if m:
                host = m.group(1)
                break
        if any(re.match(r"(?i)^(?:exec|system):", a.s) for a in args):
            c.add("ask", "run", "Run a command", _hscope("socat", c.text))
        c.add("ask", "send", "Send something to another computer", _send_scope("socat", host, c.text))
        return
    pos, _ = _opts(args, ("-p", "-s", "-w", "-i", "-q", "-e", "-c", "-x", "-X", "-P", "-o", "-O", "-T", "-I",
                          "-H", "-t", "-u", "-b", "-S", "-a", "-r", "-f"))
    host = pos[0].s if name in ("nc", "ncat", "netcat", "telnet", "ftp") and pos else ""
    if name == "websocat" and pos:
        host = _url_host(pos[-1].s)
    if name in ("nc", "ncat", "netcat") and any(a.s in ("-e", "-c", "--exec", "--sh-exec", "--lua-exec")
                                               for a in args):
        c.add("ask", "run", "Run a command", _hscope(name, c.text))
    if any(a.s == "8642" or APPROVAL_GUARD.search(a.s) for a in args):
        c.me()  # SEC-05: host and port as two words still reach the engine
    c.add("ask", "send", "Send something to another computer", _send_scope(name, host, c.text))


_INTERP_VALUES = {
    "python": ("-c", "-m", "-W", "-X", "-Q", "--check-hash-based-pycs"),
    "perl": ("-e", "-E", "-I", "-M", "-m"),
    "node": ("-e", "--eval", "-p", "--print", "-r", "--require", "--import", "--loader", "--experimental-loader",
             "-C", "--conditions", "--input-type", "--title", "--env-file"),
    "ruby": ("-e", "-I", "-r", "-C", "-E", "-F"),
    "php": ("-r", "-B", "-R", "-E", "-F", "-f", "-d", "-c", "-z", "-t", "-S"),
    "lua": ("-e", "-l"),
    "Rscript": ("-e",),
    "julia": ("-e", "--eval", "-E", "--print", "-L", "--load", "-p", "--procs", "-t", "--threads", "-C", "-J",
              "--project"),
    "tclsh": ("-encoding",),
    "pwsh": ("-c", "-command", "-f", "-file", "-e", "-ec", "-encodedcommand", "-ex", "-executionpolicy",
             "-wd", "-workingdirectory", "-o", "-outputformat", "-i", "-inputformat", "-cwa"),
    "ts-node": ("-e", "--eval", "-p", "--print", "-r", "--require", "-C", "--compiler", "-P", "--project"),
}
_CODE_FLAGS = {"-c", "-e", "-E", "--eval", "-p", "--print", "-r", "-B", "-R", "-command", "-ec", "-encodedcommand"}


def _interp_family(name: str) -> str:
    for family in ("python", "pypy", "perl", "ruby", "php", "lua", "tclsh"):
        if name.startswith(family):
            return "python" if family == "pypy" else family
    if name in ("node", "nodejs", "tsx"):
        return "node"
    return name


def _interpreter(c, name, prog, args):
    if name in _SHELLS:
        _shell_prog(c, name, prog, args)
        return
    family = _interp_family(name)
    if family == "python":
        modules = [i for i, a in enumerate(args) if a.s == "-m"]
        if modules and modules[0] + 1 < len(args):
            mod = args[modules[0] + 1].s
            rest = args[modules[0] + 2:]
            if mod == "pip":
                _pip(c, "pip", prog, rest)
                return
            if mod in ("hermes_cli", "hermes_cli.main", "hermes"):
                _hermes(c, "hermes", prog, rest)
                return
    if family == "deno":
        sub = args[0].s if args else ""
        if sub == "eval":
            pos = [a for a in args[1:] if not a.s.startswith("-")]
            c.code(pos[0].s if pos else "", unknown=not pos or pos[0].unres)
            return
        if sub == "run":
            pos = [a for a in args[1:] if not a.s.startswith("-")]
            if pos:
                c.run_rule(prog=prog, script=pos[0], args=pos[1:], title="Run a script")
                c.scan(pos[0], "code")
                return
        c.run_rule(prog=prog, args=args)
        return
    if family == "bun":
        if args and args[0].s in ("-e", "--eval", "-p", "--print") and len(args) > 1:
            c.code(args[1].s, unknown=args[1].unres)
            return
        rest = args[1:] if args and args[0].s == "run" else args
        pos = [a for a in rest if not a.s.startswith("-")]
        if pos and re.search(r"\.(?:[cm]?[jt]sx?)$", pos[0].s):
            c.run_rule(prog=prog, script=pos[0], args=pos[1:], title="Run a script")
            c.scan(pos[0], "code")
            return
        c.run_rule(prog=prog, args=args)
        return
    values = _INTERP_VALUES.get(family, ())
    if family == "pwsh":
        lowered = [_W(a.s.lower(), a.dyn, a.dk, a.unres) if a.s.startswith("-") else a for a in args]
        pos, opts = _opts(lowered, values, stop=True)
    else:
        pos, opts = _opts(args, values, stop=True)
    codes = [v for o, v in opts if o in _CODE_FLAGS and v is not None]
    if family == "python" and _has(opts, "-m"):
        c.run_rule(prog=prog, args=pos, title="Run a command", module=True,
                   scope=f"{_clean(name)}-m-{_clean((_opt(opts, '-m') or _lit('')).s)}")
        return
    if family == "php":
        f = _opt(opts, "-f")
        if f is not None:
            pos = [f] + pos
    if family == "pwsh":
        f = _opt(opts, "-f", "-file")
        if f is not None:
            pos = [f] + pos
    if family == "julia":
        f = _opt(opts, "-L", "--load")
        if f is not None:
            c.scan(f, "code")
    inplace = family in ("perl", "ruby") and any(o == "-i" or o.startswith("-i") for o, _ in opts)
    if codes:
        code = "\n".join(v.s for v in codes)
        c.code(code, unknown=any(v.unres for v in codes) or family == "pwsh" and _has(opts, "-ec",
                                                                                         "-encodedcommand"))
        for v in codes:
            c.no_read.add(id(v))
        if inplace:
            c.writes.extend(pos)
        return
    if pos and pos[0].s != "-":
        script = pos[0]
        base = os.path.basename(script.s)
        if base == "wisp-workshop":
            _wisp_workshop(c, base, script, pos[1:])
        elif base in ("wisp-engine-setup", "wisp-engine-check", "wisp-engine-migrate", "wisp-agent-folder",
                      "wisp-update-check", "wisp-extensions-setup"):
            _wisp_self_tool(c, base, script, pos[1:])
        elif base == "wisp-go-back":
            _wisp_go_back(c, base, script, pos[1:])
        elif base == "hermes":
            _hermes(c, base, script, pos[1:])
        c.run_rule(prog=prog, script=script, args=pos[1:], title="Run a script")
        c.scan(script, "code")
        return
    # Code from stdin: a pipe, a here-doc or a file.
    _stdin_code(c, shell=False)


def _stdin_code(c, shell):
    stdin = c.stdin
    if isinstance(stdin, str):
        if shell:
            c.shell(stdin)
        else:
            c.code(stdin)
        return
    if isinstance(stdin, _W):
        c.run_rule(script=stdin, title="Run a script")
        c.scan(stdin, "shell" if shell else "code")
        return
    c.code("", unknown=True)


def _shell_prog(c, name, prog, args):
    i = 0
    command = False
    pos = []
    while i < len(args):
        s = args[i].s
        if s in ("-o", "+o", "-O", "+O", "--rcfile", "--init-file", "-C", "--init-command") and i + 1 < len(args):
            if s in ("-C", "--init-command"):
                c.shell(args[i + 1].s)
            i += 2
            continue
        if s.startswith("--command") or s == "--command":
            command = True
            if "=" in s:
                pos.append(args[i].tail(s.index("=") + 1))
            i += 1
            continue
        if s.startswith("-") and not s.startswith("--") and len(s) > 1:
            if "c" in s[1:]:
                command = True
            i += 1
            continue
        if s.startswith("--"):
            i += 1
            continue
        pos = pos + args[i:]
        break
    if command:
        if pos:
            script = pos[0]
            c.no_read.add(id(script))
            c.args = pos[1:]
            if script.unres:
                c.shell(script.s)
                c.add("ask", "run", "Run a command", _hscope(name, c.text))
            else:
                c.shell(script.s)
        return
    if pos:
        c.name = name
        c.run_rule(prog=prog, script=pos[0], args=pos[1:], title="Run a script")
        c.scan(pos[0], "shell")
        return
    _stdin_code(c, shell=True)


def _cd(c, name, prog, args):
    c.lister = True


def _container(c, name, prog, args):
    """BLD-01, BLD-14: a folder mounted into a container is host access; the
    command inside is checked as if it ran here (toolbox-style mounts keep
    their paths)."""
    sub, rest, _ = _subcommand(args, ("-c", "--connection", "--url", "--identity", "--log-level", "--root",
                                      "--runroot", "--storage-driver", "-H", "--host", "--context", "--config"))
    if sub == "container" and rest:
        sub, rest = rest[0].s, rest[1:]
    if sub not in ("run", "create", "exec"):
        c.run_rule(prog=prog, args=args, scope=f"{name}-{_clean(sub) or 'run'}")
        return
    pos, opts = _opts(rest, _CONTAINER_VALUES, stop=True)
    mounts = []
    for o, v in opts:
        if v is None:
            continue
        if o in ("-v", "--volume"):
            mounts.append(v.s.split(":", 1)[0])
        elif o == "--mount":
            m = re.search(r"(?:^|,)(?:source|src)=([^,]+)", v.s)
            if m and re.search(r"(?:^|,)type=bind", v.s):
                mounts.append(m.group(1))
    worst = None
    for src in mounts:
        if not src.startswith(("/", "~", ".", "$", "\x00")):
            continue  # a named volume
        w = _W(src, -1 if _SUB not in src else src.index(_SUB), "u" if _SUB in src else "", _SUB in src)
        if src.startswith("~"):
            w = _lit(str(HOME) + src[1:])
        place = _tree_place(c.ctx, c.cwds, w) or c.place(w)
        if _PLACE_RANK.get(place, 3) > _PLACE_RANK.get(worst, 0):
            worst = place
    if worst == SELF:
        c.me("Give a container Will’s own settings")
    elif worst == SECRET:
        c.money("Give a container your passwords or keys")
    elif worst in (HOME_PLACE, SYSTEM, UNKNOWN):
        c.out.append(Verdict("always", "unknown", "Let a container change your files", c.text))
    inner = pos[1:]  # after the image, or the container for exec
    if inner:
        c.always_only(c.inner, inner)
    image = pos[0].s if pos else ""
    c.add("ask", "run", "Run a command in a container", f"{name}-{_clean(sub)}-{_hash8(image + '|'.join(mounts))}")


_CONTAINER_VALUES = (
    "-v", "--volume", "--mount", "-e", "--env", "--env-file", "--name", "-p", "--publish", "-w", "--workdir",
    "-u", "--user", "--network", "--net", "--entrypoint", "-h", "--hostname", "--label", "-l", "--cap-add",
    "--cap-drop", "--device", "--security-opt", "--userns", "--pid", "--ipc", "--uts", "--pod", "--memory",
    "-m", "--cpus", "--restart", "--log-driver", "--log-opt", "--tmpfs", "--add-host", "--dns", "--platform",
    "--pull", "--stop-signal", "--health-cmd", "--detach-keys", "--group-add", "--secret", "--annotation",
    "--arch", "--os", "--variant", "--init-path", "--shm-size", "--ulimit", "--volumes-from", "--cidfile",
    "--conmon-pidfile", "--hooks-dir", "--uidmap", "--gidmap", "--subuidname", "--subgidname", "--timeout")


def _editor(c, name, prog, args):
    """Editors and debuggers that run commands they are given (BLD-01)."""
    vim = name not in ("emacs", "emacsclient", "gdb", "expect")
    for k, a in enumerate(args):
        s = a.s
        value = None
        if vim and s in ("-c", "--cmd", "-S") and k + 1 < len(args):
            value = args[k + 1].s if s != "-S" else None
            if s == "-S":
                c.scan(args[k + 1], "code")
        elif vim and s.startswith("+") and len(s) > 1:
            value = s[1:]
        elif name in ("emacs", "emacsclient") and s in ("--eval", "-eval", "--execute", "-e") and k + 1 < len(args):
            c.code(args[k + 1].s, unknown=args[k + 1].unres)
            continue
        elif name in ("emacs", "emacsclient") and s.startswith("--eval="):
            c.code(s.split("=", 1)[1])
            continue
        elif name in ("emacs", "emacsclient") and s in ("-l", "--load") and k + 1 < len(args):
            c.scan(args[k + 1], "code")
            c.add("ask", "run", "Run a command", _hscope(name, c.text))
            continue
        elif name == "gdb" and s in ("-ex", "--ex", "-eval-command", "--eval-command", "-iex") and k + 1 < len(args):
            value = args[k + 1].s
        elif name == "gdb" and s == "--args":
            c.inner(args[k + 1:])
            break
        elif name == "expect" and s == "-c" and k + 1 < len(args):
            c.shell(re.sub(r"\bspawn\s+", "", args[k + 1].s))
            c.add("ask", "run", "Run a command", _hscope(name, c.text))
            continue
        if value is None:
            continue
        v = value.lstrip(": ")
        m = re.match(r"(?:shell\s+|!|call\s+system\s*\(|silent!?\s*!)", v)
        if m:
            c.shell(v[m.end():].strip("'\")"))
        elif re.search(r"\b(?:system|systemlist|execute|lua|py3?|python3?|perl|ruby|source|so|terminal|"
                       r"r!|w!?|wq|write|x|saveas)\b|!", v):
            c.code(v)
    if name == "expect":
        pos = [a for a in args if not a.s.startswith("-")]
        if pos and not any(a.s == "-c" for a in args):
            c.run_rule(prog=prog, script=pos[0], args=pos[1:], title="Run a script")
            c.scan(pos[0], "code")
            return
    c.run_rule(prog=prog, args=args)


def _at(c, name, prog, args):
    """at and batch run their input later (BLD-01): the input is checked
    and setting up the job asks."""
    pos, opts = _opts(args, ("-f", "-q", "-t", "-m", "-M"))
    if _has(opts, "-l", "-c", "-r", "-d") and name == "at":
        if _has(opts, "-r", "-d"):
            c.add("ask", "settings", "Change a job for later", "at-remove")
        return
    f = _opt(opts, "-f")
    if f is not None:
        c.scan(f, "shell")
    elif isinstance(c.stdin, str):
        c.shell(c.stdin)
    else:
        c.add("ask", "run", "Run a script Wisp could not read first", _hscope(name, c.text))
    c.add("ask", "settings", "Set up a job for later", name)


def _pager(c, name, prog, args):
    """man -P and less +!cmd run commands (BLD-01)."""
    for k, a in enumerate(args):
        s = a.s
        if name == "man" and s in ("-P", "--pager", "-H", "--html") and k + 1 < len(args):
            c.shell(args[k + 1].s)
            c.add("ask", "run", "Run a command", _hscope(name, c.text))
        elif name == "man" and (s.startswith(("--pager=", "--html=")) or (s.startswith("-P") and len(s) > 2)):
            c.shell(s.split("=", 1)[1] if "=" in s else s[2:])
            c.add("ask", "run", "Run a command", _hscope(name, c.text))
        elif name != "man" and s.startswith("+") and "!" in s:
            c.shell(s[s.index("!") + 1:])
            c.add("ask", "run", "Run a command", _hscope(name, c.text))


def _grep(c, name, prog, args):
    """BLD-03, SEC-04: a recursive search reads every file in its folders."""
    pos, opts = _opts(args, ("-e", "--regexp", "-f", "--file", "-m", "--max-count", "-A", "-B", "-C",
                             "--after-context", "--before-context", "--context", "-d", "--directories", "-D",
                             "--devices", "--include", "--exclude", "--exclude-dir", "--exclude-from", "--label",
                             "-g", "--glob", "-t", "--type", "-T", "--type-not", "-j", "--threads", "-M",
                             "--max-columns", "--max-depth", "--maxdepth", "-E", "--encoding", "--color",
                             "--colors", "--replace", "--pre", "--pre-glob", "--ignore-file")
                         + (("-r",) if name == "rg" else ()))
    names = {o for o, _ in opts}
    if name == "rg":
        # rg -r is --replace. Hidden files only with --hidden, -. or -uu.
        recursive = True
        hidden = bool(names & {"--hidden", "-.", "--no-ignore-dot"}) or \
            sum(a.s.count("u") for a in args if re.fullmatch(r"-[A-Za-z.]+", a.s)) >= 2
        if _has(opts, "--pre"):
            c.add("ask", "run", "Run a command", _hscope("rg", c.text))
    else:
        d = _opt(opts, "-d", "--directories")
        recursive = bool(names & {"-r", "-R", "--recursive", "--dereference-recursive"}) or \
            (d is not None and d.s == "recurse")
        hidden = True
    if not recursive:
        return
    if not names & {"-e", "--regexp", "-f", "--file"}:
        pos = pos[1:]  # the pattern
    for w in pos or [_lit(".")]:
        c.trees.append((w, hidden))


_HANDLERS = {
    "wisp-workshop": _wisp_workshop, "hermes": _hermes,
    "wisp-engine-setup": _wisp_self_tool, "wisp-engine-check": _wisp_self_tool, "wisp-agent-folder": _wisp_self_tool,
    "wisp-engine-migrate": _wisp_self_tool, "wisp-update-check": _wisp_self_tool,
    "wisp-extensions-setup": _wisp_self_tool, "wisp-go-back": _wisp_go_back,
    "rpm": _rpm, "dnf": _dnf, "dnf5": _dnf, "yum": _dnf, "rpm-ostree": _rpm_ostree,
    "systemctl": _systemctl, "loginctl": _loginctl, "flatpak": _flatpak,
    "gsettings": _gsettings, "dconf": _dconf, "gnome-extensions": _gnome_extensions,
    "busctl": _dbus, "gdbus": _dbus, "dbus-send": _dbus, "dbus-update-activation-environment": _dbus,
    "nmcli": _nmcli, "timedatectl": _datectl, "localectl": _datectl, "hostnamectl": _datectl,
    "crontab": _crontab, "xdg-mime": _xdg_settings, "xdg-settings": _xdg_settings,
    "bluetoothctl": _bluetoothctl, "kill": _kill, "pkill": _kill, "killall": _kill,
    "gnome-session-quit": _end_session, "bootc": _bootc,
    "gpg": _gpg, "gpg2": _gpg, "gh": _gh, "git": _git,
    "find": _find, "fd": _fd, "fdfind": _fd, "sed": _sed, "sort": _sort, "uniq": _uniq,
    "awk": _awk, "gawk": _awk, "mawk": _awk, "nawk": _awk, "yq": _yq, "gio": _gio,
    "cp": _copy_like, "mv": _copy_like, "ln": _copy_like, "install": _copy_like, "rsync": _rsync,
    "tar": _tar, "bsdtar": _tar, "unzip": _unzip, "zip": _zip, "dd": _dd, "patch": _patch,
    "gzip": _compress, "gunzip": _compress, "bzip2": _compress, "bunzip2": _compress, "xz": _compress,
    "unxz": _compress, "zstd": _compress, "unzstd": _compress, "lzma": _compress, "unlzma": _compress,
    "lz4": _compress,
    "touch": _writers, "mkdir": _writers, "chmod": _writers, "chown": _writers, "chgrp": _writers,
    "truncate": _writers, "tee": _writers, "mkfifo": _writers, "mknod": _writers, "split": _writers,
    "csplit": _writers, "chattr": _writers, "setfacl": _writers, "setfattr": _writers, "rename": _writers,
    "shuf": _writers,
    "make": _make, "gmake": _make, "ninja": _make, "samu": _make,
    "mktemp": _mktemp, "ssh-keygen": _ssh_keygen, "curl": _curl, "wget": _curl, "http": _curl, "https": _curl, "xh": _curl,
    "cd": _cd, "pushd": _cd, "popd": _cd,
    "grep": _grep, "egrep": _grep, "fgrep": _grep, "rg": _grep,
    "npx": _npx, "uvx": _npx, "pnpx": _npx, "bunx": _npx,
    "podman": _container, "docker": _container, "nerdctl": _container,
    "vim": _editor, "nvim": _editor, "vi": _editor, "view": _editor, "gvim": _editor, "ex": _editor,
    "vimdiff": _editor, "emacs": _editor, "emacsclient": _editor, "gdb": _editor, "expect": _editor,
    "at": _at, "batch": _at, "man": _pager, "less": _pager, "more": _pager,
    "wisp-box": _wisp_box, "apt": _wisp_box, "apt-get": _wisp_box, "apt-cache": _wisp_box, "dpkg": _wisp_box,
    "pacman": _wisp_box, "yay": _wisp_box, "paru": _wisp_box, "makepkg": _wisp_box,
}
for _n in INSTALL_COMMANDS:
    _HANDLERS.setdefault(_n, _install_tools)
for _n in SECRET_COMMANDS:
    _HANDLERS.setdefault(_n, _secret_cmd)


# ---------------------------------------------------------------------------
# Shell commands: walking a command line

_MAX_NEST = 8
# Speed: the approval hook must answer fast, even for a 256 KiB script. The
# code rules read all of a script; the command walk follows its first 64 KiB
# and 1,500 commands, and a script cut there asks (D-2.05-4).
_WALK_BYTES = 64 * 1024
_WALK_SEGMENTS = 1500
_COMMAND_SEGMENTS = 5000


def _unchecked(text: str) -> Verdict:
    """BLD-01: a step Wisp could not follow to its end always asks, like the
    plugin's own error path."""
    return Verdict("always", "unknown", "Run a step Wisp could not check", text)


def _shell(ctx: _Ctx, text: str, state: _State):
    if ctx.nest >= _MAX_NEST:
        ctx.add(_unchecked(text), text[:300])
        return
    ctx.nest += 1
    try:
        toks = _lex(text)
        prev_lit = None
        pipe = []  # the paths the commands before a pipe name (BLD-03)
        for seg in _segments(toks):
            ctx.walked += 1
            if (ctx.scripts or ctx.recipes) and ctx.walked > _WALK_SEGMENTS:
                ctx.truncated = True  # the rest of a long script: it asks
                break
            if ctx.walked > _COMMAND_SEGMENTS:
                # A command too long to follow.
                ctx.add(_unchecked(text), text[seg.start:seg.start + 300])
                break
            if seg.before not in ("&&", "|", "|&") and state.restore is not None:
                state.cwds, state.restore = state.restore, None
            if seg.funchead or (not seg.words and not seg.redirs):
                prev_lit = None
                continue
            stdin = None
            if seg.before in ("|", "|&"):
                stdin = prev_lit if prev_lit is not None else _UNKNOWN_IN
            else:
                pipe = []
            prev_lit = _segment(ctx, seg, state, text, stdin, pipe)
    finally:
        ctx.nest -= 1


def _bind_loop(ctx: _Ctx, state: _State, words):
    """``for f in a b c``: Wisp checks the body once, with ``$f`` set to the
    item that would need the strongest question."""
    if not words:
        return
    name = words[0].plain()
    if not name or not _NAME_RE.fullmatch(name):
        return
    if len(words) < 2 or words[1].plain() != "in":
        state.env[name] = None  # the script's own arguments: unknown
        return
    best, best_rank = None, None
    for w in words[2:]:
        e = _expand(w, state)
        rank = (_PLACE_RANK.get(_write_place(ctx, state.cwds, e), 3), _reads_secret(ctx, state.cwds, e),
                e.unres or e.dyn >= 0)
        if best_rank is None or rank > best_rank:
            best, best_rank = e, rank
    if best is None:
        state.env[name] = None
    else:
        state.env[name] = best if (best.unres or best.dyn >= 0) else best.s


def _segment(ctx: _Ctx, seg: _Seg, state: _State, text: str, stdin, pipe=None):
    seg_text = text[seg.start:seg.end]
    # What runs inside $( ), backticks, <( ) and here-docs runs first.
    for w in seg.words:
        for body in w.subs:
            _shell(ctx, body, state.child())
    for r in seg.redirs:
        if r.target is not None:
            for body in r.target.subs:
                _shell(ctx, body, state.child())
        for body in r.subs:
            _shell(ctx, body, state.child())
    words = seg.words
    i = 0
    while i < len(words):
        p = words[i].plain()
        if p in _KEYWORDS:
            i += 1
            continue
        if p == "function" and i + 1 < len(words):
            i += 2
            continue
        break
    head = words[i].plain() if i < len(words) else None
    if head in ("for", "select"):
        _bind_loop(ctx, state, words[i + 1:])
        return None
    if head == "case":
        state.case += 1
        return None
    if head == "esac":
        state.case = max(0, state.case - 1)
        return None
    if state.case and seg.after == ")" and seg.before != "(":
        return None  # a case pattern
    hijack = False
    assigns = []
    while i < len(words):
        a = words[i].assignment()
        if a is None:
            break
        assigns.append(a)
        if a[0] in _HIJACK:
            hijack = True
        i += 1
    if i >= len(words):
        for name, value_parts in assigns:
            tmp = _Word(0)
            tmp.parts = value_parts
            value = _expand(tmp, state)
            state.env[name] = value if (value.unres or value.dyn >= 0) else value.s
            if name in _HIJACK:
                state.hijack = True
    ews = [_expand(w, state) for w in words[i:]]
    for r in seg.redirs:
        if r.op in ("<<", "<<-", "<<~"):
            stdin = r.body if r.body is not None else ""
        elif r.op == "<<<" and r.target is not None:
            t = _expand(r.target, state)
            stdin = t.s if not t.unres else _UNKNOWN_IN
        elif r.op == "<" and r.target is not None:
            stdin = _expand(r.target, state)
    c = _Cmd(ctx, state, ews, seg_text, stdin, hijack)
    if pipe is not None:
        c.pipe = tuple(pipe)
    c.run()
    if pipe is not None and len(pipe) < 128:
        pipe.extend(_feed(c))
    for r in seg.redirs:
        if r.target is None or r.op in ("<<", "<<-", "<<~", "<<<"):
            continue
        t = _expand(r.target, state)
        if r.op in (">&", "<&") and (t.s.isdigit() or t.s == "-"):
            continue  # 2>&1: one output joined to another, nothing written
        if r.op in ("<", "<&"):
            if _reads_secret(ctx, c.cwds, t):
                c.money("Read passwords or keys")
            continue
        if r.op == "<>" and _reads_secret(ctx, c.cwds, t):
            c.money("Read passwords or keys")
        v = _path_verdict(ctx, c.cwds, [t], seg_text, c.name or "files")
        if v is not None:
            c.out.append(v)
        _note_written(ctx, c.cwds, t, c.literal if r.op in (">", ">|", "&>") else None)
    if c.name not in _KEEPS_TEXT:
        for w in c.writes:
            _note_written(ctx, c.cwds, w, c.stdin if c.name == "tee" and isinstance(c.stdin, str) else None)
    for v in c.out:
        ctx.add(v, seg_text)
    if c.name in ("cd", "pushd", "popd") and ews:
        _change_dir(state, c.name, ews[1:], seg.after, any(n == "CDPATH" for n, _ in assigns))
    return c.literal


# Programs that print the files in the folder they run in when given none.
_LISTS_HERE = frozenset({"ls", "find", "fd", "fdfind", "tree", "du", "exa", "eza", "lsd", "rg"})


def _literal_paths(text: str) -> list:
    """The words of known text, as xargs splits them, as paths."""
    return [_tool_word(x.strip("'\"")) for x in text.split()[:64] if x.strip("'\"")]


def _feed(c) -> list:
    """BLD-03: what a command may print for the next one in a pipe to use as
    paths: its known text, or each path it names and everything in each
    folder it names (``find ~/.ssh | xargs cat``)."""
    if isinstance(c.literal, str):
        return _literal_paths(c.literal)
    paths = [a for a in c.args if a.s and not a.s.startswith("-") and _is_pathlike(a)]
    if not paths and c.name in _LISTS_HERE:
        paths = [_lit(".")]
    out = []
    for a in paths[:32]:
        out.append(a)
        if a.fixed and not a.unres:
            base = a.s.rstrip("/")
            out.append(_W(base + "/" + _SUB, len(base) + 1, "u", True))
    return out


# Commands that change a file's mode, owner, times or attributes, or make a
# folder, but never a file's text: a script body Wisp already knows stays
# known, so `chmod +x x.sh && ./x.sh` is read as before.
_KEEPS_TEXT = frozenset({"chmod", "chown", "chgrp", "chattr", "setfacl", "setfattr", "touch", "mkdir", "mkfifo"})


def _note_written(ctx: _Ctx, cwds, w: _W, body):
    """Remember what this command writes into a file it may run later."""
    if w.dyn >= 0 or w.unres:
        ctx.written[""] = None  # somewhere Wisp cannot tell
        return
    for cand in _cands(cwds, w):
        if cand is None:
            ctx.written[""] = None
            continue
        key = _norm(cand)
        if key in ctx.written and ctx.written[key] != body:
            body = None
        ctx.written[key] = body if isinstance(body, str) else None


def _change_dir(state: _State, name: str, args, after, cdpath=False):
    pos = [a for a in args if not a.s.startswith("-") or a.s == "-"]
    old = state.cwds[0] if len(state.cwds) == 1 else None
    cdpath = cdpath or state.env.get("CDPATH", "CDPATH" in state.env)
    if name == "popd" or (pos and pos[0].s == "-") or (name == "pushd" and not pos):
        new = [None]
    elif cdpath and pos and not pos[0].s.startswith(("/", "./", "../")) and pos[0].s not in (".", ".."):
        new = [None]  # SEC-01: CDPATH can send a plain name anywhere
    elif not pos:
        new = [os.path.normpath(str(HOME))]
    else:
        w = pos[0]
        new = []
        for cand in _cands(state.cwds, w):
            if cand is None:
                new.append(None)
            elif w.dyn >= 0 or _SUB in cand:
                at = _dyn_at(cand, w)
                new.append(_prefix_dir(cand, at) + "/" + _SUB)
            else:
                new.append(os.path.normpath(cand))
    state.set_cwds(new, after == "&&")
    one = state.cwds[0] if len(state.cwds) == 1 else None
    state.env["OLDPWD"] = old if old and _SUB not in old else None
    state.env["PWD"] = one if one and _SUB not in one else None


_SELF_MENTION_CACHE = {}


def _self_mention(command: str):
    home = os.path.normpath(str(HOME))
    rx = _SELF_MENTION_CACHE.get(home)
    if rx is None:
        homes = {re.escape(home), re.escape(os.path.realpath(home))}
        rx = re.compile(r"(?:~|\$HOME|\$\{HOME\}|" + "|".join(homes) + r")[\"']?/[\"']?(?:" + _SELF_NAMES + ")")
        _SELF_MENTION_CACHE.clear()
        _SELF_MENTION_CACHE[home] = rx
    return rx.search(command)


def _is_read_only_mention(command: str) -> bool:
    """A plain look at a file in Will's own places: cat, ls, grep and the like
    with nothing else going on."""
    toks = _lex(command)
    words = [t for t in toks if isinstance(t, _Word)]
    if len(words) != len(toks) or not words or any(w.subs for w in words):
        return False
    first = words[0].plain()
    return first in ("cat", "ls", "grep", "rg", "head", "tail", "less", "stat")


def _combine(found, detail: str) -> Verdict | None:
    top = _strongest([v for v, _ in found])
    if top is None:
        return None
    focus = []
    # The lines that made the strongest verdict first (BLD-13, SEC-14), then
    # the parts of the command each verdict came from.
    for v, text in found:
        if v is top:
            for line in v.focus:
                if line not in focus:
                    focus.append(line)
    for v, text in found:
        if text not in focus:
            focus.append(text)
    if top.strength != "always":
        keys = sorted({f"{v.category}-{v.scope}" if v.scope else v.category for v, _ in found})
        if len(keys) > 1:
            # SEC-08: chained steps get a key of their own, so one Always
            # allow never covers whatever is chained to it.
            scope = "+".join(_clean(k) for k in keys)
            if len(scope) > 160:
                scope = f"multi-{_hash8(scope)}"
            top = replace(top, scope=scope)
    return replace(top, detail=detail, focus=tuple(focus))


# SEC-01, BLD-03: names that, next to a part Wisp could not work out, may
# still be a secret or Will's own settings.
_UNRES_SECRET = re.compile(_DOT + "(?:" + _SECRET_NAMES + r")|\.hermes/(?:\.env|auth)|approval\.key"
                           r"|\bid_(?:rsa|dsa|ecdsa|ed25519)(?:_sk)?(?![\w.-]*\.pub)\b")
_UNRES_SELF = re.compile(_DOT + "(?:" + _SELF_NAMES + ")")


def classify_command(command: str, cwd, settings: Settings) -> Verdict | None:
    """``cwd``: the folder the command starts in, or a list of the folders it
    may start in (None: unknown)."""
    command = command.strip()
    if not command:
        return None
    ctx = _Ctx(settings)
    found = []
    # D-2.05-5: the engine's approval route and its key, wherever they appear.
    if APPROVAL_GUARD.search(command):
        found.append((Verdict("always", "self", "Change Will’s own rules or settings", command),
                      APPROVAL_GUARD.search(command).group()))
    # Will's own places named anywhere, unless the command only looks at them.
    m = _self_mention(command)
    if m and not _is_read_only_mention(command):
        found.append((Verdict("always", "self", "Change Will’s own rules or settings", command), m.group()))
    starts = list(cwd) if isinstance(cwd, (list, tuple)) else [cwd]
    starts = [None if c is None else os.path.normpath(str(c)) for c in starts] or [None]
    state = _State(starts)
    _shell(ctx, command, state)
    if state.shared["unres"]:
        # A path built from parts Wisp could not work out: the names in the
        # command still count (SEC-01).
        m = _UNRES_SECRET.search(command)
        if m:
            found.append((Verdict("always", "money", "Read passwords or keys", command), m.group()))
        m = _UNRES_SELF.search(command)
        if m and not _is_read_only_mention(command):
            found.append((Verdict("always", "self", "Change Will’s own rules or settings", command), m.group()))
    return _combine(found + ctx.found, command)
