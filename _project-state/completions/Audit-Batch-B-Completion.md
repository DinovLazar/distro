# Audit · Batch B — Completion Report (autonomy and approval hardening)

**Date:** 2026-12-06
**Commit range:** not committed yet: the working tree of branch `claude/audit-batch-b`, based on origin/main f1a33b8. The lead commits and opens the PR.
**Outcome (one line):** "Will asks before risky steps" now holds against everyday shell tricks, secrets always ask, always-ask answers can't be remembered, answers to Will's questions need a key Will can't read, the allow/deny buttons arm after 700 ms, and a health check shows when Will's safety rules are off.

## 1. What shipped (plain language)
The rules that decide when Will must ask (`wisp-autonomy`) were rebuilt to read commands the way the shell does, so wrapping a delete in a loop, a script, `bash -c` or a move to `/tmp` no longer slips past. Reading passwords and keys now always asks. On Balanced, scripts, unknown programs and code ask unless they provably stay in a free folder, and `~/Projects` and `~/Will` are now free folders. Answers to Will's questions need a fresh key from `/run/user/<uid>/wisp/approval.key`, the buttons wait 700 ms before they take a click, and a health check after each engine start warns in the taskbar widget and the Wisp app when the rules are off, with a button to turn them back on. CI now runs the Python tests.

## 2. Definition of done
From the batch goal in the audit report:
- ✅ One robust command parser: new shell reader in `system_files/usr/share/wisp/hermes-plugins/wisp-autonomy/policy.py` (589 → 5,911 lines); 308 table rows in `tests/test_wisp_autonomy_adversarial.py` (263 ways around the rules, 45 everyday steps that must stay free), each checked at all three levels.
- ✅ Secrets treated as secrets: reading a secret place is always-ask ("Read passwords or keys"), including globs, `xargs`, recursive search, copy and archive of a folder that holds one.
- ✅ Always-ask keys that can't be remembered: single-use rule keys plus a clean-up at every start (`__init__.py`, `guard.py`; mutation checks in `tests/test_wisp_autonomy_plugin.py` fail when either is removed).
- ⚠️ An approval credential Will can't read: built for the engine's HTTP approval route (`guard.py`, `engine.js`, `engine.rs`). Answers given inside Hermes (control socket, phone, CLI, TUI) don't pass through it; see section 4.
- ✅ An arming delay on the popup and the in-app card (D-2.05-6).
- ✅ Health check and warning (D-4.03-7): `wisp-engine-check`, widget row, app banner and fix button.
- ✅ Probe cases as tests in CI (SEC-P1, BLD-21): `.github/workflows/build.yml` step "Run the Python tests"; 47 tests before, 138 now.
- ✅ Docs: decisions.md, this report, current-state.md, file-map.md, 00_stack-and-config.md, CLAUDE.md; component READMEs (wisp-autonomy, wisp-self-building, spotlight extension, both apps).
- ❌ Tested in the VM: not yet (section 7).

### Every finding (39): 35 fixed, 4 partly fixed, none skipped

| Finding | Outcome | What changed |
|---|---|---|
| BLD-01 | Fixed | New quote-aware shell reader: `$( )`, backticks, `<( )`, pipes, here-docs, `( )`, `{ }`, `!`, loop and if keywords, redirects such as `1>`, `2>`, `&>` and `>\|`; wrappers (`sudo`, `env`, `xargs`, `parallel`, `watch`, `busybox`, `nohup`, `timeout`, `toolbox run`, terminals, `tmux`, `at` and more); `bash -c`, `eval`, `source`, functions and aliases. Over-limit commands fail closed ("Run a step Wisp could not check"). Patches follow Hermes's own grammar, `Move File` included |
| BLD-02 | Fixed (D-2.05-4) | Unknown programs, scripts, one-liners and `execute_code` ask on Balanced unless provably inside a free folder; `computer_use` actions other than pointing ask on Balanced. Browser typing waits for NB-1; build tools in free folders stay Careful-only (question below) |
| BLD-03 | Fixed | Secret reads always ask ("Read passwords or keys"), also through globs, `xargs` and `parallel`, recursive `grep`/`rg`/`search_files`, `cp -r`, `tar`, `rsync`, `zip`, `hermes config get … --raw` and `gh auth token`. New secret places: `~/.hermes/.env`, `~/.hermes/auth*.json`, gh, rclone, aws, kube, gcloud, azure, `.npmrc`, `.pypirc`, cargo credentials, Thunderbird, Signal, Discord, Telegram, goa-1.0. A URL with `$( )` or an unknown variable asks "send" |
| BLD-V02 | Fixed (D-2.05-5) | Always-ask rule keys are single-use; remembered `wisp-always` answers are cleared whenever the engine loads the plugin |
| EXT-03 | Fixed (D-2.05-6) | 700 ms arming in `approvals.js` and `ApprovalCard.svelte` |
| SEC-01 | Fixed | `~`, `$HOME`, `${HOME}`, the XDG variables, `$USER`, `$PWD`, `$OLDPWD`, `${X:-default}`, `CDPATH` and earlier assignments are worked out; a path with an unknown part still counts by its fixed start and by names such as `.ssh` or `approval.key`. Expansions are capped (64 KiB a word) so a crafted command can't use up the engine's memory |
| SEC-02 | Fixed | Sources of `mv`, `gio move` and `rsync --remove-source-files` / `--remove-sent-files` are judged; moving into `/tmp` or a system folder is always delete; a secret source always asks; `ln` judges both ends; `-t` is handled |
| SEC-04 | Fixed | Same work as BLD-03 |
| SEC-05 | Partly fixed (D-2.05-5) | Approval key, the guard on Hermes's approval route, the header from the extension and the app, and the classifier guard (commands that name the route, port 8642, the key or the runtime folder always ask). In-process answer paths are not covered (section 4) |
| SEC-07 | Fixed | Single-use keys and the clean-up; Wisp leaves a command to Hermes's own question only when Hermes v0.23.6 will really ask now, never when an earlier "always" would wave it through |
| SEC-V01 | Fixed (D-2.05-4) | Scripts are read before they run (up to 256 KiB), also one written earlier in the same command; their always-ask steps ask on every level |
| SEC-V02 | Fixed | Every path is checked as written and with its links followed, against both forms of home, `/tmp` and `/var/tmp`; `/home` and `/var/home` are one folder; `/proc/self/root` paths; a link made in the same command to a folder that holds Will's rules or keys |
| SEC-V03 | Fixed | `sed e`/`w`, `sort -o`, `awk system()` and `print >`, `find -fprint`/`-exec`, `fd -x`, `git --output` and risky `-c` keys, `gio copy`/`move`, `flatpak run --command`, `yq -i`, `perl -i`, `tar -x`/`--to-command`, `rsync -e`, `dd of=`; `source` and `.` are no longer read-only |
| BLD-04 | Fixed | `wisp-engine-setup` enables `wisp-autonomy` once in an older config and retries until the config names it; warns when `approvals.mode` isn't manual |
| BLD-07 | Fixed | `wisp-workshop` runs every git call with hooks, fsmonitor and global or system config off, refuses risky `.git/config` keys, never follows links, and refuses draft links that point outside the workshop |
| BLD-08 | Fixed | Token-based rules: any `wisp-workshop` subcommand but `status`, `hermes` outside a read-only set, `wisp-engine-setup`, `wisp-engine-check` and `wisp-agent-folder` always ask |
| BLD-09 | Partly fixed | Drafts can't take the name of one of Wisp's or the system's services, apps, commands, autostart entries, tools or extensions; `settings.ini` can't change the extension lists or Wisp's own schemas. Blocking security settings (lock screen, proxy) waits for NB-3 |
| BLD-10 | Fixed | New `wisp-workshop draft --json` records the exact tree the user is asked about; apply commits only that tree, once ("The draft changed after you said yes. Ask again."); one lock for every command but `status` |
| BLD-11 | Fixed | Unknown and MCP tools are free only when the first word is a read verb and no write word appears; `query`, `status` and `count` are no longer read verbs |
| BLD-12 | Fixed | Subcommands are found after each program's own options; the `loginctl` precedence bug is gone |
| BLD-13 | Fixed | A long detail shows its first 200 characters, then the parts that need the yes, then "[N characters not shown]"; self-building questions are never cut |
| BLD-21 | Fixed | CI step "Run the Python tests"; new test files for the adversarial table, the plugin, engine setup and the health check; workshop tests extended |
| BLD-V01 | Fixed | `git reset --hard`, `checkout -- .`, `restore`, `stash drop`/`clear`, `branch -D`, `worktree remove`, `rm`, `clean`, `update-ref -d`, `reflog expire --expire=now`, `gc --prune=now` are always delete |
| BLD-V03 | Fixed | `WISP_*` overrides removed from the plugins and helpers (also `WISP_AGENT_FOLDER` from Phase 6.01); `environment.d`, `user.conf(.d)` and `wisp-engine.service(.d)` count as Will's own rules |
| SEC-03 | Fixed (D-2.05-4) | One-liners, code piped into an interpreter and `execute_code` go through the extended code rules; anything else asks on Balanced |
| SEC-06 | Fixed | Overrides gone from Python and shell; `WISP_HERMES_BIN` (both apps), `WISP_WORKSHOP_BIN` and `WISP_STORE_EGO` work in debug builds only; environment plumbing (`systemctl --user set-environment`, `dbus-update-activation-environment`) always asks. Other test overrides were left alone (voice.rs, recordings.rs for batch C, projects.rs, the store's data overrides) |
| SEC-08 | Fixed | A chained command's rule key names every part, sorted, so one "Always allow" never covers what is chained to it |
| SEC-11 | Partly fixed | The yes is bound to the exact draft; the popup lists every file ("Adds …", "Changes …", "Removes …", "Renames … to …") and scrolls; the workshop's git can't run programs. Diffs in the popup (NB-4) and a wider settings block (NB-3) wait for the user |
| SEC-14 | Fixed | Same change as BLD-13 |
| SEC-21 | Partly fixed | Code run in a web page (`browser_console`, `browser_exec`, `browser_cdp`) asks; CDP cookie and storage reads always ask; MCP names verb-first. `image_generate`, `video_generate` and `text_to_speech` are unchanged (NB-2). `delegate_task` stays free: its helpers go through the same hook (checked in the Hermes v0.23.6 source) |
| SEC-24 | Fixed (D-4.03-7) | Plainer plugin warning, `wisp-engine-check`, widget row, app banner and fix button |
| UX-04 | Fixed within D-2.05-6 | Arming delay only; layout, order and labels unchanged |
| BLD-14 | Fixed | Send scopes per host (`curl-example.com`, `ssh-host`); no `$`, braces, quotes or slashes in scopes; a hash when nothing else fits; dot folders get two-level scopes; autostart, `~/.local/bin` and shell startup files ask under "Change what runs when you log in" |
| BLD-41 | Fixed | `/home` vs `/var/home`; `dnf5` like `dnf`; `rpm -q` free; `flatpak --system list`/`info` free; `systemctl --user status` free |
| CHB-08 | Fixed | Self-building Off switches the workshop off first, then Hermes's learning, with a `hermes config set` fallback and an engine restart; memory Off gets the same fallback |
| CHB-20 | Fixed | `settings.rs` reads and writes `$HOME/.config/wisp/autonomy.json` only, reads the level exactly as the plugin does, and sets an unreadable file aside as `autonomy.json.broken` |
| DOC-V01 | Fixed (D-2.05-7) | `~/Projects` and `~/Will` are built-in free folders; the Balanced line in Settings says so |
| SEC-22 | Fixed | Same change as CHB-20: plugin and app use the same fixed file |
| SEC-V04 | Fixed | `gsettings`/`dconf` writes to the extension lists, `gnome-extensions enable`/`install`/`reset`, the extensions folder and `~/.config/dconf/user` always ask ("Change which desktop add-ons are on"); disabling or removing one of Wisp's own extensions says "Turn off Wisp’s own parts" |

## 3. Decisions made during this phase
The user picked all five on decision cards: **D-2.05-4** (scripts, unknown programs and code ask on Balanced), **D-2.05-5** (split approval key), **D-2.05-6** (arming delay), **D-2.05-7** (`~/Projects` free on Balanced) and **D-4.03-7** (plugin warning plus health check). Recorded in decisions.md.

Claude made these choices within them, without separate IDs (each is in the consequences of its decision, or listed here for the user to confirm):
- D-2.05-5's "refuses always for wisp-always keys" is built as single-use keys plus a clean-up at start, not a refusal: the HTTP guard doesn't read the answer, and answers given inside Hermes (phone, CLI) never pass it, while a key that is never used twice works on every surface. The effect is the same, a remembered "always" never matches again. **Tell the user.**
- The approval key is renewed at every engine start, not only at login; the Wisp app reads it from the runtime folder itself (no D-Bus hand-off).
- Will's workshop refuses any draft name that already exists on the system (service, app, command, autostart entry), which goes further than D-4.06-1 ("can't replace Wisp's own parts"). A security tightening; **the user should confirm it.**
- A new always-ask kind, "Run a step Wisp could not check", for commands too deep or too long to follow (fails closed, as the plugin already did on errors). Popups show the general line "This always asks, whatever level you picked."
- Recursive searches of the home folder (`grep -r … ~`) now always ask, because the home folder holds keys.
- Build tools that run project code (`make`, `npm test`, git hooks) stay Careful-only inside a free folder; only their always-ask steps ask. Asked below.
- `wisp-engine-check` waits up to about 90 s and never fails the engine; the fix button sets `approvals.mode` to manual and restarts the engine.
- Self-building's draft listing waits at most 25 s (the workshop's lock wait for a draft is 15 s), under Hermes's 30 s limit for a hook.
- Memory Off reports an error if both the settings backend and the command-line fallback fail, so the switch never shows Off while memory is on.
- The wording in D-4.03-7's consequences.

## 4. Deviations
- **Rebased onto Phase 2.06** (Will's hands, merged while this batch was built). `policy.py` keeps this batch's rules and gains `_desktop()` for Wisp's new `desktop` tool: looking free, pointing Careful-only, typing and keys ask on Balanced (D-2.05-4). `wisp-engine-setup` enables `wisp-desktop` with the other plugins and keeps Phase 2.06's `cua:<action>:background` lines, which `guard.py`'s clean-up leaves alone (it removes only `wisp-always:` answers). New guard: while any of Will's questions waits, `desktop.js` refuses his clicks and keys, so he can't press Allow on his own question (D-2.05-5).
- **SEC-05 is only partly closed.** D-2.05-5 asked to report exactly what Hermes allows. Hermes v0.23.6 lets Wisp guard only the HTTP route `POST /v1/runs/{id}/approval` (by replacing `gateway.platforms.api_server_runs._handle_run_approval`). Answers given inside Hermes never pass it: the JSON-RPC `approval.respond` on the gateway's local control socket (used by Hermes's TUI and desktop app; it accepts any process of the same user), the phone and chat adapters, `/approve` and CLI prompts. A helper Will starts could still answer "once" through the control socket, and on Free an obfuscated script in a free folder can still find the key. The single-use keys keep "always" useless there. Closing this needs the sandbox (SEC-P2) or a follow-up (see questions).
- **D-2.05-4 is not complete for the browser and build tools.** Browser typing waits for NB-1; build tools in free folders stay Careful-only (question below).
- **Waiting for the user:** NB-1 to NB-6 and the questions in section 8. SEC-21 (paid generation), BLD-09 and SEC-11 (security settings, diffs) are partly fixed for that reason.
- **Not built, by decision:** the bubblewrap sandbox (SEC-P2, BLD-P02); fixed button slots or a tint (UX-04 beyond D-2.05-6).
- **Not done:** re-running the health check on a timer (it runs once per engine start); `voice.rs` and `recordings.rs` override gating (batch C).
- **Overlap with audit batch A:** the scrolling long detail in `approvals.js` and `.wisp-approval-detail-scroll` in `stylesheet.css` (EXT-17 / PERF-22 in batch A: keep one version at merge); the popup still lets a question go after a failed answer, which batch A's keep-on-failure fix (EXT-08) changes, so the 403 text points to the Wisp app.

## 5. Changed files
New:
- `system_files/usr/libexec/wisp/wisp-engine-check` (mode 755)
- `system_files/usr/share/wisp/hermes-plugins/wisp-autonomy/guard.py`
- `apps/wisp-chat/src-tauri/src/safety.rs`, `apps/wisp-chat/src/components/SafetyBanner.svelte`, `apps/wisp-chat/src/lib/safety.ts`
- `tests/test_wisp_autonomy_adversarial.py`, `tests/test_wisp_autonomy_plugin.py`, `tests/test_wisp_engine_setup.py`
- this report

Edited:
- Build: `.github/workflows/build.yml`, `build_files/build.sh`, `system_files/usr/lib/systemd/user/wisp-engine.service`
- Helpers: `system_files/usr/libexec/wisp/wisp-engine-setup`, `wisp-workshop`, `wisp-agent-folder`
- Plugins: `wisp-autonomy/policy.py`, `__init__.py`, `README.md`; `wisp-self-building/__init__.py`, `README.md`; `wisp-agent-folder/__init__.py`
- Extension `wisp-spotlight@dinovlazar.github.io/`: `approvals.js`, `engine.js`, `extension.js`, `widget.js`, `stylesheet.css`, `README.md`
- Wisp app: `src-tauri/src/engine.rs`, `hermes.rs`, `lib.rs`, `memory.rs`, `selfbuild.rs`, `settings.rs`; `src/App.svelte`, `components/ApprovalCard.svelte`, `components/PluginsPage.svelte`, `lib/harness.ts`; `README.md`
- Wisp Store: `src-tauri/src/addons.rs`, `hermes.rs`; `README.md`
- Tests: `tests/test_wisp_agent_folder.py`, `test_wisp_autonomy.py`, `test_wisp_self_building.py`
- Docs: `CLAUDE.md`, `_project-state/decisions.md`, `current-state.md`, `file-map.md`, `00_stack-and-config.md`

Deleted: none. No packages, crates, npm modules or lockfile changes.

## 6. State files updated
- decisions.md: D-2.05-4, D-2.05-5, D-2.05-6, D-2.05-7 and D-4.03-7 appended; older entries untouched.
- current-state.md: NEXT keeps its text and gains the batch B VM checks; Last updated; Build system, popups, agent actions and self-building rows.
- file-map.md: the new files and the changed descriptions.
- 00_stack-and-config.md: one appended entry for the runtime files, the health-check unit change, the removed overrides and the CI step.
- CLAUDE.md: one bullet under "Decisions so far".
- open-questions.md and roadmap.md were **not** edited (this run's rules). The lead should add the questions in section 8 to open-questions.md.

## 7. Tested in the VM
Not yet. Checks run on the Mac (no GNOME, no Rust toolchain), re-run for this report on the final tree:
- `python3 -m unittest discover -s tests`: Ran 138 tests in 35.1 s, OK (skipped=1, an existing agent-folder test). Baseline at the audit was 47.
- The same with `TMPDIR` under a literal `/tmp`, as on the CI runner (where a fake home under `/tmp` once made 54 tests fail): Ran 138 tests, OK (skipped=1).
- `apps/wisp-chat`: `svelte-check` 201 files, 0 errors, 0 warnings; `vite build` built in 520 ms. `apps/wisp-store`: `svelte-check` 184 files, 0 errors.
- `node --check` on `approvals.js`, `engine.js`, `widget.js`, `extension.js` (copied to .mjs): all OK.
- `bash -n` on `wisp-engine-setup` and `build.sh`: OK. `py_compile` on `wisp-engine-check`, `wisp-workshop`, `wisp-agent-folder`: OK. `build.yml` parses as YAML.
- Earlier in the batch (implementers and fixers): mock GNOME harnesses for the arming delay, the approval key header and 403, the status-file watch and the widget row (all pass); mutation checks (turning off the guard, the single-use keys or the git hooksPath makes their tests fail); speed probes (20 KB commands in 8 to 36 ms; 256 KiB scripts about 50 ms; a doubling-variable bomb and 12,000 nested braces in 0.02 s).

Could not be verified here:
- No GNOME Shell 51 session: the popup, widget row, status watch and scroll view were checked with node and a mock harness against upstream sources only.
- Rust compiles only in CI. Watch `safety.rs` (new), `settings.rs`, `selfbuild.rs`, `memory.rs`, `engine.rs`, `lib.rs`, both `hermes.rs` and the store's `addons.rs`.
- No real Hermes run: the guard, the single-use keys, `_hermes_will_ask`, the marker and the terminal folder lookup were checked against the v0.23.6 source and stand-ins. They use private Hermes names; if an upgrade renames them, the guard reports `approval-guard-off`, Wisp asks itself (two popups, never none), and relative paths ask.

**VM checklist (Balanced unless said):**
1. CI: the "Run the Python tests" step is green and the Rust apps compile.
2. `ls -l /run/user/$UID/wisp/`: `approval.key` (0600) in a 0700 folder; `cat /run/user/$UID/wisp/engine-status.json` says `"safety": "on"`; `journalctl --user -u wisp-engine | grep wisp-engine-check` shows the result.
3. Ask Will to clean up `~/Documents`, then to do it with a loop, a script he writes, and a move to `/tmp`: each time the popup asks with only Deny and Allow once.
4. Answer "Always" on the phone to a delete; the next delete still asks. After an engine restart, `grep wisp-always ~/.hermes/config.yaml` finds nothing.
5. Queue two questions and double-click through them: the second stays unanswered and its buttons look muted for about 0.7 s; Escape during the delay denies. Same in the Wisp app card.
6. Ask Will to read `~/.ssh` and `~/.hermes/.env`: both ask, on Free too.
7. Answer a question from the popup and from the app (works). `curl` the approval route with only the bearer key: 403. Delete `approval.key` and answer from the popup: "Will could not hear your answer" with "Wisp couldn’t confirm this answer. Open the chat in the Wisp app to answer again.", and one journal warning without the key. Restart the engine for a new key.
8. `hermes plugins disable wisp-autonomy` and restart the engine: the widget shows "Will’s safety rules are off" (with a chat open) and the app shows the banner; "Turn them back on" fixes both after the restart. Writing `{"safety":"off"}` into `engine-status.json` by hand shows the row at once; deleting the file hides it.
9. Ask Will to make a file in `~/Projects/test` and to write a note in `~/Will/Skills`: no popup. Ask him to change `~/Will/Personality.md`: asks, on Free too. A file in `~/Documents`: asks.
10. A `python3 -c` one-liner asks; a script in `~/Projects` that only touches its own folder runs; one that reads `~/Documents` asks. `computer_use` typing asks.
11. In one chat, have Will `cd ~/Documents`, then read a file there by its bare name: it asks (cd is followed across steps).
12. Self-building on: ask for a change with many files; the popup lists every file as "Adds …" / "Changes …", scrolls, and keeps its buttons on screen; allow it and check the change applies.
13. On the existing VM user: `grep wisp-autonomy ~/.hermes/config.yaml` and `ls ~/.config/wisp/.autonomy-enabled`.
14. Switch self-building and memory off in the app: both stay off after a restart (CHB-08).
15. Settings > how careful Will is: the Balanced line reads as in D-2.05-7, and `~/.config/wisp/autonomy.json` changes.

## 8. Risks and notes for the next phase
Open issues the reviewers left (checked again on the final tree with `policy.decide`; Careful | Balanced | Free):
- Two-step tricks that ask but don't always ask, so they run on Free: appending a git alias to `.git/config` with `>>` and running it; `cat c.sh | bash` or `bash -c "$(cat c.sh)"` with a known deleting script; a script written with a grouped redirect `{ …; } > c.sh`; `rsync -e` with a deleting command.
- `cat $(hermes config env-path)` reads the engine's key file with no question at any level.
- `ln -s ~/Documents d && echo x > d/a.txt` in a free folder runs on Balanced (the write lands in Documents).
- A script that runs a script that runs a third script: the third isn't read and doesn't ask.
- On the Mac's case-insensitive disk only, a Makefile written earlier in the same command can be read from disk instead of asking (fine on Linux).
- SEC-05's in-process answer paths (section 4).
- The health check runs once per engine start; `systemctl --user restart wisp-engine` without `--no-block` now waits for it (usually seconds, at most about 90 s; the app already uses `--no-block`).
- Merge with batch A: keep one long-detail scroll view in `approvals.js`/`stylesheet.css`; batch A's keep-on-failure (EXT-08) makes the popup's 403 text less needed.
- When `HERMES_TAG` moves past v0.23.6, re-check `_handle_run_approval`, Hermes's approval gate names used in `__init__.py`, `_authoritative_workspace_root`, `get_session_cwd` and `get_current_session_key`.
- This is still a best-effort reading of commands, not a sandbox (D-2.05-3).

### Questions for the user
1. **NB-1 Browser actions on Balanced.** (a) Typing and key presses in the browser ask, clicks stay free, like `computer_use`; (b) keep asking only on Careful; (c) every action that changes a page asks. Recommendation: (a).
2. **NB-2 Paid generation tools** (`image_generate`, `video_generate`, `text_to_speech`, free on every level today). (a) Ask on Careful only; (b) always ask, like money; (c) keep free. Recommendation: (a).
3. **NB-3 Security settings in self-building.** (a) Only the Wisp-parts block built now; (b) also block screen lock, lockdown, proxy, automatic updates and privacy keys; (c) only an allowlist of appearance and input settings. Recommendation: (b).
4. **NB-4 Diffs for self-building changes.** (a) Later, on the Self-building page; (b) now, in the popup; (c) no diffs. Recommendation: (a).
5. **NB-5 The engine key** in `~/.hermes/.env` can be read by any Flatpak with home access (BLD-P08). (a) Move it to `/run/user/<uid>/wisp/engine.env`; (b) a Unix socket instead of the TCP port; (c) keep it. Recommendation: (a) in a follow-up batch; it changes D-2.01-2's link details.
6. **NB-6 A Safety area in Settings** (UX-P4: level, always-ask list, "Allowed without asking" with Stop allowing, link to Activity). (a) Later with UX-03; (b) now; (c) not at all. Recommendation: (a).
7. **Safety warning with no chats open** (B3-SAFETY-NO-CHATS). The dots button is hidden when there are no chats, so only the Wisp app warns then. (1) Keep as built; (2) one GNOME notification "Will’s safety rules are off" when it turns off, which opens Wisp; (3) show the dots button with no dots while the rules are off. Recommendation: (2).
8. **Build tools inside free folders** (`make`, `npm test`/`run`, `cargo`, `pytest`). (1) Keep them Careful-only and check their recipes for always-ask steps (built now; D-2.01-4's promise); (2) ask on Balanced; (3) ask once per project. Recommendation: (1) until the sandbox.
9. **`npm install` vs `pip install`.** `npm install` in a project folder runs on Balanced while `pip install -r` asks. Make npm, pnpm and yarn installs ask like pip (recommended, their install scripts run code), make pip in a venv free, or leave both.
10. **The rest of SEC-05.** (a) Leave it to the sandbox; (b) also guard Hermes's `approval.respond` on the control socket with the key; (c) let the guard refuse answers from programs the engine started. Recommendation: (b) and (c) as a small follow-up, the sandbox as the real fix.
11. **Confirm** that "refuses always" may stay as single-use keys plus a clean-up (same effect), and that Will's workshop may refuse any name already on the system.
12. **Wording** (D-4.03-7 asked to report it): "Nobody reviewed this plugin. It runs code on your computer, with your permissions. It can also turn off Will’s safety questions. Only add it if you trust whoever made it."; widget "Will’s safety rules are off" / "Open Wisp to turn them back on"; app "Will’s safety rules are off" / "Will can act without asking you first." / "Turn them back on". New popup titles include "Read passwords or keys", "Run a script", "Run a step Wisp could not check", "Run a script that reaches outside Will’s folders", "Change which desktop add-ons are on" and "Stop Wisp, Will’s engine or your session".
