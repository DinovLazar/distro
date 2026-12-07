# build_files

What builds the Wisp image, besides the `Containerfile`:

- `build.sh`: every change to the system image, and the checks that stop the build when something Wisp needs is missing.
- `hermes-build.sh`: builds Will's engine, Hermes Agent, in its own stage.
- `hermes-contract.py`: run by `build.sh`; checks that the pinned Hermes still has what Wisp needs.
- `signing-policy.py`: run by `build.sh`; writes `/etc/containers/policy.json`, so installed PCs accept only Wisp images signed with Wisp's key (D-1.02-1). Tested by `tests/test_signing_policy.py`.
- `image-info.sh`: writes `/usr/lib/wisp/image-info.json` and the `IMAGE_ID` and `IMAGE_VERSION` lines of os-release (D-1.02-4).
- `shipped-paths.txt`: names users' settings and data point to (see below).

## Bumping Hermes

1. Change `HERMES_TAG` and `HERMES_COMMIT` in the `Containerfile` together, in one commit. `HERMES_COMMIT` is the full 40-character commit the tag points to (`git ls-remote https://github.com/NousResearch/hermes-agent refs/tags/<tag>^{}`). The build stops if the tag points anywhere else (BLD-22, SEC-18).
2. Build. `hermes-contract.py` runs inside `build.sh` and checks, against the new Hermes: the tool arguments and plugin hooks Will's safety rules read; that every Wisp plugin loads and `approve` still stops a risky step (and a broken plugin blocks instead of letting the step through); the Hermes parts the Wisp app and helpers import (memory notebooks and their lock, skills lists, backups, speech to text); the settings keys Wisp writes; and that Hermes's settings migration keeps a Wisp config. Its docstring is the full list. A failure names what changed.
3. When a check fails, change Wisp to match the new Hermes, then change the check in `hermes-contract.py` in the same commit. Coverage for anything new Wisp starts using from Hermes goes into `hermes-contract.py` too.
4. Test in the VM: an existing account (its `~/.hermes` is migrated by `wisp-engine-migrate` at the next start) and a new one.

The monthly workflow "Watch Hermes and its bundled runtimes" (`.github/workflows/hermes-watch.yml`, D-7.01-17) fails when a newer Hermes release exists or the runtimes Hermes bundles are behind. It never bumps anything itself.

## shipped-paths.txt is API

Users' settings and data point to names Wisp ships: a wallpaper they picked, an icon theme, an extension in their enabled list, a unit they turned off, an app the installer gave them (GAP1-09, GAP1-14). `shipped-paths.txt` lists them.

- Never remove a line. Never rename what a line names without keeping a compatibility link (a symlink, an alias unit, a second extension folder) at the old name for at least one Fedora release.
- Add a line for every new name of these kinds when it first ships.
- `build.sh` checks that every entry is in the image. `tests/test_shipped_paths.py` checks the repo: every entry has its source, every app in `wisp.preinstall` is listed and the other way round, and (with full git history) no app was ever deleted from `wisp.preinstall`.
- An app Wisp stops picking moves to the Retired section at the end of `wisp.preinstall`; deleting its entry would uninstall it from every PC (GAP1-07). What retiring means (keep installing it on new PCs, or a list `flatpak preinstall` leaves alone) is for the user to decide when the first app is retired, after the VM check.

## Moving Wisp folders later (Q20/Q23)

A plan only. Q20 placed the agent folder at `~/Will` (D-6.01-1), and recordings moved there with a link at the old path (D-6.01-2). The workshop may still move there (D-4.06-3), and Q23 (the projects folder) is open; nothing else moves until the user decides. Today the paths are written into the code: recordings in `~/Will/Recordings` (with `~/.local/share/wisp/recordings` linked to it), the workshop in `~/.local/share/wisp/workshop`, projects in `~/Projects`. `~/.config/wisp/projects.json` and `~/.local/state/wisp/workshop.json` store absolute paths (GAP1-15).

When a move is decided:

1. One place says where the folders are: `~/.config/wisp/paths.json`, with `version`, `recordings`, `workshop` and `projects`. The extension's `recorder.js`, the Wisp app (Rust) and `wisp-workshop` all read it, with today's paths when it is missing.
2. The move is a numbered migration step, run once per account and recorded like Wisp's other default steps: it moves the data, then leaves a symlink at the old path, so an older Wisp after going back still finds everything.
3. The same step rewrites the absolute paths in `projects.json` and `workshop.json` (or they are stored relative to a folder from `paths.json` from then on).
4. All readers switch to `paths.json` in one build, before the build that moves anything.
