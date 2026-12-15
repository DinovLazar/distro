"""Goals and loops in Wisp's own chats (D-3.01-9).

Hermes Agent has two ways to let Will keep going on his own, ``/goal`` and
``/loop``, with their state in Hermes's own chat database
(``hermes_cli.goals.GoalManager``, ``hermes_cli.loops.LoopManager``). Hermes
drives them in its terminal chat and in phone chats, but not for chats that
come in through its API server, which is how the Wisp app and the Super bar
talk to Will, and the API server reads "/goal" as plain text. This plugin
drives them there:

- ``wisp_goal`` (Will's tool): set a goal for this chat ("keep going until the
  tests pass"), see it, pause, resume or clear it. After each of Will's
  answers in a chat with a goal, ``post_llm_call`` waits for the run to end,
  asks Hermes's goal judge (the auxiliary model) whether the goal is met, and
  if not, starts the next run in the same chat with Hermes's own
  continuation prompt. It stops when the judge says done or blocked, after
  ``goals.max_turns`` turns (20), or when the user stops Will.
- ``wisp_loop`` (Will's tool): repeat a task in this chat every so often
  ("every 10 minutes check the build"), self-paced when no interval is given,
  a number of times or until something is true. A thread in the engine
  (``hermes gateway`` only) starts each due run; ``post_llm_call`` hands the
  answer to Hermes (``complete_tick``), which stops the loop when Will ends
  his answer with LOOP_COMPLETE, the condition is met, the count is reached
  or ``loops.max_ticks`` (100) runs were made.

Runs this plugin starts go to the API server like the app's own
(``POST /v1/runs`` with the chat's ``session_id``), with its key from the
engine's environment. So that they get a taskbar dot and the Wisp app can
follow them, each is added to ``/run/user/<uid>/wisp/auto-runs.json``, which
the Wisp extension watches (``autoruns.js``). The Wisp app shows the goal or
loop above the message box with Pause and Stop (``wisp-goals`` helper).

Only chats from the API server are driven here, and their goal and loop are
kept under the key ``wisp:<session id>`` (``state_key``), not the chat's own
id. Hermes v0.23.6's gateway runs its own goal step after API-server turns
too, but sends the next turn through its message queue: that turn has no run,
so no dot, no live view in the app, and a question Will asks in it reaches
no one (the API server can't send messages). Under a key of its own the goal
is invisible to that step and this plugin drives it alone, with real runs.
Hermes's loop watcher skips these loops as well: they have no messaging
route. In a phone chat Will is told to use Hermes's own /goal and /loop.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

log = logging.getLogger("wisp.goals")

API_PLATFORM = "api_server"
# A loop this plugin started carries this route, which Hermes's own watcher
# skips (it needs a platform and a chat id).
ROUTE = {"wisp": API_PLATFORM}
# Run states that mean the run is over (gateway/platforms/api_server_runs.py).
ENDED = {"completed", "failed", "cancelled", "interrupted"}
STOPPED = {"cancelled", "interrupted"}
LOOP_POLL_SECONDS = 15
WAIT_LIMIT_SECONDS = 6 * 3600
AUTO_RUNS_KEPT = 30

KEY_PREFIX = "wisp:"


def state_key(session_id: str) -> str:
    """Where this plugin keeps a chat's goal and loop in Hermes's state."""
    return KEY_PREFIX + session_id


_platform: dict[str, str] = {}  # session id -> platform, from pre_llm_call
_told: set[str] = set()  # chats that got the note
_busy: set[str] = set()  # chats a goal step is being judged or started for
_loop_runs: dict[str, str] = {}  # run id -> session id, loop runs still going
_lock = threading.Lock()


# ---------------------------------------------------------------------------
# Talking to the API server, as the Wisp app does


def _hermes_home() -> Path:
    home = os.environ.get("HERMES_HOME", "")
    return Path(home) if home else Path(os.path.expanduser("~")) / ".hermes"


def _env_file() -> dict[str, str]:
    out: dict[str, str] = {}
    try:
        text = (_hermes_home() / ".env").read_text(encoding="utf-8")
    except OSError:
        return out
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
            v = v[1:-1]
        out[k.strip()] = v
    return out


def api() -> tuple[str, str]:
    """The API server's address and key, from the engine's environment."""
    env = {**_env_file(), **{k: v for k, v in os.environ.items() if k.startswith("API_SERVER_")}}
    port = str(env.get("API_SERVER_PORT") or "8642").strip()
    if not port.isdigit():
        port = "8642"
    return f"http://127.0.0.1:{port}", str(env.get("API_SERVER_KEY") or "")


def _call(method: str, path: str, body: dict | None = None, timeout: float = 30) -> dict:
    base, key = api()
    if not key:
        raise RuntimeError("no API server key")
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method)
    req.add_header("Authorization", f"Bearer {key}")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=timeout) as res:
        out = json.loads(res.read() or b"{}")
    return out if isinstance(out, dict) else {}


def start_run(session_id: str, text: str) -> str:
    out = _call("POST", "/v1/runs", {"input": text, "session_id": session_id})
    run = str(out.get("run_id") or "")
    if not run:
        raise RuntimeError("the engine gave no run id")
    return run


def run_status(run_id: str) -> str:
    try:
        return str(_call("GET", f"/v1/runs/{run_id}", timeout=15).get("status") or "")
    except urllib.error.HTTPError as e:
        return "gone" if e.code == 404 else ""
    except Exception:  # noqa: BLE001 - the engine is busy or restarting
        return ""


def latest_run(session_id: str) -> str:
    """The run of the chat's newest message from the user (or from Wisp),
    read from Hermes's chat database: the API server keeps it on the row."""
    try:
        from persistence_assembly import open_persistence, profile_scope
        with open_persistence(profile_scope()) as store:
            rows = store.messages.read_transcript(session_id)
    except Exception:  # noqa: BLE001
        return ""
    for row in reversed(rows):
        if getattr(row, "role", "") == "user":
            meta = getattr(row, "display_metadata", None) or {}
            return str(meta.get("submission_id") or "") if isinstance(meta, dict) else ""
    return ""


def wait_for_end(run_id: str, limit: float = WAIT_LIMIT_SECONDS) -> str:
    """Wait until the run is over; its last state ("" if it never said)."""
    deadline = time.monotonic() + limit
    status = ""
    while time.monotonic() < deadline:
        status = run_status(run_id)
        if status in ENDED or status == "gone":
            return status
        time.sleep(2)
    return status


def runtime_dir() -> Path:
    return Path("/run/user") / str(os.getuid()) / "wisp"


def announce(session_id: str, run_id: str, title: str) -> None:
    """Tell the Wisp extension about a run Will started on his own, so it gets
    a dot and the app can follow it (autoruns.js)."""
    path = runtime_dir() / "auto-runs.json"
    try:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        import fcntl
        with open(path.with_suffix(".lock"), "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                runs = json.loads(path.read_text(encoding="utf-8")).get("runs", [])
            except (OSError, ValueError, AttributeError):
                runs = []
            runs = [r for r in runs if isinstance(r, dict)][-(AUTO_RUNS_KEPT - 1):]
            runs.append({"session": session_id, "run": run_id, "title": title[:80], "at": time.time()})
            import tempfile
            fd, name = tempfile.mkstemp(prefix=".auto-runs.", dir=path.parent)
            tmp = Path(name)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump({"version": 1, "runs": runs}, f)
            os.replace(tmp, path)
    except OSError as e:
        log.debug("wisp-goals: couldn't write auto-runs.json: %s", e)


def every_label(seconds) -> str:
    """10m, 1h30m, 45s."""
    s = int(seconds or 0)
    h, rest = divmod(s, 3600)
    m, sec = divmod(rest, 60)
    return "".join(f"{v}{u}" for v, u in ((h, "h"), (m, "m"), (sec, "s")) if v)


def _short(text: str, n: int = 60) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= n else text[: n - 1] + "…"


# ---------------------------------------------------------------------------
# Goals


def _goal_step(session_id: str, run_id: str, answer: str) -> None:
    """After a turn in a chat with a goal: judge it and maybe go on."""
    from hermes_cli.goals import GoalManager
    try:
        status = wait_for_end(run_id) if run_id else (time.sleep(5) or "")
        mgr = GoalManager(state_key(session_id))
        if not mgr.is_active():
            return
        if status in STOPPED:
            mgr.pause("you stopped Will")
            return
        if status == "failed":
            mgr.pause("Will's last step failed")
            return
        decision = mgr.evaluate_after_turn(answer or "", user_initiated=False)
        if not decision.get("should_continue") or not decision.get("continuation_prompt"):
            return
        # The user wrote again meanwhile: their message goes first, and the
        # goal is judged again after it.
        if run_id and latest_run(session_id) not in ("", run_id):
            return
        if not GoalManager(state_key(session_id)).is_active():
            return  # paused or cleared from the app while the judge ran
        state = mgr.state
        new_run = start_run(session_id, str(decision["continuation_prompt"]))
        announce(session_id, new_run, f"Goal: {_short(getattr(state, 'goal', ''), 50)}")
    except Exception as e:  # noqa: BLE001 - never break Will's turn
        log.warning("wisp-goals: goal step for %s failed: %s", session_id, e)
    finally:
        with _lock:
            _busy.discard(session_id)


def _has_goal(session_id: str) -> bool:
    try:
        from hermes_cli.goals import GoalManager
        return GoalManager(state_key(session_id)).is_active()
    except Exception:  # noqa: BLE001
        return False


# ---------------------------------------------------------------------------
# Loops


def _loop_tick_done(session_id: str, answer: str) -> None:
    try:
        from hermes_cli.loops import LoopManager
        mgr = LoopManager(state_key(session_id))
        state = mgr.state
        if state is None or not state.awaiting_response or (state.route or {}) != ROUTE:
            return
        mgr.complete_tick(answer or "")
    except Exception as e:  # noqa: BLE001
        log.warning("wisp-goals: loop step for %s failed: %s", session_id, e)


def loop_watch_once(now: float | None = None) -> list[str]:
    """Start the run of every due loop of Wisp's chats; the runs started."""
    from hermes_cli.loops import LoopManager, goal_blocks_loop_tick, list_active_loops
    started = []
    now = time.time() if now is None else now
    # Loop runs that ended without an answer (failed, stopped, the engine
    # restarted): give the tick back, or pause the loop if the user stopped it.
    with _lock:
        running = dict(_loop_runs)
    for run_id, sid in running.items():
        status = run_status(run_id)
        if status in ENDED or status == "gone":
            with _lock:
                _loop_runs.pop(run_id, None)
            mgr = LoopManager(state_key(sid))
            state = mgr.state
            if state is not None and state.awaiting_response:
                if status in STOPPED:
                    mgr.pause("you stopped Will")
                else:
                    mgr.abandon_tick()
    for key, state in list_active_loops():
        if not key.startswith(KEY_PREFIX) or (state.route or {}) != ROUTE:
            continue
        sid = key[len(KEY_PREFIX):]
        if state.awaiting_response:
            # Claimed long ago and nobody is following it (the engine restarted).
            if sid not in running.values() and now - (state.last_fired_at or now) > 3600:
                LoopManager(key).abandon_tick()
            continue
        if now < state.next_due_at or goal_blocks_loop_tick(key):
            continue
        last = latest_run(sid)
        if last and run_status(last) not in ENDED | {"gone", ""}:
            continue  # Will is answering in that chat: the tick waits for it
        mgr = LoopManager(key)
        text = mgr.fire_tick()
        if not text:
            continue
        try:
            run_id = start_run(sid, text)
        except Exception as e:  # noqa: BLE001
            log.warning("wisp-goals: couldn't start the loop run for %s: %s", sid, e)
            mgr.abandon_tick()
            continue
        with _lock:
            _loop_runs[run_id] = sid
        every = every_label(getattr(state, "interval_seconds", 0)) if state.mode == "interval" else ""
        announce(sid, run_id, f"Every {every}: {_short(state.prompt, 40)}" if every
                 else f"Repeating: {_short(state.prompt, 45)}")
        started.append(run_id)
    return started


def _loop_watcher() -> None:
    time.sleep(LOOP_POLL_SECONDS)  # let the API server start
    while True:
        try:
            loop_watch_once()
        except Exception as e:  # noqa: BLE001
            log.debug("wisp-goals: loop watch failed: %s", e)
        time.sleep(LOOP_POLL_SECONDS)


def is_engine_process(argv: list[str] | None = None) -> bool:
    """Only Will's engine (``hermes gateway``, with the API server on) runs
    loops, never ``hermes chat`` or ``hermes serve``."""
    import sys
    args = [a for a in (argv if argv is not None else sys.argv)[1:4] if not a.startswith("-")]
    if not args or args[0] != "gateway" or (len(args) > 1 and args[1] not in ("run", "start")):
        return False
    enabled = os.environ.get("API_SERVER_ENABLED") or _env_file().get("API_SERVER_ENABLED", "")
    return str(enabled).strip().lower() in ("1", "true", "yes", "on")


# ---------------------------------------------------------------------------
# Will's tools

GOAL_SCHEMA = {
    "name": "wisp_goal",
    "description": (
        "Keep working in this chat until a goal is met, without the user having to say 'go on'. Use it when the user "
        "asks you to keep going until something is done ('keep fixing until the tests pass', 'don't stop until the "
        "site works'). After each of your answers a judge checks the goal; if it isn't met you get the next turn "
        "automatically (at most max_turns). action set (goal, optional max_turns), status, pause, resume or clear."),
    "parameters": {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": ["set", "status", "pause", "resume", "clear"]},
            "goal": {"type": "string", "description": "What done looks like, checkable: 'all tests in ~/Projects/app pass'"},
            "max_turns": {"type": "integer", "description": "Most turns before it pauses (default 20)"},
        },
        "required": ["action"],
    },
}

LOOP_SCHEMA = {
    "name": "wisp_loop",
    "description": (
        "Repeat a task in this chat every so often while the user is away ('every 10 minutes check whether the "
        "download finished', 'check the build every hour until it passes'). Each time you get the task as a new "
        "turn here; end your answer with LOOP_COMPLETE on its own line when it is finished. For jobs on a calendar "
        "that should run whatever chat is open (every morning at 8), use a cron job instead. action start (prompt, "
        "every like 30s, 10m, 2h or empty to pace yourself, times, until), status, pause, resume or stop."),
    "parameters": {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": ["start", "status", "pause", "resume", "stop"]},
            "prompt": {"type": "string", "description": "The task to repeat, in words"},
            "every": {"type": "string", "description": "30s, 10m, 2h, 1h30m; empty: self-paced"},
            "times": {"type": "integer", "description": "Stop after this many runs (0: no count)"},
            "until": {"type": "string", "description": "Stop when this is true, checked by a judge"},
        },
        "required": ["action"],
    },
}

NOT_HERE = ("Goals and loops from this tool work in Wisp's own chats (the Wisp app and the Super bar). In this chat "
            "the user can type /goal <what done looks like> or /loop <every> <task> instead.")


def _not_here(session_id: str) -> bool:
    return _platform.get(session_id, API_PLATFORM) != API_PLATFORM


def wisp_goal(args: dict, session_id: str = "", **_) -> str:
    if not session_id:
        return json.dumps({"error": "No chat to set a goal for."})
    if _not_here(session_id):
        return json.dumps({"error": NOT_HERE})
    from hermes_cli.goals import GoalManager
    action = str(args.get("action") or "status").strip().lower()
    mgr = GoalManager(state_key(session_id))
    try:
        if action == "set":
            goal = " ".join(str(args.get("goal") or "").split())
            if not goal:
                return json.dumps({"error": "Say what done looks like in goal."})
            turns = args.get("max_turns")
            mgr.set(goal, max_turns=max(1, min(int(turns), 100)) if turns else None)
            return json.dumps({"ok": True, "status": mgr.status_line(),
                               "note": "Work on it now. After each answer a judge checks it; you get the next turn "
                                       "by yourself until it is met. The user sees it above the message box."})
        if action == "pause":
            mgr.pause("paused by Will")
        elif action == "resume":
            mgr.resume()
        elif action == "clear":
            mgr.clear()
            return json.dumps({"ok": True, "status": "No goal in this chat now."})
        return json.dumps({"ok": True, "status": mgr.status_line()})
    except (ValueError, TypeError) as e:
        return json.dumps({"error": str(e)})


def wisp_loop(args: dict, session_id: str = "", **_) -> str:
    if not session_id:
        return json.dumps({"error": "No chat to repeat a task in."})
    if _not_here(session_id):
        return json.dumps({"error": NOT_HERE})
    from hermes_cli.loops import LoopManager, parse_interval_token
    action = str(args.get("action") or "status").strip().lower()
    mgr = LoopManager(state_key(session_id))
    try:
        if action == "start":
            prompt = " ".join(str(args.get("prompt") or "").split())
            if not prompt:
                return json.dumps({"error": "Say what to repeat in prompt."})
            if prompt.startswith("/"):
                return json.dumps({"error": "Say the task in words, not as a /command."})
            every = str(args.get("every") or "").strip().lower().removeprefix("every").strip()
            seconds = None
            if every:
                seconds = parse_interval_token(every.replace(" ", ""))
                if seconds is None:
                    return json.dumps({"error": f"Can't read the interval {every!r}: use 30s, 10m, 2h or 1h30m."})
            mgr.set(prompt, interval_seconds=seconds, times=int(args.get("times") or 0),
                    until=str(args.get("until") or ""), route=ROUTE, later=True)
            return json.dumps({"ok": True, "status": mgr.status_line(),
                               "note": "The first run comes after one interval. Tell the user in one line."})
        if action == "pause":
            mgr.pause("paused by Will")
        elif action == "resume":
            mgr.resume()
        elif action == "stop":
            mgr.clear()
            return json.dumps({"ok": True, "status": "No loop in this chat now."})
        return json.dumps({"ok": True, "status": mgr.status_line()})
    except (ValueError, TypeError) as e:
        return json.dumps({"error": str(e)})


# ---------------------------------------------------------------------------
# Hooks

NOTE = ("[Wisp] To keep working in this chat until something is done without the user saying 'go on', use "
        "wisp_goal. To repeat a task in this chat every so often, use wisp_loop (calendar jobs that run whatever chat "
        "is open are cron jobs).")


def _on_pre_llm_call(session_id: str = "", platform: str = "", **_kwargs):
    if not session_id:
        return None
    with _lock:
        _platform[session_id] = platform or API_PLATFORM
        if len(_platform) > 2000:
            _platform.pop(next(iter(_platform)))
        if platform != API_PLATFORM or session_id in _told:
            return None
        _told.add(session_id)
        if len(_told) > 2000:
            _told.pop()
    return {"context": NOTE}


def _on_post_llm_call(session_id: str = "", assistant_response="", platform: str = "", **_kwargs):
    if not session_id or platform != API_PLATFORM:
        return
    answer = assistant_response if isinstance(assistant_response, str) else str(assistant_response or "")
    _loop_tick_done(session_id, answer)
    if not _has_goal(session_id):
        return
    with _lock:
        if session_id in _busy:
            return
        _busy.add(session_id)
    run_id = latest_run(session_id)
    threading.Thread(target=_goal_step, args=(session_id, run_id, answer), daemon=True,
                     name=f"wisp-goal-{session_id[:16]}").start()


_watcher_started = False


def register(ctx):
    global _watcher_started
    ctx.register_tool(name="wisp_goal", toolset="wisp-goals", handler=wisp_goal,
                      description=GOAL_SCHEMA["description"], schema=GOAL_SCHEMA, emoji="\U0001f3af")
    ctx.register_tool(name="wisp_loop", toolset="wisp-goals", handler=wisp_loop,
                      description=LOOP_SCHEMA["description"], schema=LOOP_SCHEMA, emoji="\U0001f501")
    ctx.register_hook("pre_llm_call", _on_pre_llm_call)
    ctx.register_hook("post_llm_call", _on_post_llm_call)
    if not _watcher_started and is_engine_process():
        _watcher_started = True
        threading.Thread(target=_loop_watcher, daemon=True, name="wisp-loops").start()
