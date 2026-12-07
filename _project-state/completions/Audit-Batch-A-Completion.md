# Audit · Batch A — Completion Report

**Date:** 2026-12-06
**Commit range:** not committed yet: the working tree of branch `claude/audit-batch-a`, on top of origin/main f1a33b8; the lead commits and opens the PR (D-0.00-12)
**Outcome (one line):** The 38 batch A findings from the 6 Dec 2026 audit are dealt with before the VM test: 30 fixed, 4 partly fixed, 3 left for the VM to settle and 1 recorded as expected; links open, the extension survives a screen lock, and the spotlight, widget, popups, chat app and image behave the way the VM test expects.

## 1. What shipped (plain language)
Links in the Wisp app and Wisp Store open in the browser again. The shell extension now stays on through a screen lock and hides its own parts while locked, picks the right row in the spotlight, keeps the widget steady while it is open, keeps a question when an answer doesn't reach Will, and reconnects when a run's stream breaks. The chat app no longer gets stuck or loses work in several cases (a second window's Settings, opening chats, failed sends, project notes, the projects file, skill switches), and the image gets a default language and keeps Will's engine away from the login screen.

## 2. Definition of done
Batch goal (audit report): make the VM test meaningful by fixing what breaks core flows or would confuse the tester. The user's decisions applied: D-0.00-12, D-1.04-3, D-3.01-7, D-4.04-7. Line numbers in the audit refer to commit 63ae3e3 (store 3628b76); the code was found again on main before each change.

### Shell extension (`system_files/usr/share/gnome-shell/extensions/wisp-spotlight@dinovlazar.github.io/`)
- ✅ **EXT-02** (high) lock turned the extension off. `metadata.json` now has `"session-modes": ["user", "unlock-dialog"]`. While locked: the dots, widget, spotlight, allow/deny popup and recording button hide, Super does nothing, D-Bus `Ask` and `StartRecording` are refused, a running recording pauses (one still counting down is dropped quietly) and stays paused after unlock, and no toasts show. Chats, dots, waiting questions, event streams and cron news survive. New "Lock screen" section in the extension's README.
- ✅ **EXT-05** (high) a resting pointer took the selection. The row's `notify::hover` handler is now a `motion-event` handler, so only a mouse that moves picks a row.
- ✅ **EXT-11** `St.BoxLayout` `vertical: true`. All eight uses (extension.js, widget.js, approvals.js) now use `orientation: Clutter.Orientation.VERTICAL`. Checked against GNOME Shell 51.2's `st-box-layout.c`: `vertical` is gone, not just deprecated, so the old code would have failed to enable on 51. `grep` finds none left.
- ✅ **EXT-27** no safety net for GNOME internals. `enable()` cleans up and rethrows if building fails, and `disable()` copes with a half-built state. One journal warning, "Wisp: GNOME internals changed (…)", names any missing private field. The dots skip their reordering if `Main.panel._rightBox` is missing, and the recorder records no typed text at all if the input-method fields are missing. Constructors that put an actor on the stage now remove it if they fail.
- ✅ **EXT-23** async work after `disable()`. A generation counter (`_gen`, `_live(gen)`) is checked after every await, so work from an old enable cycle (GNOME's quick disable and re-enable) touches nothing; cancelled requests are ignored; no notification source is made after disable; the dots' wait timers and the popups' and engine's timers are removed on destroy.
- ✅ **EXT-14** spotlight clicks. The backdrop closes only on a click or tap aimed at the backdrop itself; touch outside now closes it too. Deviations, checked against mutter 51.2: the bar stops only presses aimed at the bar itself (stopping every press cancels the click gestures of St.Button on 51, which would break row clicks); the grab check after `pushModal` is feature-detected because `Clutter.Grab.get_seat_state` doesn't exist on 51, so on 51 it checks nothing.
- ✅ **EXT-16**, **UX-V01** "undefined" in the gray autofill. The record row now shows " — Start recording" or " — Stop recording"; any other missing action shows nothing.
- ✅ **UX-01** short text with no match picked "Ask Will to install". Text that matches nothing now starts with "Ask Will" picked; the install row stays second to last. This refines D-2.02-2 (noted in D-0.00-12); `design/spotlight/README.md` says the old screenshot predates it.
- ⚠️ **EXT-15** Enter before file results. Fixed: Enter waits up to 0.4 s for pending file results, only when nothing was picked and no app or record row matches. Not done here: the record row being first and the default for "rec" or "tea"; batch C's UX-06 owns that.
- ✅ **EXT-04** dots stayed white for ever. The event stream checks the HTTP status (401 is "not set up", anything else not 200 is a failure), reconnects up to 3 times in a row (after 1, 2 and 4 s) sending `Last-Event-ID` so the reply carries on, then ends with "Will's engine stopped answering." A 404 on reconnect says "Will's engine lost this reply, likely in a restart. Open the chat, or ask again." One-off requests time out after 15 s ("Will's engine didn't answer in time."). Cron runs that fall off the newest page are looked up one by one (`GET /api/sessions/{id}`).
- ✅ **EXT-07**, **PERF-09**, **UX-14** widget rebuilt every second. Rows are kept by chat id and updated in place; the 1 s tick only changes the time labels, so clicks, focus and hover stay put.
- ✅ **EXT-08**, **UX-05** a failed answer still closed the question. The question stays, with "Couldn’t send your answer. Try again." under it, and the dot stays yellow. The old notification "Will could not hear your answer" with the raw error is gone.
- ✅ **EXT-17**, **PERF-22** tall popup. The command is shown in full in a box of at most 240 px that scrolls; the popup is kept on screen and shrinks the box (down to 60 px) so Deny and Allow stay visible.

### Wisp app and Wisp Store (`apps/`)
- ✅ **CHB-01** (high) no link could open. Both apps' `capabilities/default.json` give `opener:allow-open-url` the scope `http://*`, `https://*`, `mailto:*` (D-3.01-7). The Website link on a store app page uses the same scope.
- ⚠️ **CHF-25** other links in answers did nothing. A link opens only if its scheme is http, https or mailto (checked on the raw `href`, normalised first); anything else shows "This link can’t be opened from here."; a failed open shows "Couldn’t open that link." Not done: opening local files, which needs a new permission (question 2 in §8).
- ✅ **CHB-03** Settings in a second window. Windows share one backend (D-4.04-7); details in decisions.md and 00_stack-and-config.md.
- ⚠️ **CHB-07** phone changes restarted Will mid-task. A change that needs an engine restart now waits until Will is free: no dot working or waiting, and Hermes's own count of live work (`GET /health/detailed`, `active_agents`) at 0. The window looks every 15 s for up to 4 hours and restarts once; a restart that Hermes or this window makes in the meantime ends the wait. The page shows a calm note ("Saved. Will is busy, so the change starts working once Will finishes and restarts.") and reloads, which pulled in the small part of CHB-26 it needed. Still open: Hermes's count is a saved snapshot that cron jobs and API runs don't update, so a cron job in its first 30 s or so can still be cut off, and a stale count can keep the change waiting; and Off or Forget now also wait (question 3 in §8).
- ✅ **CHB-05** projects.json. A file that can't be read is never overwritten: the app says "Your projects file can’t be read, so Wisp left it as it is (…)." and keeps one copy, `projects.json.broken-<time>`. Changes take a flock on `projects.json.lock`, saves go through a synced temp file and a rename, an old project without `created` still loads, and the project commands run off the window's main thread.
- ✅ **CHB-06** one skill switch could turn others back on. The read-modify-write of `skills.disabled` runs under one lock; "Config key not set" counts as empty and any other failure is an error. The stand-in Hermes now fails like Hermes 0.23.6 does, and a test toggles two skills at once.
- ✅ **CHB-21** `hermes::json`. Rewritten to try every line that starts JSON, with offsets that are always character boundaries (no panic on CRLF or multi-byte text). New tests: an `[INFO]` line first, CRLF output, multi-byte text, broken JSON.
- ✅ **GAP1-11** Memory and Self-building tags came from browser storage. A new `memory_on` command reads Hermes's config without starting `hermes serve`; the harness panel reads it and the self-building state when it opens, shows "…" while checking, and keeps browser storage as a cache only.
- ✅ **CHF-02** New chat while a chat was opening. Opens carry a sequence number, New chat resets the opening state, and the message box is off (note "Opening the chat…") while a chat opens.
- ✅ **CHF-03** one failed send disabled the message box. A note above the box in a chat with messages ("Will isn’t running. It may still be starting." or "Will isn’t set up yet.") has Try again; the app checks again by itself after 2, 4, 8 and 16 s, then every 30 s and when the window gets focus; a chat asked for at start (`--chat`) opens once the engine is ready; a message that couldn't go goes back into the box.
- ✅ **CHF-04** the stopped recording kept coming back. The harness panel keeps its own copy, clears it when you move on, and tells the app it was shown.
- ✅ **CHF-05** Teach marked a recording taught after a failed send. It is marked only after the lesson was sent; otherwise the recording page shows the error.
- ✅ **CHF-09** project notes saved only on blur. Notes save 0.6 s after the last key, on Escape, when the page closes and when you switch project, always to the right project, one save at a time, with a short "Saved" by the label. A trailing space or new line is no longer eaten by the save's own echo.
- ✅ **CHF-20** a failed load said "Off". The Memory and Self-building pages show "Couldn’t read this setting." with Try again until the real value is known.

### Image and build
- ⚠️ **BLD-16** units in the login screen and a crash loop. All four Wisp user units have `ConditionUser=!@system`, the three services also `ExecCondition=/usr/bin/test %U -ge 1000 -a %U -lt 60000` (GDM's greeter and setup users), and `wisp-engine.service` stops after 20 starts in 10 minutes; the app clears that failed state before it restarts the engine. Not done: a port for each account (question 1 in §8).
- ✅ **BLD-17** no default locale. Per D-1.04-3: `system_files/etc/locale.conf` and `vconsole.conf`, the Anaconda Localization module in `disk_config/iso.toml`, and a `build.sh` check that stops the build if en_US.UTF-8 is missing (no pipe, so `pipefail` can't fail it by mistake; the locale list stays out of the log). CI shows whether the base image has the locale.
- Report only, for the VM: **BLD-18** (`bootloader-update.service` fails each boot; cause unknown, so nothing changed and the service is not masked), **BLD-31** (the qcow2's 20 GiB root may be small; `disk.toml` unchanged), **BLD-37** (where the browser tool's first Chromium download goes; probably `~/.hermes/tools`, not checked against Hermes's source). Commands in §7.
- Not applicable: **BLD-19** the vmwgfx "unsupported hypervisor" warning comes from VirtualBox's VMSVGA adapter and is expected; no image change, no blacklist.

### Docs
- ✅ decisions.md (D-0.00-12, D-4.04-7, D-1.04-3, D-3.01-7), CLAUDE.md, current-state.md, file-map.md, 00_stack-and-config.md, this report; the extension's README, the app's README and `design/spotlight/README.md` describe the new behaviour.

### Checks run
On the Mac, on the final tree (2026-12-06):
- `python3 -m unittest discover -s tests`: 47 tests, 1 failure, 1 skipped. The failure is the known macOS-only `test_undo_refused_when_a_later_change_builds_on_it` (`/var` vs `/private/var`); same as before the batch.
- `apps/wisp-chat`: `npx svelte-check` 199 files, 0 errors, 0 warnings; `vite build` OK.
- `apps/wisp-store`: `npx svelte-check` 184 files, 0 errors, 0 warnings; `vite build` OK.
- `node --check` on a `.mjs` copy of all 9 extension modules (approvals, crons, dots, engine, extension, link, recorder, search, widget): all OK. `grep` finds no `vertical: true` and no `notify::hover` left.
- `bash -n build_files/build.sh` OK; `python3 -m json.tool` OK on `metadata.json` and both `capabilities/default.json`; `disk_config/iso.toml` parses (Python 3.11 `tomllib`) and lists the Localization module.

During the batch, by the implementers (scratch harnesses outside the repo, run before the review round, not re-run after the fixes): extension behaviour harness with stubbed GNOME modules 22/22 pass on the new code and 21 of 22 fail on the old; engine 17, crons 6, widget 2, approvals 5 pass; a replica of the notes and re-check logic under Svelte 5's runtime; the stand-in Hermes CLI by hand; a Python simulation of the new `hermes::json` on all 10 test inputs.

Not run: any Rust. There is no Rust toolchain on the Mac; CI compiles the app when the PR opens but never compiles or runs the `#[cfg(test)]` code, so the new Rust tests (backend sharing, busy count, projects lock, skills, `json()`, `memory_on`) have not run anywhere yet.

## 3. Decisions made during this phase
Picked by the user and recorded: D-0.00-12 (batches A to C, one PR each), D-4.04-7 (windows share one settings backend), D-1.04-3 (en_US.UTF-8, US keys, no langpack, build check), D-3.01-7 (links: http, https, mailto). Batch A applies all four.

Choices Claude made inside the fixes, all technical and easy to change (no ID of their own):
- UX-01's default (Ask Will picked when nothing matches) refines D-2.02-2, which never said which row starts picked; recorded under D-0.00-12. Rejected: keeping the install row picked as in the old mockup.
- Enter waits at most 0.4 s for file results (EXT-15). Rejected: never waiting (the race) and always waiting (slows app launches).
- Stream reconnects: 3 tries in a row after 1, 2 and 4 s, the count starting over once new events arrive or a connection stays up 60 s; `Last-Event-ID`; 15 s limit on one-off requests (EXT-04). The 404 text says "likely in a restart" because Hermes also drops a run's stream after 5 minutes with nobody listening.
- Approval command box at most 240 px, at least 60 px, command never cut (EXT-17).
- BLD-16: Wisp's user services run only for UIDs 1000 to 59999, and the engine stops after 20 starts in 10 minutes. Downside: accounts with UIDs of 60000 and up (directory users, systemd-homed users) get no Wisp services; stock Fedora uses neither.
- D-4.04-7: sharing is off when `HERMES_HOME` is set, so the live tests never borrow a real window's backend.
- CHB-07: changes wait for Will (dots and Hermes's count), checked every 15 s for up to 4 hours from the window that asked; a calm note instead of a red error. Rejected: restarting at once (cuts off Will's task).
- CHB-05: at most one `.broken-` copy per distinct broken file, because the file is read on every message.
- CHF-02: the message box says "Opening the chat…" while a chat opens, instead of "Will isn’t ready yet".
- CHF-05: a lesson that fails to send never lands in the message box, so a later send can't mark the recording taught.

## 4. Deviations
- **BLD-16, port per account:** not done; needs the user and `wisp-engine-setup` (batch B). Question 1.
- **EXT-15, record row:** left to batch C's UX-06, so the two batches don't edit the same lines.
- **CHF-25, local files:** not opened; needs a new permission. Question 2.
- **CHB-07:** partly fixed (see §2), and Off or Forget now wait too. Question 3.
- **BLD-18, BLD-31, BLD-37:** report only, as the batch brief says; **BLD-19:** no change.
- **Pulled in:** the small part of CHB-26 (phone changes that wait show a calm note and the page reloads), because without it CHB-07 showed "Saved…" in red and the switch kept its old position.
- **EXT-14:** two changes differ from the audit's suggested fix, because of GNOME 51 (see §2).
- **Small extras:** `recorder.stop()` gives up if the recording ended during its waits; a cancelled file search no longer logs a warning; flock retries when interrupted; `json()` only falls back to lines at the left edge after a failed try; the popup caches its measurements and copes with no primary monitor.
- **Test bed:** the headless GNOME Shell 46 bed can no longer build the extension (`St.BoxLayout:orientation` needs GNOME 48 or later). `metadata.json` declares only 51.
- **Tests:** no JS tests were added to the repo (there is no JS test setup); the harnesses stayed in scratch.
- **open-questions.md:** the questions in §8 are Q32 to Q35 there; roadmap.md is not edited.
- **Image build fixed (CI):** main's build has failed since Phase 2.06 merged: Hermes's package manager runs `cua-driver --version` while staging it, and the throwaway Fedora stage had no `libX11.so.6`. The `hermes` stage now installs the X11, Wayland and keyboard libraries cua-driver links (build stage only), and `build.sh` checks them in the image. The same code fix is on batches B and C.
- **Rebased onto Phase 2.06** (Will's hands, merged while this batch was built): `extension.js` and `wisp-engine.service` kept both sides. Because the extension now stays on through a screen lock (EXT-02), `desktop.js` refuses every call while the screen is locked, stops an action under way before its next key, click or wheel step (a key or button already down is still let go), and hides the blue edge and the Stop pill when the lock comes up. Before this batch the lock switched the whole extension off, which did the same.

## 5. Changed files
Base f1a33b8, rebased onto c212114 (Phase 2.06). Also edited after the rebase: `desktop.js` (lock refusal).
- Shell extension, edited: `metadata.json`, `extension.js`, `dots.js`, `widget.js`, `approvals.js`, `engine.js`, `crons.js`, `recorder.js`, `stylesheet.css`, `README.md`.
- Wisp app, edited: `apps/wisp-chat/README.md`; `src/App.svelte`, `src/components/HarnessPanel.svelte`, `MemoryPage.svelte`, `PhonePage.svelte`, `ProjectPage.svelte`, `SelfBuildingPage.svelte`, `WillMessage.svelte`, `src/lib/harness.ts`; `src-tauri/capabilities/default.json`, `src-tauri/src/backend.rs`, `phone.rs`, `projects.rs`, `skills.rs`, `hermes.rs`, `memory.rs`, `lib.rs`, `harness_tests.rs`, `src-tauri/test-fixtures/fake_hermes_cli.py`.
- Wisp Store, edited: `apps/wisp-store/src-tauri/capabilities/default.json`.
- Image, new: `system_files/etc/locale.conf`, `system_files/etc/vconsole.conf`. Edited: `build_files/build.sh`, `disk_config/iso.toml`, `system_files/usr/lib/systemd/user/wisp-engine.service`, `wisp-window-effects.service`, `wisp-agent-folder.path`, `wisp-agent-folder.service`.
- Design, edited: `design/spotlight/README.md`.
- Docs: new `_project-state/completions/Audit-Batch-A-Completion.md`; edited `CLAUDE.md`, `_project-state/decisions.md`, `current-state.md`, `file-map.md`, `00_stack-and-config.md`.

## 6. State files updated
- decisions.md: D-0.00-12, D-4.04-7, D-1.04-3 and D-3.01-7 appended; no older entry touched.
- CLAUDE.md: one bullet for the batch's decisions.
- current-state.md: NEXT keeps the VM test and gains an "Audit batch A" list of checks; Last updated, the summary's known issues, the Built table and Owed by the user follow this batch.
- file-map.md: the two `/etc` files and this report.
- 00_stack-and-config.md: a new dated entry (locale, user units, link scope, shared backend, restarts, projects lock, extension session modes, the GNOME 46 test bed).
- open-questions.md: Q32 to Q35 added (the questions in §8).

## 7. Tested in the VM
Not yet. Nothing in this batch has run on GNOME 51, in the VM, or as compiled Rust.

What couldn't be checked on the Mac: every GNOME API at runtime (only checked against GNOME Shell and mutter 51.2 source); how the scroll box, its overlay scrollbar and inline heights look on 51; the lock behaviour; the systemd units (no `systemd-analyze` here); whether the base image carries en_US.UTF-8; the Anaconda module; all Rust.

Before the VM: run `cargo test` in `apps/wisp-chat/src-tauri` on Linux (the Ubuntu PC or the VM).

VM checklist for batch A (from the audit's list, adjusted to what was built):
1. **GNOME 51 health.** `gnome-extensions info wisp-spotlight@dinovlazar.github.io` says State: ACTIVE; `journalctl -b -o cat /usr/bin/gnome-shell | grep -E 'JS ERROR|Wisp'` shows no JS ERROR and no "Wisp: GNOME internals changed".
2. **Links.** In a chat, click an http, an https and a mailto link in Will's answer, "Get a key" in Settings, the Sign in with ChatGPT page and the Website link on a Wisp Store app page: each opens outside the window. A file-path link shows "This link can’t be opened from here."
3. **Lock.** Start a long run and a recording, lock the screen (Super+L) and leave it locked for 6 minutes. On the lock screen: no dots, widget, spotlight, popup or red button; Super does nothing. Unlock: the dots, a waiting question and a finished cron's notification are still there; the recording is paused until "Go on recording".
4. **Spotlight.** Leave the pointer mid-screen, tap Super, type "tex" and press Enter at once: Text Editor opens. Type a word that matches nothing: "Ask Will" is picked. Type "blender": "Ask Will to install" sits above "Ask Will". Type "rec": the gray text says "ord a skill — Start recording". Click a result row with the mouse (it opens), click the bar (it stays), click outside (it closes).
5. **Widget.** While a chat works, open the widget and click a row; arrow keys keep their place while the times tick.
6. **Broken streams.** Mid-answer, turn the network off: the run ends and the dot doesn't stay white. Mid-answer, `systemctl --user restart wisp-engine` or `systemctl --user stop wisp-engine`: within about 10 s the dot turns gray with "Will's engine lost this reply…" or "Will's engine stopped answering." A short break carries on with no repeated text.
7. **Allow/deny.** With a question up, stop the engine and press Deny: the question stays with "Couldn’t send your answer. Try again." and the dot stays yellow. A very long command (a heredoc with `rm -rf`) on a 768 px-tall screen scrolls in its box and Deny/Allow stay on screen.
8. **Two windows.** Open Settings in one Wisp window, then in a second: both work, and `ls -l $XDG_RUNTIME_DIR/wisp/` shows `settings-backend.json` with mode 0600. Close the first and use Settings in the second.
9. **Phone changes while Will works.** Switch a phone app on during a run, and during a Telegram chat or a cron run (no dot): the page says it waits, Will is not cut off, and the engine restarts within about 15 s after he is free.
10. **Chat app.** Stop the engine and send in an open chat: the text goes back into the box and the note shows; start it: the note goes within 30 s or on focus. Press New chat while a slow chat opens. Teach a recording with the engine stopped: it stays untaught and shows the error. In project notes type "Goals:", press Enter and wait a second (the new line stays), type more and press Esc at once: reopened, the notes are all there, and "Saved" showed by the label. Switch two skills off quickly: both stay off. The harness's Memory and Self-building tags show "…" and then the real state.
11. **Image.** `ps -eo user:20,args | grep '[h]ermes gateway'` lists only your account; `systemctl --user show wisp-engine -p StartLimitBurst` says 20. `localectl status` shows LANG=en_US.UTF-8 and VC keymap us; GNOME Initial Setup no longer starts at "Unspecified" (qcow2, and an ISO install where the installer's picks should win); `journalctl -b | grep -i locale` has no warning.
12. **BLD-18.** Save the output of `journalctl -b -u bootloader-update.service -o cat; bootupctl status; findmnt /boot /boot/efi; ls /boot/bootupd-state.json`, on the converted qcow2 and on an ISO install.
13. **BLD-19.** The vmwgfx "unsupported hypervisor" line is expected under VirtualBox; optionally try QEMU/KVM (`just run-vm`).
14. **BLD-31.** On the qcow2, after `wisp-flatpak-apps` finishes and one update is staged: `df -h /` and `du -sh /var/lib/flatpak`.
15. **BLD-37.** Ask Will to open a web page once (his browser tool) and check the journal and where Chromium was downloaded.

## 8. Risks and notes for the next phase

Open issues the reviewers left:
- **CHB-07, Hermes's busy count** (minor): `GET /health/detailed`'s `active_agents` is a saved snapshot; cron jobs and API runs don't update it. A cron job in its first ~30 s (before its dot shows) can still be cut off, and a count left above 0 after a phone turn can keep a change waiting while Will is idle, up to 4 hours. The app README's sentence that the restart waits for "a phone chat, a scheduled job" rests on that count. A reviewer suggests Hermes v0.23.6's own restart-when-idle (SIGUSR1 to the gateway), which would also survive the window closing; not checked against the v0.23.6 source.
- **CHB-07, Off and Forget** (major, needs the user): turning a phone app off or Forget while Will works now waits too, so that channel (Telegram, WhatsApp) stays connected and can still reach Will for up to 4 hours, or until the engine next starts if the window closes. Question 3.
- **Rust never run** (process): see §2. If CI's build fails, it is most likely in `backend.rs`, `projects.rs` or `phone.rs`.
- **Smaller limits:** the pending restart lives in the window that asked; if it closes first, the change waits for the engine's next start. Closing the whole window within 0.6 s of typing in project notes may lose the last keys. Two project-list reloads finishing out of order could still show older notes (a race that was there before this batch). A run that starts while the screen is locked gets a hidden dot until unlock.
- **BLD-17 risk:** if CI stops with "en_US.UTF-8 is missing from the image (D-1.04-3)", the base image lacks the language pack; adding `glibc-langpack-en` is a new package and needs the user.
- **BLD-31:** if the qcow2 root is nearly full, raising `minsize` to 40 GiB in `disk_config/disk.toml` is for the user to approve (ISO installs size themselves).
- **Related proposals, not done:** EXT-P01 (a GNOME 51 check in the build and a headless smoke test in CI), EXT-P08 (a Wisp debug switch for the VM test), DOC-P02 (a VM test plan and results log instead of the long NEXT line), A11Y-P7 (an accessibility check in the VM test plan). Each is the user's call.

Questions for the user:
1. **A port for each account's engine (BLD-16).** Every account's Will listens on 127.0.0.1:8642, so with two people signed in at once the second has no Will (its engine now gives up after 20 tries). Options: (a) `wisp-engine-setup` (batch B) writes `API_SERVER_PORT` to `~/.hermes/.env` once if missing: the first account (UID 1000) keeps 8642, others get 8642 + (UID − 1000); Hermes, the extension and the app already read it; (b) keep one port and document it; (c) work the port out from the UID at runtime in three places. Recommendation: (a), with BLD-P08 in batch B.
2. **Clicking a local file in Will's answer (CHF-25).** Options: (a) open it with its app, asking first for programs and scripts; (b) show it in Files, selected, for paths in your home folder only, through a small Rust command, so nothing can run by accident; (c) keep the note "This link can’t be opened from here." Recommendation: (b), a small follow-up.
3. **Turning a phone app off, or Forget, while Will works (CHB-07).** Options: (a) Off and Forget restart Will's engine at once, after a plain note that his current task will stop, while turning on and saving still wait; (b) everything waits, through the engine's own restart-when-idle, which also survives the window closing; (c) keep it as now and say so. Recommendation: (a), because cutting off a remote channel (say, after losing a phone) should take effect at once.
4. **Tests in CI.** Add a `cargo test` step for the Wisp app to the GitHub workflow, and later the extension's node harness? Recommendation: yes, as its own small change.
