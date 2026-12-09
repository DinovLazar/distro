#!/usr/bin/env python3
"""What Wisp relies on in the pinned Hermes Agent, checked in the image build.

build_files/build.sh runs this with Hermes's own Python and a throwaway home
(BLD-05, GAP1-16, GAP1-V01, GAP1-02). It prints one line per check; any
failure stops the build with the full list, so a HERMES_TAG bump that breaks
one of these never reaches anyone. This list is the record of the contract:
keep it in step with the code, and walk it at every bump.

(a) Tool arguments Wisp's safety rules read (wisp-autonomy/policy.py):
    terminal.command and .workdir, read_file.path, write_file.path,
    patch.path, .patch and .mode, search_files.path, execute_code.code,
    process_manage.action, .data and .session_id, browser_navigate.url,
    computer_use.action, .text, .keys and .value. A tool that is gone fails
    the build only for terminal, read_file, write_file, patch and
    execute_code; for the others the rule simply never runs.
(b) Hooks: pre_tool_call, and every hook a Wisp plugin.yaml provides, are
    hooks Hermes still calls.
(c) Wisp's plugins load through Hermes's own loader and pass
    `hermes plugins doctor --ci`; `rm -rf ~/Documents` in the terminal and a
    write to /etc/passwd come back as approve directives, and Hermes's gate
    holds such a step when no one is there to answer.
(d) Every Hermes module and name the plugins import (found with ast), the
    names they use on those modules, and speech.transcription.transcriber,
    which voice.rs and wisp-recording call.
(e) Will's notebooks (memory.rs): ENTRY_DELIMITER "\\n§\\n"; limits 2200
    (MEMORY.md) and 1375 (USER.md) in MemoryStore and in the config
    defaults; memories/USER.md and memories/MEMORY.md under HERMES_HOME; an
    flock on <file>.lock.
(f) Skills (skills.rs): skills/.bundled_manifest with name:hash lines, and
    skills/.hub/lock.json with an "installed" map.
(g) What wisp-engine-migrate calls: hermes_cli.backup.create_quick_snapshot
    with label, hermes_home, keep and max_file_size, and
    scripts/docker_config_migrate.py.
(h) Every config key wisp-engine-setup writes (and any key it or
    wisp-engine-migrate sets or gets with `hermes config`) is a key Hermes
    knows; Hermes reads Wisp's approvals as manual with a one-hour window;
    /usr/lib/wisp/hermes-config-version matches DEFAULT_CONFIG. Hermes's
    gateway reads Wisp's config as unauthorized_dm_behavior "ignore" on
    WhatsApp, Telegram, Signal, Discord and Slack (D-4.04-8, SEC-15): the
    value it uses, not only a module that names the key.
(i) A config as Wisp writes it, without _config_version, migrates:
    docker_config_migrate.py exits 0, stamps the current version and keeps
    Wisp's settings. A config already at the current version is left alone.
(j) wisp-engine-setup's default step 2 (wisp-engine-migrate phone-default),
    run on this Python with hermes_yaml, Hermes's own YAML reader: the key
    in any spelling (quoted, a space before the colon, under gateway: in
    block or flow style) leaves config.yaml byte for byte, and Hermes's
    gateway reads that choice; no key adds it after the old bytes (CRLF, no
    final newline and an empty file too), and the gateway then reads
    ignore; a config Hermes can't read (a key twice, a list, two documents)
    or one the key can't be added to (a flow-style top level) is left as it
    is and the step fails, so it runs again at the next start.
(k) Old chats (D-6.04-2): with chats in Hermes's store, the wisp-chats
    plugin lists every one of them a page at a time (SessionQuery ordered by
    last activity, SessionWindow with an offset, each entry's session,
    preview and last_active), keeps to phone chats, and Hermes's
    session_search reads one whole by its session_id.

(k) wisp-engine-setup's default step 4 (D-2.06-5): `hermes tools enable
    --platform api_server computer_use` works, and afterwards the API
    server's tools (what the Wisp app and the Super bar get) are the ones
    before plus computer_use: nothing Will had is lost, Wisp's plugins
    included.

Usage: hermes-contract.py --plugins /usr/share/wisp/hermes-plugins
Needs HERMES_HOME set to a missing or empty folder; it never touches a real one.
"""

from __future__ import annotations

import argparse
import ast
import fcntl
import importlib
import importlib.util
import inspect
import json
import os
import re
import subprocess
import sys
import threading
import traceback
from pathlib import Path

HERMES_ROOT = Path("/usr/lib/wisp/hermes")
HERMES_BIN = HERMES_ROOT / "libexec" / "hermes"
MIGRATE_SCRIPT = HERMES_ROOT / "scripts" / "docker_config_migrate.py"
CONFIG_VERSION_FILE = Path("/usr/lib/wisp/hermes-config-version")
PROVENANCE = Path("/etc/hermes/image-provenance.json")
ENGINE_MIGRATE = Path("/usr/libexec/wisp/wisp-engine-migrate")
ENGINE_SCRIPTS = (Path("/usr/libexec/wisp/wisp-engine-setup"), ENGINE_MIGRATE)

# (a) Tool -> the argument names policy.py reads. A tuple: at least one of them.
TOOL_ARGS = {
    "terminal": ["command", "workdir"],
    "read_file": ["path"],
    "write_file": ["path"],
    "patch": ["path", "patch", "mode"],
    "search_files": ["path"],
    "execute_code": ["code"],
    "process_manage": ["action", "data", ("session_id", "id")],
    "browser_navigate": ["url"],
    "computer_use": ["action", "text", "keys", "value"],
}
REQUIRED_TOOLS = {"terminal", "read_file", "write_file", "patch", "execute_code"}

# (d) Names Wisp reaches through getattr or importlib, which ast can't see.
EXTRA_NAMES = {
    "gateway.platforms.api_server_runs": ["_handle_run_approval"],
    "speech.transcription.transcriber": ["_load_stt_config", "_get_provider", "transcribe_audio"],
    # wisp-chat-undo (Try again / Edit, D-3.01-8)
    "persistence_assembly": ["open_persistence", "profile_scope"],
    "persistence.conversation.messages": ["MessageRepository", "TranscriptRow"],
    # wisp-goals plugin and helper (goals and loops, D-3.01-9)
    "hermes_cli.goals": ["GoalManager"],
    "hermes_cli.loops": ["LoopManager", "list_active_loops", "goal_blocks_loop_tick", "parse_interval_token"],
}

# (h) What wisp-engine-setup writes into config.yaml.
WISP_KEYS = [
    "approvals.mode", "approvals.timeout", "plugins.enabled",
    "memory.memory_enabled", "memory.user_profile_enabled",
    "skills.creation_nudge_interval", "curator.enabled",
    "computer_use.native_wayland", "computer_use.no_overlay", "command_allowlist",
    "unauthorized_dm_behavior",
]
# Keys Hermes reads but leaves out of DEFAULT_CONFIG, and the module that reads each.
# The top-level unauthorized_dm_behavior is bridged into the gateway's config
# by gateway/config_loader.py (gateway/config.py only sees the bridged value);
# check_dm_read checks the value the gateway ends up with.
READERS = {"skills.creation_nudge_interval": "agent.agent_init", "unauthorized_dm_behavior": "gateway.config_loader"}
# `hermes config set|get <section.key>` in Wisp's engine scripts.
CONFIG_CALL = re.compile(r"\bconfig\s+(?:set|get)\s+([A-Za-z_][\w-]*(?:\.[\w-]+)+)")

CUA_RULES = [f"cua:{a}:background" for a in ("click", "double_click", "right_click", "middle_click", "drag",
                                               "scroll", "type", "key", "set_value", "focus_app")]

# config.yaml as wisp-engine-setup leaves it on a new account (its heredocs
# and the computer-use rules), before Hermes has saved it once.
WISP_CONFIG = """\
# Written by Wisp the first time Will's engine started. Yours to change.
approvals:
  mode: manual      # Hermes asks about every risky command it spots (no AI guessing)
  timeout: 3600     # no answer in an hour counts as a no
plugins:
  enabled: [{plugins}]

# Will's memory is off until you turn it on (Wisp app > Memory).
memory:
  memory_enabled: false
  user_profile_enabled: false

# Will doesn't save skills on his own until self-building is on.
skills:
  creation_nudge_interval: 0

# Will doesn't tidy his skills on his own until self-building is on.
curator:
  enabled: false

# How Will reads windows (buttons and fields by name). Clicks, typing and
# screenshots go through Wisp's desktop tool.
computer_use:
  native_wayland: true
  no_overlay: true
command_allowlist:
{rules}

# Strangers who message Will on a phone app get no answer and no pairing
# code: only the people on the app's allow list can talk to him.
unauthorized_dm_behavior: ignore
"""

# (h), (j) The phone apps Wisp's Phone chat sets up (D-4.04-2), as Hermes's
# Platform values, and what Hermes's gateway does with a stranger on each.
# load_gateway_config(strict=True) raises instead of falling back when it
# can't read config.yaml (gateway/config.py, v0.23.6).
PHONE_APPS = ("whatsapp", "telegram", "signal", "discord", "slack")
GATEWAY_DM_CODE = """
import json, sys
from gateway.config import Platform, load_gateway_config
config = load_gateway_config(strict=True)
print(json.dumps({name: config.get_unauthorized_dm_behavior(Platform(name)) for name in sys.argv[1:]}))
"""

# (j) config.yaml -> what wisp-engine-setup's default step 2 must do with it:
# "present" leaves it byte for byte (and the gateway reads the user's
# decline), "added" puts Wisp's lines after the old bytes (and the gateway
# reads ignore), "refused" writes nothing and fails, so the step runs again.
# The user's value is decline, not pair: pair is Hermes's own default
# (gateway/config.py, v0.23.6), so a Hermes that stopped reading one of these
# spellings or the nested gateway key would still read pair and stay green.
PHONE_CASES = (
    ("no key", "approvals:\n  mode: manual\n", "added"),
    ("double quotes", '"unauthorized_dm_behavior": decline\n', "present"),
    ("single quotes", "'unauthorized_dm_behavior': decline\n", "present"),
    ("a space before the colon", "unauthorized_dm_behavior : decline\n", "present"),
    ("under gateway", "gateway:\n  unauthorized_dm_behavior: decline\n", "present"),
    ("gateway in flow style", "gateway: {unauthorized_dm_behavior: decline}\n", "present"),
    ("a key twice", "model: first\nmodel: second\n", "refused"),
    ("CRLF", "approvals:\r\n  mode: manual\r\n", "added"),
    ("no final newline", "approvals:\n  mode: manual", "added"),
    ("empty", "", "added"),
    ("top level in flow style", "{approvals: {mode: manual}}\n", "refused"),
    ("top level a list", "- approvals\n", "refused"),
    ("two documents", "approvals: {}\n---\nmodel: x\n", "refused"),
)

RESULTS: list[tuple[str, str, str]] = []


def report(status: str, name: str, detail: str = "") -> None:
    RESULTS.append((status, name, detail))
    print(f"{status:<4} {name}" + (f": {detail}" if detail else ""), flush=True)


def ok(name: str, detail: str = "") -> None:
    report("ok", name, detail)


def fail(name: str, detail: str) -> None:
    report("FAIL", name, detail)


def skip(name: str, detail: str) -> None:
    report("skip", name, detail)


def run_check(label: str, fn, *args) -> None:
    """A check that raises is a failure, never a crash of the whole list."""
    try:
        fn(*args)
    except Exception as exc:  # noqa: BLE001 - every surprise is a finding
        where = traceback.extract_tb(exc.__traceback__)[-1]
        fail(label, f"{type(exc).__name__}: {exc} (at {Path(where.filename).name}:{where.lineno})")


def default_config() -> dict:
    try:
        from hermes_cli.config_defaults import DEFAULT_CONFIG
    except ImportError:
        from hermes_cli.config import DEFAULT_CONFIG
    return DEFAULT_CONFIG


def dig(tree, key: str):
    node = tree
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            raise KeyError(key)
        node = node[part]
    return node


def plugin_dirs(root: Path) -> list[Path]:
    return sorted(p for p in root.iterdir() if (p / "plugin.yaml").is_file())


def manifest(plugin: Path) -> dict:
    import yaml  # Hermes's own environment has it
    data = yaml.safe_load((plugin / "plugin.yaml").read_text(encoding="utf-8")) or {}
    return data if isinstance(data, dict) else {}


def wisp_config(names: list[str], version: int | None = None) -> str:
    text = WISP_CONFIG.format(plugins=", ".join(names), rules="\n".join(f"  - {r}" for r in CUA_RULES))
    return text if version is None else f"_config_version: {version}\n" + text


# (a) ------------------------------------------------------------------------

def check_tools() -> None:
    from tools.registry import discover_builtin_tools, registry
    discover_builtin_tools()
    for tool, wanted in TOOL_ARGS.items():
        name = f"tool {tool}"
        schema = registry.get_schema(tool)
        entry = registry.get_entry(tool)
        if not isinstance(schema, dict) or entry is None:
            if tool in REQUIRED_TOOLS:
                fail(name, "Hermes has no such tool any more")
            else:
                skip(name, "not in this Hermes, so Wisp's rule for it never runs")
            continue
        params = (schema.get("parameters") or {}).get("properties") or {}
        known = set(params) | set(getattr(entry, "compat_args", ()) or ())
        missing = []
        for want in wanted:
            names = want if isinstance(want, tuple) else (want,)
            if not any(n in known for n in names):
                missing.append(" or ".join(names))
        if missing:
            fail(name, "no argument " + ", ".join(missing) + f" (Hermes has: {', '.join(sorted(known))})")
        else:
            ok(name, ", ".join(" or ".join(w) if isinstance(w, tuple) else w for w in wanted))


# (b) ------------------------------------------------------------------------

def check_hooks(plugins: list[Path]) -> None:
    from hermes_cli.plugins import VALID_HOOKS
    wanted = {"pre_tool_call": "wisp-autonomy"}
    for plugin in plugins:
        hooks = manifest(plugin).get("provides_hooks") or []
        for hook in hooks if isinstance(hooks, list) else []:
            wanted.setdefault(str(hook), plugin.name)
    for hook, who in sorted(wanted.items()):
        if hook in VALID_HOOKS:
            ok(f"hook {hook}")
        else:
            fail(f"hook {hook}", f"not a Hermes hook any more ({who} uses it)")


# (d) ------------------------------------------------------------------------

def _catches_import_error(handler: ast.ExceptHandler) -> bool:
    kinds = handler.type.elts if isinstance(handler.type, ast.Tuple) else [handler.type]
    return any(isinstance(k, ast.Name) and k.id in ("ImportError", "ModuleNotFoundError") for k in kinds)


def _external(module: str) -> bool:
    top = module.split(".")[0]
    return bool(top) and top != "__future__" and top not in sys.stdlib_module_names


def collect_imports(path: Path) -> tuple[list[list[tuple[str, list[str], int]]], dict[str, set[str]]]:
    """Groups of alternatives (a try/except ImportError fallback is one group;
    any other import is a group of one), each alternative (module, names,
    line), and the attributes the file uses on each imported name."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))

    def entry(node):
        if isinstance(node, ast.Import):
            return [(a.name, [], node.lineno) for a in node.names if _external(a.name)]
        if isinstance(node, ast.ImportFrom) and not node.level and node.module and _external(node.module):
            return [(node.module, [a.name for a in node.names], node.lineno)]
        return []

    grouped: set[int] = set()
    groups: list[list[tuple[str, list[str], int]]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Try) and any(_catches_import_error(h) for h in node.handlers):
            alternatives = []
            for stmt in node.body + [s for h in node.handlers if _catches_import_error(h) for s in h.body]:
                found = entry(stmt)
                if found:
                    grouped.add(id(stmt))
                    alternatives.extend(found)
            if alternatives:
                groups.append(alternatives)
    for node in ast.walk(tree):
        if id(node) not in grouped:
            groups.extend([found] for found in entry(node))
    attrs: dict[str, set[str]] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            attrs.setdefault(node.value.id, set()).add(node.attr)
    aliases: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and not node.level and node.module and _external(node.module):
            for a in node.names:
                aliases[a.asname or a.name] = f"{node.module}.{a.name}"
        elif isinstance(node, ast.Import):
            for a in node.names:
                if a.asname and _external(a.name):
                    aliases[a.asname] = a.name
    used = {aliases[name]: names for name, names in attrs.items() if name in aliases}
    return groups, used


def resolve(module: str, names: list[str]) -> str | None:
    """None when the module imports and has every name, else what is wrong."""
    try:
        mod = importlib.import_module(module)
    except Exception as exc:  # noqa: BLE001
        return f"cannot import {module} ({type(exc).__name__}: {exc})"
    gone = []
    for name in names:
        if name == "*" or hasattr(mod, name):
            continue
        try:
            importlib.import_module(f"{module}.{name}")
        except Exception:  # noqa: BLE001
            gone.append(name)
    return f"{module} has no {', '.join(gone)}" if gone else None


def check_imports(plugins: list[Path]) -> None:
    for plugin in plugins:
        for path in sorted(plugin.rglob("*.py")):
            if "__pycache__" in path.parts:
                continue
            rel = f"{plugin.name}/{path.relative_to(plugin)}"
            groups, used = collect_imports(path)
            for alternatives in groups:
                problems = []
                for module, names, line in alternatives:
                    why = resolve(module, names)
                    if why is None:
                        what = f"{module}" + (f" ({', '.join(names)})" if names else "")
                        later = " (its fallback; the first choice is gone)" if problems else ""
                        ok(f"import {rel}:{line}", what + later)
                        break
                    problems.append(f"line {line}: {why}")
                else:
                    fail(f"import {rel}", "; ".join(problems))
            for target, names in sorted(used.items()):
                try:
                    obj = importlib.import_module(target)
                except Exception:  # noqa: BLE001 - not a module: a function or class
                    continue
                gone = sorted(n for n in names if not hasattr(obj, n))
                if gone:
                    fail(f"names {rel}", f"{target} has no {', '.join(gone)}")
                else:
                    ok(f"names {rel}", f"{target}: {', '.join(sorted(names))}")
    for module, names in EXTRA_NAMES.items():
        why = resolve(module, names)
        if why:
            fail(f"import {module}", why)
        else:
            ok(f"import {module}", ", ".join(names))
    from speech.transcription import transcriber
    if "source" in inspect.signature(transcriber.transcribe_audio).parameters:
        ok("speech.transcription.transcriber.transcribe_audio", "takes source=")
    else:
        fail("speech.transcription.transcriber.transcribe_audio", "no source= parameter (voice.rs, wisp-recording)")
    check_undo()
    check_goals()
    check_wake()


def check_goals() -> None:
    """The wisp-goals plugin and helper drive Hermes's own goal and loop state."""
    try:
        from hermes_cli.goals import GoalManager
        from hermes_cli.loops import LoopManager
        from session_rules.automation import LoopState
    except Exception as exc:  # noqa: BLE001
        fail("wisp-goals", f"cannot import Hermes's goals and loops ({exc})")
        return
    gone = [f"GoalManager.{n}" for n in ("set", "pause", "resume", "clear", "is_active", "evaluate_after_turn",
                                         "status_line", "state", "refresh") if not hasattr(GoalManager, n)]
    gone += [f"LoopManager.{n}" for n in ("set", "pause", "resume", "clear", "is_due", "fire_tick", "abandon_tick",
                                          "complete_tick", "status_line", "state", "refresh")
             if not hasattr(LoopManager, n)]
    fields = set(getattr(LoopState, "__dataclass_fields__", {}))
    gone += [f"LoopState.{n}" for n in ("prompt", "status", "mode", "interval_seconds", "times", "until",
                                        "ticks_fired", "next_due_at", "last_fired_at", "awaiting_response",
                                        "paused_reason", "last_stop_reason", "route") if n not in fields]
    if "user_initiated" not in inspect.signature(GoalManager.evaluate_after_turn).parameters:
        gone.append("evaluate_after_turn(user_initiated=)")
    if gone:
        fail("wisp-goals", "Hermes's goals or loops changed: " + ", ".join(gone))
    else:
        ok("wisp-goals", "GoalManager, LoopManager, LoopState")


def check_wake() -> None:
    """wisp-wake ("Hey Will", D-2.02-4) builds Hermes's sherpa keyword spotter
    with the baked-in model and runs Hermes's listener; it turns speech into
    words with the same local transcriber as voice messages."""
    try:
        from speech.wake_word import listener as ww
        from speech.wake_word import engines
        from speech.transcription import transcriber as t
    except Exception as exc:  # noqa: BLE001
        fail("wisp-wake", f"cannot import Hermes's wake word or transcriber ({exc})")
        return
    gone = [n for n in ("_build_engine", "WakeWordDetector", "_PROVIDERS") if not hasattr(ww, n)]
    gone += [f"WakeWordDetector.{n}" for n in ("start", "pause", "resume", "stop")
             if not hasattr(getattr(ww, "WakeWordDetector", None), n)]
    if getattr(ww, "_PROVIDERS", {}).get("sherpa", ("",))[0] != "_SherpaKwsEngine" or not hasattr(engines, "_SherpaKwsEngine"):
        gone.append("the sherpa engine")
    gone += [n for n in ("_load_stt_config", "_get_provider", "transcribe_audio") if not hasattr(t, n)]
    try:
        import sherpa_onnx  # noqa: F401  # the wake-sherpa extra
    except Exception:  # noqa: BLE001
        gone.append("sherpa_onnx (the wake-sherpa extra)")
    # hermes-build.sh puts the model next to Hermes's code (wisp-wake's MODEL_DIR)
    model = Path(ww.__file__).resolve().parents[2] / "wake-models"
    if not any(model.glob("*/tokens.txt")):
        gone.append(f"the keyword model in {model}")
    if gone:
        fail("wisp-wake", "Hermes's wake word changed: " + ", ".join(gone))
    else:
        ok("wisp-wake", "listener, sherpa engine, local transcriber")


def check_undo() -> None:
    """wisp-chat-undo reads a chat's rows and marks the last turn's inactive."""
    try:
        from persistence.conversation import messages as m
    except Exception as exc:  # noqa: BLE001
        fail("wisp-chat-undo", f"cannot import persistence.conversation.messages ({exc})")
        return
    gone = [n for n in ("read_transcript", "deactivate_message") if not hasattr(m.MessageRepository, n)]
    fields = set(getattr(m.TranscriptRow, "__dataclass_fields__", {}) or getattr(m.TranscriptRow, "__slots__", ()))
    gone += [f"TranscriptRow.{n}" for n in ("id", "role", "content", "visibility") if n not in fields]
    active = getattr(getattr(m, "RowVisibility", None), "ACTIVE", None)
    if getattr(active, "value", None) != "active":
        gone.append("RowVisibility.ACTIVE == 'active'")
    if gone:
        fail("wisp-chat-undo", "Hermes's chat store changed: " + ", ".join(gone))
    else:
        ok("wisp-chat-undo", "read_transcript, deactivate_message, TranscriptRow")


# (e) ------------------------------------------------------------------------

def check_memory(home: Path) -> None:
    from tools import memory_tool
    from tools import memory_tool_store as store
    if store.ENTRY_DELIMITER == "\n§\n":
        ok("memory delimiter")
    else:
        fail("memory delimiter", f"is {store.ENTRY_DELIMITER!r}, memory.rs uses '\\n§\\n'")
    params = inspect.signature(store.MemoryStore.__init__).parameters
    defaults = default_config().get("memory") or {}
    for key, want in (("memory_char_limit", 2200), ("user_char_limit", 1375)):
        got = params[key].default if key in params else None
        conf = defaults.get(key)
        if got == want and conf == want:
            ok(f"memory {key}", str(want))
        else:
            fail(f"memory {key}", f"MemoryStore {got}, config default {conf}; memory.rs uses {want}")
    folder = Path(memory_tool.get_memory_dir())
    names = (store.MemoryStore._path_for("user"), store.MemoryStore._path_for("memory"))
    if folder.resolve() == (home / "memories").resolve() \
            and [Path(p) for p in names] == [folder / "USER.md", folder / "MEMORY.md"]:
        ok("memory files", "memories/USER.md, memories/MEMORY.md")
    else:
        fail("memory files", f"{folder}, {names[0]}, {names[1]}; memory.rs uses memories/USER.md and MEMORY.md")
    notebook = folder / "MEMORY.md"
    lock_file = folder / "MEMORY.md.lock"
    with store.MemoryStore._file_lock(notebook):
        if not lock_file.exists():
            fail("memory lock", f"Hermes did not lock {lock_file.name}; memory.rs takes that lock")
            return
        fd = os.open(lock_file, os.O_RDWR)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fail("memory lock", f"{lock_file.name} is not flock-ed by Hermes; memory.rs would not wait for it")
        except BlockingIOError:
            ok("memory lock", "flock on MEMORY.md.lock")
        finally:
            os.close(fd)


# (f) ------------------------------------------------------------------------

def check_skills(home: Path) -> None:
    from tools import skills_hub, skills_sync
    skills = home / "skills"
    manifest_file = Path(skills_sync.MANIFEST_FILE)
    if manifest_file.resolve() == (skills / ".bundled_manifest").resolve():
        skills_sync._write_manifest({"wisp-contract-check": "0123abcd"})
        text = manifest_file.read_text(encoding="utf-8") if manifest_file.exists() else ""
        manifest_file.unlink(missing_ok=True)
        if text.splitlines() == ["wisp-contract-check:0123abcd"]:
            ok("skills manifest", "skills/.bundled_manifest, name:hash lines")
        else:
            fail("skills manifest", f"wrote {text!r}; skills.rs reads name:hash lines")
    else:
        fail("skills manifest", f"is {manifest_file}; skills.rs reads skills/.bundled_manifest")
    lock = Path(skills_hub.LOCK_FILE)
    empty = getattr(getattr(skills_hub, "HubLockFile", None), "EMPTY", None)
    if lock.resolve() == (skills / ".hub" / "lock.json").resolve() and Path(skills_hub.HUB_DIR).name == ".hub" \
            and isinstance(empty, dict) and isinstance(empty.get("installed"), dict):
        ok("skills hub lock", "skills/.hub/lock.json with an installed map")
    else:
        fail("skills hub lock", f"is {lock} ({empty!r}); skills.rs reads skills/.hub/lock.json 'installed'")


# (g) ------------------------------------------------------------------------

def check_migrate_apis() -> None:
    from hermes_cli.backup import create_quick_snapshot
    params = inspect.signature(create_quick_snapshot).parameters
    missing = [p for p in ("label", "hermes_home", "keep", "max_file_size") if p not in params]
    if missing:
        fail("create_quick_snapshot", "no parameter " + ", ".join(missing))
    else:
        ok("create_quick_snapshot", "label, hermes_home, keep, max_file_size")
    if MIGRATE_SCRIPT.is_file():
        ok("docker_config_migrate.py", str(MIGRATE_SCRIPT))
    else:
        fail("docker_config_migrate.py", f"{MIGRATE_SCRIPT} is missing")


# (h) ------------------------------------------------------------------------

def check_config_keys() -> None:
    defaults = default_config()
    from hermes_cli import config as hermes_config
    containers = getattr(hermes_config, "_KNOWN_CONTAINER_TYPES", {}) or {}
    keys = dict.fromkeys(WISP_KEYS)
    for script in ENGINE_SCRIPTS:
        if script.is_file():
            for line in script.read_text(encoding="utf-8", errors="replace").splitlines():
                if not line.lstrip().startswith("#"):
                    for key in CONFIG_CALL.findall(line):
                        keys.setdefault(key)
    for key in keys:
        try:
            dig(defaults, key)
            ok(f"config {key}")
            continue
        except KeyError:
            pass
        if key in containers:
            ok(f"config {key}", "a list Hermes knows, not in DEFAULT_CONFIG")
            continue
        reader = READERS.get(key)
        if reader:
            source = inspect.getsource(importlib.import_module(reader))
            if f'"{key.rsplit(".", 1)[-1]}"' in source:
                ok(f"config {key}", f"read by {reader}")
                continue
        fail(f"config {key}", "Hermes no longer knows this key; Wisp's setting would be ignored")
    latest = defaults.get("_config_version")
    if CONFIG_VERSION_FILE.is_file():
        baked = CONFIG_VERSION_FILE.read_text(encoding="utf-8").strip()
        if baked == str(latest):
            ok("hermes-config-version", baked)
        else:
            fail("hermes-config-version", f"file says {baked}, Hermes says {latest}")
    else:
        fail("hermes-config-version", f"{CONFIG_VERSION_FILE} is missing")
    from approval import context as approval_context
    mode = approval_context._get_approval_mode()
    timeout = approval_context._get_approval_timeout()
    if mode == "manual" and timeout == 3600:
        ok("approvals read", "manual, 3600 s")
    else:
        fail("approvals read", f"Hermes reads Wisp's config as mode {mode!r}, timeout {timeout!r}")


def gateway_dm(home: Path, env: dict) -> dict:
    """What Hermes's gateway does with a stranger on each of Wisp's phone
    apps, with HERMES_HOME=home. In a process of its own, so the gateway's
    env bridging and plugin loading never reach this one."""
    r = subprocess.run([sys.executable, "-I", "-B", "-c", GATEWAY_DM_CODE, *PHONE_APPS],
                       env={**env, "HERMES_HOME": str(home)}, stdin=subprocess.DEVNULL,
                       capture_output=True, text=True, timeout=120)
    lines = r.stdout.strip().splitlines()
    if r.returncode != 0 or not lines:
        out = (r.stdout + r.stderr).strip().splitlines()
        raise RuntimeError(f"the gateway could not read {home / 'config.yaml'}: exit {r.returncode}: "
                           + " | ".join(out[-6:]))
    return json.loads(lines[-1])


def check_dm_read(home: Path, env: dict) -> None:
    """D-4.04-8, SEC-15: strangers get no answer and no pairing code, on
    WhatsApp even past an allow list. The value Hermes uses, from the
    throwaway home whose config.yaml is WISP_CONFIG."""
    got = gateway_dm(home, env)
    wrong = {app: got.get(app) for app in PHONE_APPS if got.get(app) != "ignore"}
    if wrong:
        fail("strangers ignored", f"Hermes's gateway reads Wisp's config as {wrong}; strangers would get a "
                                  "pairing code (unauthorized_dm_behavior)")
    else:
        ok("strangers ignored", "unauthorized_dm_behavior ignore on " + ", ".join(PHONE_APPS))


# (c) ------------------------------------------------------------------------

def check_plugins(plugins: list[Path], env: dict) -> None:
    from hermes_cli.plugins import discover_plugins, get_plugin_manager, get_pre_tool_call_directive
    discover_plugins()
    listed = {p.get("name"): p for p in get_plugin_manager().list_plugins()}
    for plugin in plugins:
        name = manifest(plugin).get("name") or plugin.name
        info = listed.get(name)
        if info is None:
            fail(f"plugin {name}", "Hermes did not find it in HERMES_HOME/plugins")
        elif info.get("error"):
            fail(f"plugin {name}", f"did not load: {info['error']}")
        elif not info.get("enabled"):
            fail(f"plugin {name}", "found but not enabled by plugins.enabled")
        else:
            ok(f"plugin {name}", f"{info.get('hooks', 0)} hook(s), {info.get('tools', 0)} tool(s)")
    for plugin in plugins:
        try:
            r = subprocess.run([str(HERMES_BIN), "plugins", "doctor", str(plugin), "--ci"],
                               env={**env, "PYTHONDONTWRITEBYTECODE": "1"},
                               stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=300)
        except (OSError, subprocess.SubprocessError) as exc:
            fail(f"doctor {plugin.name}", str(exc))
            continue
        if r.returncode == 0:
            ok(f"doctor {plugin.name}")
        else:
            out = (r.stdout + r.stderr).strip().splitlines()
            fail(f"doctor {plugin.name}", f"exit {r.returncode}: " + " | ".join(out[-12:]))
    for tool, args in (("terminal", {"command": "rm -rf ~/Documents"}),
                       ("write_file", {"path": "/etc/passwd", "content": "x"})):
        directive, message = get_pre_tool_call_directive(tool, args)
        if directive == "approve":
            ok(f"approve {tool}", (message or "").splitlines()[0] if message else "")
        else:
            fail(f"approve {tool}", f"got {directive!r}: Will would not be asked")
    # What Hermes's own tool dispatch (tools/calls.py) runs. With no one to
    # answer, the step must be held, not run. In a thread, so a gate that
    # waits for an answer shows up here instead of hanging the build.
    from hermes_cli.plugins import _dispatch_pre_tool_call_hooks
    result: dict = {}

    def gate() -> None:
        try:
            result["block"] = _dispatch_pre_tool_call_hooks("terminal", {"command": "rm -rf ~/Documents"})[0]
        except Exception as exc:  # noqa: BLE001
            result["error"] = f"{type(exc).__name__}: {exc}"

    worker = threading.Thread(target=gate, daemon=True)
    worker.start()
    worker.join(120)
    block = result.get("block")
    if worker.is_alive():
        fail("gate holds", "Hermes waited two minutes for an answer no one can give")
    elif "error" in result:
        fail("gate holds", result["error"])
    elif isinstance(block, str) and block.startswith("BLOCKED: plugin approval gate failed"):
        fail("gate holds", "Hermes's approval gate broke; it blocks, but Will's questions would never be asked")
    elif isinstance(block, str) and block:
        ok("gate holds", "no one to answer, so the step is blocked")
    else:
        fail("gate holds", "Hermes ran an approve step with no one to answer it")


# (i) ------------------------------------------------------------------------

def check_migration(base: Path, plugins: list[Path], names: list[str], env: dict) -> None:
    import yaml
    latest = default_config().get("_config_version")
    for label, version in (("unstamped", None), ("current", latest)):
        home = base / f"migrate-{label}"
        (home / "plugins").mkdir(parents=True)
        for plugin in plugins:
            (home / "plugins" / plugin.name).symlink_to(plugin)
        config = home / "config.yaml"
        config.write_text(wisp_config(names, version), encoding="utf-8")
        before = config.read_bytes()
        r = subprocess.run([sys.executable, "-I", "-B", str(MIGRATE_SCRIPT)], env={**env, "HERMES_HOME": str(home)},
                           stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=300)
        name = f"migrate {label} config"
        if r.returncode != 0:
            out = (r.stdout + r.stderr).strip().splitlines()
            fail(name, f"exit {r.returncode}: " + " | ".join(out[-8:]))
            continue
        if version is not None:
            if config.read_bytes() == before:
                ok(name, "left alone")
            else:
                fail(name, "a config at the current version was rewritten")
            continue
        data = yaml.safe_load(config.read_text(encoding="utf-8")) or {}
        problems = []
        if data.get("_config_version") != latest:
            problems.append(f"_config_version {data.get('_config_version')!r}, not {latest}")
        for key, want in (("approvals.mode", "manual"), ("approvals.timeout", 3600),
                          ("memory.memory_enabled", False), ("memory.user_profile_enabled", False),
                          ("skills.creation_nudge_interval", 0), ("curator.enabled", False),
                          ("unauthorized_dm_behavior", "ignore")):
            try:
                got = dig(data, key)
            except KeyError:
                got = "(missing)"
            if got != want:
                problems.append(f"{key} {got!r}, not {want!r}")
        enabled = (data.get("plugins") or {}).get("enabled")
        if not isinstance(enabled, list) or sorted(map(str, enabled)) != sorted(names):
            problems.append(f"plugins.enabled {enabled!r}, not {names}")
        if problems:
            fail(name, "; ".join(problems))
        else:
            ok(name, f"now at {latest}, Wisp's settings kept")


# (j) ------------------------------------------------------------------------

def check_phone_step(base: Path, env: dict) -> None:
    why = resolve("hermes_yaml", ["safe_load"])
    if why:
        fail("phone step reader", f"{why}; the step would not read config.yaml as Hermes does")
    else:
        ok("phone step reader", "hermes_yaml.safe_load, Hermes's own")
    for name, text, want in PHONE_CASES:
        label = f"phone step: {name}"
        home = base / ("phone-" + re.sub(r"[^a-z0-9]+", "-", name.lower()))
        home.mkdir(parents=True)
        config = home / "config.yaml"
        before = text.encode("utf-8")
        config.write_bytes(before)
        config.chmod(0o600)
        r = subprocess.run([str(ENGINE_MIGRATE), "phone-default", "--home", str(base), "--hermes-home", str(home),
                            "--hermes-python", sys.executable], env={**env, "HERMES_HOME": str(home)},
                           stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120)
        after = config.read_bytes()
        problems = []
        if (r.returncode == 0) != (want != "refused"):
            problems.append(f"exit {r.returncode}, but this config should be {want}")
        if any(p.name.startswith(".config.yaml.") for p in home.iterdir()):
            problems.append("a temp file was left")
        if want == "added":
            nl = b"\r\n" if b"\r\n" in before else b"\n"
            tail = after[len(before):]
            if not after.startswith(before) or not tail.endswith(nl + b"unauthorized_dm_behavior: ignore" + nl):
                problems.append(f"not the old bytes plus Wisp's lines: {after!r}")
            elif nl == b"\r\n" and tail.replace(b"\r\n", b"").count(b"\n"):
                problems.append("CRLF file got bare newlines")
            elif before and not before.endswith(b"\n") and not tail.startswith(nl):
                problems.append("the last line was not ended first")
            if config.stat().st_mode & 0o777 != 0o600:
                problems.append(f"mode {config.stat().st_mode & 0o777:o}, not 600")
        elif after != before:
            problems.append(f"config.yaml was changed: {after!r}")
        if want != "refused" and not problems:
            expected = "ignore" if want == "added" else "decline"
            try:
                got = gateway_dm(home, env)
            except Exception as exc:  # noqa: BLE001 - a config the gateway can't read is the finding
                got = {"error": str(exc)}
            wrong = {app: got.get(app) for app in PHONE_APPS if got.get(app) != expected}
            if wrong:
                problems.append(f"Hermes's gateway reads {wrong or got}, not {expected}"
                                + (f" ({got['error']})" if "error" in got else ""))
        if problems:
            out = (r.stdout + r.stderr).strip().splitlines()
            fail(label, "; ".join(problems) + (f" [step: {' | '.join(out[-4:])}]" if out else ""))
        else:
            ok(label, {"present": "left alone; the gateway reads the user's decline",
                       "added": "added; the gateway reads ignore",
                       "refused": "nothing written; the step runs again"}[want])


# (k) ------------------------------------------------------------------------

API_SERVER_TOOLS_CODE = """
import json
from hermes_cli.plugins import discover_plugins
discover_plugins()
from hermes_cli.config import load_config
from tools.toolsets import _get_platform_tools
print(json.dumps(sorted(_get_platform_tools(load_config(), "api_server"))))
"""


def check_api_server_tools(base: Path, plugins: list[Path], names: list[str], env: dict) -> None:
    home = base / "api-server-tools"
    (home / "plugins").mkdir(parents=True)
    for plugin in plugins:
        (home / "plugins" / plugin.name).symlink_to(plugin)
    (home / "config.yaml").write_text(wisp_config(names), encoding="utf-8")
    run_env = {**env, "HERMES_HOME": str(home), "PYTHONDONTWRITEBYTECODE": "1"}

    def toolsets() -> set[str]:
        r = subprocess.run([sys.executable, "-I", "-B", "-c", API_SERVER_TOOLS_CODE], env=run_env,
                           stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=300)
        if r.returncode != 0:
            raise RuntimeError(" | ".join((r.stdout + r.stderr).strip().splitlines()[-6:]))
        return set(json.loads(r.stdout.strip().splitlines()[-1]))

    before = toolsets()
    if "computer_use" in before:
        ok("api server tools before", "computer_use already on (Hermes changed its default)")
    else:
        ok("api server tools before", f"{len(before)} toolsets, no computer_use")
    r = subprocess.run([str(HERMES_BIN), "tools", "enable", "--platform", "api_server", "computer_use"],
                       env=run_env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        fail("api server computer_use", f"exit {r.returncode}: " + " | ".join((r.stdout + r.stderr).strip().splitlines()[-6:]))
        return
    after = toolsets()
    lost = sorted(before - after)
    if "computer_use" not in after:
        fail("api server computer_use", f"still off after the step: {sorted(after)}")
    elif lost:
        fail("api server computer_use", f"the step turned off {lost}")
    else:
        ok("api server computer_use", f"on, with the {len(before)} toolsets before")


def check_old_chats(plugins: list[Path]) -> None:
    plugin = next((p for p in plugins if p.name == "wisp-chats"), None)
    if plugin is None:
        skip("old chats", "no wisp-chats plugin")
        return
    from persistence.conversation.messages import NewMessage
    from persistence.conversation.sessions import NewSession
    from persistence_assembly import open_persistence, profile_scope
    store = open_persistence(profile_scope(), eager=True)
    sources = ["api_server"] * 12 + ["telegram", "cron"]
    for i, source in enumerate(sources):
        sid = f"wisp-contract-{i:02d}"
        store.sessions.create(NewSession(session_id=sid, source=source))
        store.messages.append(sid, NewMessage(role="user", content=f"Contract chat number {i}"))
        store.messages.append(sid, NewMessage(role="assistant", content="Noted."))
    spec = importlib.util.spec_from_file_location("wisp_chats_contract", plugin / "__init__.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    page = json.loads(module.wisp_chats({"limit": 5, "offset": 10}))
    ids = sorted(c.get("session_id") for c in page.get("chats", []))
    if page.get("ok") and page.get("total") == 14 and len(ids) == 4 and page.get("next_offset") is None \
            and all(c.get("messages") == 2 and c.get("first_message", "").startswith("Contract chat")
                    for c in page["chats"]):
        ok("old chats list", "14 chats, page 11-14 with titles, counts and first messages")
    else:
        fail("old chats list", f"wisp_chats gave {json.dumps(page)[:400]}")
    phone = json.loads(module.wisp_chats({"source": "phone"}))
    if [c.get("session_id") for c in phone.get("chats", [])] == ["wisp-contract-12"]:
        ok("old chats phone", "keeps to phone chats")
    else:
        fail("old chats phone", f"wisp_chats source=phone gave {json.dumps(phone)[:300]}")
    from tools.session_search_tool import session_search
    read = json.loads(session_search(session_id="wisp-contract-03"))
    if read.get("mode") == "read" and "Contract chat number 3" in json.dumps(read):
        ok("old chats read", "session_search reads a chat whole by session_id")
    else:
        fail("old chats read", f"session_search(session_id=...) gave {json.dumps(read)[:300]}")


# ----------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--plugins", required=True, type=Path, help="folder with Wisp's Hermes plugins")
    opts = parser.parse_args()

    home_env = os.environ.get("HERMES_HOME", "")
    if not home_env:
        print("hermes-contract: set HERMES_HOME to a throwaway folder", file=sys.stderr)
        return 2
    home = Path(home_env)
    if home.exists() and any(home.iterdir()):
        print(f"hermes-contract: {home} is not empty; this check only runs in a throwaway home", file=sys.stderr)
        return 2
    plugins = plugin_dirs(opts.plugins)
    if not plugins:
        print(f"hermes-contract: no plugins in {opts.plugins}", file=sys.stderr)
        return 2
    names = [manifest(p).get("name") or p.name for p in plugins]

    # The home Wisp gives Will: its plugins linked in and its first config.
    (home / "plugins").mkdir(parents=True, exist_ok=True)
    for plugin in plugins:
        (home / "plugins" / plugin.name).symlink_to(plugin)
    (home / "config.yaml").write_text(wisp_config(names), encoding="utf-8")
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if runtime:
        Path(runtime).mkdir(mode=0o700, parents=True, exist_ok=True)
    scratch = home.parent / f"{home.name}-contract"
    scratch.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)

    try:
        stamp = json.loads(PROVENANCE.read_text(encoding="utf-8"))
        print(f"Hermes contract check: Hermes {stamp.get('version')} ({stamp.get('revision')})", flush=True)
    except (OSError, ValueError):
        print("Hermes contract check", flush=True)

    run_check("tools", check_tools)
    run_check("hooks", check_hooks, plugins)
    run_check("imports", check_imports, plugins)  # before the plugins load: warm imports load fast
    run_check("memory", check_memory, home)
    run_check("skills", check_skills, home)
    run_check("migrate apis", check_migrate_apis)
    run_check("config keys", check_config_keys)
    run_check("plugins", check_plugins, plugins, env)
    run_check("strangers", check_dm_read, home, env)  # after: it loads the plugins in a process of its own
    run_check("migration", check_migration, scratch, plugins, names, env)
    run_check("phone step", check_phone_step, scratch, env)
    run_check("api server tools", check_api_server_tools, scratch, plugins, names, env)
    run_check("old chats", check_old_chats, plugins)

    failed = [r for r in RESULTS if r[0] == "FAIL"]
    if failed:
        print(f"\nHermes contract: {len(failed)} problem(s). Wisp relies on these; see build_files/README.md.",
              file=sys.stderr)
        for _status, name, detail in failed:
            print(f"  {name}: {detail}", file=sys.stderr)
        return 1
    print(f"Hermes contract: all {len(RESULTS)} checks passed", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
