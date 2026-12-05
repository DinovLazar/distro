"""Wisp autonomy levels for Will (Phase 2.05, decision D-2.01-4).

A Hermes Agent plugin. Before every tool call it decides whether the user has
to say yes first, from the level the user picked (Careful, Balanced or Free).
When a yes is needed it hands the call to Hermes's own approval gate, which
sends an ``approval.request`` to the Wisp shell extension: the allow/deny popup
under the taskbar dots. The rules themselves live in ``policy.py``.
"""

from __future__ import annotations

import logging

from .policy import decide, load_settings

logger = logging.getLogger(__name__)


def _hermes_flags(command: str) -> bool:
    """True when Hermes's own safety check will ask about this shell command.

    Then Wisp stays out of the way, so the user gets one popup, not two. Only
    trusted when Hermes asks for every flagged command (approvals.mode manual,
    which Wisp sets): in smart mode Hermes may wave some through by itself.
    """
    try:
        from hermes_cli.config import load_config
        mode = str(((load_config() or {}).get("approvals") or {}).get("mode", "smart")).lower()
        if mode != "manual":
            return False
        from approval.detection.patterns import detect_dangerous_command
        return bool(detect_dangerous_command(command)[0])
    except Exception:  # an older or newer Hermes: ask ourselves
        return False


def _on_pre_tool_call(tool_name: str = "", args: dict | None = None, **_kwargs):
    try:
        verdict = decide(tool_name, args or {}, load_settings())
    except Exception:
        # Fail closed: a broken rule must never let a change through unasked.
        logger.exception("wisp-autonomy: could not classify %s", tool_name)
        return {"action": "approve", "message": f"Use the {tool_name} tool\nWisp could not check this step.\n[wisp-always:unknown]",
                "rule_key": "wisp-always:unknown"}
    if verdict is None:
        return None
    if tool_name == "terminal" and verdict.category != "self" and _hermes_flags(str((args or {}).get("command", ""))):
        return None
    return {"action": "approve", "message": verdict.message, "rule_key": verdict.rule_key}


def register(ctx):
    ctx.register_hook("pre_tool_call", _on_pre_tool_call)
