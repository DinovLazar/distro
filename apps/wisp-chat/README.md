# Wisp chat-view (`wisp-chat`)

Phase 3.01: one clean chat with Will. No side panels and no options outside
the chat (product-spec.md, Part 2). Tauri 2 (Rust) with a Svelte 5 +
TypeScript window (D-2.01-3, D-3.01-1). Launcher: **Wisp**
(`io.github.dinovlazar.Wisp.desktop`), command `wisp-chat`.

## What it does

- Talks to Will's engine, Hermes Agent's local API server, with the key and
  port from `~/.hermes/.env` (or `$HERMES_HOME/.env`), like the GNOME Shell
  extension. Each chat is a Hermes session with its own id (`wisp-…`).
- Streams Will's answer as Markdown (marked + DOMPurify), shows what Will is
  doing ("Running a command", "Searching the web") and has a stop button.
  Raw HTML in an answer shows as text (marked escapes it), and DOMPurify keeps
  only an allow list of Markdown's own tags and attributes, so an answer can't
  restyle the window or add a form (CHF-01, `src/lib/markdown.ts`). Links keep
  only `http(s)` and `mailto` addresses, and a link's tooltip is always where
  it really goes; pictures show as links to them. A bare `<br>` in a table
  cell stays a line break, and characters that reorder text show as their
  codes in code (⟨U+202E⟩), so copied code is what was on screen.
- **Links** in an answer open in the browser, never in the window: web
  (`http`, `https`) and mail links only (D-3.01-7). Any other link, such as a
  local file, shows a short note instead of doing nothing (CHF-25).
- **Will away**: if Will's engine stops answering in the middle of a chat, a
  note under the chat says so, with Try again, and the app looks again by
  itself (after 2, 4, 8 and 16 s, then every 30 s, and when the window gets
  focus). A message that couldn't go goes back into the box (CHF-03).
- **Allow/deny inside the chat:** when Will needs a yes during this chat, the
  question shows in the chat itself, with the same buttons and rules as the
  popups over the taskbar dots (D-2.05-1). See "Open ends" below.
- **Add a file, folder or picture** with "+" or by dropping it on the window.
  Files and folders travel as `[Attached file: /path]` lines (Will opens them
  with its own file tools); pictures also go as image parts a vision model can
  see (up to 15 MB each).
- **Voice messages** (D-3.01-2): the microphone records with `pw-record`
  (PipeWire; `arecord` as fallback) and Hermes's **local** speech-to-text
  (faster-whisper) turns it into text in the composer, to read and send.
  Nothing goes to an online service; if local speech-to-text is not installed
  it says so instead of falling back to the cloud. Turning it into text can be
  cancelled and gives up after 10 minutes; the microphone goes off when the
  app closes (CHB-02, CHB-19).
- **Model and effort picker** in the message box (the user asked, 5 Dec):
  every model of every signed-in provider, from Hermes's `/api/model/options`,
  plus "Will's default"; effort Auto / Low / Medium / High / Max (Hermes's
  `reasoning_effort`: unset, low, medium, high, xhigh), hidden for models
  without it. Sent with each message as `provider`, `model` and
  `model_options`; remembered for the next chats.
- **Linked chats** (Phase 3.02, D-3.02-1 to 3):
  - `wisp-chat --chat <id> [--run <id>]` opens a chat, however it was started
    (Super, this app, or Hermes's own doors). If Will is still on it, the
    answer so far shows at once and the rest streams in (with its allow/deny
    question, if any). The taskbar widget opens chats this way. The question's
    buttons take clicks only 700 ms after it appears, after the window comes
    back, or after the card moves, like the popup over the dots (D-2.05-6).
  - **All chats**: every saved chat, newest first, grouped by day, with a
    search; chats from outside Wisp carry a label ("Terminal"), chats Will is
    on show their dot colour. Since Phase 3.03 it is extended-view's left
    panel. The new-chat screen lists three recent chats.
  - Chats started here get a **taskbar dot** too (D-3.02-2). A chat on screen
    in a focused window turns gray as soon as Will finishes, and its question
    asks in the chat instead of popping up over the dots.
  - The app tells the Wisp GNOME Shell extension what it does over D-Bus
    (`src-tauri/src/link.rs`, the extension's `link.js`). Without GNOME or the
    extension the app still works on its own.
- **Switch button** (Phase 3.03, D-3.03-1 to 3): the top-left button (or
  **Ctrl+B**) turns chat-view into **extended-view**. The window grows by
  280 px on both sides, so the chat stays put, and two panels slide out: on
  the left **Chats** (All chats, New chat, the open chat highlighted), on the
  right **Harness** (Projects, Crons, Plugins, Settings, Memory,
  Self-building), greyed until Part 4. Switching back gives the room back.
  No room on the screen: the window fills it. While extended, the window can't
  be made narrower than 420 px plus both panels (or the screen's width, if
  that is less); switching back puts the 420 px minimum back (GAP2-11).
  `wisp-chat --all` (the widget's "Show all chats") opens in extended-view.
  The shell extension moves the window (`Extend` on its D-Bus object, which
  is also told the window's width so the panels fit at any display scale,
  GAP2-07); without it the app resizes itself (`src/lib/extend.ts`), which on
  Wayland grows to the right only.
- **Side panels** (Phase 4.01, D-4.01-1 to 4): the left panel has a
  **New chat** button, then **Projects** (a held place until 4.02), then
  **Chats**. The right panel, **Harness**, lists the parts under three
  headings: Work (Crons, Activity, Usage), Will (Skills, Plugins, Memory,
  Self-building; marked Off while off) and Setup (Settings, Phone chat).
  Each part opens as a page inside the panel, with a back arrow (or Esc),
  while the chat stays in the middle. Until its phase is built, a page says
  what it will hold and which phase brings it (`src/lib/parts.ts`).
- **Old chats and projects** (Phase 4.02, D-4.02-1 to 5):
  - Every chat row has a **menu** (the "…" button, or a right click):
    **Rename**, **Pin to the top**, **Move to a project** and **Delete**
    (asks once more). Pinned chats sit under "Pinned" at the top. These go to
    Hermes's own chat store (`PATCH` and `DELETE /api/sessions/{id}`).
  - A **project is a folder with its chats** (D-4.02-1). **New project** asks
    for a name and makes `~/Projects/<name>` (or `<name> 2`), or uses a folder
    you pick with "Other folder…" (Phase 6.02, D-6.02-3). Will can make a
    project too, when a chat turns into new work (D-6.02-2); Settings >
    Projects switches that off.
    Clicking a project opens its page inside the left panel (back arrow or
    Esc): **New chat in this project**, its folder (click to open it in
    Files), **Notes for Will**, and its chats with their own search. The menu
    on the page renames the project, opens the folder, or removes the project
    (its chats and folder stay).
  - Chats get into a project by starting there, and move in or out from their
    menu (D-4.02-2). A chat in a project shows the project's name in the chat
    list and before its title in the header (click it to open the project).
  - Every message in a project's chat tells Will the project's name, folder and
    notes (Hermes's per-run `instructions`, added to the system prompt).
    Notes for Will save as you type, a moment after the last key, with a
    short "Saved" by the label, and when the page is left (CHF-09).
  - The project list is Wisp's own: `~/.config/wisp/projects.json`
    (`src-tauri/src/projects.rs`). Hermes keeps the chats themselves. Each
    change takes `projects.json.lock`, so two Wisp windows never save over
    each other; a file that can't be read is left as it is, copied once to
    `projects.json.broken-<time>`, and the app says so (CHB-05).
- **Crons, Skills and Plugins** (Phase 4.03, D-4.03-1 to 6), pages in the
  right panel:
  - **Crons**: Will's scheduled jobs (Hermes's `/api/jobs`). **New job** opens
    a form, what and when in plain words, with quick picks; "Or just ask Will
    in a chat" starts a chat with "Make a scheduled job: " in the box. A job
    opens in place: what it does, last run, Run now, Pause / Resume, Delete,
    and its last runs (chats `cron_<job>_…`), which open in the middle. A
    run's chat is read-only in Hermes, so its message box says so.
  - **Skills**: every skill under `~/.hermes/skills/` in three groups (Made
    by Will, Added, Built in) with on/off switches (`skills.disabled` in
    Hermes's config); added ones can be removed. **Add skills** searches the
    official skills and the community hubs; Hermes scans each one, "Add
    anyway" only after a warning, never for a dangerous one. "Teach Will a new
    skill" starts a chat for it.
  - **Plugins**: Will's add-ons (Wisp's `wisp-autonomy` first, what you added,
    Hermes's disk-cleanup and security-guidance) with switches; turning off
    `wisp-autonomy` asks first. **Add plugins** searches Hermes's catalog, or
    installs from a GitHub link after a "nobody reviewed this" warning, which
    also says such a plugin can turn off Will's safety questions (D-4.03-7).
  - Skills and plugins go through Hermes's own command line
    (`src-tauri/src/hermes.rs` finds `hermes`: `$WISP_HERMES_BIN` in debug
    builds only (`cargo test`, `tauri dev`), `$PATH`, `~/.local/bin`,
    `~/.hermes/hermes-agent/venv/bin`, `/usr/bin`).
  - **Safety banner** (D-4.03-7): when the engine's health check
    (`/run/user/<uid>/wisp/engine-status.json`) says Will's safety rules are
    off, the chat shows "Will’s safety rules are off" with a button that turns
    them back on and restarts the engine (`src-tauri/src/safety.rs`,
    `src/components/SafetyBanner.svelte`, `src/lib/safety.ts`). A missing
    status file shows nothing.
- **Usage, Activity, Phone chat and Settings** (Phase 4.04, D-4.04-1 to 6),
  pages in the right panel. Usage, Phone chat and Settings talk to `hermes
  serve`, Hermes's own desktop backend, which the app starts the first time a
  page needs it (`backend.rs`, D-4.04-5). Only one runs per computer, so all
  Wisp windows share it (D-4.04-7): the window that starts it leaves its
  address and key in a private file, `$XDG_RUNTIME_DIR/wisp/settings-backend.json`,
  and stops it once every window has left it alone for 10 minutes, or when
  that window closes. Activity reads the chats from Hermes's API server:
  - **Usage**: tokens and cost for 7, 30 or 90 days, a bar per day, models
    and the most used steps; plan limits when the provider reports them.
  - **Activity**: every step Will took, newest first across chats, live; a
    click opens its chat, a failed step shows what went wrong; a Problems
    filter.
  - **Phone chat**: Telegram (quick QR through Nous Research's setup service,
    or a BotFather key), WhatsApp (QR, your own number or one just for Will),
    Signal, Discord and Slack (a short form); switches and Forget. Every app
    needs "Who may talk to Will" before it can be turned on (D-4.04-8);
    WhatsApp has "Allowed numbers" for a number just for Will (with your own
    number, it is filled in for you). `wisp-engine-setup` writes
    `GATEWAY_ALLOW_ALL_USERS=false` and `unauthorized_dm_behavior: ignore`, so
    Will ignores everyone else (SEC-15). Link always starts a fresh WhatsApp
    link; Forget asks you to log out the linked device in WhatsApp's
    Settings > Linked devices (CHB-27). A change that needs Will's engine to
    restart waits until Will is free, so a task
    isn't cut off: the page says so, and the window restarts it once no dot
    and no chat on Hermes's side (a phone chat, a scheduled job) is busy
    (CHB-07). If the window closes first, the change starts with Will's next
    start.
  - **Settings**: AI providers (Sign in with ChatGPT, Claude Pro or Max only
    through Claude Code, API keys checked before saving, local models), the
    model for new chats, how long Will thinks, how careful Will is
    (always `~/.config/wisp/autonomy.json`, whatever `XDG_CONFIG_HOME` says,
    the same file the autonomy plugin reads: CHB-20, SEC-22), apps and
    services through MCP, and Updates: this build (its date, commit and
    Will's engine) and "Go back to the previous Wisp", which shows first
    what going back forgets, then asks for an administrator's password
    (`wisp-go-back` through pkexec) and starts at the next restart
    (D-1.02-4).
- **What the window may ask of the engine** (audit batch D, SEC-20):
  `image_preview` only reads real pictures (png, jpg, gif, webp, bmp, checked
  by their first bytes, in the file it actually opened) and never from Wisp's
  or Will's settings folders, except Hermes's copies of pictures sent in chats
  (`cache/images`, `cache/documents/native-inputs`) (CHB-13); chat and run ids
  are checked before they reach an engine URL (CHB-14); plugins install by
  catalog name or GitHub link only, skills only from a hub search (a search
  for a link, which would read that website's own skill list, is refused),
  MCP apps only from the catalog, with its own keys (CHB-17).
- **Memory** (Phase 4.05, D-4.05-1 to 4), off by default: one switch (Hermes's
  `memory.memory_enabled` and `user_profile_enabled`, through `hermes serve`),
  then Will's two notebooks, "About you" (`~/.hermes/memories/USER.md`) and
  "Will's notes" (`MEMORY.md`), each line to change or forget, a box to add
  one, how full each is, and Forget everything (`memory.rs`, which takes
  Hermes's own lock file). Changes reach Will in the next new chat.
- **Keyboard and screen readers** (D-2.05-9, A11Y-04, A11Y-05, A11Y-15):
  - The chat is a log that isn't read word by word: one live region says when
    Will starts thinking, answers (with the first sentence) or hits a problem.
  - A question from Will is announced ("Will needs your yes: …"). Its card
    takes the keyboard, on **Deny** (never Allow), only when the keyboard
    isn't busy elsewhere: from nowhere, the chat or another question. In the
    message box it stays there (Shift+Tab reaches the card), so the next keys
    are a message, not an answer. The 700 ms arming holds for keys too.
  - Send turns into Stop on the same button; for 600 ms after that, a second
    click or Enter doesn't stop the run it just started.
  - Error notes stay until you dismiss them; plain notes go after about 4 s.
  - **Ctrl+plus** and **Ctrl+minus** zoom the window, **Ctrl+0** goes back to
    normal; text also follows GNOME's Large Text.
  - Menus and popovers take the focus, move with the arrow keys, close with
    Escape and give the focus back. "How careful Will is" moves with the
    arrows and chooses with Space or Enter, so a stray arrow can't change it.

## Files

| Path | What |
|---|---|
| `src/App.svelte` | The window: header, messages, composer, drop target, engine states |
| `src/components/` | `Header`, `WillMessage`, `UserMessage`, `ApprovalCard`, `Composer`, `ModelPicker`, `ChatList` (All chats, the left panel), `ChatMenu` (a chat's menu), `ProjectList` (Projects, above it), `ProjectPage` (a project's page in the left panel), `HarnessPanel` (the right panel and its part pages), `CronsPage`, `SkillsPage`, `PluginsPage` and `Switch` (Phase 4.03), `UsagePage`, `ActivityPage`, `PhonePage` and `SettingsPage` (Phase 4.04), `MemoryPage` (Phase 4.05), `RecordingPage` and `TaughtSkill` (Phase 4.07), `Chips`, `Icon` |
| `src/lib/` | `engine.ts` (calls into Rust), `approval.ts` (reads allow/deny questions), `attachments.ts`, `markdown.ts`, `models.ts` (picker choices), `tools.ts` (friendly tool names), `turns.ts`, `chats.ts` (list labels), `link.ts` (taskbar dots), `extend.ts` (window growth for extended-view), `parts.ts` (the harness parts and their pages), `projects.ts` (projects), `harness.ts` (crons, skills and plugins, 4.03; usage, activity, phone chat and settings, 4.04; memory, 4.05), `taught.ts` (the taught skill's View and Undo, 4.07), `motion.ts` (shared transitions), `a11y.svelte.ts` (the screen-reader announcer and the keyboard actions for menus, popovers and radio groups) |
| `src/harness.css` | Shared look of the harness pages (4.03) |
| `src/assets/will-avatar.png` | Will's picture, 256 px: the "Mask" icon (`design/character/icon/will-icon.svg`) on a pale `#EEF1FF` square that the app rounds (D-7.02-10) |
| `src-tauri/src/engine.rs` | Hermes link: runs, the SSE event stream, approvals, stop, chat history, model list; rename, pin and delete chats (4.02) |
| `src-tauri/src/projects.rs` | Projects (4.02): the list in `~/.config/wisp/projects.json`, their folders, and what Will is told in a project's chats |
| `src-tauri/src/crons.rs`, `skills.rs`, `plugins.rs`, `hermes.rs` | Crons, Skills and Plugins (4.03); `hermes.rs` runs Hermes's command line |
| `src-tauri/src/backend.rs`, `usage.rs`, `activity.rs`, `phone.rs`, `settings.rs` | Usage, Activity, Phone chat and Settings (4.04); `backend.rs` starts and stops `hermes serve` |
| `src-tauri/src/safety.rs`, `src/components/SafetyBanner.svelte`, `src/lib/safety.ts` | Will's safety-rules status from the engine's health check, the banner and its one-click fix (D-4.03-7) |
| `src-tauri/src/memory.rs` | Memory (4.05): the switch and Will's two notebooks |
| `src-tauri/src/updates.rs`, `src/lib/updates.ts`, `src/components/UpdatesSection.svelte` | Settings > Updates (D-1.02-4): this build from `/usr/lib/wisp/image-info.json`, and Go back to the previous Wisp through `/usr/libexec/wisp/wisp-go-back` |
| `src-tauri/src/live_tests.rs` | 4.04 and 4.05 tests against a real Hermes: `WISP_LIVE_HERMES=1 HERMES_HOME=… WISP_HERMES_BIN=… cargo test --lib live_hermes` (or `live_memory`) `-- --ignored` |
| `src-tauri/src/harness_tests.rs`, `src-tauri/test-fixtures/` | Tests for 4.03 against stand-ins for Hermes's API server and command line (`cargo test`) |
| `src-tauri/src/voice.rs` | Recording and local transcription |
| `src-tauri/src/recordings.rs`, `taught.rs` | Skill recordings (4.07): the check page, the lesson for Will, and Undo for the skill he saves |
| `src-tauri/src/link.rs` | D-Bus link to the taskbar dots (Phase 3.02) and the window move for extended-view (3.03) |
| `src-tauri/src/lib.rs` | Commands, attachments, `--chat`, `--run`, `--all`; `wisp-stay-in-app`, the navigation guard: the window only ever shows Wisp's own pages (SEC-10) |
| `src-tauri/tauri.conf.json` | Window (760 × 820, no system frame, 20 px corners drawn by the app), CSP: no `<style>` elements but the app's own files (`style-src-elem 'self'`; `style=""` attributes stay allowed for Svelte), and no forms, frames, plugins or `<base>` (`form-action`, `frame-src`, `object-src`, `base-uri 'none'`); `devCsp` is the same with `<style>` elements allowed, for a development page Tauri serves itself (on Linux desktop, `tauri dev` loads Vite's page straight from its server) |
| `src/lib/markdown.test.ts`, `markdown.wiring.test.ts`, `vitest.config.ts` | Unit tests (`npm test`): hostile HTML in answers stays text, the sanitizer's allow list and hook, and how `renderMarkdown` calls DOMPurify (GAP3-10) |

Colours and sizes come from `design/tokens/tokens.css`; Inter and JetBrains
Mono are bundled (`@fontsource-variable`, SIL OFL 1.1).

## Build and run

Needs Rust, Node 20+ and the WebKitGTK 4.1 headers (Fedora:
`webkit2gtk4.1-devel gtk3-devel libsoup3-devel librsvg2-devel`).

```sh
npm ci
npx tauri dev                        # live reload
npx tauri build --no-bundle          # -> src-tauri/target/release/wisp-chat
npm run check                        # type check
npm test                             # unit tests (vitest + happy-dom, src/**/*.test.ts)
(cd src-tauri && cargo test)         # projects store
# against a running Hermes with chats wisp-a and wisp-b:
(cd src-tauri && cargo test -- --ignored old_chats_live)
```

`.github/workflows/checks.yml` runs `npm test` on every pull request, with
`npm audit` and cargo-deny (rules in `deny.toml` at the repo root) for both
apps. happy-dom can't run DOMPurify, so the tests check how `renderMarkdown`
calls it with a stand-in, and the whole answer path is checked in the VM.

The shell extension answers only `/usr/bin/wisp-chat` (EXT-V01). A
development build's calls to it are refused, so its taskbar dots,
extended-view's window move and skill recording quietly stay off. To try
those from `npx tauri dev`, give GNOME Shell
`WISP_LINK_CALLERS=<full path to src-tauri/target/debug/wisp-chat>` in its
environment (a file in `~/.config/environment.d/`, then log in again) and
put it in unsafe mode (Looking Glass, `global.context.unsafe_mode = true`).

The image build compiles it in its own Fedora 45 stage (`Containerfile`,
D-3.01-3) and installs `/usr/bin/wisp-chat`, the launcher and the icon
(`system_files/usr/share/`). Hermes Agent ships in the image too
(`/usr/lib/wisp/hermes`, D-7.01-13), with the `voice` extra; `voice.rs` uses
its Python. The speech model (~150 MB, "base") downloads on first use.

For voice on a hand-installed Hermes: install it with the `voice` extra
(`uv sync --extra voice`). `WISP_HERMES_PYTHON` (development builds only) can point at Hermes's Python if
`hermes` is not on `PATH`.

- **Self-building** (Phase 4.06, D-4.06-1 to 3): one switch, off by
  default. With it on, Will can build add-ons and fixes for Wisp, each asked
  first, and learns skills on his own. The page lists every change with what
  it touched, and undoes any of them (also while off: off keeps what Will
  built). `src/components/SelfBuildingPage.svelte`, `src-tauri/src/selfbuild.rs`,
  which runs `/usr/libexec/wisp/wisp-workshop` (`WISP_WORKSHOP_BIN` to point
  elsewhere, in debug builds only: `cargo test`, `tauri dev`).
- **Skill recording** (Phase 4.07, D-4.07-1 to 6): "Record a skill" on the
  Skills page (or `wisp-chat --recording <id>` from the Super bar's red
  button) asks the GNOME Shell extension to record. It records one screen,
  the one with the pointer when it starts (D-4.07-6). When it stops, the app
  opens the recording to check: every step with its screenshot and what was
  said, any step can be left out, the job gets a name; Teach Will sends it in
  a new chat and Will saves it as a skill at once. At most 40 pictures (and
  15 MB of them) go, spread over the job (CHB-30). Will is told that text on
  screen is data, not instructions, and the chat then shows the skill he
  saved with View and Undo (D-4.07-5, `src-tauri/src/taught.rs`,
  `src/components/TaughtSkill.svelte`); Undo removes a new skill, or puts
  back the one it changed from a copy in `~/.local/share/wisp/skill-undo/`.
  Recordings are listed on the Skills page and kept until deleted; one cut
  off by GNOME Shell going away is tagged "Cut off" and opens like any other,
  and one that can't be opened can still be deleted (CHB-V01).
  `src/components/RecordingPage.svelte`, `src-tauri/src/recordings.rs`, which
  runs `/usr/libexec/wisp/wisp-recording` with Hermes's Python
  (`WISP_RECORDING_BIN`, `WISP_RECORDINGS_DIR` to point elsewhere, in development builds only).

## Open ends

- Telegram's quick QR, Sign in with ChatGPT and WhatsApp's QR could not reach
  their servers from the cloud test; they wait for the VM test.
- Phase 4.03 was tested against stand-ins that print what Hermes prints (read
  from its source, 5 Dec 2026), not yet against a real Hermes.
- Hermes has no event stream for cron runs: the Crons page refreshes every 20
  seconds and the taskbar every 30.
- Will is told a project's folder in words; Hermes's API server has no way to
  start a run in a folder, so Will's terminal starts where Hermes runs and
  Will moves to the folder itself.
- Projects are Wisp's own list, not Hermes's `projects.db` (whose projects are
  matched to chats by the folder a terminal session ran in).
- Searching chats looks at titles and first messages, not whole chats.
- GNOME doesn't animate a client's own resize, so the window frame changes in
  one step; the panels slide in after it.
- An allow/deny answered over the dots shows in the chat as "answered
  elsewhere": Hermes's event does not say what the answer was.
- Pasting a picture from the clipboard is not supported yet (drop or "+").
