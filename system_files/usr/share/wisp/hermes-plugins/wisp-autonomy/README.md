# wisp-autonomy (Hermes Agent plugin)

Phase 2.05. Decides which of Will's steps need your yes, from the level you pick (D-2.01-4, D-2.05-3). The yes is asked in Wisp's allow/deny popup under the taskbar dots (`approvals.js` in the Wisp spotlight extension).

| Level | What Will does without asking | What asks |
|---|---|---|
| **Careful** | Reads, searches, opens apps and files | Every change |
| **Balanced** (default) | The above, plus running programs and changing files inside the free folders (the agent and projects folders) | Installing or removing apps, changing settings, changing files elsewhere in your home folder, sending email or messages, posting online |
| **Free** | Everything else | Only the always-ask list |

**Always asks, on every level:** deleting files, admin or system changes (`sudo`, `rpm-ostree`, system files), money and passwords (keyrings, `~/.ssh`, password managers), and changes to Will's own rules (`~/.hermes`, `~/.config/wisp`). With self-building on (Phase 4.06), every change Will makes to Wisp (`wisp_build_apply`, `wisp_build_undo`) asks too, showing the files it adds or changes; his drafts in `~/.local/share/wisp/workshop` are free while it is on. These only get Deny and Allow once: "Always allow" is never offered.

How it works: Hermes calls the plugin's `pre_tool_call` hook before every tool call. When a step needs a yes, the plugin returns `{"action": "approve", "message": ..., "rule_key": ...}` and Hermes's own approval gate asks the user. The message is three lines: a plain title, the command or path, and a tag (`[wisp-ask]` or `[wisp-always:delete]`) that tells the popup which buttons to show. The rule key (`wisp-ask:install:flatpak-install`) is what "Always allow" remembers, so it stays narrow. A shell command that Hermes's own check already flags is left to Hermes, so you get one popup, not two.

**Using the desktop and the browser** (Phase 2.06): screenshots, listing windows and reading a window's buttons are free; clicking, typing, keys and scrolling (Wisp's `desktop` tool, Hermes's `computer_use`) and acting in Will's browser ask on Careful only, like running a program. Hermes's own computer_use asks its own question before every click; `wisp-engine-setup` tells it once (`cua:<action>:background` lines in `command_allowlist`) to leave those to these rules, so there is one question, not two.

This is a best-effort reading of commands and paths, not a sandbox. Hermes's hard blocklist stays on underneath.

## Settings

`~/.config/wisp/autonomy.json` (until the settings app exists, Part 4):

```json
{"level": "balanced", "free_folders": []}
```

The free folders are always the agent folder `~/Will` (Phase 6.01; the files in it that steer Will, such as Personality.md and Memory, still always ask), the projects folder `~/Projects` (Phase 6.02) and the folder of every project in the Wisp app's list (`~/.config/wisp/projects.json`, inside the home folder only). `free_folders` adds more. Making a project for a chat (the `wisp_project` tool of the wisp-projects plugin) counts as changing files in the projects folder, or in the folder the user named for it. An unknown level counts as Careful; a missing file counts as Balanced.

## Turning it on

On Wisp it is on already: `wisp-engine-setup` (run by `wisp-engine.service`, D-7.01-13) links it into `~/.hermes/plugins` and, when there is no `~/.hermes/config.yaml` yet, writes:

```yaml
approvals:
  mode: manual      # Hermes asks about every risky command it spots (no AI guessing)
  timeout: 3600     # no answer in an hour counts as a no
plugins:
  enabled: [wisp-autonomy]
```

With an older config, add those lines by hand and run `systemctl --user restart wisp-engine`. On a hand-installed Hermes: `mkdir -p ~/.hermes/plugins && ln -s /usr/share/wisp/hermes-plugins/wisp-autonomy ~/.hermes/plugins/wisp-autonomy`, then the same config and restart `hermes gateway`. Check it loads with `hermes plugins doctor ~/.hermes/plugins/wisp-autonomy`.

## Tests

```bash
python3 -m unittest discover -s tests     # from the repo root
```
