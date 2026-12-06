"""Will's eyes and hands on the GNOME desktop (Phase 2.06, D-2.06-3).

GNOME on Wayland lets no ordinary program see the screen or move the mouse,
so the Wisp GNOME Shell extension does it (``desktop.js``) and this plugin
gives Will one tool, ``desktop``, that calls it over D-Bus:

- ``screenshot``: the whole screen, scaled to at most 1280 px wide, handed to
  the model as a picture when it can see pictures. Coordinates in every other
  action are pixels of the last screenshot; the plugin turns them back into
  the screen's own.
- ``windows`` / ``focus_window``: the open windows, and bringing one forward.
- ``click``, ``double_click``, ``right_click``, ``middle_click``, ``move``,
  ``drag``, ``scroll``: the mouse.
- ``type``, ``key``: the keyboard. Typing into a password box is refused.

Reading what is inside windows (buttons and fields by name) is Hermes's own
``computer_use`` tool, backed by cua-driver through accessibility: the two
work together (D-2.06-3).

Every action goes through the wisp-autonomy rules like Hermes's computer_use:
looking is free, clicking and typing ask on Careful. The extension answers
only Will's engine, and shows a glow with a Stop button while Will acts.
"""

from __future__ import annotations

import base64
import io
import json
import os
import shutil
import subprocess
import threading
import time

BUS_NAME = "org.gnome.Shell"
OBJECT_PATH = "/io/github/dinovlazar/Wisp/Desktop"
INTERFACE = "io.github.dinovlazar.Wisp.Desktop"
MAX_EDGE = 1280  # the screenshot Will sees is at most this wide or tall
TIMEOUT_S = 30
KEEP_S = 15 * 60  # screenshots on disk are deleted after this

NOTE = """[Wisp] You can see and use this computer's desktop (GNOME) with the desktop tool: take a screenshot first, then click, type, press keys, scroll or drag using pixel positions in that screenshot; take another screenshot to check what happened. desktop windows lists open windows and focus_window brings one forward. To open an app, prefer a command (gtk-launch <app id>, xdg-open <file or URL>) over clicking around. To read a window's buttons, fields and text by name, use computer_use with action capture, mode ax and app set to the app's name; on this desktop it only reads, so act with the desktop tool at the place you see in a screenshot. For web pages prefer web_search, web_extract and browser_exec, which are faster than clicking in a browser window. Never type passwords: ask the user to type them. While you use the desktop the user sees a glow and a Stop button; if a step is refused because they pressed Stop, stop and ask them what to do."""

_lock = threading.Lock()
# Per chat: how screenshot pixels map to the screen's own (the last screenshot's scale)
_scale: dict[str, float] = {}
_told: set[str] = set()


class DesktopError(Exception):
    pass


def _call(method: str, signature: str = "", *args) -> object:
    """Call the Wisp extension and return the method's one answer."""
    busctl = shutil.which("busctl") or "/usr/bin/busctl"
    argv = [busctl, "--user", "--json=short", f"--timeout={TIMEOUT_S}", "call",
            BUS_NAME, OBJECT_PATH, INTERFACE, method]
    if signature:
        argv += [signature, *[str(a) for a in args]]
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=TIMEOUT_S + 5)
    except (OSError, subprocess.SubprocessError) as e:
        raise DesktopError(f"Could not reach the desktop: {e}") from e
    if p.returncode != 0:
        err = (p.stderr or p.stdout).strip()
        if "UnknownObject" in err or "UnknownMethod" in err or "ServiceUnknown" in err or "No such" in err:
            err = ("The Wisp desktop add-on isn't running (it needs a GNOME session with the Wisp Spotlight "
                   "extension on). " + err)
        raise DesktopError(err or f"{method} failed")
    try:
        return json.loads(p.stdout)["data"][0]
    except (ValueError, KeyError, IndexError) as e:
        raise DesktopError(f"Unexpected answer from the desktop: {p.stdout[:200]}") from e


def _call_json(method: str, signature: str = "", *args) -> dict:
    raw = _call(method, signature, *args)
    try:
        data = json.loads(raw) if isinstance(raw, str) else {"ok": bool(raw)}
    except ValueError:
        data = {"ok": False, "error": str(raw)[:300]}
    return data if isinstance(data, dict) else {"ok": True, "value": data}


def _shots_dir() -> str:
    base = os.environ.get("XDG_RUNTIME_DIR") or os.path.join(os.path.expanduser("~"), ".cache")
    path = os.path.join(base, "wisp-desktop")
    os.makedirs(path, mode=0o700, exist_ok=True)
    # Screenshots kept for a model that reads them from disk go after a while.
    cutoff = time.time() - KEEP_S
    for name in os.listdir(path):
        try:
            full = os.path.join(path, name)
            if os.path.getmtime(full) < cutoff:
                os.remove(full)
        except OSError:
            pass
    return path


def _native_images() -> bool:
    try:
        from tools.vision_tools import _should_use_native_vision_fast_path
        return bool(_should_use_native_vision_fast_path())
    except Exception:
        return True


def _session(kwargs: dict) -> str:
    return str(kwargs.get("session_id") or kwargs.get("task_id") or "default")


def _to_screen(session: str, *values) -> list[int]:
    with _lock:
        f = _scale.get(session, 1.0)
    return [int(round(float(v) * f)) for v in values]


def _screenshot(session: str) -> dict | str:
    path = os.path.join(_shots_dir(), f"screen-{int(time.time() * 1000)}.png")
    info = _call_json("Screenshot", "s", path)
    if not info.get("ok"):
        return json.dumps(info)
    from PIL import Image
    try:
        with Image.open(path) as img:
            img.load()
            sw, sh = int(info["width"]), int(info["height"])
            s = min(1.0, MAX_EDGE / max(sw, sh))
            w, h = max(1, round(sw * s)), max(1, round(sh * s))
            small = img.convert("RGB").resize((w, h), Image.LANCZOS)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
    with _lock:
        _scale[session] = sw / w
        if len(_scale) > 200:
            _scale.pop(next(iter(_scale)))
    focused = info.get("focused") or {}
    win = focused.get("window") or {}
    px, py = info.get("pointer") or (0, 0)
    f = w / sw
    summary = (f"Screenshot of the whole screen, {w}x{h} pixels. Use these pixel positions in click, move, "
               f"drag and scroll. The pointer is at ({round(px * f)}, {round(py * f)}). "
               f"Window with the keyboard: {win.get('app', 'none')} — {win.get('title', '')!s}."
               + (" A password box has the keyboard: don't type into it." if focused.get("password_box") else ""))
    if not _native_images():
        keep = os.path.join(_shots_dir(), f"screen-{int(time.time() * 1000)}-small.png")
        small.save(keep, "PNG")
        return json.dumps({"ok": True, "screenshot_path": keep, "width": w, "height": h, "summary": summary,
                           "hint": "Your model can't see tool pictures: use vision_analyze on screenshot_path."})
    buf = io.BytesIO()
    small.save(buf, "PNG", optimize=True)
    url = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    return {"_multimodal": True,
            "content": [{"type": "text", "text": summary}, {"type": "image_url", "image_url": {"url": url}}],
            "text_summary": summary + " (picture not shown: this model can't see tool pictures)"}


def _windows(session: str) -> str:
    data = _call_json("Windows")
    with _lock:
        f = _scale.get(session, 1.0)
    for win in data.get("windows", []):
        for k in ("x", "y", "width", "height"):
            win[k] = round(win[k] / f)
    data["note"] = "Positions are in pixels of your last screenshot. Use id with focus_window."
    return json.dumps(data, ensure_ascii=False)


def _need(args: dict, *names: str) -> list:
    missing = [n for n in names if args.get(n) is None or args.get(n) == ""]
    if missing:
        raise DesktopError(f"Missing {', '.join(missing)}.")
    return [args[n] for n in names]


def desktop(args: dict, **kwargs):
    session = _session(kwargs)
    action = str(args.get("action", "")).strip().lower()
    try:
        if action == "screenshot":
            return _screenshot(session)
        if action == "windows":
            return _windows(session)
        if action == "focus_window":
            (wid,) = _need(args, "window_id")
            ok = _call("Activate", "u", int(wid))
            return json.dumps({"ok": bool(ok)} if ok else {"ok": False, "error": "No window with that id."})
        if action in ("click", "double_click", "right_click", "middle_click"):
            x, y = _to_screen(session, *_need(args, "x", "y"))
            button = {"right_click": 3, "middle_click": 2}.get(action, 1)
            count = 2 if action == "double_click" else 1
            return json.dumps(_call_json("Click", "iiuu", x, y, button, count))
        if action == "move":
            x, y = _to_screen(session, *_need(args, "x", "y"))
            return json.dumps(_call_json("Move", "ii", x, y))
        if action == "drag":
            x1, y1, x2, y2 = _to_screen(session, *_need(args, "x", "y", "to_x", "to_y"))
            return json.dumps(_call_json("Drag", "iiii", x1, y1, x2, y2))
        if action == "scroll":
            x, y = _to_screen(session, *_need(args, "x", "y"))
            dx, dy = int(args.get("scroll_x") or 0), int(args.get("scroll_y") or 0)
            if not dx and not dy:
                dy = 3
            return json.dumps(_call_json("Scroll", "iiii", x, y, dx, dy))
        if action == "type":
            (text,) = _need(args, "text")
            return json.dumps(_call_json("Type", "s", str(text)))
        if action == "key":
            (keys,) = _need(args, "keys")
            return json.dumps(_call_json("Key", "s", str(keys)))
        if action == "wait":
            time.sleep(min(max(float(args.get("seconds") or 1), 0), 10))
            return json.dumps({"ok": True})
        return json.dumps({"ok": False, "error": f"Unknown action {action!r}."})
    except DesktopError as e:
        return json.dumps({"ok": False, "error": str(e)})
    except (TypeError, ValueError) as e:
        return json.dumps({"ok": False, "error": f"Bad value: {e}"})


SCHEMA = {
    "name": "desktop",
    "description": (
        "See and use this computer's GNOME desktop like a person at the screen. Take a screenshot first; "
        "x and y are pixel positions in your latest screenshot. Actions: screenshot, windows (list open "
        "windows), focus_window (window_id), click, double_click, right_click, middle_click, move (x, y), "
        "drag (x, y to to_x, to_y), scroll (x, y, scroll_y: wheel clicks, positive = down; scroll_x sideways), "
        "type (text into whatever has the keyboard), key (keys such as 'ctrl+s', 'Return', 'alt+tab', 'super'), "
        "wait (seconds). After acting, take a new screenshot to check the result. Never type passwords."),
    "parameters": {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": [
                "screenshot", "windows", "focus_window", "click", "double_click", "right_click",
                "middle_click", "move", "drag", "scroll", "type", "key", "wait"]},
            "x": {"type": "integer", "description": "Pixels from the left of your latest screenshot"},
            "y": {"type": "integer", "description": "Pixels from the top of your latest screenshot"},
            "to_x": {"type": "integer", "description": "drag: where to let go"},
            "to_y": {"type": "integer", "description": "drag: where to let go"},
            "scroll_y": {"type": "integer", "description": "scroll: wheel clicks, positive = down"},
            "scroll_x": {"type": "integer", "description": "scroll: wheel clicks, positive = right"},
            "text": {"type": "string", "description": "type: the text"},
            "keys": {"type": "string", "description": "key: one key or a combination joined with +"},
            "window_id": {"type": "integer", "description": "focus_window: an id from windows"},
            "seconds": {"type": "number", "description": "wait: up to 10"},
        },
        "required": ["action"],
    },
}


def _on_pre_llm_call(session_id: str = "", **_kwargs):
    key = session_id or "default"
    with _lock:
        if key in _told:
            return None
        _told.add(key)
        if len(_told) > 500:
            _told.pop()
    return {"context": NOTE}


def register(ctx):
    ctx.register_tool(name="desktop", toolset="wisp-desktop", handler=desktop,
                      description=SCHEMA["description"], schema=SCHEMA, emoji="\U0001f5b1")
    ctx.register_hook("pre_llm_call", _on_pre_llm_call)
