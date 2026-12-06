"""Wisp's approval key, remembered answers and safety marker (D-2.05-5).

Three small jobs for the wisp-autonomy plugin, done once when Hermes loads it:

- The approval key (SEC-05). ``wisp-engine-setup`` writes a fresh random key
  to ``/run/user/<uid>/wisp/approval.key`` at every engine start. Wisp's
  popup and the Wisp app send it as ``X-Wisp-Approval`` when they answer an
  approval; :func:`install_approval_guard` wraps Hermes's
  ``POST /v1/runs/{id}/approval`` handler so an answer without it is refused
  (403). The key is kept apart from ``~/.hermes/.env`` (the key that starts
  runs) so that whatever can start runs still can't say yes for the user;
  reading either file is always-ask for Will's tools ("Read passwords or
  keys"). This only covers answers over the engine's HTTP API: answers given
  inside Hermes itself (the phone chat, ``hermes`` in a terminal, the TUI)
  never pass through it, and are covered by the single-use rule keys of
  ``__init__.py`` instead.
- Remembered answers (SEC-07, BLD-V02). Always-ask steps get a new rule key
  each time, so an "always" answer can never match again; :func:`purge_always_rules`
  also clears the ones Hermes stored before, at every start.
- The marker (D-4.03-7). :func:`write_marker` writes
  ``/run/user/<uid>/wisp/autonomy-loaded.json`` from the engine's own process,
  so ``wisp-engine-check`` can tell that Will's safety rules really loaded.
"""

from __future__ import annotations

import functools
import hmac
import json
import logging
import os
import sys
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)

# Wisp's runtime folder, made by wisp-engine-setup (0700). Keyed on the uid,
# never on XDG_RUNTIME_DIR, so the engine's environment can't move it
# (BLD-V03). Tests patch it.
RUNTIME_DIR = Path(f"/run/user/{os.getuid()}/wisp")
KEY_FILE = "approval.key"
MARKER_FILE = "autonomy-loaded.json"
HEADER = "X-Wisp-Approval"
# How Hermes stores a remembered answer to one of Wisp's always-ask steps.
ALWAYS_PREFIX = "plugin_rule:wisp-always"
REFUSED = "This answer did not come from Wisp."


def read_key() -> str | None:
    """The approval key, read fresh each time (it changes at every engine start)."""
    try:
        fd = os.open(RUNTIME_DIR / KEY_FILE, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except OSError:
        return None
    try:
        with os.fdopen(fd, "rb") as f:
            key = f.read(4096).decode("ascii", "replace").strip()
    except OSError:
        return None
    return key or None


def _key_matches(given) -> bool:
    key = read_key()
    if not key or not isinstance(given, str) or not given.strip():
        return False  # no key file or no header: fail closed
    return hmac.compare_digest(given.strip().encode("utf-8", "replace"), key.encode("ascii", "replace"))


def _find_request(args: tuple, kwargs: dict, web):
    """The aiohttp request among a handler's arguments.

    Hermes calls the module function as ``(self, request, *, _api_server)``
    (``api_server._run_route_delegate``); look in kwargs and after ``self``
    first, so the adapter itself is never taken for the request.
    """
    candidates = [kwargs.get("request"), *args[1:], *args[:1], *kwargs.values()]
    base = getattr(web, "BaseRequest", None)
    if isinstance(base, type):
        for item in candidates:
            if isinstance(item, base):
                return item
    for item in candidates:
        if item is not None and callable(getattr(getattr(item, "headers", None), "get", None)):
            return item
    return None


def _refusal(web):
    # Hermes's own error shape (api_server._openai_error).
    body = {"error": {"message": REFUSED, "type": "forbidden", "param": None, "code": "wisp_approval_key"}}
    return web.json_response(body, status=403)


def install_approval_guard() -> bool:
    """Make Hermes refuse approval answers that don't carry Wisp's key.

    Wraps ``gateway.platforms.api_server_runs._handle_run_approval``, the only
    handler for ``POST /v1/runs/{id}/approval``. Hermes looks it up on the
    module at every request, so replacing the module attribute is enough. Safe
    to call again (Hermes reloads plugins with ``discover_plugins(force=True)``):
    a guarded handler is left as it is.
    """
    try:
        import importlib
        runs = importlib.import_module("gateway.platforms.api_server_runs")
        from aiohttp import web
    except Exception:
        logger.warning("wisp-autonomy: cannot guard approval answers in this Hermes", exc_info=True)
        return False
    orig = getattr(runs, "_handle_run_approval", None)
    if not callable(orig):
        logger.warning("wisp-autonomy: cannot guard approval answers in this Hermes")
        return False
    if getattr(orig, "_wisp_guard", False):
        return True

    @functools.wraps(orig)
    async def guarded(*args, **kwargs):
        request = _find_request(args, kwargs, web)
        try:
            given = request.headers.get(HEADER, "") if request is not None else ""
        except Exception:
            given = ""
        if not _key_matches(given):
            logger.warning("wisp-autonomy: refused an approval answer without Wisp's approval key")
            return _refusal(web)
        return await orig(*args, **kwargs)

    guarded._wisp_guard = True
    runs._handle_run_approval = guarded
    return True


def purge_always_rules() -> int:
    """Forget every remembered answer to one of Wisp's always-ask steps.

    Hermes keeps "always" answers in ``command_allowlist`` of
    ``~/.hermes/config.yaml`` (``approval.gate.save_permanent_allowlist``).
    Returns how many entries went; saves only when something changed.
    """
    try:
        from hermes_cli.config import load_config, save_config
        config = load_config() or {}
        stored = config.get("command_allowlist")
        if not isinstance(stored, list):
            return 0
        kept = [k for k in stored if not (isinstance(k, str) and k.strip().startswith(ALWAYS_PREFIX))]
        purged = len(stored) - len(kept)
        if purged:
            config["command_allowlist"] = kept
            save_config(config)
            logger.info("wisp-autonomy: cleared %d remembered answer(s) to always-ask steps", purged)
        return purged
    except Exception:
        logger.warning("wisp-autonomy: could not clear remembered answers to always-ask steps", exc_info=True)
        return 0


def approvals_mode() -> str | None:
    """Hermes's ``approvals.mode`` (manual, smart or off), or None if unreadable."""
    try:
        from hermes_cli.config import load_config
        mode = ((load_config() or {}).get("approvals") or {}).get("mode")
    except Exception:
        return None
    if isinstance(mode, bool):  # YAML reads a bare `off` as false
        return "off" if mode is False else "manual"
    return str(mode).strip().lower() if mode is not None else None


def is_engine_process() -> bool:
    """True in Hermes's gateway, the process wisp-engine.service runs
    (``hermes gateway``, or ``hermes gateway run``).

    Other ``hermes`` commands load plugins too and must not overwrite the
    gateway's marker. Only this process's own command line counts: the
    ``_HERMES_GATEWAY`` variable is inherited by every program the engine
    starts, so a ``hermes`` command Will runs would look like the engine
    (SEC-05).
    """
    argv = sys.argv[1:]
    return argv[:1] == ["gateway"] and (len(argv) == 1 or argv[1] == "run" or argv[1].startswith("-"))


def write_marker(mode: str | None, guard_ok: bool, purged: int) -> bool:
    """Tell wisp-engine-check that the rules loaded in this process."""
    if not is_engine_process():
        return False
    data = {"version": 1, "pid": os.getpid(), "approvals_mode": mode,
            "approval_guard": bool(guard_ok), "purged": int(purged)}
    tmp = None
    try:
        RUNTIME_DIR.mkdir(mode=0o700, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=RUNTIME_DIR, prefix=".autonomy-loaded.")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f)
            f.write("\n")
        os.chmod(tmp, 0o600)
        os.replace(tmp, RUNTIME_DIR / MARKER_FILE)
        return True
    except OSError:
        logger.warning("wisp-autonomy: could not write %s", RUNTIME_DIR / MARKER_FILE, exc_info=True)
        if tmp:
            try:
                os.unlink(tmp)
            except OSError:
                pass
        return False
