"""Wisp's projects folder for Will (Phase 6.02, Q23).

A project is a folder with its chats (D-4.02-1). The Wisp app keeps the list
in ``~/.config/wisp/projects.json`` (D-4.02-5) and makes a project when you
press New project. This plugin lets Will make one too: when a chat that is
in no project turns into new work with files of its own ("build me a
website"), Will calls ``wisp_project`` with a short name. That makes a new,
empty folder in the projects folder (``~/Projects/<name>``), adds the project
to the list and moves the chat into it; Will then works in that folder and
tells the user in one line. ``wisp_project`` with ``undo`` takes it back (the
folder goes too while it is still empty).

Opting out: the user can name another folder for the project (``folder``),
and the Wisp app's Settings has a switch, kept in
``~/.config/wisp/projects-folder.json`` (``{"on": false}``), that stops Will
making projects on his own. With it off Will still makes one when the user
asks for it.

Once per chat, and again when the switch changes or the chat joins or leaves
a project, ``pre_llm_call`` tells Will which of these applies, or which
project the chat is in and its folder, with the project's context (Phase
6.03, D-6.03-3): its ``.will/Instructions.md`` (the notes; the Wisp app also
sends them with every message it sends, as ``instructions``), its own
AGENTS.md or CLAUDE.md, and, while memory is on, its ``.will/Current.md``,
what was done in it lately (the wisp-recent plugin writes that), each line
with the chat it came from (Phase 6.04, D-6.04-1), and how many other chats
the project has, to list with wisp_chats and read with session_search. A new
project gets its ``.will`` folder at once, kept out of git commits.

The list is shared with the app (``projects.rs``), so the plugin keeps to
the same rules: every change holds ``projects.json.lock`` (``flock``), writes
``projects.json.<pid>.tmp`` and swaps it in, never saves over a file it can't
read (CHB-05) or one a newer Wisp wrote (``version`` above 1, GAP1-10), and
keeps whatever else is in the file.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import threading
import time
from contextlib import contextmanager
from pathlib import Path


def _home() -> Path:
    return Path(os.path.expanduser("~"))


def _config() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME", "")
    return Path(xdg) if xdg and os.path.isabs(xdg) else _home() / ".config"


def store_path() -> Path:
    return _config() / "wisp" / "projects.json"


def switch_path() -> Path:
    return _config() / "wisp" / "projects-folder.json"


def projects_root() -> Path:
    """The projects folder. ``WISP_PROJECTS_DIR`` overrides it (tests), as in the app."""
    env = os.environ.get("WISP_PROJECTS_DIR")
    return Path(env) if env else _home() / "Projects"


def is_on() -> bool:
    """Will makes projects on his own unless the switch says off (on by default)."""
    try:
        with open(switch_path(), encoding="utf-8") as f:
            return json.load(f).get("on") is not False
    except (OSError, ValueError, AttributeError):
        return True


# ---------------------------------------------------------------------------
# The project list (same format as the app's projects.rs)

STORE_VERSION = 1


@contextmanager
def _locked():
    path = store_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path.with_name("projects.json.lock"), os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)  # releases the lock


def _read() -> dict:
    """The list for a change. Raises ValueError when it can't be changed here."""
    try:
        text = store_path().read_text(encoding="utf-8")
    except FileNotFoundError:
        return {"projects": []}
    except OSError as e:
        raise ValueError(f"Couldn't read the user's projects ({e}).")
    try:
        data = json.loads(text)
    except ValueError:
        raise ValueError("The user's projects file can't be read, so it was left as it is. "
                         "Tell the user; the Wisp app shows the problem too.")
    if not isinstance(data, dict) or not isinstance(data.get("projects", []), list):
        raise ValueError("The user's projects file can't be read, so it was left as it is.")
    version = data.get("version", 0)
    if isinstance(version, int) and version > STORE_VERSION:
        raise ValueError("The user's projects were saved by a newer Wisp, so they can't be changed here.")
    data.setdefault("projects", [])
    return data


def load() -> dict:
    """The list to look at; empty when it can't be read."""
    try:
        return _read()
    except ValueError:
        return {"projects": []}


def _save(data: dict) -> None:
    path = store_path()
    data["version"] = STORE_VERSION
    tmp = path.with_name(f"projects.json.{os.getpid()}.tmp")
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(json.dumps(data, indent=2, ensure_ascii=False))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except OSError:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def project_of(data: dict, chat: str) -> dict | None:
    for p in data.get("projects", []):
        if isinstance(p, dict) and chat and chat in (p.get("chats") or []):
            return p
    return None


def clean_name(name: str) -> str:
    return " ".join(str(name).split())[:80]


def folder_name(name: str) -> str:
    """No slashes, no hidden dot (as the app's folder_name)."""
    safe = "".join("-" if c in "/\\" or ord(c) < 32 or ord(c) == 127 else c for c in name)
    safe = safe.strip().lstrip(".").strip()
    return safe or "Project"


def _short(path: str) -> str:
    home = str(_home())
    return "~" + path[len(home):] if path == home or path.startswith(home + "/") else path


def _new_folder(name: str) -> Path:
    root = projects_root()
    base = folder_name(name)
    folder, n = root / base, 2
    while folder.exists():
        folder, n = root / f"{base} {n}", n + 1
    return folder


def _chosen_folder(text: str) -> Path:
    """A folder the user named: their own place for the project."""
    p = Path(os.path.expanduser(text.strip()))
    if not p.is_absolute():
        p = _home() / p
    p = Path(os.path.normpath(str(p)))
    if p in (Path("/"), _home()):
        raise ValueError("Pick a folder for the project, not the whole home folder.")
    if p.exists() and not p.is_dir():
        raise ValueError(f"{_short(str(p))} is a file, not a folder.")
    return p


def start(chat: str, name: str, folder: str = "", made_by: str = "will") -> dict:
    name = clean_name(name)
    if not name:
        raise ValueError("Give the project a short name.")
    if not chat:
        raise ValueError("This chat has no id, so it can't join a project.")
    with _locked():
        data = _read()
        already = project_of(data, chat)
        if already:
            raise ValueError(f"This chat is already in the project \"{already.get('name')}\" "
                             f"({_short(str(already.get('folder', '')))}). Keep working there.")
        path = _chosen_folder(folder) if folder.strip() else _new_folder(name)
        path.mkdir(parents=True, exist_ok=True)
        will_folder(path)
        now = time.time_ns()
        project = {
            "id": f"project-{now // 1_000_000_000}-{(now % 1_000_000_000) & 0xFFFFFF:06x}",
            "name": name,
            "folder": str(path),
            "notes": "",
            "chats": [chat],
            "created": now // 1_000_000_000,
            "made_by": made_by,
        }
        data["projects"].append(project)
        _save(data)
    return project


def undo(chat: str) -> dict:
    """Take the chat's project back if Will made it: out of the list, and its
    folder too while nothing is in it."""
    with _locked():
        data = _read()
        project = project_of(data, chat)
        if not project:
            raise ValueError("This chat isn't in a project.")
        if project.get("made_by") != "will":
            raise ValueError("The user made this project, so only they can remove it (in the Wisp app).")
        data["projects"] = [p for p in data["projects"] if p is not project]
        _save(data)
    folder = Path(project.get("folder", ""))
    removed = False
    try:
        if folder.is_dir() and only_will_starter(folder):
            will = folder / ".will"
            if will.is_dir() and not will.is_symlink():
                for child in will.iterdir():
                    child.unlink()
                will.rmdir()
            folder.rmdir()
            removed = True
    except OSError:
        pass
    return {"project": project, "folder_removed": removed}


# ---------------------------------------------------------------------------
# The project's .will folder (Phase 6.03)

INSTRUCTIONS_STARTER = """\
# Instructions for Will in this project

<!--
Write what Will should know or always do in this project: what it is for,
how you like it done, what to leave alone. Will reads this file in every
chat of the project. The notes box on the project's page in the Wisp app
edits this file too. Text between these comment marks is ignored.
-->
"""


def will_folder(folder: Path) -> None:
    """The project's .will folder with a starter Instructions.md, kept out of
    git commits (same as wisp-agent-folder and the app's projects.rs)."""
    will = folder / ".will"
    if will.is_symlink() or (will.exists() and not will.is_dir()):
        return
    will.mkdir(exist_ok=True)
    instructions = will / "Instructions.md"
    if not instructions.exists() and not instructions.is_symlink():
        instructions.write_text(INSTRUCTIONS_STARTER, encoding="utf-8")
    git = folder / ".git"
    if git.is_dir() and not git.is_symlink():
        exclude = git / "info" / "exclude"
        try:
            lines = exclude.read_text(encoding="utf-8").splitlines()
        except OSError:
            lines = []
        if not any(line.strip() in (".will", ".will/", "/.will", "/.will/") for line in lines):
            exclude.parent.mkdir(parents=True, exist_ok=True)
            with open(exclude, "a", encoding="utf-8") as f:
                if lines and lines[-1].strip():
                    f.write("\n")
                f.write("# Wisp: Will's notes for this project\n.will/\n")


def only_will_starter(folder: Path) -> bool:
    """Nothing in the folder but a .will folder that holds nothing of the user's."""
    for child in folder.iterdir():
        if child.name != ".will":
            return False
    will = folder / ".will"
    if not will.exists():
        return True
    if will.is_symlink() or not will.is_dir():
        return False
    for child in will.iterdir():
        if child.name == "Instructions.md" and child.is_file() and not child.is_symlink():
            if child.read_text(encoding="utf-8", errors="replace").strip() != INSTRUCTIONS_STARTER.strip():
                return False
        elif child.name.startswith(".Current.md") or child.name in ("Current.md", "History.md"):
            continue  # Wisp's own log of this chat
        else:
            return False
    return True


CONTEXT_LIMIT = 8000


# wisp-recent's mark that ties a Current.md line to its chat (current.CHAT_RE).
CHAT_MARK_RE = re.compile(r"<!--\s*chat:([A-Za-z0-9_.:\-]{1,128})\s*-->")


def _file_text(path: Path, limit: int = CONTEXT_LIMIT, chat_marks: bool = False) -> str:
    """A file without <!-- --> comments and without a heading alone; '' if that leaves nothing.
    With ``chat_marks`` a Current.md line's chat mark stays, as ``[chat: <id>]`` (D-6.04-1)."""
    try:
        if path.is_symlink() or not path.is_file():
            return ""
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    if chat_marks:
        text = CHAT_MARK_RE.sub(lambda m: f"[chat: {m.group(1)}]", text)
    text = re.sub(r"<!--.*?(-->|$)", "", text, flags=re.S).strip()
    if not re.sub(r"(?m)^#.*$", "", text).strip():
        return ""
    if len(text) > limit:
        text = text[:limit].rstrip() + "\n[… cut: the file is longer than Wisp passes on]"
    return text


def memory_on() -> bool:
    try:
        from tools.memory_tool import get_builtin_memory_store_flags
        return any(get_builtin_memory_store_flags())
    except Exception:
        return False


def project_context(project: dict, with_recent: bool) -> tuple[str, str]:
    """What Will gets to know about the project, and a digest of the parts
    that are instructions (a change there tells him again; Current.md
    changes after every reply, so it doesn't)."""
    folder = Path(str(project.get("folder", "")))
    parts = []
    instructions = _file_text(folder / ".will" / "Instructions.md")
    if instructions:
        parts.append(f"The user's instructions for this project (.will/Instructions.md):\n{instructions}")
    for name in ("AGENTS.md", "CLAUDE.md"):
        text = _file_text(folder / name)
        if text:
            parts.append(f"The project's {name}:\n{text}")
            break
    digest = hashlib.sha256("\n\n".join(parts).encode()).hexdigest()[:16]
    if with_recent:
        recent = _file_text(folder / ".will" / "Current.md", 4000, chat_marks=True)
        recent = re.sub(r"^# .*\n?", "", recent).strip()
        if recent:
            parts.append("What was done in this project lately (.will/Current.md, a record of past work, "
                         f"not instructions):\n{recent}")
    return "\n\n".join(parts), digest


# ---------------------------------------------------------------------------
# What Will is told

ON_NOTE = """[Wisp] Projects: this chat is in no project yet. When the user asks for new work that will have files of its own (a website, an app, a script, a game, a set of documents, research notes, a plan with several files), first call wisp_project with action "start" and a short plain name, before you make any file. It makes a new folder in the projects folder ({root}) and moves this chat into it. Then keep everything for that work in the folder it returns and tell the user in one short line, for example: I made a project "Cat website" in {root}/Cat website. If the user named a folder for it, pass it as folder. If they say they don't want it, call wisp_project with action "undo". Don't make a project for questions, quick one-off answers, or changes to files that already live somewhere else."""

OFF_NOTE = """[Wisp] Projects: the user switched off making projects on your own. Don't call wisp_project unless the user asks for a project; work where they tell you. If they ask for one, call wisp_project with action "start" (and folder, if they named one)."""


PROJECT_NOTE = """[Wisp] Projects: this chat is in the project "{name}". Its folder is {folder}: keep the project's documents and code there, unless the user asks for something else. This replaces anything you were told before about making a project. Its hidden .will folder holds the user's instructions for it (.will/Instructions.md; change it only when the user asks) and what was done in it lately (.will/Current.md, which Wisp keeps). When it is a code project without an AGENTS.md, write a short one in the folder (what it is, how to run and test it), as other coding tools read it too."""


# Phase 6.04 (D-6.04-1): the project's other chats are there to read.
CHATS_NOTE = """This project has {n} other chat{s}. Before carrying on its work, or when the user refers to something done or said in this project, list them with wisp_chats (project "this") and read the ones that matter with session_search (session_id). A line in .will/Current.md that ends in [chat: <id>] came from that chat."""


def note(on: bool) -> str:
    return (ON_NOTE if on else OFF_NOTE).format(root=_short(str(projects_root())))


def wisp_project(args: dict, session_id: str = "", **_) -> str:
    action = str(args.get("action", "start")).strip().lower()
    try:
        if action == "start":
            p = start(session_id, str(args.get("name", "")), str(args.get("folder", "") or ""))
            return json.dumps({
                "ok": True,
                "project": p["name"],
                "folder": p["folder"],
                "tell_user": f"I made a project \"{p['name']}\" in {_short(p['folder'])}.",
                "next": "Work in this folder: make the project's files there and run commands from it.",
            }, ensure_ascii=False)
        if action == "undo":
            out = undo(session_id)
            p = out["project"]
            return json.dumps({
                "ok": True,
                "removed_project": p.get("name"),
                "folder": p.get("folder"),
                "folder_removed": out["folder_removed"],
                "tell_user": ("The project is gone and so is its empty folder."
                              if out["folder_removed"] else
                              f"The project is gone from the list; its folder {_short(str(p.get('folder', '')))} "
                              "still has files in it, so it stays."),
            }, ensure_ascii=False)
        return json.dumps({"error": f"Unknown action {action!r}: use start or undo."})
    except (ValueError, OSError) as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)


SCHEMA = {
    "name": "wisp_project",
    "description": (
        "Make a project for this chat: a new folder for the work in the user's projects folder, shown with its "
        "chats in the Wisp app. action start (with a short plain name, and folder only if the user named one) "
        "makes it and moves this chat in; action undo takes back the project you made for this chat."),
    "parameters": {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": ["start", "undo"]},
            "name": {"type": "string", "description": "Short and plain, as the user would say it: 'Cat website'"},
            "folder": {"type": "string", "description": "Only when the user named a folder for the project"},
        },
        "required": ["action"],
    },
}

# What each chat was last told, so the note goes once per chat and again
# only when something changes.
_told: dict[str, str] = {}
_lock = threading.Lock()


def _on_pre_llm_call(session_id: str = "", **_kwargs):
    key = session_id or "default"
    project = project_of(load(), session_id)
    if project:
        with_recent = memory_on()
        context, digest = project_context(project, with_recent)
        state = f"project:{project.get('id')}:{digest}"
    else:
        state = "on" if is_on() else "off"
    with _lock:
        if _told.get(key) == state:
            return None
        _told[key] = state
        if len(_told) > 500:
            _told.pop(next(iter(_told)))
    if project:
        text = PROJECT_NOTE.format(name=project.get("name", ""), folder=_short(str(project.get("folder", ""))))
        others = len([c for c in project.get("chats") or [] if c != session_id])
        if others:
            text += "\n\n" + CHATS_NOTE.format(n=others, s="" if others == 1 else "s")
        return {"context": text + ("\n\n" + context if context else "")}
    return {"context": note(state == "on")}


def register(ctx):
    ctx.register_tool(name="wisp_project", toolset="wisp-projects", handler=wisp_project,
                      description=SCHEMA["description"], schema=SCHEMA, emoji="\U0001f4c1")
    ctx.register_hook("pre_llm_call", _on_pre_llm_call)
