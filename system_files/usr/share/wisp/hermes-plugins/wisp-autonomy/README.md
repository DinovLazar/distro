# wisp-autonomy (Hermes Agent plugin)

Phase 2.05. Decides which of Will's steps need your yes, from the level you pick (D-2.01-4, D-2.05-3, D-2.05-4). The yes is asked in Wisp's allow/deny popup under the taskbar dots (`approvals.js` in the Wisp spotlight extension) and in the Wisp app.

| Level | What Will does without asking | What asks |
|---|---|---|
| **Careful** | Reads, searches, opens apps and files | Every change, every program Wisp doesn't know, every piece of code |
| **Balanced** (default) | The above, plus changing files and running programs inside `~/Projects`, `~/Will` and your free folders, when Wisp can see the whole step stays there | Installing or removing apps, changing settings, changing files anywhere else, sending email or messages, posting online, scripts, programs and code Wisp can't follow (a script outside those folders, one Wisp can't read, one this command writes first, one whose code names places outside those folders, `python3 -c`, `execute_code`, code in a web page), changing a project's `.git` hooks or settings, typing and key presses on your screen or into a running program |
| **Free** | Everything else | Only the always-ask list |

**Always asks, on every level** (Deny and Allow once only, never "Always allow"):

- deleting files: `rm` and friends, `find -delete`, moving files into `/tmp` or a system folder (also with `rsync --remove-source-files` or a patch's `Move File`), `rsync --delete`, `git reset --hard`, `git clean`, `git checkout -- .`, `git update-ref -d`, `git reflog expire --expire=now`, `git gc --prune=now` and other ways of throwing work away;
- admin and system changes: `sudo`, `rpm-ostree`, `bootc`, `dnf`, system files, going back to the previous Wisp (`wisp-go-back apply`, D-1.02-4);
- passwords and keys, reading them too: keyrings, `~/.ssh`, `~/.gnupg`, password managers, browser and mail profiles, chat apps' data, cloud logins (`~/.aws`, `~/.config/gcloud`, `~/.azure`, `~/.kube`), `~/.npmrc`, `~/.pypirc`, `~/.cargo/credentials`, `~/.hermes/.env`, the logins in `~/.hermes/auth*.json`, their copies in `~/.hermes/state-snapshots` and `~/.hermes/backups` (GAP1-01), `gh auth token`, `hermes config get … --raw` or a key's own name; also a recursive search, copy or archive of a folder that holds any of them (`grep -r … ~`, `cp -r ~ …`, `tar … ~`);
- Will's own rules and Wisp's own parts: `~/.hermes`, `~/.config/wisp`, the engine's environment (`~/.config/environment.d`, `systemctl --user set-environment`, `wisp-engine.service` drop-ins), any desktop add-on (`~/.local/share/gnome-shell/extensions`, `gnome-extensions enable` or `install`, the list of enabled extensions, `~/.config/dconf/user`), Wisp's own settings schemas, stopping the engine, Wisp or your session (`systemctl --user stop wisp-engine`, `killall gnome-shell`, `gnome-session-quit`), a link to a folder that holds any of these, `Personality.md`, `Instructions.md`, `How I use Wisp.md` and `Memory/` in `~/Will` (D-6.01-4);
- the engine's approval route: anything that talks to `/v1/runs/<id>/approval` on port 8642 (`nc 127.0.0.1 8642` too, or a curl config file that names it), or names `approval.key` or `/run/user/<uid>/wisp`;
- with self-building on (Phase 4.06), every change Will makes to Wisp (`wisp_build_apply`, `wisp_build_undo`). The popup lists every file the draft adds, changes, removes or renames ("Adds bin/clock", "Renames bin/old to bin/new"), the ones that start programs first; the workshop records which draft the yes is for. His drafts in `~/.local/share/wisp/workshop` are free while it is on;
- a step Wisp could not check to its end: a command nested too deep or too long to follow, a patch with a file line Wisp can't read, a container given your home folder, `awk` running a command it builds, a tool call whose arguments aren't where Will's engine keeps them (a renamed `command`, `code` or `path`, GAP1-V01) ("Run a step Wisp could not check").

## Settings

`~/.config/wisp/autonomy.json`, always this path (nothing in the environment can move it):

```json
{"level": "balanced", "free_folders": []}
```

- No file, a file Wisp can't read, or broken JSON: Balanced.
- JSON that isn't an object (a list, a number, text): Careful.
- An object with no `level`: Balanced. `level` is not case-sensitive (`"Balanced"` works); any other value, or one that isn't text, counts as Careful.
- `free_folders` counts only when it is a list of text; otherwise no extra folders are free.
- `~/Projects` and `~/Will` are always free folders on Balanced (D-2.05-7, D-6.02-1), even with an empty list, and so is the folder of every project in the Wisp app's list (`~/.config/wisp/projects.json`, strictly inside the home folder), since a project can use a folder you pick (D-6.02-3, D-6.02-4). Making a project for a chat (`wisp_project`, the wisp-projects plugin) counts as changing files in `~/Projects`, or in the folder named for it.

## How it works

Hermes calls the plugin's `pre_tool_call` hook before every tool call. When a step needs a yes, the plugin returns `{"action": "approve", "message": ..., "rule_key": ...}` and Hermes's own approval gate asks. The message is a plain title, the command or path, and a tag (`[wisp-ask]` or `[wisp-always:delete]`) that tells the popup which buttons to show. A long command shows its first 200 characters, then the parts that need the yes, then `[N characters not shown]`.

- apt and pacman through Wisp's Ubuntu and Arch boxes (`/usr/libexec/wisp/wisp-box`, D-1.05-2) count as installs: `wisp-box apt install`, `pacman -S`, `yay`, `dpkg -i` and `makepkg` ask like `flatpak install` (keys such as `wisp-ask:install:box-apt-install`); `apt search`, `pacman -Ss` and `-Q`, `dpkg -L`, `wisp-box status`, `sync` and `tidy` only look and are free.
- The rule key (`wisp-ask:install:flatpak-install`) is what "Always allow" remembers, so it stays narrow: a script's key names that one file (`wisp-ask:run:python3-1a2b3c4d`), and chained steps get a key naming all of them (`wisp-ask:install:install-flatpak-install+send-curl-example.com`), so one "Always allow" never covers what is chained to it.
- Always-ask keys are single-use: the plugin adds a new random ending each time, so a remembered "always" answer can never match one again.
- Answers sent to the engine's approval route need the `X-Wisp-Approval` key from `/run/user/<uid>/wisp/approval.key`, which `wisp-engine-setup` makes fresh at every engine start. Wisp's popup and the Wisp app send it; Will's steps that name the route or the key always ask.
- A shell command that Hermes's own check flags is left to Hermes only when Hermes will really ask now, so you get one popup, not two, and never none. Will's own rules are always Wisp's question.
- Commands are read the way the shell reads them: `$HOME` and `~`, variables (with `${X:-default}`, `$USER`, `$PWD`), `cd` (and `CDPATH`), `bash -c`, `eval`, `xargs` and `parallel` (with the paths the commands before the pipe name, so `find ~/.ssh | xargs cat` reads keys), `sudo` and other programs that start a command (`toolbox run`, `flatpak-spawn`, `tmux`, terminals, `git rebase -x`, `npm exec`, `make --eval`, `at`), `$( )`, `printf` escapes piped into a shell, pipes and redirects such as `2>` and `&>`, links (`/home` and `/var/home` are the same folder) and `/proc/self/root`. A path built from parts Wisp can't work out still counts by the names in it (`.ssh`, `approval.key`).
- Relative paths are taken from the folder Hermes runs the chat's commands in, which follows `cd` from one step to the next (for terminal commands, the folder Hermes keeps under the turn's own key). When Wisp can't ask Hermes for it, every relative path asks, and a name like `id_ed25519` counts on its own.
- Scripts Will runs (`python3 build.py`, `./run.sh`, `source x.sh`) are read first, up to 256 KiB: the code rules check the whole file (and the local files a Python or JavaScript script imports), and for shell scripts the commands in the first 64 KiB (1,500 commands) are checked like Will's own. A script Wisp can't read (missing, too big, a compiled program), one written earlier in the same command with text Wisp can't see, a shell script cut at the limit, or code that finds the home folder or names a path outside the free folders asks on Balanced. A script written in the same command is checked by what was written; `chmod +x` or `touch` before running it don't change that.
- `make`, `npm`/`pnpm`/`yarn` scripts (`npm test`, `npm run build`) and git's own settings and hooks run commands from files in the project: their always-ask steps (deleting, Will's rules, keys) always ask, and inside a free folder the run itself stays Careful-only, as working in the projects folder was promised (D-2.01-4). For `make` that means the recipes it will run: the goals you name (or the first target), what they need, `$(MAKE)` calls and `$(shell ...)`. A deleting `clean:` rule asks only when make runs it; a recipe Wisp can't rule out (a needed name it can't work out) asks on Careful and Balanced.
- Helpers Will starts with `delegate_task` are Hermes agents of their own, and their tool calls go through the same `pre_tool_call` hooks (checked in Hermes v0.23.6: `agent/subagents/spawn.py` makes an `AIAgent`, and `agent/tool_executor.py` runs the hooks for every tool call).

**Using the desktop and the browser** (Phase 2.06): screenshots, listing windows and reading a window's buttons are free. Clicking, scrolling and dragging (Wisp's `desktop` tool, Hermes's `computer_use`) and acting in Will's browser ask on Careful only, like running a program. Typing and key presses on the desktop ask on Balanced too (D-2.05-4), with their own rule key, so an "Always allow" given to a click never covers them, and typed text that reads as a command is checked as one. Hermes's own computer_use asks its own question before every click; `wisp-engine-setup` tells it once (`cua:<action>:background` lines in `command_allowlist`) to leave those to these rules, so there is one question, not two.

This is a best-effort reading of commands and paths, not a sandbox (D-2.05-3). A program can still do things Wisp can't see from its command line. Hermes's hard blocklist stays on underneath, and a real sandbox is a later step.

## Turning it on

On Wisp it is on already: `wisp-engine-setup` (run by `wisp-engine.service`, D-7.01-13) links it into `~/.hermes/plugins` and, when there is no `~/.hermes/config.yaml` yet, writes:

```yaml
approvals:
  mode: manual      # Hermes asks about every risky command it spots (no AI guessing)
  timeout: 3600     # no answer in an hour counts as a no
plugins:
  enabled: [wisp-autonomy, wisp-self-building, wisp-agent-folder]
```

With an older config, setup enables the plugin once (and tries again at the next start until the config names it); after that, your own choice stands. At every start `wisp-engine-check` makes sure the rules really loaded and writes `/run/user/<uid>/wisp/engine-status.json`. When they didn't, `approvals.mode` isn't `manual`, or the approval key check didn't install, the taskbar widget and the Wisp app show "Will’s safety rules are off".

On a hand-installed Hermes: `mkdir -p ~/.hermes/plugins && ln -s /usr/share/wisp/hermes-plugins/wisp-autonomy ~/.hermes/plugins/wisp-autonomy`, then the same config and restart `hermes gateway`. Check it loads with `hermes plugins doctor ~/.hermes/plugins/wisp-autonomy`.

## Tests

```bash
python3 -m unittest discover -s tests     # from the repo root
```

`tests/test_wisp_autonomy.py` covers the levels and keys; `tests/test_wisp_autonomy_adversarial.py` covers the ways around them that were found, row by row.
