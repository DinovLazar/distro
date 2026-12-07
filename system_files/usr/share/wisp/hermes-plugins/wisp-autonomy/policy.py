"""Which of Will's steps need the user's yes (D-2.01-4).

Three levels, picked by the user (Balanced by default):

- Careful: Will reads, searches and opens things freely; every change asks.
- Balanced: reading, searching, opening apps and working inside the free
  folders (the agent and projects folders) are free; installing apps,
  changing settings, editing files elsewhere, sending email or messages and
  posting online ask.
- Free: Will acts freely, except for the always-ask list.

Always asks, on every level: deleting files, admin or system changes (sudo,
rpm-ostree), anything with money or passwords, and changes to Will's own
rules.

``decide()`` returns ``None`` (go ahead) or a ``Verdict``. A verdict's rule key
tells the popup which buttons to show: ``wisp-ask:<category>:<scope>`` gets
Deny, Allow and Always allow; ``wisp-always:<category>`` gets Deny and Allow
once (the user, 5 Dec 2026). "Always allow" is remembered by Hermes for that
rule key, so the scope keeps it narrow: one program and what it does
(``flatpak-install``), one folder (``Documents``) or one tool.

This is a best-effort reading of tool calls, not a sandbox: a command can hide
what it does. Hermes's own dangerous-command check and its hard blocklist stay
on underneath.
"""

from __future__ import annotations

import json
import os
import re
import shlex
from dataclasses import dataclass, replace
from pathlib import Path

CAREFUL, BALANCED, FREE = "careful", "balanced", "free"
LEVELS = (CAREFUL, BALANCED, FREE)
DEFAULT_LEVEL = BALANCED

# Where the user's choice is kept until the settings app exists (Part 4).
# {"level": "balanced", "free_folders": ["~/Some/folder"]}
SETTINGS_PATH = "~/.config/wisp/autonomy.json"

# The free folders (D-2.01-4): Will's agent folder (Phase 6.01, D-6.01-1) and
# the projects folder (Phase 6.02), plus the folder of every project in the
# Wisp app's list (a project can use a folder of the user's choosing). The
# files in ~/Will that steer Will stay "self" places: those always ask.
AGENT_FOLDER = "~/Will"
PROJECTS_LIST = "~/.config/wisp/projects.json"


def projects_folder() -> str:
    return os.environ.get("WISP_PROJECTS_DIR") or "~/Projects"


def project_folders(path: str | None = None) -> list[str]:
    """The folders of the user's projects, inside the home folder only (never
    the home folder itself)."""
    path = os.path.expanduser(path or os.environ.get("WISP_PROJECTS_LIST", PROJECTS_LIST))
    try:
        with open(path, encoding="utf-8") as f:
            projects = json.load(f).get("projects") or []
    except (OSError, ValueError, AttributeError):
        return []
    home = Path(os.path.expanduser("~"))
    out = []
    for p in projects:
        folder = p.get("folder") if isinstance(p, dict) else None
        if not isinstance(folder, str) or not folder:
            continue
        f = Path(os.path.normpath(os.path.expanduser(folder)))
        if f.is_absolute() and home in f.parents:
            out.append(str(f))
    return out


def default_free_folders() -> tuple[str, ...]:
    return (AGENT_FOLDER, projects_folder(), *project_folders())


@dataclass(frozen=True)
class Settings:
    level: str = DEFAULT_LEVEL
    # The agent folder, the projects folder and each project's folder; see
    # default_free_folders. Tests pass their own.
    free_folders: tuple[str, ...] = ()


@dataclass(frozen=True)
class Verdict:
    strength: str  # "always" (every level), "ask" (Careful, Balanced) or "careful" (Careful only)
    category: str
    title: str
    detail: str = ""
    scope: str = ""  # what "Always allow" covers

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
        """
        detail = self.detail.strip()
        if len(detail) > 600:
            detail = detail[:599] + "…"
        tag = f"[wisp-always:{self.category}]" if self.strength == "always" else "[wisp-ask]"
        return "\n".join(part for part in (self.title, detail, tag) if part)


def load_settings(path: str | None = None) -> Settings:
    path = os.path.expanduser(path or os.environ.get("WISP_AUTONOMY_SETTINGS", SETTINGS_PATH))
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return Settings(free_folders=default_free_folders())
    if not isinstance(data, dict):
        data = {"level": CAREFUL}
    level = str(data.get("level", DEFAULT_LEVEL)).lower()
    if level not in LEVELS:
        level = CAREFUL  # an unreadable choice falls back to the safest level
    folders = data.get("free_folders") or []
    if not isinstance(folders, list):
        folders = []
    own = tuple(str(f) for f in folders if isinstance(f, str))
    return Settings(level=level, free_folders=default_free_folders() + own)


def decide(tool_name: str, args: dict, settings: Settings) -> Verdict | None:
    verdict = classify(tool_name, args, settings)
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
# Paths

HOME = Path(os.path.expanduser("~"))

# Inside the home folder, but holding passwords, keys or payment details.
SECRET_PLACES = (
    ".ssh", ".gnupg", ".password-store", ".local/share/keyrings", ".pki",
    ".mozilla", ".config/google-chrome", ".config/chromium", ".config/BraveSoftware",
    ".var/app/org.mozilla.firefox", ".var/app/com.google.Chrome",
    ".var/app/org.chromium.Chromium", ".netrc", ".git-credentials", ".docker/config.json",
)
# Will's own rules and engine settings: only the user changes these.
SELF_PLACES = (".hermes", ".config/wisp", ".local/share/gnome-shell/extensions/wisp-spotlight@dinovlazar.github.io",
               # What self-building made live and its record: only an approved
               # change (wisp_build_apply) may touch these (Phase 4.06).
               ".local/share/wisp/workshop-live", ".local/state/wisp",
               # Will's agent folder (Phase 6.01): the files that steer him.
               # His skills and recordings in it are ordinary files.
               "Will/Personality.md", "Will/Instructions.md", "Will/How I use Wisp.md", "Will/Memory")
# Will's workshop, where he drafts changes to Wisp (Phase 4.06). With
# self-building on, drafting there is like working in a free folder: nothing
# in it is live until you approve the change.
WORKSHOP = ".local/share/wisp/workshop"
SELF_BUILDING_SWITCH = "~/.config/wisp/self-building.json"


def self_building_on() -> bool:
    """Self-building is off unless the switch file says on (D-0.00-6)."""
    path = os.path.expanduser(os.environ.get("WISP_SELF_BUILDING_SWITCH", SELF_BUILDING_SWITCH))
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f).get("on") is True
    except (OSError, ValueError, AttributeError):
        return False
# Places anyone may scribble in.
SCRATCH_PLACES = ("/tmp", "/var/tmp", "/dev/null", "/dev/stdout", "/dev/stderr")


def _resolve(path: str, cwd: Path) -> Path:
    p = Path(os.path.expanduser(path.strip().strip("'\"")))
    if not p.is_absolute():
        p = cwd / p
    return Path(os.path.normpath(str(p)))


def _under(p: Path, base: Path) -> bool:
    return p == base or base in p.parents


def place_of(path: str, cwd: Path, settings: Settings) -> str:
    """'self', 'secret', 'system', 'scratch', 'free' or 'home'."""
    p = _resolve(path, cwd)
    for rel in SELF_PLACES:
        if _under(p, HOME / rel):
            return "self"
    for rel in SECRET_PLACES:
        if _under(p, HOME / rel):
            return "secret"
    for scratch in SCRATCH_PLACES:
        if _under(p, Path(scratch)):
            return "scratch"
    for folder in settings.free_folders:
        if _under(p, _resolve(folder, HOME)):
            return "free"
    if _under(p, HOME / WORKSHOP) and self_building_on():
        return "free"
    if not _under(p, HOME):
        return "system"
    return "home"


def _path_verdict(paths: list[str], cwd: Path, settings: Settings, what: str) -> Verdict | None:
    """What writing to these paths needs. ``what`` is shown as the detail."""
    places = {place_of(p, cwd, settings) for p in paths if p}
    if "self" in places:
        return Verdict("always", "self", "Change Will’s own rules or settings", what)
    if "secret" in places:
        return Verdict("always", "money", "Touch passwords or keys", what)
    if "system" in places:
        return Verdict("always", "admin", "Change a system file", what)
    scope = _folder_scope([p for p in paths if p], cwd)
    if "home" in places:
        return Verdict("ask", "files", "Change files outside Will’s folders", what, scope)
    if "free" in places:
        return Verdict("careful", "files", "Change files", what, scope)
    return None  # scratch space only


def _folder_scope(paths: list[str], cwd: Path) -> str:
    """The top folder in the home folder these paths are in ("Documents")."""
    tops = set()
    for path in paths:
        p = _resolve(path, cwd)
        if _under(p, HOME) and p != HOME:
            tops.add(p.relative_to(HOME).parts[0])
        else:
            tops.add("home")
    return "+".join(sorted(tops))[:80]


# ---------------------------------------------------------------------------
# Tools

READ_ONLY_TOOLS = {
    "read_file", "search_files", "web_search", "web_extract", "vision_analyze", "video_analyze",
    "skills_list", "skill_view", "session_search", "todo_list", "clarify", "read_terminal",
    "read_window_below", "show_tip", "annotate_preview", "drive_preview", "desktop_preview",
    "focus_pane", "gui_tour", "setup_beat", "close_terminal", "set_theme", "delegate_task",
    "image_generate", "video_generate", "text_to_speech", "desktop_project",
    "browser_snapshot", "browser_console", "browser_get_images",
}
SEND_TOOLS = {"send_message", "discord_tool", "react_to_message"}
READ_ONLY_COMPUTER_ACTIONS = {"capture", "wait", "list_apps", "list_windows"}
# Wisp's own desktop tool (Phase 2.06, wisp-desktop plugin): looking is free.
READ_ONLY_DESKTOP_ACTIONS = {"screenshot", "windows", "wait"}
READ_ONLY_WORDS = re.compile(r"(^|_)(get|list|search|read|view|fetch|find|query|status|describe|show|lookup)(_|$)")


def classify(tool_name: str, args: dict, settings: Settings) -> Verdict | None:
    """The strongest rule this tool call falls under, before the level is applied."""
    verdict = _classify(tool_name or "", args, settings)
    if verdict and verdict.strength != "always" and not verdict.scope:
        verdict = replace(verdict, scope=_slug(tool_name or "tool"))
    return verdict


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9.+_-]+", "-", text.lower()).strip("-")[:80]


def _classify(name: str, args: dict, settings: Settings) -> Verdict | None:
    if name in READ_ONLY_TOOLS or name.startswith("kanban_"):
        return None
    if name == "terminal":
        cwd = _resolve(str(args.get("workdir") or os.environ.get("TERMINAL_CWD") or os.getcwd()), HOME)
        return classify_command(str(args.get("command", "")), cwd, settings)
    if name == "execute_code":
        return classify_code(str(args.get("code", "")))
    if name == "write_file":
        path = str(args.get("path", ""))
        return _path_verdict([path], _cwd(), settings, path)
    if name == "patch":
        return classify_patch(args, settings)
    if name == "browser_vault":
        return Verdict("always", "money", "Use a saved password", str(args.get("action", "")))
    if name.startswith("browser_"):
        return Verdict("careful", "browser", "Click or type in the browser", _short(args))
    if name == "computer_use":
        action = str(args.get("action", ""))
        if action in READ_ONLY_COMPUTER_ACTIONS:
            return None
        return Verdict("careful", "computer", "Use your mouse and keyboard", action.replace("_", " "))
    if name == "desktop":
        action = str(args.get("action", "")).lower()
        if action in READ_ONLY_DESKTOP_ACTIONS:
            return None
        detail = action.replace("_", " ")
        if action == "type":
            detail = f"Type: {str(args.get('text', ''))[:200]}"
        elif action == "key":
            detail = f"Press {args.get('keys', '')}"
        return Verdict("careful", "computer", "Use your mouse and keyboard", detail, "desktop")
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
        # Making a project's folder (Phase 6.02): free like the projects
        # folder itself, unless the user named a folder elsewhere.
        action = str(args.get("action", "start")).lower()
        name_ = " ".join(str(args.get("name", "")).split())[:80]
        if action == "undo":
            return Verdict("careful", "files", "Take back the project Will made", "", "projects")
        folder = str(args.get("folder", "") or "").strip()
        if folder:
            return _path_verdict([folder], HOME, settings, f"Make the project “{name_}” in {folder}")
        return Verdict("careful", "files", "Make a project", f"“{name_}” in {projects_folder()}", "projects")
    if name == "wisp_build_undo":
        return Verdict("always", "build", "Undo a change Will made to Wisp", str(args.get("id", "")))
    if name in ("memory", "skill_manage"):
        return Verdict("careful", "memory", "Save to Will’s memory" if name == "memory" else "Change Will’s skills",
                       _short(args))
    if name == "process_manage":
        return Verdict("careful", "run", "Stop or change a running program", _short(args))
    if name.startswith("mcp__"):
        parts = name.split("__")
        server, tool = (parts[1], "__".join(parts[2:])) if len(parts) > 2 else (name, name)
        if READ_ONLY_WORDS.search(tool.lower()):
            return None
        return Verdict("ask", f"mcp-{server}", f"Use {server}: {tool.replace('_', ' ')}", _short(args), _slug(tool))
    # A tool Wisp does not know yet.
    if READ_ONLY_WORDS.search(name.lower()):
        return None
    return Verdict("ask", "other", f"Use the {name.replace('_', ' ')} tool", _short(args))


def draft_summary() -> str:
    """What Will's draft in the workshop adds or changes, for the popup."""
    import subprocess
    try:
        p = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"],
                           cwd=HOME / WORKSHOP, capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return ""
    if p.returncode != 0:
        return ""
    words = {"A": "Adds", "?": "Adds", "M": "Changes", "D": "Removes", "R": "Renames"}
    lines = []
    for line in p.stdout.splitlines():
        code, path = line[:2].strip() or "M", line[3:].strip().strip('"')
        lines.append(f"{words.get(code[0], 'Changes')} {path}")
    if len(lines) > 8:
        lines = lines[:8] + [f"and {len(lines) - 8} more"]
    return "\n".join(lines)


def _cwd() -> Path:
    return _resolve(os.environ.get("TERMINAL_CWD") or os.getcwd(), HOME)


def _short(args: dict) -> str:
    try:
        text = json.dumps(args, ensure_ascii=False)
    except (TypeError, ValueError):
        text = str(args)
    return text if len(text) <= 300 else text[:299] + "…"


PATCH_FILE = re.compile(r"^\*\*\* (Add|Update|Delete) File: (.+)$", re.M)


def classify_patch(args: dict, settings: Settings) -> Verdict | None:
    paths = [str(args["path"])] if args.get("path") else []
    deleted = []
    for kind, path in PATCH_FILE.findall(str(args.get("patch", ""))):
        paths.append(path.strip())
        if kind == "Delete":
            deleted.append(path.strip())
    if deleted:
        return Verdict("always", "delete", "Delete files", "\n".join(deleted))
    return _path_verdict(paths, _cwd(), settings, "\n".join(paths))


CODE_DELETE = re.compile(r"\b(os\.(remove|unlink|rmdir|removedirs)|shutil\.rmtree|\.unlink\(|\.rmdir\(|send2trash)")
CODE_ADMIN = re.compile(r"\b(sudo|pkexec|rpm-ostree|bootc)\b")


def classify_code(code: str) -> Verdict | None:
    preview = code.strip()
    if CODE_ADMIN.search(code):
        return Verdict("always", "admin", "Run code that makes a system change", preview)
    if CODE_DELETE.search(code):
        return Verdict("always", "delete", "Run code that deletes files", preview)
    return Verdict("careful", "code", "Run a piece of code", preview)


# ---------------------------------------------------------------------------
# Shell commands

ADMIN_COMMANDS = {
    "sudo", "pkexec", "su", "doas", "run0", "rpm-ostree", "bootc", "ostree", "dnf", "dnf5", "yum", "rpm",
    "usermod", "useradd", "userdel", "groupadd", "groupdel", "mount", "umount", "fdisk", "parted",
    "sfdisk", "wipefs", "dd", "firewall-cmd", "setenforce", "grubby", "reboot", "shutdown", "poweroff",
    "halt", "modprobe", "insmod", "rmmod", "sysctl", "authselect", "update-crypto-policies",
}
DELETE_COMMANDS = {"rm", "rmdir", "unlink", "shred", "trash", "trash-put", "gio-trash", "srm", "wipe"}
SECRET_COMMANDS = {"passwd", "chpasswd", "secret-tool", "pass", "gopass", "keepassxc-cli", "bw", "op", "gnome-keyring-daemon"}
INSTALL_COMMANDS = {"pip", "pip3", "pipx", "npm", "pnpm", "yarn", "cargo", "brew", "gem", "go", "uv", "distrobox", "toolbox"}
SEND_COMMANDS = {"mail", "mailx", "sendmail", "mutt", "neomutt", "msmtp", "ssh", "scp", "sftp", "ftp", "wormhole", "rclone"}
OPEN_COMMANDS = {"xdg-open", "gtk-launch", "gnome-open", "kde-open", "open"}
READ_COMMANDS = {
    "ls", "cat", "head", "tail", "less", "more", "grep", "egrep", "fgrep", "rg", "fd", "locate", "which",
    "whereis", "type", "file", "stat", "wc", "uniq", "cut", "tr", "jq", "yq", "echo", "printf", "pwd",
    "whoami", "id", "date", "cal", "uptime", "uname", "df", "du", "free", "lsblk", "lscpu", "lsusb", "lspci",
    "ps", "pgrep", "top", "htop", "printenv", "tree", "basename", "dirname", "realpath", "readlink",
    "md5sum", "sha1sum", "sha256sum", "diff", "cmp", "column", "true", "false", "test", "[", "sleep",
    "man", "help", "journalctl", "ping", "ip", "ss", "nproc", "hostnamectl", "timedatectl", "localectl",
    "fastfetch", "neofetch", "inxi", "sensors", "env", "fc-list", "sort", "awk", "sed", "find", "git",
    "flatpak", "systemctl", "gsettings", "dconf", "nmcli", "curl", "wget", "gio", "gnome-extensions",
    "loginctl", "bluetoothctl", "wpctl", "pactl", "xdg-mime", "xdg-settings", "crontab",
    "cd", "pushd", "popd", "export", "source", ".", "set", "unset", "alias", "history", "clear",
}
GIT_READ = {"", "status", "log", "diff", "show", "remote", "rev-parse", "ls-files", "blame", "describe",
            "shortlog", "grep", "--version", "help", "fetch"}
# Words that only start the real command.
WRAPPERS = {"env", "nohup", "time", "nice", "ionice", "command", "exec", "builtin", "stdbuf", "setsid", "timeout", "xargs", "flatpak-spawn"}
# Commands that write to files named in their arguments.
WRITERS = {"touch", "mkdir", "chmod", "chown", "chgrp", "truncate", "tee", "ln", "cp", "mv", "install", "rsync", "unzip", "tar", "patch"}

# ;  &&  ||  |  &  newlines  $(  `  )  (but not the & in 2>&1 or &>file)
SEGMENT_SPLIT = re.compile(r"\|\||&&|;|\n|(?<![<>])&(?![>&])|\|(?!\|)|\$\(|`|\)")
REDIRECT = re.compile(r"(?<![0-9<])>>?\|?\s*([^\s;&|<>]+)")
ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")

# Strongest first; the first match decides.
_RANK = {"always": 3, "ask": 2, "careful": 1}


def _strongest(verdicts: list[Verdict | None]) -> Verdict | None:
    found = [v for v in verdicts if v is not None]
    if not found:
        return None
    return max(found, key=lambda v: _RANK[v.strength])


def classify_command(command: str, cwd: Path, settings: Settings) -> Verdict | None:
    command = command.strip()
    if not command:
        return None
    text = command if len(command) <= 600 else command[:599] + "…"

    # Mentions of Will's own settings anywhere in the command.
    if re.search(r"(~|\$HOME|" + re.escape(str(HOME)) + r")/(\.hermes|\.config/wisp)\b", command) or \
            re.search(r"(~|\$HOME|" + re.escape(str(HOME)) + r")/[\"']?Will/[\"']?(Personality\.md|Instructions\.md|How|Memory\b)",
                      command) or \
            re.search(r"\bhermes\s+(config|plugins|setup|update|uninstall)\b", command) or \
            re.search(r"\bwisp-workshop\s+(apply|undo|on|off|sync)\b", command):
        if not _is_read_only_mention(command):
            return Verdict("always", "self", "Change Will’s own rules or settings", text)

    verdicts: list[Verdict | None] = []
    for target in REDIRECT.findall(command):
        if not target.startswith("&"):
            verdicts.append(_path_verdict([target], cwd, settings, text))
    for segment in SEGMENT_SPLIT.split(command):
        verdicts.append(_classify_segment(segment, cwd, settings, text))
    return _strongest(verdicts)


def _is_read_only_mention(command: str) -> bool:
    words = _words(command)
    return bool(words) and words[0] in ("cat", "ls", "grep", "rg", "head", "tail", "less", "stat") and \
        not REDIRECT.search(command) and not re.search(r"[;|&]", command)


def _words(segment: str) -> list[str]:
    try:
        words = shlex.split(segment, comments=True)
    except ValueError:
        words = segment.split()
    # Drop leading VAR=value and wrapper words (and their option values).
    while words:
        w = words[0]
        if ASSIGNMENT.match(w):
            words = words[1:]
        elif w in WRAPPERS and not (w == "env" and len(words) == 1):
            words = words[1:]
            while words and (words[0].startswith("-") or words[0].replace(".", "").isdigit()):
                words = words[1:]
        else:
            break
    if words:
        words[0] = os.path.basename(words[0])
    return words


def _args(words: list[str]) -> list[str]:
    return [w for w in words[1:] if not w.startswith("-")]


def _classify_segment(segment: str, cwd: Path, settings: Settings, text: str) -> Verdict | None:
    verdict = _classify_words(_words(segment), cwd, settings, text)
    if verdict and verdict.strength != "always" and not verdict.scope:
        words = _words(segment)
        sub = next((w for w in words[1:] if not w.startswith("-")), "")
        scope = f"{words[0]}-{sub}" if re.fullmatch(r"[a-z][a-z0-9-]*", sub or "-") else words[0]
        verdict = replace(verdict, scope=_slug(scope))
    return verdict


def _classify_words(words: list[str], cwd: Path, settings: Settings, text: str) -> Verdict | None:
    if not words:
        return None
    cmd, rest = words[0], words[1:]
    sub = rest[0] if rest else ""
    flags = " ".join(rest)

    if cmd in ADMIN_COMMANDS:
        if cmd == "rpm-ostree" and sub in ("status", "db", "--version"):
            return None
        if cmd == "rpm" and not re.search(r"(^|\s)-[a-zA-Z]*[iUeF]|--(install|upgrade|erase|freshen)", flags):
            return None
        if cmd == "dnf" and sub in ("search", "info", "list", "repoquery", "provides"):
            return None
        return Verdict("always", "admin", "Make a change to the system (admin)", text)
    if cmd in DELETE_COMMANDS or (cmd == "gio" and sub in ("trash", "remove")):
        return Verdict("always", "delete", "Delete files", text)
    if cmd == "find" and re.search(r"(^|\s)-(delete|exec|execdir|ok|okdir)\b", flags):
        if re.search(r"-delete\b|-exec(dir)?\s+(rm|shred|unlink)\b", flags):
            return Verdict("always", "delete", "Delete files", text)
        return Verdict("ask", "run", "Run a command on many files", text)
    if cmd == "git" and sub == "clean":
        return Verdict("always", "delete", "Delete files", text)
    if cmd in ("bash", "sh", "zsh", "dash") and "-c" in rest:
        i = rest.index("-c")
        if i + 1 < len(rest):
            return classify_command(rest[i + 1], cwd, settings) or None
    if cmd in SECRET_COMMANDS or (cmd == "gpg" and "--export-secret" in flags):
        return Verdict("always", "money", "Touch passwords or keys", text)
    if cmd == "systemctl" and "--user" not in rest:
        if sub in ("status", "is-active", "is-enabled", "list-units", "list-unit-files", "show", "cat", "--version", ""):
            return None
        return Verdict("always", "admin", "Make a change to the system (admin)", text)
    if cmd == "flatpak":
        if "--system" in rest:
            return Verdict("always", "admin", "Install or remove an app for every user (admin)", text)
        if sub in ("install", "uninstall", "remove", "update", "upgrade", "remote-add", "remote-delete", "override"):
            return Verdict("ask", "install", "Install, update or remove an app", text)
        return None
    if cmd in INSTALL_COMMANDS:
        if (cmd in ("pip", "pip3", "pipx", "gem", "brew", "cargo", "go") and sub in ("install", "uninstall", "upgrade", "reinstall")) or \
                (cmd in ("npm", "pnpm", "yarn") and ("-g" in rest or "--global" in rest or sub == "global")) or \
                (cmd == "uv" and sub in ("tool", "pip")) or \
                (cmd in ("distrobox", "toolbox") and sub in ("create", "rm", "remove", "assemble", "upgrade")):
            return Verdict("ask", "install", "Install, update or remove software", text)
    if cmd in ("gsettings", "dconf"):
        if sub in ("set", "reset", "reset-recursively", "write", "load", "update"):
            return Verdict("ask", "settings", "Change a setting", text)
        return None
    if cmd == "gnome-extensions":
        if any(w.startswith("wisp-spotlight") for w in rest) and sub in ("disable", "uninstall", "reset"):
            return Verdict("always", "self", "Turn off Wisp’s own parts", text)
        if sub in ("enable", "disable", "install", "uninstall", "reset"):
            return Verdict("ask", "settings", "Change a setting", text)
        return None
    if cmd == "nmcli" and re.search(r"\b(up|down|modify|add|delete|connect|disconnect|radio|on|off)\b", flags):
        return Verdict("ask", "settings", "Change network settings", text)
    if cmd in ("timedatectl", "localectl", "hostnamectl") and sub.startswith("set-"):
        return Verdict("always", "admin", "Make a change to the system (admin)", text)
    if cmd == "systemctl" or cmd == "loginctl" and sub in ("enable-linger", "disable-linger"):
        if sub in ("status", "is-active", "is-enabled", "list-units", "list-unit-files", "show", "cat", ""):
            return None
        return Verdict("ask", "settings", "Change a background service", text)
    if cmd == "crontab" and sub not in ("-l",):
        return Verdict("ask", "settings", "Set up a repeating job", text)
    if cmd in ("xdg-mime", "xdg-settings") and sub in ("default", "set"):
        return Verdict("ask", "settings", "Change a default app", text)
    if cmd == "bluetoothctl" and re.search(r"\b(pair|remove|connect|disconnect|trust|power|block)\b", flags):
        return Verdict("ask", "settings", "Change Bluetooth settings", text)
    if cmd in SEND_COMMANDS:
        if cmd == "rclone" and sub in ("ls", "lsd", "lsl", "size", "about", "listremotes", "config"):
            return None
        return Verdict("ask", "send", "Send something to another computer", text)
    if cmd == "git" and sub == "push":
        return Verdict("ask", "send", "Post your code online (git push)", text)
    if cmd == "gh" and (re.search(r"\b(create|merge|close|comment|edit|delete|release|upload)\b", flags) or
                        re.search(r"-X\s*(POST|PUT|PATCH|DELETE)|--method\s+(POST|PUT|PATCH|DELETE)", flags)):
        return Verdict("ask", "send", "Post something on GitHub", text)
    if cmd in ("curl", "wget", "http", "xh"):
        if re.search(r"(^|\s)(-X\s*(POST|PUT|PATCH|DELETE)|--request\s+(POST|PUT|PATCH|DELETE)|-d\b|--data|-F\b|--form|-T\b|--upload-file|--post-data|--post-file|--json)", flags):
            return Verdict("ask", "send", "Send data to a website", text)
        out = _output_file(cmd, rest)
        if out:
            return _path_verdict([out], cwd, settings, text)
        return None
    if cmd in WRITERS or (cmd == "sed" and re.search(r"(^|\s)(-i|--in-place)", flags)):
        targets = _writer_targets(cmd, words)
        return _path_verdict(targets or ["."], cwd, settings, text)
    if cmd in OPEN_COMMANDS or (cmd == "gio" and sub == "open") or (cmd == "flatpak" and sub == "run"):
        return None
    if cmd == "git" and sub not in GIT_READ:
        return Verdict("careful", "run", "Run a command", text)
    if cmd in READ_COMMANDS:
        return None
    # Any other program: Careful asks, the rest let Hermes's own checks speak.
    return Verdict("careful", "run", "Run a command", text)


def _output_file(cmd: str, rest: list[str]) -> str | None:
    for i, w in enumerate(rest):
        if w in ("-o", "--output", "-O" if cmd == "wget" else "--never") and i + 1 < len(rest):
            return rest[i + 1]
        if w.startswith("--output="):
            return w.split("=", 1)[1]
    if cmd == "wget" or (cmd == "curl" and ("-O" in rest or "--remote-name" in rest)):
        return "."  # saves into the current folder
    return None


def _writer_targets(cmd: str, words: list[str]) -> list[str]:
    args = _args(words)
    if cmd in ("cp", "mv", "ln", "install", "rsync"):
        return args[-1:]
    if cmd in ("chmod", "chown", "chgrp"):
        return args[1:]
    if cmd == "sed":
        return args[1:]
    if cmd in ("unzip", "tar", "patch"):
        for i, w in enumerate(words):
            if w in ("-d", "-C", "--directory") and i + 1 < len(words):
                return [words[i + 1]]
        return ["."]
    return args
