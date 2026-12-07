"""Wisp autonomy levels for Will (Phase 2.05, decision D-2.01-4).

A Hermes Agent plugin. Before every tool call it decides whether the user has
to say yes first, from the level the user picked (Careful, Balanced or Free).
When a yes is needed it hands the call to Hermes's own approval gate, which
sends an ``approval.request`` to the Wisp shell extension: the allow/deny popup
under the taskbar dots. The rules themselves live in ``policy.py``; the
approval key, the clean-up of remembered answers and the marker that
wisp-engine-check reads live in ``guard.py`` (D-2.05-5, D-4.03-7).
"""

from __future__ import annotations

import logging
import os
import secrets

from . import guard
from .policy import decide, load_settings

logger = logging.getLogger(__name__)


def _single_use(rule_key: str) -> str:
    """An always-ask step's rule key, made new each time (SEC-07, BLD-V02).

    Hermes remembers "always" and "session" answers by rule key, and its own
    surfaces (the phone chat, the ``hermes`` CLI) offer them. A key that is
    never used twice means no remembered answer can ever let one through. The
    popups still read the category: their pattern stops at the second colon.
    """
    return f"{rule_key}:{secrets.token_hex(6)}"


def _hermes_will_ask(tool_name: str, args: dict) -> bool:
    """True only when Hermes's own check will really ask the user about this
    call now, so Wisp can stay out of the way (one popup, not two).

    Mirrors ``approval.gate.check_all_command_guards`` (terminal) and
    ``check_execute_code_guard`` (execute_code) of Hermes v0.23.6. Anything
    unclear, or a Hermes that differs, gives False: then Wisp asks itself and
    the user may see two popups, never none. Before, any command Hermes's
    patterns flagged was left to Hermes, even one it would wave through
    because an earlier "always" answer covered its pattern (SEC-07).
    """
    try:
        if tool_name not in ("terminal", "execute_code"):
            return False
        from approval import context as approval_context
        from approval import gate
        if approval_context._get_approval_mode() != "manual" or gate._yolo_active():
            return False
        if (os.environ.get("TERMINAL_ENV") or "local") != "local":
            return False  # a sandboxed backend may skip Hermes's questions
        _callback, is_cli, is_gateway, is_ask = gate._presence()
        session = approval_context.get_current_session_key()
        if tool_name == "terminal":
            command = str(args.get("command") or "")
            if not (is_cli or is_gateway or is_ask):
                return False
            from approval.detection.patterns import _approval_key_aliases, detect_dangerous_command
            flagged, pattern_key, _description = detect_dangerous_command(command)
            if not flagged or not pattern_key:
                return False
            if gate._command_matches_permanent_allowlist(command):
                return False
            keys = {pattern_key, *(_approval_key_aliases(pattern_key) or ())}
            return not any(gate.is_approved(session, key) for key in keys)
        # execute_code: Hermes asks for the whole script only on the gateway
        # or an ask bridge (Wisp's runs), never on a local viewer's own turn.
        for ctx in gate._unattended_contexts():
            if ctx.name == "unattended" and is_ask:
                break
            return False  # Hermes decides from approvals.<context>_mode without asking
        if not (is_gateway or is_ask) or gate._is_local_viewer_turn():
            return False
        return not gate.is_approved(session, "execute_code")
    except Exception:
        return False


def _on_pre_tool_call(tool_name: str = "", args: dict | None = None, **_kwargs):
    args = args if isinstance(args, dict) else {}
    # The task's own working folder, which follows cd (BLD-01, SEC-01).
    # Hermes passes "" for the default task; an older engine passes nothing.
    task_id = _kwargs.get("task_id")
    task_id = None if task_id is None else (str(task_id) or "default")
    try:
        verdict = decide(tool_name, args, load_settings(), task_id)
    except Exception:
        # Fail closed: a broken rule must never let a change through unasked.
        logger.exception("wisp-autonomy: could not classify %s", tool_name)
        return {"action": "approve", "message": f"Use the {tool_name} tool\nWisp could not check this step.\n[wisp-always:unknown]",
                "rule_key": _single_use("wisp-always:unknown")}
    if verdict is None:
        return None
    # Never hand Will's own rules to Hermes: that question must be Wisp's.
    if verdict.category != "self" and _hermes_will_ask(tool_name, args):
        return None
    rule_key = verdict.rule_key
    if verdict.strength == "always":
        rule_key = _single_use(rule_key)
    return {"action": "approve", "message": verdict.message, "rule_key": rule_key}


def register(ctx):
    """Each step on its own, and never raising: the rules come first, so they
    are on even if the rest fails; no marker is written without them."""
    try:
        ctx.register_hook("pre_tool_call", _on_pre_tool_call)
    except Exception:
        logger.exception("wisp-autonomy: could not register Will's safety rules")
        return
    guard_ok = False
    try:
        guard_ok = guard.install_approval_guard()
    except Exception:
        logger.exception("wisp-autonomy: could not guard approval answers")
    purged = 0
    try:
        purged = guard.purge_always_rules()
    except Exception:
        logger.exception("wisp-autonomy: could not clear remembered answers")
    mode = None
    try:
        mode = guard.approvals_mode()
    except Exception:
        logger.exception("wisp-autonomy: could not read approvals.mode")
    try:
        guard.write_marker(mode, guard_ok, purged)
    except Exception:
        logger.exception("wisp-autonomy: could not write the marker")
