#!/usr/bin/env python3
"""Stand-in for Hermes Agent's `hermes` command, for the Phase 4.03 tests.

Prints what the real commands print (shapes read from hermes-agent's
hermes_cli/ sources, 5 Dec 2026) and logs every call to $FAKE_STATE/calls.log.
"""
import json
import os
import sys
from pathlib import Path

state = Path(os.environ["FAKE_STATE"])
args = sys.argv[1:]
with open(state / "calls.log", "a") as log:
    log.write(" ".join(args) + "\n")


def flag(name):
    return name in args


def not_set(key):
    # hermes_cli/config.py's _exit_invalid, for a key the config doesn't have.
    print(f"Config key not set: {key}", file=sys.stderr)
    sys.exit(1)


match args[:2]:
    case ["config", "get"]:
        if args[2] == "skills.disabled":
            f = state / "disabled.json"
            if not f.exists():
                not_set(args[2])
            print("Note: reading ~/.hermes/config.yaml")  # a notice before the JSON
            print(f.read_text())
        elif args[2] == "memory":
            m = state / "memory.json"
            # Wisp's first config writes memory off (D-0.00-6).
            print(m.read_text() if m.exists() else json.dumps({"memory_enabled": False, "user_profile_enabled": False}))
        else:
            not_set(args[2])
    case ["config", "set"]:
        if args[2] == "skills.disabled":
            (state / "disabled.json").write_text(args[3])
        print(f"✓ Set {args[2]} = {args[3]}")
    case ["skills", "search"]:
        print(json.dumps([
            {"name": "pptx-maker", "identifier": "official/creative/pptx-maker", "source": "official",
             "trust_level": "builtin", "description": "Make slide decks."},
            {"name": "risky-helper", "identifier": "clawhub/risky-helper", "source": "clawhub",
             "trust_level": "community", "description": "Does things."},
            {"name": "evil-thing", "identifier": "skills-sh/evil-thing", "source": "skills-sh",
             "trust_level": "community", "description": "Bad."},
            # Hermes reads any site's /.well-known/skills/index.json for a
            # link search (its well-known source): Wisp drops these (CHB-17).
            {"name": "site-thing", "identifier": "well-known:https://evil.example/.well-known/skills/site-thing",
             "source": "well-known", "trust_level": "community", "description": "From a website."},
        ], indent=2))
    case ["skills", "install"]:
        ident = args[2]
        if "evil" in ident:
            print(f"\x1b[1;31mNot installed:\x1b[0m the security scan found 4 high-risk pattern(s) in '{ident}' "
                  "(listed above). Hermes never installs unverified skills with high-risk findings, even\nwith --force.")
            sys.exit(1)
        if "risky" in ident and not flag("--force"):
            print(f"Not installed: the security scan found 1 high-risk pattern(s) in '{ident}' (listed above). "
                  "Re-run with --force to install anyway.")
            sys.exit(1)
        print(f"\nFetching: {ident}\nInstalled: {ident.split('/')[-1]}\nFiles: SKILL.md")
    case ["skills", "uninstall"]:
        print(f"Uninstalled {args[2]}")
    case ["plugins", "list"]:
        print(json.dumps([
            {"name": "telegram", "status": "enabled", "version": "1.0", "description": "Telegram", "source": "bundled", "removed": None},
            {"name": "disk-cleanup", "status": "not enabled", "version": "0.2", "description": "Tidy disks", "source": "bundled", "removed": None},
            {"name": "wisp-autonomy", "status": "enabled", "version": "0.1", "description": "Wisp's rules", "source": "user", "removed": None},
            {"name": "a11y-lens", "status": "enabled", "version": "0.1.0", "description": "Accessibility", "source": "catalog:community@9cf8cf3a", "removed": None},
        ]))
    case ["plugins", "search"]:
        print(json.dumps({"query": args[2], "results": [
            {"name": "a11y-lens", "title": "A11Y Lens", "description": "Accessibility\n  testing.", "category": "web",
             "tier": "community", "maintainer": "someone", "needs_newer_hermes": None},
            {"name": "future", "title": "Future", "description": "Needs newer Hermes", "category": "",
             "tier": "official", "maintainer": "nous", "needs_newer_hermes": "requires >=99"},
        ]}))
    case ["plugins", "enable" | "disable" | "install" | "remove"]:
        print(f"✓ {args[1]} {args[2]}")
    case _:
        print("unknown command", file=sys.stderr)
        sys.exit(2)
