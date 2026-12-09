"""Wisp self-building for Will (Phase 4.06, D-0.00-6, D-4.06-1).

Off by default. With it on, Will may improve Wisp; he improves himself
with Hermes's learning loop, a switch of its own:

- Wisp: Will drafts add-ons and fixes in his workshop folder
  (``~/.local/share/wisp/workshop``), then calls ``wisp_build_apply``. That
  step always asks the user first (the wisp-autonomy plugin gives it the
  ``build`` always-ask category), and only then does ``wisp-workshop`` make
  it live. Each approved change can be undone on the Self-building page of
  the Wisp app, or by Will with ``wisp_build_undo``.
- Himself: Hermes's own learning loop (saving skills after long tasks,
  polishing them, tidying old ones). Since D-6.03-4 it has its own switch
  on the Self-building page, "Will learns from his work", on by default, in
  Hermes's config; this plugin's switch is "Will can change Wisp".

The three tools are always there (a ``check_fn`` would not do: Hermes keeps
a running engine's tool list until its config changes), but applying
refuses while self-building is off; listing and undoing still work, since
what Will built stays when it is switched off (D-4.06-2). Once per chat,
and again whenever the switch has changed, the plugin tells Will whether
self-building is on and how the workshop works, and what a GNOME update
left for him to look at: his desktop add-ons that may not load on it, and
settings he changed that it took away or changed (GAP1-13).
"""

from __future__ import annotations

import json
import os
import subprocess
import threading

# Fixed: no environment variable may point Will at another helper or switch
# (BLD-V03, SEC-06). Tests patch the module's values.
WORKSHOP_BIN = "/usr/libexec/wisp/wisp-workshop"
SWITCH = "~/.config/wisp/self-building.json"
STATE = "~/.local/state/wisp/workshop.json"

ON_NOTE = """[Wisp] Self-building is ON: you may improve Wisp and yourself.
To build something for Wisp (a desktop add-on, an app, a command, a background job, a desktop setting, or a tool for yourself), draft it in ~/.local/share/wisp/workshop (read its README.md first). Layout: extensions/<uuid>/ (GNOME Shell extension, folder named after its uuid), apps/<name>.desktop, bin/<name>, services/<unit>.service|.timer, autostart/<name>.desktop, will-tools/<name>/ (a Hermes plugin), settings.ini (lines "schema key = value", applied with gsettings). Check your work, then call wisp_build_apply with a short plain title and why. The user approves each change and sees every file it adds, changes or removes; nothing in the workshop is live before that, and a draft changed after the yes is refused (ask again). Never edit Wisp's own files in /usr or ~/.local/share/wisp/workshop-live. You can't replace Wisp's own parts or the system's commands, apps and background jobs: build alongside them with another name (not wisp-...). Keep links inside the workshop, and don't change its .git settings. A new desktop add-on loads after the user logs out and back in, and a new tool for you after your engine restarts: say so. wisp_build_list shows past changes, wisp_build_undo takes one back.
You may also save a workflow you worked out as a skill with skill_manage, and improve a skill you used."""

OFF_NOTE = """[Wisp] Self-building is OFF. Don't build add-ons or changes for Wisp (wisp_build_apply refuses), and only create or change skills when the user asks you to. If the user wants Wisp itself changed or extended, tell them they can switch on Self-building in the Wisp app (open the side panels, then Self-building). What you built before still works; wisp_build_list and wisp_build_undo still work."""


def is_on() -> bool:
    try:
        with open(os.path.expanduser(SWITCH), encoding="utf-8") as f:
            return json.load(f).get("on") is True
    except (OSError, ValueError, AttributeError):
        return False


def _workshop(*args: str, timeout: float = 120) -> str:
    try:
        p = subprocess.run([WORKSHOP_BIN, *args, "--json"], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as e:
        return json.dumps({"error": f"wisp-workshop could not run: {e}"})
    out = p.stdout.strip() or json.dumps({"error": (p.stderr or "wisp-workshop failed").strip()})
    return out


NOTE_WORDS = {
    "logout": "Tell the user: the new desktop add-on loads after they log out and back in.",
    "restart-will": "Your new tool is ready after your engine restarts (systemctl --user restart wisp-engine, or the next log-in).",
}


def _compat_lines(data: dict) -> list[str]:
    """What a GNOME update left for Will (GAP1-13), from the workshop's
    status: add-ons that don't list the running GNOME, settings it took away."""
    def listed(name: str) -> list:
        value = data.get(name)
        return value if isinstance(value, list) else []

    lines = []
    outdated = [u for u in listed("outdated_extensions") if isinstance(u, str)]
    if outdated:
        gnome = data.get("gnome")
        where = f"GNOME {gnome}" if isinstance(gnome, int) else "this version of GNOME"
        lines.append(f"These desktop add-ons you built may not work on {where}: {', '.join(outdated)}. "
                     "Offer to update them.")
    skipped = [s["key"] for s in listed("skipped") if isinstance(s, dict) and isinstance(s.get("key"), str)]
    if skipped:
        lines.append(f"Some settings you changed are gone or work differently on this GNOME and were skipped: "
                     f"{', '.join(skipped)}.")
    return lines


def _compat_now() -> list[str]:
    """The GAP1-13 lines for a chat's note. The workshop is asked only when
    its state holds a skipped setting or one of Will's add-ons, so most
    chats start without running it."""
    try:
        with open(os.path.expanduser(STATE), encoding="utf-8") as f:
            state = json.load(f)
    except (OSError, ValueError):
        return []
    if not isinstance(state, dict):
        return []
    links = state.get("links") if isinstance(state.get("links"), list) else []
    if not state.get("skipped") and not any(isinstance(l, dict) and l.get("kind") == "extensions" for l in links):
        return []
    try:
        # Short: the chat waits for this note.
        data = json.loads(_workshop("status", timeout=10))
    except ValueError:
        return []
    return _compat_lines(data) if isinstance(data, dict) else []


def _with_notes(raw: str) -> str:
    try:
        data = json.loads(raw)
    except ValueError:
        return raw
    if isinstance(data, dict) and data.get("notes"):
        data["tell_user"] = [NOTE_WORDS[n] for n in data["notes"] if n in NOTE_WORDS]
    if isinstance(data, dict) and (lines := _compat_lines(data)):
        data["heads_up"] = lines
    return json.dumps(data, ensure_ascii=False)


def build_apply(args: dict, **_) -> str:
    title = str(args.get("title", "")).strip()
    why = str(args.get("why", "")).strip()
    return _with_notes(_workshop("apply", title, why))


def build_undo(args: dict, **_) -> str:
    return _with_notes(_workshop("undo", str(args.get("id", "")).strip()))


def build_list(args: dict, **_) -> str:
    return _with_notes(_workshop("status"))


TOOLS = {
    "wisp_build_apply": (
        build_apply,
        "Make what you drafted in your workshop (~/.local/share/wisp/workshop) live on this computer, as one "
        "change. The user is asked first and can undo it later. Give a short plain title (what it does for them) "
        "and why.",
        {"title": {"type": "string", "description": "Short, plain: 'Show seconds in the clock'"},
         "why": {"type": "string", "description": "One sentence: why the user wanted it"}},
        ["title"],
    ),
    "wisp_build_undo": (
        build_undo,
        "Take back one change you made to Wisp, by its id from wisp_build_list. The user is asked first.",
        {"id": {"type": "string", "description": "The change's id"}},
        ["id"],
    ),
    "wisp_build_list": (
        build_list,
        "List the changes you made to Wisp with self-building, newest first, with what each touched.",
        {},
        [],
    ),
}

# Which state each chat was last told about, so the note is sent once per
# chat and again only when the switch changes.
_told: dict[str, bool] = {}
_lock = threading.Lock()


def _on_pre_llm_call(session_id: str = "", **_kwargs):
    on = is_on()
    key = session_id or "default"
    with _lock:
        if _told.get(key) == on:
            return None
        _told[key] = on
        if len(_told) > 500:
            _told.pop(next(iter(_told)))
    return {"context": "\n".join([ON_NOTE if on else OFF_NOTE, *_compat_now()])}


def register(ctx):
    for name, (handler, description, properties, required) in TOOLS.items():
        parameters: dict = {"type": "object", "properties": properties}
        if required:
            parameters["required"] = required
        ctx.register_tool(name=name, toolset="wisp-self-building", handler=handler, description=description,
                          schema={"name": name, "description": description, "parameters": parameters},
                          emoji="\U0001f6e0")
    ctx.register_hook("pre_llm_call", _on_pre_llm_call)
