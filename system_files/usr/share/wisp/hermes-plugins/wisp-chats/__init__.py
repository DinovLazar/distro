"""Will reads every old chat (Wisp Phase 6.04, D-6.04-1, D-6.04-2).

Hermes's own ``session_search`` already searches and reads past chats: every
chat from the Wisp app and the Super bar (Hermes's API server), phone chats,
scheduled jobs and the terminal live in the same ``state.db``. What it can't
do is list them: with no search words it shows only the ten newest, with no
way to page back, and it knows nothing of Wisp's projects. So "what did we
talk about last month?", "list my chats" or "read the other chats in this
project" had no answer.

``wisp_chats`` is that list: every chat, newest (or oldest) first, a page at a
time, with its title, when it started and was last active, where it came
from (Wisp, a phone app, a scheduled job, the terminal), its project and how
many messages it has. It can keep to one project (``"this"`` for the chat's
own), one kind of place, a stretch of time, or words in the title or first
message. Each chat comes with its ``session_id`` and link, so Will reads it
with ``session_search(session_id=…)`` and points the user to it; the Wisp
app shows the link as a button that opens the chat.

The tool only reads: it opens Hermes's store read-only, the way
``session_search`` does, and leaves out the same chats Hermes hides
(integrations, sub-agents, kanban workers). Phone chats can use it too: only
people on the phone allow list talk to Will (D-4.04-8). Like searching old
chats, it doesn't depend on the memory switch (D-4.05-2). Deleted chats are
gone from Hermes's store, so they are gone for Will too.
"""

from __future__ import annotations

import json
import logging
import os
import re
from datetime import datetime, timedelta
from pathlib import Path

logger = logging.getLogger(__name__)

# The chats Hermes's own session_search leaves out (tools/session_search_tool.py).
HIDDEN_SOURCES = ("kanban", "subagent", "tool")

# Where a chat came from, in the words the Wisp app uses (lib/chats.ts).
WISP_SOURCES = {"api_server", "desktop"}
SCHEDULED_SOURCES = {"cron"}
TERMINAL_SOURCES = {"cli", "tui", "oneshot", "local", "acp"}
OTHER_SOURCES = {"webhook"}
LABELS = {
    "api_server": "Wisp", "desktop": "Wisp", "cron": "Scheduled job", "cli": "Terminal", "tui": "Terminal",
    "oneshot": "Terminal", "local": "Terminal", "acp": "Code editor", "webhook": "Webhook",
    "bluebubbles": "iMessage", "whatsapp_cloud": "WhatsApp", "whatsapp": "WhatsApp", "msgraph_webhook": "Teams",
    "sms": "SMS",
}
KINDS = ("wisp", "phone", "scheduled", "terminal")

PAGE = 200            # rows read from Hermes's store at a time
SCAN_CAP = 10_000     # rows looked at in one call, at most
DEFAULT_LIMIT = 20
MAX_LIMIT = 50
PREVIEW = 160
CHAT_ID_RE = re.compile(r"^[A-Za-z0-9_.:\-]{1,128}$")


def _short(path: str) -> str:
    home = os.path.expanduser("~")
    return "~" + path[len(home):] if path == home or path.startswith(home + "/") else path


# ---------------------------------------------------------------------------
# Wisp's projects (read only; the app and wisp-projects keep the list)


def _projects_file() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME", "")
    base = Path(xdg) if xdg and os.path.isabs(xdg) else Path(os.path.expanduser("~/.config"))
    return base / "wisp" / "projects.json"


def projects() -> list[dict]:
    try:
        data = json.loads(_projects_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    items = data.get("projects", []) if isinstance(data, dict) else []
    return [p for p in items if isinstance(p, dict) and p.get("name")]


def project_by_chat(items: list[dict]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for p in items:
        for chat in p.get("chats") or []:
            if isinstance(chat, str):
                out.setdefault(chat, p)
    return out


def find_project(items: list[dict], wanted: str, current: str) -> dict | None:
    """``this`` is the chat's own project; otherwise a name (any case) or id."""
    wanted = " ".join(str(wanted).split())
    if wanted.lower() in ("this", "current", "this project"):
        return project_by_chat(items).get(current) if current else None
    for p in items:
        if str(p.get("id", "")) == wanted or str(p.get("name", "")).casefold() == wanted.casefold():
            return p
    return None


# ---------------------------------------------------------------------------
# Reading the chats


def kind_of(source: str) -> str:
    source = (source or "").lower()
    if source in WISP_SOURCES:
        return "wisp"
    if source in SCHEDULED_SOURCES:
        return "scheduled"
    if source in TERMINAL_SOURCES or not source:
        return "terminal"
    if source in OTHER_SOURCES:
        return "other"
    return "phone"  # Telegram, WhatsApp, Signal, Discord, Slack and the rest of Hermes's chat apps


def label_of(source: str) -> str:
    source = source or "cli"
    if source in LABELS:
        return LABELS[source]
    return source[:1].upper() + source[1:].replace("_", " ")


def parse_bound(value, now: datetime | None = None) -> float | None:
    """An ISO date or time, or a time back from now: 7d, 24h, 2w, 3m (months)."""
    if value is None or not str(value).strip():
        return None
    text = str(value).strip().lower()
    now = now or datetime.now()
    m = re.fullmatch(r"(\d{1,4})\s*([hdwm])", text)
    if m:
        n, unit = int(m.group(1)), m.group(2)
        step = {"h": timedelta(hours=n), "d": timedelta(days=n), "w": timedelta(weeks=n),
                "m": timedelta(days=30 * n)}[unit]
        return (now - step).timestamp()
    try:
        when = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    except ValueError:
        raise ValueError(f"'{value}' is not a date (2026-11-01), a time (2026-11-01T14:00) or a span (7d, 2w, 3m)")
    return when.timestamp()


def when_text(ts) -> str:
    try:
        t = datetime.fromtimestamp(float(ts))
    except (TypeError, ValueError, OSError, OverflowError):
        return ""
    return f"{t.strftime('%a')} {t.day} {t.strftime('%b %Y, %H:%M')}"


def link_of(session_id: str) -> str:
    """The link Hermes's session_search writes for a chat, so both read the same."""
    try:
        from tools.session_search_tool import _session_link
        return _session_link(session_id)
    except Exception:
        return f"@session:{session_id}"


def _preview(text) -> str:
    text = " ".join(str(text or "").split())
    # Wisp's attachment lines ("[Attached file: /path]") say little in a list.
    text = re.sub(r"\[Attached [^\]]*\]?", "", text).strip()
    return text if len(text) <= PREVIEW else text[: PREVIEW - 1].rstrip() + "…"


def _rows(store):
    """Every listed chat, most recently active first, a page at a time."""
    from persistence.conversation.sessions import SessionOrder, SessionQuery, SessionWindow
    query = SessionQuery(order=SessionOrder.LAST_ACTIVE, exclude_sources=HIDDEN_SOURCES, include_archived=True)
    offset = 0
    while offset < SCAN_CAP:
        page = store.sessions.list_sessions(query, SessionWindow(limit=PAGE, offset=offset), compact_rows=True)
        if not page:
            return
        yield from page
        if len(page) < PAGE:
            return
        offset += len(page)


def gather(store, *, project: dict | None = None, kind: str = "", after: float | None = None,
           before: float | None = None, words: str = "", chat_projects: dict[str, dict] | None = None,
           current: str = "") -> tuple[list[dict], bool]:
    """The chats that fit, newest first, and whether the scan stopped at SCAN_CAP."""
    chat_projects = chat_projects or {}
    wanted = set(project.get("chats") or []) if project else None
    needles = [w.casefold() for w in words.split()] if words else []
    out: list[dict] = []
    seen: set[str] = set()
    scanned = 0
    for entry in _rows(store):
        scanned += 1
        s = entry.session
        sid = str(s.session_id)
        lineage = [str(x) for x in (getattr(entry, "lineage_ids", ()) or ())] or [sid]
        root = str(getattr(entry, "lineage_root_id", None) or sid)
        if sid in seen:
            continue
        seen.add(sid)
        if wanted is not None and not wanted.intersection(lineage + [root]):
            continue
        source = str(s.source or "")
        if kind and kind_of(source) != kind:
            continue
        started = float(s.started_at or 0)
        active = float(entry.last_active or s.ended_at or started or 0)
        if after is not None and active < after:
            continue
        if before is not None and started >= before:
            continue
        title = " ".join(str(getattr(s, "title", "") or "").split())
        preview = _preview(entry.preview)
        if needles:
            hay = f"{title} {preview}".casefold()
            if not all(n in hay for n in needles):
                continue
        p = next((chat_projects[c] for c in [sid, root] + lineage if c in chat_projects), None)
        item = {
            "session_id": sid,
            "link": link_of(sid),
            "title": title or (preview[:60] + ("…" if len(preview) > 60 else "")) or "Untitled chat",
            "started": when_text(started),
            "last_active": when_text(active),
            "from": label_of(source),
            "messages": int(s.message_count or 0) if isinstance(s.message_count, (int, float)) else None,
            "first_message": preview,
        }
        if p:
            item["project"] = str(p.get("name"))
        if current and current in lineage + [root, sid]:
            item["this_chat"] = True
        item["_active"] = active
        out.append(item)
    return out, scanned >= SCAN_CAP


# ---------------------------------------------------------------------------
# Will's tool

HOW_TO_READ = (
    "To read a chat, call session_search with its session_id alone (the whole chat, or the first and last "
    "messages of a long one; scroll with around_message_id). To find chats by what was said in them, use "
    "session_search with a query. In the Wisp app, writing a chat's link shows the user a button that opens "
    "it; in a phone chat, say the chat's name and day instead.")

SCHEMA = {
    "name": "wisp_chats",
    "description": (
        "List the user's chats with you: all of them, any time back, from the Wisp app and the Super bar, phone "
        "chats, scheduled jobs and the terminal. Newest first, a page at a time (offset for more). Keep to a "
        "project ('this' for this chat's project), to where the chats came from, to a stretch of time, or to "
        "words in the title or first message. Use it for 'what did we talk about last month', 'list my chats', "
        "'the chat about the garden from a while ago', or to see the other chats of a project before carrying "
        "on its work. " + HOW_TO_READ),
    "parameters": {
        "type": "object",
        "properties": {
            "project": {"type": "string",
                        "description": "Only this project's chats: its name, or 'this' for this chat's project"},
            "source": {"type": "string", "enum": ["all", *KINDS],
                       "description": "Where the chats came from: wisp (the Wisp app and the Super bar), phone "
                                      "(Telegram, WhatsApp and the other phone apps), scheduled (scheduled "
                                      "jobs), terminal. Default all."},
            "after": {"type": "string",
                      "description": "Only chats active on or after this: a date (2026-11-01) or a span back "
                                     "from now (7d, 2w, 3m)"},
            "before": {"type": "string",
                       "description": "Only chats started before this: a date (2026-12-01) or a span back from "
                                      "now (30d)"},
            "words": {"type": "string", "description": "Words that must all be in the title or first message"},
            "sort": {"type": "string", "enum": ["newest", "oldest"], "description": "Default newest"},
            "offset": {"type": "integer", "minimum": 0, "description": "Chats to skip, for the next page"},
            "limit": {"type": "integer", "minimum": 1, "maximum": MAX_LIMIT,
                      "description": f"Chats per page, default {DEFAULT_LIMIT}"},
        },
        "required": [],
    },
}


def _error(text: str) -> str:
    return json.dumps({"ok": False, "error": text}, ensure_ascii=False)


def _int(value, default: int, low: int, high: int) -> int:
    try:
        return max(low, min(high, int(value)))
    except (TypeError, ValueError):
        return default


def _open_store():
    from hermes_constants import get_hermes_home
    from persistence_assembly import open_persistence_reader
    return open_persistence_reader(get_hermes_home())


def wisp_chats(args: dict, session_id: str = "", **_kwargs) -> str:
    args = args if isinstance(args, dict) else {}
    kind = str(args.get("source") or "all").strip().lower()
    if kind not in ("all", *KINDS):
        return _error(f"source is one of all, {', '.join(KINDS)}.")
    try:
        after, before = parse_bound(args.get("after")), parse_bound(args.get("before"))
    except ValueError as e:
        return _error(str(e))
    items = projects()
    project = None
    if str(args.get("project") or "").strip():
        project = find_project(items, str(args["project"]), session_id)
        if project is None:
            names = ", ".join(sorted(str(p.get("name")) for p in items)) or "none yet"
            if str(args["project"]).strip().lower() in ("this", "current", "this project"):
                return _error("This chat is in no project. The user's projects: " + names + ".")
            return _error(f"No project called '{args['project']}'. The user's projects: {names}.")
    words = " ".join(str(args.get("words") or "").split())[:200]
    offset = _int(args.get("offset"), 0, 0, SCAN_CAP)
    limit = _int(args.get("limit"), DEFAULT_LIMIT, 1, MAX_LIMIT)
    oldest = str(args.get("sort") or "").strip().lower() == "oldest"
    try:
        with _open_store() as store:
            found, capped = gather(store, project=project, kind="" if kind == "all" else kind, after=after,
                                   before=before, words=words, chat_projects=project_by_chat(items),
                                   current=session_id)
    except Exception as e:  # the store is busy, missing or from another Hermes
        logger.info("wisp-chats: couldn't read the chats", exc_info=True)
        return _error(f"Couldn't read the chats just now ({type(e).__name__}). Try again, or use session_search.")
    found.sort(key=lambda c: c["_active"], reverse=not oldest)
    page = found[offset:offset + limit]
    for c in page:
        c.pop("_active", None)
    result = {
        "ok": True,
        "total": len(found),
        "showing": f"{offset + 1}-{offset + len(page)}" if page else "none",
        "order": "oldest first" if oldest else "newest first (by last activity)",
        "chats": page,
        "next_offset": offset + len(page) if offset + len(page) < len(found) else None,
        "how_to_read": HOW_TO_READ,
    }
    if project:
        result["project"] = {"name": project.get("name"), "folder": _short(str(project.get("folder", "")))}
    if capped:
        result["note"] = (f"Only the {SCAN_CAP} most recently active chats were looked at; narrow it with after "
                          "and before, or use session_search with a query for older ones.")
    if not found:
        result["note"] = "No chats fit. Try fewer filters, or session_search with a query."
    return json.dumps(result, ensure_ascii=False)


def register(ctx):
    ctx.register_tool(name="wisp_chats", toolset="wisp-chats", handler=wisp_chats,
                      description=SCHEMA["description"], schema=SCHEMA, emoji="\U0001f5c2")
