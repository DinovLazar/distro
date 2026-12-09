# Wisp spotlight (GNOME Shell extension)

Phases 2.02 to 2.05, linked with the Wisp app in Phase 3.02. Tap **Super** to open the spotlight; **double-tap Super** for GNOME's overview (D-2.02-1). The apps view stays on **Super+A**.

- The double tap follows the system's double-click time (Settings > Accessibility > Pointing and Clicking > Double-Click Delay), not a fixed time (D-2.02-3).
- While **Slow Keys** or **Bounce Keys** is on, there is no double tap: a Super tap opens or closes the spotlight (or closes an open overview), and the overview is the **Activities** button or Super+A. The spotlight's footer says so.
- While **Sticky Keys** is on, a Super tap does nothing, as in stock GNOME.

- Type an app name: Enter opens it.
- Type a file name: matches come from the Files app's search, like the GNOME overview. An Enter pressed before they arrive waits for them a moment (at most 0.4 s), unless an app already matches.
- Type a sentence (3 or more words), or press **Ctrl+Enter**: the prompt flies to the right of the top bar and becomes a **taskbar dot** (Phase 2.03).
- Text that matches nothing starts with "Ask Will" picked. An app that is not installed gets an "Ask Will to install" row above it.
- Only a mouse that moves picks a row; a pointer resting where the list appears doesn't.
- On a short screen the bar moves up and its results scroll, so "Ask Will" stays on screen.
- Escape, or a click or tap outside the bar, closes it.
- **Screen readers** (A11Y-02): the search box is named "Search apps and files, or ask Will", the results are a list, and Tab and the arrow keys move the pick. Each pick is read as "<row>. Enter: <what Enter does>", such as "Files. Enter: Open app". It is read a moment after the pick settles, so arrowing or typing fast says it once.

## Taskbar dots (Phase 2.03)

One dot per active chat, on the right of the top bar just left of the tray, volume, network and power icons, in **two rows** filled column by column; the newest chat is on the right. Past 12 chats the oldest hide behind a "+N".

The colours are D-2.03-1; D-2.03-2 adds shapes, so the colour is never the only cue, and a red dot for chats that didn't finish.

| Dot | Means |
|---|---|
| White ring (hollow) | Will is working |
| Yellow, blinking for about 5 s, then steady with a ring | Will needs you (an allow/deny) |
| Green, filled | An answer is ready |
| Gray ring (hollow) | Seen; the dot goes away 10 minutes later |
| Red, filled | Didn't finish; it stays until you open the chat |

- **The blink** stops after about 5 seconds; the dot then stays yellow with a ring until you answer. Turning yellow again starts a new blink. All blinking dots share one timer, with a short fade and a long hold, so the screen isn't redrawn the whole time (PERF-16).
- **Reduced Motion** (D-2.03-2 calls it Reduce Animation): with Settings > Accessibility > Seeing > **Reduced Motion** on (GNOME 51's switch, `org.gnome.desktop.a11y.interface reduced-motion`), or animations off (`org.gnome.desktop.interface enable-animations`, also off without 3D graphics), the dot never blinks: it is steady with the ring at once.
- **Screen readers:** the dots' top-bar button is named in words, such as "Will’s chats: 1 waiting for your yes, 2 working" or "Will’s chats: all caught up", and each dot says its chat and state, such as "Tidy Downloads: waiting for your yes". The states are "working", "waiting for your yes", "answer ready", "seen" and "didn’t finish".

If Will's engine stops answering during a run, the shell opens the run's event stream again up to 3 times in a row (after 1, 2 and 4 s), carrying on from the last event it saw. After that the dot turns red and a notification says "Will's engine stopped answering." A request the engine doesn't answer in 15 s counts as offline (EXT-04).

## Chat widget (Phase 2.04)

**Hover or click** the dots: a widget drops down with Will's icon, a summary ("2 working · 1 needs you"), and the **5 newest chats** with their name, status and time working (live). Clicking a chat opens it in the Wisp app, live if Will is still on it; a green or red dot then turns gray. **Show all chats** opens the Wisp app in extended-view, whose left panel lists every chat (D-2.04-1, D-3.03-1). Without the Wisp app installed, a click shows the answer as a notification.

The rows keep the calm plain dots (D-2.04-2) in the same colours as the top bar, red for a chat that didn't finish (D-2.03-2). For screen readers each row is named "<chat>, <status>, <time>", the time to the minute ("Tidy Downloads, Working…, 2 minutes"), so the name doesn't change every second; the last row is "Show all chats, <number>". The rows are updated in place, so the row the keyboard is on stays put; when the list of chats changes, the keyboard goes back to the same chat's row (A11Y-11).

### Safety rules row (D-4.03-7)

After Will's engine starts, `wisp-engine-check` writes `/run/user/<uid>/wisp/engine-status.json`. The extension reads it at start and again whenever it changes (a file monitor; if one can't be made, every 60 seconds). It uses one field: **`safety`**. When it is `"off"` (the `wisp-autonomy` plugin is not running, or approvals are not manual, so Will would act without asking), the widget shows a calm row at the top of the list:

> **Will's safety rules are off**
> Open Wisp to turn them back on

Clicking it opens the Wisp app, which shows the fix. A missing or unreadable file, or any other value, counts as not off. The dots do not change (D-2.03-1): the row is only in the widget, so it shows while there is a chat to open the widget from; the Wisp app shows the same warning on its own.

## Linked chats (Phase 3.02)

- Chats from Super carry a chat id (`wisp-<time>-<rand>`), so the Wisp app can open them.
- Chats started in the Wisp app get dots too (D-3.02-2); a follow-up in a chat that still has a dot reuses it.
- A chat on screen in a focused Wisp window turns gray as soon as Will finishes, and its allow/deny question asks inside the chat instead of popping up here; the popup comes back if you switch away.
- `link.js` puts a D-Bus object on the session bus for the app: `io.github.dinovlazar.Wisp.Chats` at `/io/github/dinovlazar/Wisp/Chats` (bus name `org.gnome.Shell`), with `Started`, `Viewing`, `ActiveRun`, `FocusChat` and `States` (D-3.02-3), and `Extend` (Phase 3.03), which grows a Wisp window by a panel's width on both sides for extended-view and gives the room back (D-3.03-2, D-3.03-3). It also takes the app's own width in CSS px, so the panels come out the right size at any display scale (GAP2-07). `Ask(s prompt) -> b` (Phase 5.02) starts a new chat with Will in the background from another program, the same way as a spotlight prompt, with its own dot: Wisp Store's Send to agent uses it (D-5.01-5).
- **Who may call `Wisp.Chats`** (EXT-V01, SEC-13): only Wisp's own programs. `link.js` and `desktop.js` read the calling program from `/proc` (`callers.js`), and a path counts only when the caller sees the same files as the shell (same mount namespace and root), so a program in mounts of its own can't pass for Wisp. `Wisp.Chats` answers `/usr/bin/wisp-chat` for every method except `Ask`, which answers only `/usr/bin/wisp-store`; other callers (a Flatpak, a script, `gdbus` or `busctl`, Will himself) get `AccessDenied`. This stops casual use, not a program that already runs as you and is set on it: one can open a bus connection and then become the real app, or wait for its old pid to go to a Wisp app. `Viewing`, `Extend` and `StartRecording` act on the caller's own window, whatever pid it sends. A development build can be let in with `WISP_LINK_CALLERS` (absolute paths, colon-separated) in gnome-shell's environment, honoured only while GNOME Shell is in unsafe mode (in Looking Glass, `global.context.unsafe_mode = true`); those may call every method, and each is logged when the extension starts.

## Scheduled jobs (Phase 4.03)

Will's scheduled jobs (crons, made in the Wisp app's Crons page) run on their own. `crons.js` looks at Hermes's chats from cron runs every 30 seconds (`/api/sessions?source=cron`; Hermes has no event stream for them): a run gets a white dot while Will works, and when it finishes the dot goes **green** and a **notification** ("Scheduled job done: <name>", with the start of Will's answer) pops up; clicking it opens the chat in the Wisp app (D-4.03-2). A run without an answer gets a red dot and a "had a problem" notification; a run whose check saw nothing new just drops its dot. Runs that ended before the shell started are left alone.

## Runs Will starts himself (goals, loops, Hey Will)

A chat with a goal gets its next turn from Will himself, a loop runs again on its timer, and "Hey Will" starts a chat by voice (D-3.01-9, D-2.02-4). Whatever starts one of those runs adds it to `/run/user/<uid>/wisp/auto-runs.json` (`{"version": 1, "runs": [{session, run, title, at}]}`, the newest 30). `autoruns.js` watches the file (and looks again every 10 seconds) and treats each new run like a chat sent from the Super bar: a white dot while Will works, his questions pop up, green when done. Runs from before the shell started are left alone; `autorunlist.js` is the plain list sums.

## Skill recording (Phase 4.07)

`recorder.js` records a job for Will to learn (D-4.07-1 to 4, D-4.07-6). It starts from the Wisp app's Skills page (`StartRecording` on the D-Bus object above) or from the Super bar, whose "Record a skill" row shows for the full words "record" or "teach" (D-4.07-6), after a 3-second count. It comes after any app matches, and Enter picks it only when the whole command is typed ("record a skill" or "teach will"); a mouse resting where the row appears does not pick it either. While a recording runs, the same words, or "stop recording", give a "Stop recording" row. While it runs a red button with the time sits left of the dots; its menu has Stop and check, Pause, the microphone switch and "Throw this recording away".

A recording takes **one screen**: the one with the pointer when it starts (D-4.07-6). Clicks, windows that open and typing in apps on other screens are not steps, and the screenshots show that screen alone. Every other screen shows a small **Use this screen instead** button at the top that moves the recording there. If screens are plugged in or out, the recording keeps its screen; if that screen is gone it moves to another one and says so. It keeps:

- each click (app, window, where in the window) with a screenshot; clicks come from the pointer's button state 50 times a second, because on Wayland app windows get their clicks before any shell event filter. A click's place counts from the top-left corner of the recorded screen, which each step stores as `monitor`;
- what was typed into which box, from GNOME's input method; password and PIN boxes only say that something was typed;
- keys typed into GNOME itself (on any screen), and windows that open (with a screenshot). Only text typed into the Super bar and the overview search is written down. Typing anywhere else in GNOME, such as the admin password (polkit), keyring and Wi-Fi password dialogs or the run dialog, is never written down, only that something was typed (and whether it was a password box), and no screenshot is taken while such a dialog is open;
- the microphone through `pw-record` (or `arecord`), one WAV per stretch between pauses.

Enter and shortcuts typed into app windows are not visible to the shell; the screenshots and the voice cover them. It pauses when the screen locks and stops after 30 minutes. If a new GNOME renames the input method's fields it reads, no typed text is recorded at all (the journal says "Wisp: GNOME internals changed"). Each recording is a folder in `~/Will/Recordings/<id>/` (Will's agent folder, Phase 6.01), made private: the folder is 0700, and the screenshots and `recording.json` the shell writes are 0600; when it stops, the Wisp app opens it to check (`wisp-chat --recording <id>`). `RecordingState` and `StopRecording` let the app show and stop it.

With several screens, the red recording button stays in the top bar of the main screen, like the dots and Will's questions (D-2.05-8).

**Screen readers and motion** (A11Y-16): the red button's name says the time and whether it is paused ("Skill recording, 1:05, paused"). The count, the start, a pause, going on, the stop and throwing it away are read out. The red dot blinks while recording; it stays steady while paused, and always with Reduced Motion on or animations off, like the taskbar dots. The Wisp app's check page says that Enter, Tab and shortcuts in apps aren't recorded.

## Lock screen

The extension stays on while the screen is locked (`session-modes` in `metadata.json`), so running chats, their dots, waiting questions and scheduled-job news are all still there after unlocking. On the lock screen itself none of Wisp's own parts show (GNOME may still list Will's notifications there, as it does for any app): the dots, the chat widget, the spotlight, the allow/deny popup and the recording button hide, and Super does nothing. A recording pauses (one still counting down is dropped) and stays paused after unlock until you go on from the red button. `Ask` and `StartRecording` are refused until the screen is unlocked.

## Allow/deny popups (Phase 2.05)

When Will needs a yes, its dot blinks yellow and a popup **drops down under the dots by itself**. It does **not take the keyboard**, so typing in another app can never answer it (D-2.05-2); the keyboard comes to it only on purpose, or with a screen reader on (see below). It shows the chat, what Will wants to do in plain words, and the command or file.

| Kind of step | Buttons (D-2.05-1) |
|---|---|
| Asks on your level: installing apps, changing settings, files outside Will's folders, sending or posting | **Deny**, **Allow**, **Always allow** |
| Always asks: deleting, admin or system changes, money or passwords, Will's own rules, or anything Hermes's own safety check flags | **Deny**, **Allow once**, and a line saying why |

- **Always allow** is remembered by Hermes for that kind of step (say, `flatpak install`) in every chat. To undo one, remove its line under `command_allowlist` with `hermes config edit` (a settings screen comes in Part 4).
- Several questions queue up ("1 of 2"). The popup steps aside while the chat widget is open; clicking a yellow chat in the widget brings its question back. It never shows on the lock screen.
- **Arming delay (D-2.05-6).** Each time the popup opens, or shows a different question, its buttons look muted and ignore clicks, Enter and Space for **700 ms**, then arm. A double-click on one question, a click meant for the app underneath, or a key pressed for something else, can't answer a question that has just appeared. Escape still denies at once. The buttons, their order and labels are unchanged (D-2.05-1, D-2.05-2).
- **Approval key (D-2.05-5).** Every answer also sends the header `X-Wisp-Approval` with the key from `/run/user/<uid>/wisp/approval.key` (made new by `wisp-engine-setup` at every engine start; only your user can read it, and Will's own tools must ask before they touch it). The file is read for each answer, so the new key after a restart just works. If it can't be read, the answer goes without the header, the engine refuses it (the safe way round), and the shell log says so once; the key itself is never logged. A refusal (HTTP 403) shows "Wisp couldn’t confirm this answer. Try again."
- With several screens, the dots and the popup stay on the main screen, with GNOME's top bar (D-2.05-8).
- No answer in an hour counts as a no (Hermes's `approvals.timeout`).
- If an answer doesn't reach Will's engine, the question stays in the popup with a short note and the dot stays yellow, so you can answer again.
- A long command, or every file of a change to Wisp, is shown in full and scrolls inside its box; Deny and Allow always stay on screen (EXT-17).

Which steps ask is decided by the **`wisp-autonomy` Hermes plugin** (`/usr/share/wisp/hermes-plugins/wisp-autonomy/`), from the level you pick: Careful, Balanced (default) or Free (D-2.01-4, D-2.05-3). On Balanced, Will's own folder `~/Will` (except his rules and memory) and `~/Projects` are free (D-2.05-7), but running a script, an unknown program or code asks unless everything it touches is provably inside a free folder (D-2.05-4). See its README.

### Answering with the keyboard or a screen reader (D-2.05-9)

The default for mouse users stays as above. The keyboard moves to the popup only on purpose, and then always to **Deny**, never Allow:

- **Super+Y** ("Answer Will"). The shortcut is the `answer-will` key of `org.gnome.shell.extensions.wisp-spotlight` (`/usr/share/glib-2.0/schemas/org.gnome.shell.extensions.wisp-spotlight.gschema.xml`); change it with `gsettings set org.gnome.shell.extensions.wisp-spotlight answer-will "['<Super>y']"`. It works on the desktop and in the overview.
- **Ctrl+Alt+Tab**: while the popup shows, it is in the list as "Will needs your yes".
- **The notification**: each question also shows a GNOME notification, "Will needs your yes", with the chat and the question, and an **Answer** button. It comes from the same "Will" as the scheduled-job notifications. Answer, or a click on it, moves the keyboard to that question. A question in a chat open in the Wisp app has no notification: the app shows and says it. The notification goes when the question is answered, times out or goes away.
- **A screen reader**: while Settings' Screen Reader is on, the popup takes the keyboard by itself when it opens, on Deny. Orca reads "Will needs your yes" and the question; a new question, or "Couldn’t send your answer", is read out too. If the Super bar or a menu has the keyboard at that moment, the popup waits and takes it once they close.

Then **Tab** and the arrow keys move between Deny, Allow, Always allow and the command's box, **Enter** or **Space** presses a button, and **Escape** denies at once. When the popup took the keyboard by itself (a screen reader), Escape waits for the 700 ms too, since it was likely meant for something else, and a held Escape never denies. The command's box scrolls with the arrows, Page Up/Down, Home and End, so all of it can be read without a mouse. The arming delay (D-2.05-6) holds for keys as for clicks: for 700 ms after the keyboard arrives or a new question shows, Enter and Space do nothing, and a key held down never answers. When the popup closes, the keyboard goes back to the window that had it, or to the next question's Deny.

## Text size and High Contrast

Font sizes in `stylesheet.css` are in pt, so the spotlight, the dots' widget and the popup grow with Settings > Accessibility > Seeing > **Large Text**, like GNOME's own. With **High Contrast** on, `stylesheet-high-contrast.css` is loaded on top of `stylesheet.css`, with stronger edges and text, and taken off again when it is turned off.

## Will's eyes and hands (Phase 2.06)

`desktop.js` lets Will see and use the desktop (D-2.06-3). GNOME on Wayland lets no ordinary program look at the screen or move the mouse, so the extension does it: a D-Bus object, `io.github.dinovlazar.Wisp.Desktop` at `/io/github/dinovlazar/Wisp/Desktop` on `org.gnome.Shell`, with `Screenshot`, `Windows`, `Activate`, `Click`, `Move`, `Drag`, `Scroll`, `Type`, `Key` and `Focused`. Will reaches it through the `wisp-desktop` Hermes plugin (`/usr/share/wisp/hermes-plugins/wisp-desktop/`).

- **Who may call:** only Will's engine. A call is answered when the calling program, or one of the programs that started it, runs from `/usr/lib/wisp/hermes`, seen the way the shell sees it (same mount namespace and root, `callers.js`); anything else gets `AccessDenied`. (A test session can add places with `WISP_DESKTOP_CALLERS`, colon-separated, in gnome-shell's environment.)
- **Clicks and keys** go through a virtual mouse and keyboard (Clutter's virtual input devices, as gnome-remote-desktop uses), so the real pointer moves. **Text** goes to an app's text box whole through GNOME's input method, so accents and emoji type whatever the keyboard layout; elsewhere it is typed key by key. **Password boxes:** `Type` refuses while one has the keyboard.
- **While Will acts** a Wisp-blue line runs round the screen with a pill, "Will is using your computer", and **Stop**. Stop ends every run Will is working on and refuses his clicks for a few seconds. A ring shows where he clicked. None of it shows in his own screenshots.

## Automatic dark mode (Phase 7.06)

The first-run setup's Look page offers Light, Dark or **Automatic** (D-7.06-4). Automatic turns on `auto-dark` in this extension's settings, and `autodark.js` makes GNOME's style dark from sunset to sunrise, using the sun's times GNOME's Night Light knows (Settings > Displays > Night Light on "Sunset to Sunrise"), else Night Light's own hours, else 20:00 to 6:00. It switches only when the hours turn, so a choice made in between holds until the next turn. Picking Light or Dark in GNOME's Settings, or the quick settings' Dark Style button, turns automatic off.

While Will works, the PC doesn't dim, lock or go to sleep by itself (D-7.04-13): `awake.js` asks GNOME's session manager to hold off while any chat's dot is white, and lets go when none is. Caffeine's coffee cup in the top bar stays the user's own switch for keeping the PC awake for as long as they like. `keep-awake-while-working` turns Wisp's part off. The same dots give Will's badge on the Wisp icon in the dock (`badge.js`): how many chats wait for your answer.

## Desktop tour after setup (Phase 7.06)

The setup's Ready page has "Show me around" (D-7.06-8). The Wisp app calls `StartTour(will)` on the link and closes, and `tour.js` walks the user through the real desktop with coach-mark hints: a "Press the Super key" card in the middle, then the bar opens with "Hi Will! Let’s get to know each other." typed in and a hint to press Enter (Escape brings the card back), then Enter flies the message into a dot and opens `wisp-chat --intro --intro-chat <id> --hello=<text>` in that chat, with a hint under the dots. With `will` false (no AI yet) the tour is the card and the bar only. Nothing is stored; Settings > Getting started runs it again.

Meet Will asks `Practice(session)` before "how careful should I be?" (D-7.06-9): a real allow/deny popup under the dots with Deny and Allow, a "Practice" footer and the tour's hint beside it. It never reaches Hermes, never sends a notification and shows even while the chat is open in the app; the app reads the answer with `PracticeAnswer(session)` ("waiting", "allow", "deny" or "gone").

## Files

| File | What it does |
|---|---|
| `extension.js` | Super key, the spotlight window, keyboard, fly animation, chat states |
| `dots.js` | The taskbar dots: layout, colours, blinking |
| `widget.js` | The chat widget that drops down from the dots |
| `approvals.js` | The allow/deny popups under the dots |
| `link.js` | Linked chats: D-Bus link with the Wisp app, opens chats there |
| `callers.js` | Who is calling: the program behind a D-Bus call, for `link.js` and `desktop.js` |
| `crons.js` | Scheduled jobs: dots and notifications for cron runs (Phase 4.03) |
| `autoruns.js`, `autorunlist.js` | Dots for runs Will starts himself: goal turns, loop runs and Hey Will (D-3.01-9) |
| `recorder.js` | Skill recording: the recorder and its red button (Phase 4.07) |
| `desktop.js` | Will's eyes and hands: screenshots, clicks, typing and the "Will is using your computer" glow (Phase 2.06) |
| `tour.js` | The desktop tour after setup and the hint beside Meet Will's practice question (Phase 7.06) |
| `autodark.js`, `darkhours.js` | Automatic dark mode from sunset to sunrise (Phase 7.06); `darkhours.js` is the plain time sums |
| `badge.js` | Will's badge: a red number on the Wisp icon in the dock while chats wait for an answer, sent as a Unity launcher entry that Dash to Dock shows (D-7.04-11) |
| `awake.js` | Keeps the PC from dimming and sleeping while any chat is working, through GNOME's session manager, while `keep-awake-while-working` is on (D-7.04-13) |
| `search.js` | App search (GNOME's app index) and file search (Files' search provider) |
| `engine.js` | Talks to Will's engine: Hermes Agent's local API server |
| `stylesheet.css` | The look, from `design/tokens` |
| `stylesheet-high-contrast.css` | Stronger edges and text on top of `stylesheet.css` while GNOME's High Contrast is on |
| `wisp-mark.svg` | Copy of `design/logo/wisp-mark.svg` |
| `will-icon.svg` | Copy of `design/character/icon/will-icon.svg`, on the Ask Will row |

Outside this folder: `/usr/share/glib-2.0/schemas/org.gnome.shell.extensions.wisp-spotlight.gschema.xml`, the extension's settings (the `answer-will` shortcut, D-2.05-9, and `auto-dark`, D-7.06-4), compiled with GNOME's other schemas in the image build.

## Will's engine

The image ships Will's engine, Hermes Agent, in `/usr/lib/wisp/hermes` (D-7.01-13). `wisp-engine.service` starts it at login with its local API server on 127.0.0.1:8642; on its first start, `wisp-engine-setup` writes `API_SERVER_ENABLED` and a long random `API_SERVER_KEY` into `~/.hermes/.env` (Hermes refuses a short key) and turns on the autonomy plugin. Until onboarding exists, pick a provider once:

```bash
hermes model                # pick a provider and paste an API key
systemctl --user restart wisp-engine
```

Without the engine, sending a prompt shows "Will is not set up yet". On a system without the image's Hermes (development), install it by hand with `curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash`, add the two `.env` lines above and run `hermes gateway`.

## Debugging

```bash
journalctl --user -f -o cat /usr/bin/gnome-shell     # extension logs
journalctl --user -f -u wisp-engine                  # Will's engine
gnome-extensions info wisp-spotlight@dinovlazar.github.io
gnome-extensions disable wisp-spotlight@dinovlazar.github.io   # back to stock Super
```
