# Wisp spotlight (GNOME Shell extension)

Phases 2.02 to 2.05, linked with the Wisp app in Phase 3.02. Tap **Super** to open the spotlight; **double-tap Super** for GNOME's overview (D-2.02-1). The apps view stays on **Super+A**.

- Type an app name: Enter opens it.
- Type a file name: matches come from the Files app's search, like the GNOME overview.
- Type a sentence (3 or more words), or press **Ctrl+Enter**: the prompt flies to the right of the top bar and becomes a **taskbar dot** (Phase 2.03).
- An app that is not installed gets an "Ask Will to install" row.
- On a short screen the bar moves up and its results scroll, so "Ask Will" stays on screen.
- Escape or a click outside closes it.

## Taskbar dots (Phase 2.03)

One dot per active chat, on the right of the top bar just left of the tray, volume, network and power icons, in **two rows** filled column by column; the newest chat is on the right. Past 12 chats the oldest hide behind a "+N".

| Colour | Means (D-2.03-1) |
|---|---|
| White | Will is working |
| Yellow, blinking | Will needs you (an allow/deny) |
| Green | An answer is ready |
| Gray | Seen (or failed); the dot goes away 10 minutes later |

## Chat widget (Phase 2.04)

**Hover or click** the dots: a widget drops down with Will's icon, a summary ("2 working · 1 needs you"), and the **5 newest chats** with their name, status and time working (live). Clicking a chat opens it in the Wisp app, live if Will is still on it; a green dot then turns gray. **Show all chats** opens the Wisp app in extended-view, whose left panel lists every chat (D-2.04-1, D-3.03-1). Without the Wisp app installed, a click shows the answer as a notification.

## Linked chats (Phase 3.02)

- Chats from Super carry a chat id (`wisp-<time>-<rand>`), so the Wisp app can open them.
- Chats started in the Wisp app get dots too (D-3.02-2); a follow-up in a chat that still has a dot reuses it.
- A chat on screen in a focused Wisp window turns gray as soon as Will finishes, and its allow/deny question asks inside the chat instead of popping up here; the popup comes back if you switch away.
- `link.js` puts a D-Bus object on the session bus for the app: `io.github.dinovlazar.Wisp.Chats` at `/io/github/dinovlazar/Wisp/Chats` (bus name `org.gnome.Shell`), with `Started`, `Viewing`, `ActiveRun`, `FocusChat` and `States` (D-3.02-3), and `Extend` (Phase 3.03), which grows a Wisp window by a panel's width on both sides for extended-view and gives the room back (D-3.03-2, D-3.03-3). It also takes the app's own width in CSS px, so the panels come out the right size at any display scale (GAP2-07). `Ask(s prompt) -> b` (Phase 5.02) starts a new chat with Will in the background from another program, the same way as a spotlight prompt, with its own dot: Wisp Store's Send to agent uses it (D-5.01-5).

## Scheduled jobs (Phase 4.03)

Will's scheduled jobs (crons, made in the Wisp app's Crons page) run on their own. `crons.js` looks at Hermes's chats from cron runs every 30 seconds (`/api/sessions?source=cron`; Hermes has no event stream for them): a run gets a white dot while Will works, and when it finishes the dot goes **green** and a **notification** ("Scheduled job done: <name>", with the start of Will's answer) pops up; clicking it opens the chat in the Wisp app (D-4.03-2). A run without an answer gets a gray dot and a "had a problem" notification; a run whose check saw nothing new just drops its dot. Runs that ended before the shell started are left alone.

## Skill recording (Phase 4.07)

`recorder.js` records a job for Will to learn (D-4.07-1 to 4, D-4.07-6). It starts from the Wisp app's Skills page (`StartRecording` on the D-Bus object above) or from the Super bar, whose "Record a skill" row shows for the full words "record" or "teach" (D-4.07-6), after a 3-second count. It comes after any app matches, and Enter picks it only when the whole command is typed ("record a skill" or "teach will"); a mouse resting where the row appears does not pick it either. While a recording runs, the same words, or "stop recording", give a "Stop recording" row. While it runs a red button with the time sits left of the dots; its menu has Stop and check, Pause, the microphone switch and "Throw this recording away".

A recording takes **one screen**: the one with the pointer when it starts (D-4.07-6). Clicks, windows that open and typing in apps on other screens are not steps, and the screenshots show that screen alone. Every other screen shows a small **Use this screen instead** button at the top that moves the recording there. If screens are plugged in or out, the recording keeps its screen; if that screen is gone it moves to another one and says so. It keeps:

- each click (app, window, where in the window) with a screenshot; clicks come from the pointer's button state 50 times a second, because on Wayland app windows get their clicks before any shell event filter. A click's place counts from the top-left corner of the recorded screen, which each step stores as `monitor`;
- what was typed into which box, from GNOME's input method; password and PIN boxes only say that something was typed;
- keys typed into GNOME itself (on any screen), and windows that open (with a screenshot). Only text typed into the Super bar and the overview search is written down. Typing anywhere else in GNOME, such as the admin password (polkit), keyring and Wi-Fi password dialogs or the run dialog, is never written down, only that something was typed (and whether it was a password box), and no screenshot is taken while such a dialog is open;
- the microphone through `pw-record` (or `arecord`), one WAV per stretch between pauses.

Enter and shortcuts typed into app windows are not visible to the shell; the screenshots and the voice cover them. It pauses when the screen locks and stops after 30 minutes. Each recording is a folder in `~/Will/Recordings/<id>/` (Will's agent folder, Phase 6.01), made private: the folder is 0700, and the screenshots and `recording.json` the shell writes are 0600; when it stops, the Wisp app opens it to check (`wisp-chat --recording <id>`). `RecordingState` and `StopRecording` let the app show and stop it.

With several screens, the red recording button stays in the top bar of the main screen, like the dots and Will's questions (D-2.05-8).

## Allow/deny popups (Phase 2.05)

When Will needs a yes, its dot blinks yellow and a popup **drops down under the dots by itself**. It does **not take the keyboard**, so typing in another app can never answer it (D-2.05-2). It shows the chat, what Will wants to do in plain words, and the command or file.

| Kind of step | Buttons (D-2.05-1) |
|---|---|
| Asks on your level: installing apps, changing settings, files outside Will's folders, sending or posting | **Deny**, **Allow**, **Always allow** |
| Always asks: deleting, admin or system changes, money or passwords, Will's own rules, or anything Hermes's own safety check flags | **Deny**, **Allow once**, and a line saying why |

- **Always allow** is remembered by Hermes for that kind of step (say, `flatpak install`) in every chat. To undo one, remove its line under `command_allowlist` with `hermes config edit` (a settings screen comes in Part 4).
- Several questions queue up ("1 of 2"). The popup steps aside while the chat widget is open; clicking a yellow chat in the widget brings its question back. It never shows on the lock screen.
- With several screens, the dots and the popup stay on the main screen, with GNOME's top bar (D-2.05-8).
- No answer in an hour counts as a no (Hermes's `approvals.timeout`).

Which steps ask is decided by the **`wisp-autonomy` Hermes plugin** (`/usr/share/wisp/hermes-plugins/wisp-autonomy/`), from the level you pick: Careful, Balanced (default) or Free (D-2.01-4, D-2.05-3). See its README.

## Will's eyes and hands (Phase 2.06)

`desktop.js` lets Will see and use the desktop (D-2.06-3). GNOME on Wayland lets no ordinary program look at the screen or move the mouse, so the extension does it: a D-Bus object, `io.github.dinovlazar.Wisp.Desktop` at `/io/github/dinovlazar/Wisp/Desktop` on `org.gnome.Shell`, with `Screenshot`, `Windows`, `Activate`, `Click`, `Move`, `Drag`, `Scroll`, `Type`, `Key` and `Focused`. Will reaches it through the `wisp-desktop` Hermes plugin (`/usr/share/wisp/hermes-plugins/wisp-desktop/`).

- **Who may call:** only Will's engine. A call is answered when the calling program, or one of the programs that started it, runs from `/usr/lib/wisp/hermes`; anything else gets `AccessDenied`. (A test session can add places with `WISP_DESKTOP_CALLERS`, colon-separated, in gnome-shell's environment.)
- **Clicks and keys** go through a virtual mouse and keyboard (Clutter's virtual input devices, as gnome-remote-desktop uses), so the real pointer moves. **Text** goes to an app's text box whole through GNOME's input method, so accents and emoji type whatever the keyboard layout; elsewhere it is typed key by key. **Password boxes:** `Type` refuses while one has the keyboard.
- **While Will acts** a Wisp-blue line runs round the screen with a pill, "Will is using your computer", and **Stop**. Stop ends every run Will is working on and refuses his clicks for a few seconds. A ring shows where he clicked. None of it shows in his own screenshots.

## Files

| File | What it does |
|---|---|
| `extension.js` | Super key, the spotlight window, keyboard, fly animation, chat states |
| `dots.js` | The taskbar dots: layout, colours, blinking |
| `widget.js` | The chat widget that drops down from the dots |
| `approvals.js` | The allow/deny popups under the dots |
| `link.js` | Linked chats: D-Bus link with the Wisp app, opens chats there |
| `crons.js` | Scheduled jobs: dots and notifications for cron runs (Phase 4.03) |
| `recorder.js` | Skill recording: the recorder and its red button (Phase 4.07) |
| `desktop.js` | Will's eyes and hands: screenshots, clicks, typing and the "Will is using your computer" glow (Phase 2.06) |
| `search.js` | App search (GNOME's app index) and file search (Files' search provider) |
| `engine.js` | Talks to Will's engine: Hermes Agent's local API server |
| `stylesheet.css` | The look, from `design/tokens` |
| `wisp-mark.svg` | Copy of `design/logo/wisp-mark.svg` |
| `will-icon.svg` | Copy of `design/character/icon/will-icon.svg`, on the Ask Will row |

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
