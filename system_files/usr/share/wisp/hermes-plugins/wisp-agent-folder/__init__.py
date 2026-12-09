"""Will's agent folder, ~/Will (Wisp Phase 6.01, D-6.01-1 to 4).

The folder is Will's brain in plain files, and editing them changes Will
(D-6.01-3). Hermes already reads three parts of it through links that
``/usr/libexec/wisp/wisp-agent-folder`` makes in ~/.hermes: Personality.md
(Hermes's SOUL.md), Memory (its notebooks) and Skills. This plugin adds the
rest: once per chat, and again whenever one of them changes, ``pre_llm_call``
tells Will where his folder is and passes on what you wrote in
Instructions.md (standing instructions, like a CLAUDE.md) and
How I use Wisp.md. Text inside ``<!-- -->`` comments is left out, so the
starter files add nothing until you write in them.
"""

from __future__ import annotations

import hashlib
import os
import re
import threading
from pathlib import Path

# Fixed: an environment variable that moved it would load Will's
# instructions from a folder wisp-autonomy doesn't protect (BLD-V03). Tests
# patch the module's value.
FOLDER = Path(os.path.expanduser("~/Will"))
# Enough for a long CLAUDE.md, not enough to drown a chat.
LIMIT = 8000

ABOUT = """[Wisp] Your folder is {folder}: your brain as plain files the user can read and edit.
- Personality.md: who you are (already part of your instructions).
- Instructions.md and How I use Wisp.md: the user's standing instructions and what they use this computer for (below, when they wrote any).
- Memory/: your notebooks, USER.md ("About you") and MEMORY.md ("Will's notes"); change them with your memory tool.
- Skills/: your skills; Recordings/: jobs the user recorded to teach you.
- Current.md and History/: your recent memory, what you and the user did lately (Wisp keeps it; set your chat's line with wisp_recent).
- Projects.md, Skills.md, Crons.md and MCP apps.md: lists Wisp keeps up to date. Change jobs with your cron tools and apps in Settings, never by editing the lists.
Change Personality.md or Instructions.md only when the user asks you to."""


def _comments_out(text: str) -> str:
    return re.sub(r"<!--.*?(-->|$)", "", text, flags=re.S)


def _read(name: str) -> str:
    """The file without comments and without a heading alone; '' if that leaves nothing."""
    try:
        text = (FOLDER / name).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    text = _comments_out(text).strip()
    if not re.sub(r"(?m)^#.*$", "", text).strip():
        return ""
    if len(text) > LIMIT:
        text = text[:LIMIT].rstrip() + "\n[… cut: the file is longer than Wisp passes on]"
    return text


def note() -> str:
    parts = [ABOUT.format(folder=str(FOLDER).replace(os.path.expanduser("~"), "~", 1))]
    for name, title in (("Instructions.md", "The user's instructions for you"),
                        ("How I use Wisp.md", "How the user uses Wisp")):
        text = _read(name)
        if text:
            parts.append(f"{title} ({name} in your folder):\n{text}")
    return "\n\n".join(parts)


# What each chat was last told (a hash), so the note goes once per chat and
# again only when the files change.
_told: dict[str, str] = {}
_lock = threading.Lock()


def _on_pre_llm_call(session_id: str = "", **_kwargs):
    text = note()
    digest = hashlib.sha256(text.encode()).hexdigest()
    key = session_id or "default"
    with _lock:
        if _told.get(key) == digest:
            return None
        first = key not in _told
        _told[key] = digest
        if len(_told) > 500:
            _told.pop(next(iter(_told)))
    if not first:
        text = "[Wisp] The user changed a file in your folder; this replaces what you were told before.\n\n" + text
    return {"context": text}


def register(ctx):
    ctx.register_hook("pre_llm_call", _on_pre_llm_call)
