# 00_stack-and-config.md — distro (append-only)

The only home for the stack: base system, build tooling, components and their exact versions. Record exact versions when something is added or upgraded. Past entries are never rewritten; a change is a new dated entry.

## 2026-12-04 — Starting point

| Layer | Choice | Decision |
|---|---|---|
| Base | Fedora (release and variant not chosen) | D-0.00-1 |
| Architecture | x86_64 only | D-0.00-2 |
| Desktop environment | **Not chosen** | open-questions.md |
| Package manager | **Ask the user** (Fedora's default is dnf) | D-0.00-5 |
| Init system | **Ask the user** (Fedora's default is systemd) | D-0.00-5 |
| Image build tooling | **Not chosen** | open-questions.md |
| AI chat bar / agent | **Not chosen** (language, toolkit, model providers all open) | open-questions.md |
| Preinstalled apps | **Each one chosen by the user** | D-0.00-5 |
| Licence | **Not chosen** | D-0.00-4 |

## Machines and tools

| What | Value |
|---|---|
| Development machine | Mac (Apple Silicon), repo at `~/Projects/distro` |
| Test machine | Ubuntu PC (user-OptiPlex-3000), runs the distro in a VM; hypervisor not chosen |
| Repo | github.com/DinovLazar/distro, public, branch `main` |
| Main development tool | Claude Code |

## 2026-12-04 — Desktop chosen

| Layer | Choice | Decision |
|---|---|---|
| Desktop environment | KDE Plasma (version follows the Fedora release, not chosen yet) | D-0.00-8 |

## 2026-12-04 — Build method chosen

| Layer | Choice | Decision |
|---|---|---|
| Base image | Fedora Kinoite 45 (Fedora Atomic, KDE Plasma 6.8); exact image tag pinned when the recipe is written | D-0.00-10 |
| Build method | Containerfile (bootc) from the Universal Blue image template, built by GitHub Actions on x86_64 runners | D-0.00-10 |
| Installer and disk images | bootc image builder, through the template's workflow | D-0.00-10 |
| App installs | Mostly Flatpak; system packages through rpm-ostree (reboot) or the image recipe; Distrobox for a mutable Fedora | D-0.00-10 |
| Updates | Whole-image updates with one-step rollback | D-0.00-10 |

## 2026-12-04 — Build set up (Phase 1.04)

| What | Value |
|---|---|
| Base image | `quay.io/fedora/fedora-kinoite:45` (tag 45 tracks Fedora 45 updates) |
| Output image | `ghcr.io/dinovlazar/distro:latest` |
| Template | ublue-os/image-template, copied 2026-12-04 (Apache-2.0) |
| Disk builder | `quay.io/centos-bootc/bootc-image-builder:latest` via osbuild/bootc-image-builder-action |
| Signing | cosign v3.1.6 key pair made on the Mac; private key in repo secret `SIGNING_SECRET` and git-ignored `cosign.key`; CI installs cosign v3.1.5 |
| CI runners | GitHub-hosted `ubuntu-26.04` (x86_64) |

## 2026-12-04 — Brand fonts chosen

| Layer | Choice | Decision |
|---|---|---|
| UI font | Inter (SIL OFL 1.1); not in the image yet | D-7.02-3 |
| Code and terminal font | JetBrains Mono (SIL OFL 1.1); not in the image yet | D-7.02-3 |

## 2026-12-04 — Desktop changed to GNOME (D-1.01-2)

| Layer | Choice | Decision |
|---|---|---|
| Desktop environment | GNOME, stock (version follows Fedora 45), replaces KDE Plasma | D-1.01-2 |
| Base image | `quay.io/fedora/fedora-silverblue:45`, replaces `quay.io/fedora/fedora-kinoite:45` | D-1.01-2 |
| Test VM | VirtualBox on the Ubuntu PC | user, 2026-12-04 |

## 2026-12-04 — AI app architecture (Phase 2.01)

| Layer | Choice | Decision |
|---|---|---|
| Agent engine | Hermes Agent (Nous Research, MIT, Python); version picked when it is added | D-2.01-2 |
| Chat app (chat-view, extended-view) | Tauri (Rust shell, HTML/CSS/TypeScript UI); version picked when it is added | D-2.01-3 |
| Spotlight, taskbar dots, widget, approval popups | GNOME Shell extension (GJS) | D-2.01-3 |
| AI providers | API keys: Anthropic, OpenAI, Google Gemini, OpenRouter. Sign in with ChatGPT. Local: Ollama and OpenAI-compatible servers. Claude Pro/Max via the official Claude Code program (installed by the user) | D-2.01-1 |
| Agent autonomy | Careful / Balanced / Free, Balanced default | D-2.01-4 |

## 2026-12-05 — Spotlight (Phase 2.02)

| Layer | Choice | Decision |
|---|---|---|
| Spotlight | GNOME Shell extension `wisp-spotlight@dinovlazar.github.io` v0.1 (GJS, ES modules), `shell-version` 51, in `/usr/share/gnome-shell/extensions/`, turned on for every user by `zz0-wisp.gschema.override` | D-2.02-1, D-2.02-2 |
| Engine link | Hermes Agent's local API server (`127.0.0.1:8642`, bearer key, `POST /v1/runs` + SSE `/v1/runs/{id}/events`), read from `~/.hermes/.env`. Prototype tested 2026-12-04 against Hermes main `4173608` (2026.9.24, Python 3.14). Hermes is not in the image yet | D-2.01-2 |
| Top bar | GNOME Shell extension `wisp-topbar@dinovlazar.github.io` v0.1 (stylesheet only), `shell-version` 51, on for every user | D-7.04-1 |
| Tray icons | Fedora package `gnome-shell-extension-appindicator` 66 (`appindicatorsupport@rgcjonas.gmail.com`), on for every user | D-7.04-2 |
| File search | GNOME Files' search provider (localsearch), the overview's own source | D-2.02-2 |

## 2026-12-05 — Allow/deny popups and autonomy levels (Phase 2.05)

| Layer | Choice | Decision |
|---|---|---|
| Popups | `approvals.js` in `wisp-spotlight@dinovlazar.github.io` (v0.3): answers with `POST /v1/runs/{id}/approval` (`{request_id, execution_generation, choice}` on current Hermes, `{choice, request_id}` on older) | D-2.05-1, D-2.05-2 |
| Autonomy levels | Hermes plugin `wisp-autonomy` 0.1.0 (Python, `pre_tool_call` hook returning `{"action": "approve"}`), shipped in `/usr/share/wisp/hermes-plugins/`; level in `~/.config/wisp/autonomy.json` | D-2.05-3 |
| Hermes settings Wisp needs | `approvals.mode: manual`, `approvals.timeout: 3600`, `plugins.enabled: [wisp-autonomy]` in `~/.hermes/config.yaml` | D-2.05-1, D-2.05-3 |
| Tested against | Hermes Agent main `28829d1f` (4 Dec 2026), Python 3.13, with a stand-in model; GNOME Shell 46 headless | — |

## 2026-12-05 — Chat-view (Phase 3.01)

| Layer | Choice | Decision |
|---|---|---|
| Chat app shell | Tauri 2 (crate `tauri` 2.x, CLI 2.13), Rust 2021 edition; plugins dialog 2 and opener 2; `reqwest` 0.12 without TLS (engine is on 127.0.0.1), `tokio` 1 | D-2.01-3 |
| Chat app UI | Svelte 5.56, TypeScript 6.0, Vite 8, `@sveltejs/vite-plugin-svelte` 7; marked 18 + DOMPurify 3 for Markdown; `@fontsource-variable/inter` and `/jetbrains-mono` | D-3.01-1 |
| Chat app in the image | Compiled in a `quay.io/fedora/fedora:45` stage (rust, cargo, nodejs, npm, webkit2gtk4.1-devel, gtk3-devel, libsoup3-devel, librsvg2-devel); image gains `webkit2gtk4.1` | D-3.01-3 |
| Voice messages | `pw-record` (PipeWire) or `arecord`, then Hermes's local faster-whisper (`speech.transcription`, Hermes `voice` extra) | D-3.01-2 |
| Engine link (chat-view) | Hermes API server: `POST /v1/runs` with `session_id`, image parts in `input`, SSE events, `/v1/runs/{id}/approval`, `/stop`, `/api/sessions/{id}` and `/messages`, `/api/model/options` for the model picker (per-request `provider`, `model`, `model_options.reasoning_effort`, D-3.01-5). Tested 2026-12-05 against Hermes main `5578674c` (Python 3.14) with a stand-in model | D-2.01-2 |

## 2026-12-05 — Icon themes (Phase 7.03)

| Layer | Choice | Decision |
|---|---|---|
| Icon themes | `Wisp-Flat` (default) and `Wisp-Facet`, freedesktop icon themes in `/usr/share/icons/`, scalable SVG only, `Inherits=Adwaita,hicolor`; icon cache built in `build.sh` | D-7.03-4, D-7.03-5 |
| Default | `org.gnome.desktop.interface icon-theme='Wisp-Flat'` in `zz0-wisp.gschema.override` | D-7.03-4 |
| Generator | Node + Playwright scripts in `design/icons/src/` (no runtime dependency) | D-7.03-5 |
| Default icon theme (replaces the row above) | Yaru, Fedora package `yaru-icon-theme` 25.10.3-5.fc45 (installed by the 5 Dec 2026 build); `icon-theme='Yaru'`; Wisp-Flat and Wisp-Facet stay as options | D-7.03-6 |

## 2026-12-05 — Preinstalled GNOME extensions (Phase 7.01)

| Layer | Choice | Decision |
|---|---|---|
| Blur | Fedora package `gnome-shell-extension-blur-my-shell` 78 (`blur-my-shell@aunetx`, shell-version 46 to 51), on for every user; only overview, app folders and lock screen blurred by default, set in `zz0-wisp.gschema.override` | D-7.01-1 |
| Tested against | Blur my Shell v78 from source in a headless GNOME Shell 46 (Ubuntu 24.04), with the Wisp spotlight and top bar extensions | — |

## 2026-12-05 — Linked chats (Phase 3.02)

| What | Choice | Decision |
|---|---|---|
| App ↔ shell link | D-Bus `io.github.dinovlazar.Wisp.Chats` exported by the spotlight extension (`Gio.DBusExportedObject`); the app uses `zbus` 5 (already in the dependency tree through the file dialog, now direct) | D-3.02-3 |
| Engine link (linked chats) | `GET /api/sessions?limit&offset` for the chat list, `GET /v1/runs/{id}` for run status, `GET /v1/runs/{id}/events` (replays from the start) to follow a running chat; spotlight runs now pass `session_id`. Tested 2026-12-05 against Hermes main `5578674c` with a stand-in model, inside a headless GNOME Shell 46 | D-3.02-3 |

## 2026-12-05 — Preinstalled apps and Will's engine (Phase 7.01)

| Layer | Choice | Decision |
|---|---|---|
| App source | Flathub (`dl.flathub.org/repo/flathub.flatpakrepo`, fetched at build), unfiltered, priority 10 above Fedora's remote | D-7.01-2, D-7.01-14 |
| How Flatpaks get in | `/usr/share/flatpak/preinstall.d/wisp.preinstall` + `wisp-flatpak-apps.service` (`flatpak preinstall --system`, Flatpak 1.17+; Fedora 44 has 1.18.1) | D-7.01-14 |
| Flathub apps (27) | org.gnome.Calculator, Calendar, clocks, Weather, Maps, Contacts, TextEditor, Loupe, Papers, Snapshot, Showtime, Decibels, Characters, font-viewer, Logs, baobab, Connections, Extensions, SimpleScan, gedit; org.libreoffice.LibreOffice; org.videolan.VLC; com.vscodium.codium; org.gimp.GIMP; com.obsproject.Studio; com.mattjakeman.ExtensionManager; com.github.tchx84.Flatseal | D-7.01-3 to 12 |
| Fedora packages | vim-enhanced, nano, git, gnome-tweaks, fastfetch, btop, gh | D-7.01-11, D-7.01-12 |
| Browser | Firefox RPM from the Silverblue base, unchanged | D-7.01-4 |
| Will's engine | Hermes Agent v0.23.6 (commit a6d60eda), `/usr/lib/wisp/hermes`; its pm-pinned Python 3.14.9, uv 0.13.5, Node 26.12.1, ffmpeg 9.0.1, ripgrep 15.2.0; extras all, anthropic, voice, messaging, documents; ~2.1 GB on disk | D-7.01-13 |
| Engine service | `wisp-engine.service` (systemd user, enabled globally), `hermes gateway`, API server 127.0.0.1:8642 | D-7.01-13 |

## 2026-12-05 — Old chats and projects (Phase 4.02)

| What | Choice | Decision |
|---|---|---|
| Project list | Wisp's own JSON file, `~/.config/wisp/projects.json` (`$XDG_CONFIG_HOME` honoured): name, folder, notes, chat ids. No new dependencies | D-4.02-5 |
| Project folders | `~/Projects/<name>` (`<name> 2` if taken) or a folder the user picks; `WISP_PROJECTS_DIR` overrides it for tests | D-4.02-1, D-6.02-1, D-6.02-3 |
| Engine link (old chats) | `PATCH /api/sessions/{id}` with `title` or `pinned`, `DELETE /api/sessions/{id}`, `GET /api/sessions/{id}` for a project's chats, `pinned` read from the list; project context sent as `instructions` on `POST /v1/runs` | D-4.02-5 |
| Tested against | Hermes Agent main `981d97ed` (5 Dec 2026), Python 3.14, with a stand-in model: rename, pin, delete and the project instructions reaching the model's system prompt | — |

## 2026-12-05 · Phase 4.03 crons, skills and plugins (D-4.03-1 to 6)

| Item | Value | Decision |
|---|---|---|
| Crons | Hermes API server `/api/jobs` (`GET ?include_disabled=true`, `POST` `{name, prompt, schedule, deliver: "local"}`, `POST /{id}/pause`, `/resume`, `/run`, `DELETE /{id}`); a job's runs are the chats `cron_<id>_*` from `GET /api/sessions?source=cron` | D-4.03-1, D-4.03-6 |
| Skills | Read from `$HERMES_HOME/skills/**/SKILL.md` (front matter `name`, `description`; `.bundled_manifest` = built in, `.hub/lock.json` = added, the rest made by Will); on/off via `hermes config get/set skills.disabled`; `hermes skills search <q> --source all --limit 20 --json`, `install <id> --yes [--force]`, `uninstall <name> --yes` | D-4.03-3, D-4.03-6 |
| Plugins | `hermes plugins list --json` (bundled ones hidden except disk-cleanup and security-guidance), `enable <name> --no-allow-tool-override`, `disable`, `search <q> --json`, `install <catalog name or https://github.com/o/r> --enable --yes-deps`, `remove` | D-4.03-4, D-4.03-6 |
| `hermes` binary | `$WISP_HERMES_BIN`, then `$PATH`, `~/.local/bin/hermes`, `~/.hermes/hermes-agent/venv/bin/hermes`, `/usr/bin/hermes`, `/usr/local/bin/hermes`; run with `NO_COLOR=1 TERM=dumb COLUMNS=200`, no stdin | D-4.03-6 |
| Taskbar | Extension `crons.js` polls `GET /api/sessions?source=cron&limit=20` every 30 s; end reasons `cron_complete` (green), `cron_incomplete_no_output` (failed), `cron_suppressed` (no dot); notification text from `GET /api/sessions/{id}/messages`; `MessageTray.Source` + `Notification` `activated` | D-4.03-2 |
| New dependencies | None (Rust, npm and extension) | — |
| Tested against | Stand-ins `apps/wisp-chat/src-tauri/test-fixtures/` that print what Hermes Agent main `47892f63` (5 Dec 2026) prints, read from its source; the cloud container was not allowed to install Hermes this time. Rust `cargo test` 6 pass; svelte-check clean; `crons.js` logic checked in Node | — |

## 2026-12-06 · Apps installed by the installer (D-7.01-15, D-7.01-16)

| What | Value | Decision |
|---|---|---|
| ISO builder | bootc-image-builder `anaconda-iso` (unchanged); it can't carry Flatpaks in the ISO | D-7.01-15 |
| Install-time apps | kickstart `%post --log=/var/log/wisp-install-apps.log` in `disk_config/iso.toml` runs `/usr/libexec/wisp/wisp-flatpak-apps`, then `restorecon -RF /var/lib/flatpak`; failure never stops the install | D-7.01-15 |
| Boot catch-up | `wisp-flatpak-apps.service` runs the same script | D-7.01-14 |
| Preinstall list | 37 Flathub apps in `wisp.preinstall` | D-7.01-16 |
| New Fedora package | `sysprof` | D-7.01-16 |
## 2026-12-05 — Window effects and motion (Phase 7.04)

| Layer | Choice | Decision |
|---|---|---|
| Open and close effect | Burn My Windows v49 (`burn-my-windows@schneegans.github.com`, GPL-3.0-or-later, shell-version 45 to 51), GitHub release zip pinned by sha256 in `build.sh`; effect Glide (250 ms) through `wisp-glide.conf` | D-7.04-3, D-7.04-4, D-7.04-5 |
| Minimise effect | Compiz alike magic lamp effect v25 (`compiz-alike-magic-lamp-effect@hermes83.github.com`, GPL-3.0, shell-version 45 to 51), extensions.gnome.org zip (version_tag 76122) pinned by sha256 | D-7.04-3, D-7.04-5 |
| Title bar buttons | `org.gnome.desktop.wm.preferences button-layout='appmenu:minimize,close'` | D-7.04-3 |
| Effect profile service | `wisp-window-effects.service` (systemd user, enabled globally, before `graphical-session-pre.target`) | D-7.04-5 |
| Wisp motion | GNOME Shell `ease()` / `Clutter.Timeline` in the spotlight extension; Svelte transitions through `apps/wisp-chat/src/lib/motion.ts` | D-7.04-6 |
| Tested against | Wisp extension in a headless GNOME Shell 46 (Ubuntu 24.04) with animations forced on and off; the two effect extensions are not yet tested (wait for the VM) | — |
| Test VM | `distro-gnome`: 3D acceleration on (VMSVGA, 128 MB), 2026-12-06 | — |

## 2026-12-06 · Settings, usage, activity and phone chat (D-4.04-1 to 6)

| What | Value | Decision |
|---|---|---|
| Hermes desktop backend | `hermes serve --host 127.0.0.1 --port 0`, started by the Wisp app on demand, ready line `HERMES_BACKEND_READY port=N`, token in `HERMES_DASHBOARD_SESSION_TOKEN`, sent as header `X-Hermes-Session-Token`; stopped after 10 idle minutes or with the app (PR_SET_PDEATHSIG); one per computer; about 300 MB while running | D-4.04-5 |
| Usage | `GET /api/analytics/usage?days=N` (7, 30 or 90); plan limits from `hermes usage --json` | D-4.04-5 |
| Activity | API server (8642) `GET /api/sessions?limit=30`, then `/api/sessions/{id}/messages` for chats with tool calls | D-4.04-4 |
| Phone chat | `GET/PUT /api/messaging/platforms[/{id}]` (`{enabled, env, clear_env}`); Telegram quick setup `/api/messaging/telegram/onboarding/start`, `/{id}`, `/{id}/apply` (Nous Research setup service); WhatsApp `/api/messaging/whatsapp/onboarding/start` (`mode` bot or self-chat), `/{id}`, `/{id}/apply` (Baileys bridge installed by npm into `~/.hermes/scripts/whatsapp-bridge` the first time) | D-4.04-2, D-4.04-3 |
| Settings | `/api/env` (keys `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GOOGLE_API_KEY`, `OPENROUTER_API_KEY`), `/api/providers/validate`, `/api/providers/oauth` (openai-codex device code; claude-code external), `/api/providers/custom-endpoints`, `/api/model/info`, `/api/model/set`, `/api/config` (`agent.reasoning_effort`), `/api/mcp/servers`, `/api/mcp/catalog`, `/api/mcp/catalog/install`; how careful Will is in `~/.config/wisp/autonomy.json` | D-4.04-6 |
| Gateway restart | Hermes exits the gateway with code 75 after a change; `wisp-engine.service` `Restart=on-failure`, `RestartSec=10`; fallback `systemctl --user restart --no-block wisp-engine.service` | D-4.04-5 |
| New dependency | Rust crate `qrcode` 0.14 (`default-features = false`, `features = ["svg"]`) for the QR codes | D-4.04-2 |
| Tested against | Real Hermes Agent v0.23.6 in the cloud (Python 3.14 venv, stand-in OpenAI model): usage, activity, phone forms, keys, model, effort, local model and MCP all pass (`live_tests.rs`). Telegram quick QR, ChatGPT sign-in and the WhatsApp QR could not reach their servers from the cloud. `cargo test` 19 pass, 2 ignored; svelte-check clean | — |

## 2026-12-06 · Phase 4.05 memory

| What | Value | Decision |
|---|---|---|
| Memory switch | Hermes config `memory.memory_enabled` + `memory.user_profile_enabled` together, through `hermes serve` `GET/PUT /api/config`; `write_approval` stays false; no `memory.provider` | D-4.05-1, D-4.05-3 |
| Default | `wisp-engine-setup` appends `memory: {memory_enabled: false, user_profile_enabled: false}` to `~/.hermes/config.yaml` when it has no `memory:` section (Hermes's own default is true) | D-4.05-4 |
| Notebooks | `~/.hermes/memories/USER.md` (About you, 1,375 chars) and `MEMORY.md` (Will's notes, 2,200 chars); entries joined by `\n§\n`; lock `<file>.lock` (flock, 0600); atomic temp-and-rename; Hermes reads them once at the start of each chat | D-4.05-4 |
| Old chats | Hermes `session_search` untouched, always available | D-4.05-2 |
| Tested against | Real Hermes Agent v0.23.6 (cloud, stand-in model): memory off by default, switch on/off, add, change, forget, Hermes's own `MemoryStore` reads the result, and the running gateway's prompt has the notes and the `memory` tool only when on, with no restart (`live_tests.rs` `live_memory`). `cargo test` 23 pass, 3 ignored; svelte-check clean | — |

## 2026-12-06 · Phase 4.06 self-building

| What | Value | Decision |
|---|---|---|
| Switch | `~/.config/wisp/self-building.json` (`{"on": true}`; missing = off), written by `wisp-workshop on/off` | D-4.06-1, D-4.06-3 |
| Learning loop | Hermes config `skills.creation_nudge_interval` (10 on, 0 off; Hermes's code default is 10) and `curator.enabled`, through `hermes serve` `PUT /api/config`; `wisp-engine-setup` writes 0 / false when the config doesn't say (`hermes config set` when a `skills:` section exists) | D-4.06-1, D-4.06-3 |
| Workshop | `~/.local/share/wisp/workshop` (git, commits by "Will", trailer `Wisp-Why:`, undo commits `Wisp-Undoes:`), live copy `~/.local/share/wisp/workshop-live` (git archive of HEAD), record `~/.local/state/wisp/workshop.json` | D-4.06-3 |
| Links | extensions/ → `~/.local/share/gnome-shell/extensions` + `org.gnome.shell enabled-extensions`; apps/ → `~/.local/share/applications`; bin/ → `~/.local/bin`; services/ → `~/.config/systemd/user` (+ `enable --now` with [Install]); autostart/ → `~/.config/autostart`; will-tools/ → `~/.hermes/plugins` (+ `hermes plugins enable`); settings.ini → `gsettings set` | D-4.06-3 |
| Hermes plugin | `wisp-self-building` 0.1.0: tools `wisp_build_apply`, `wisp_build_undo`, `wisp_build_list` (toolset `wisp-self-building`, deferred behind Hermes's `tool_search`), hook `pre_llm_call`; enabled in `plugins.enabled` | D-4.06-3 |
| Approvals | wisp-autonomy category `build` (always asks, Deny / Allow once); popup note in `approvals.js` and `approval.ts` | D-4.06-3 |
| Tested against | Real Hermes Agent v0.23.6 (cloud, stand-in model): setup on a new and an older config, the plugin loads and its tools reach the model through `tool_search`, the on/off note per chat, and a `wisp_build_apply` call through Hermes's `tool_call` bridge raises the "Change Wisp" approval with the file list. `wisp-workshop` tested with stand-ins for gsettings, systemctl and hermes (`tests/test_wisp_self_building.py`); `python3 -m unittest` 25 pass; `cargo test selfbuild` passes; svelte-check clean | — |

## 2026-12-06 · Phase 4.07 skill recording

| What | Value | Decision |
|---|---|---|
| Recordings | `~/.local/share/wisp/recordings/<id>/` (`rec-YYYYMMDD-HHMMSS-xxxx`): `recording.json` (version 1, written by the extension), `shots/NNNN.png` (`Shell.Screenshot`, at most 150), `voice-N.wav` (16 kHz mono s16), `thumbs/` (480 px JPEG), `teach/step-NNN.jpg` (1280 px JPEG, red ring), `said.json`, `wisp.json` (name, left-out steps, taught) | D-4.07-3, D-4.07-4 |
| Capture | Pointer buttons polled every 20 ms (`global.get_pointer()`); text from `Main.inputMethod` (`surrounding-text-set`, `_currentFocus` of type `MetaWaylandTextInputFocus`, `_purpose` 8 = password, 9 = PIN); shell keys from `Clutter.Event.add_filter`; new windows from `window-created` + `shown`; at most 400 steps, 30 minutes | D-4.07-1, D-4.07-4 |
| Microphone | `pw-record --rate 16000 --channels 1 --format s16`, else `arecord`; stopped with SIGINT | D-4.07-1 |
| D-Bus | `io.github.dinovlazar.Wisp.Chats`: `StartRecording(u pid) -> s id`, `RecordingState() -> s json`, `StopRecording() -> b`; app flag `wisp-chat --recording <id>` | D-4.07-4 |
| Helper | `/usr/libexec/wisp/wisp-recording thumbs|transcribe|teach`, run with Hermes's Python (`PYTHONPATH=/usr/lib/wisp/hermes`); Pillow 13 (Hermes core dependency); speech via `speech.transcription.transcriber.transcribe_audio`, local or local_command only | D-4.07-4 |
| Tested against | Extension in a headless GNOME Shell 46 (Ubuntu 24.04) with gedit: clicks, double clicks, typing, a prefilled box, a dialog window, overview typing and keys, pause, discard, the start countdown, screenshots, a stand-in microphone. Helper unit tests (stand-in speech-to-text: Hugging Face is blocked in the cloud, so the real model was not tried). App screens in a browser with the Tauri side mocked. Not tried: a real Hermes learning a skill from a recording | — |

## 2026-12-06 · Phase 5.01 app store design (no code yet)

| What | Value | Decision |
|---|---|---|
| Where | `apps/wisp-store/` in this repo; its own public repo at the Flathub release | D-5.01-1 |
| Toolkit | Tauri 2 + Svelte 5 + TypeScript (plain Vite), like `apps/wisp-chat/` | D-5.01-2 |
| App sources | Flathub web API (search, categories, details, free-licence mark) + Flatpak for installs; the distro's AppStream data + PackageKit (dnf5 backend on Fedora 44+, apt on Debian/Ubuntu); rpm-ostree D-Bus (`org.projectatomic.rpmostree1`) on image-based Fedora. Matched by AppStream id; Flathub first | D-5.01-3, D-5.01-4, D-5.01-6 |
| Skills | Official skills hub and community hubs, safety-scanned, as on the Skills page (Hermes on Wisp; skill folder download elsewhere) | D-5.01-7 |
| Add-ons | extensions.gnome.org (GNOME Shell's `org.gnome.Shell.Extensions` D-Bus service installs) and Hermes's plugin catalog (Wisp only) | D-5.01-8 |
| Send to agent | Wisp: background chat over the Wisp D-Bus link (D-3.02-3). Elsewhere: copies "install and download [app name]" | D-5.01-5 |

## 2026-12-06 · Phase 5.02 Wisp Store built

| What | Value | Decision |
|---|---|---|
| App | `apps/wisp-store/`, program `wisp-store`, id `io.github.dinovlazar.WispStore`, launcher "Wisp Store"; built in its own Containerfile stage like `wisp-chat` | D-5.02-4, D-5.02-6 |
| Frontend | Svelte 5 + TypeScript + Vite 8 (same versions as `apps/wisp-chat/`), DOMPurify, marked | D-5.01-2 |
| Rust crates | tauri 2, tauri-plugin-dialog / opener / clipboard-manager 2, reqwest 0.12 (rustls, gzip), zbus 5 (p2p), quick-xml 0.37, flate2, serde_yaml_ng 0.10, tokio | — |
| Flathub | API v2 at `https://flathub.org/api/v2` (`/collection/popular|trending|recently-added`, `/collection/category/<id>`, `POST /search` with `is_free_license`, `/appstream/<id>`, `/summary/<id>`); installs with the `flatpak` command (system install, else user) | D-5.01-6 |
| Distro packages | AppStream catalogs in `/usr/share/swcatalog`, `/var/cache/swcatalog`, `/var/lib/swcatalog` and the older `app-info` folders (XML and DEP-11 YAML); PackageKit 1.x D-Bus (`org.freedesktop.PackageKit`); on image-based Fedora rpm-ostree D-Bus (`org.projectatomic.rpmostree1`, `UpdateDeployment` with install-packages / uninstall-packages, no reboot) | D-5.01-6 |
| Skills | Hermes skills index `https://hermes-agent.nousresearch.com/docs/api/skills-index.json` (Hermes's own cache first); with Hermes `hermes skills install|uninstall|check|update`; without, files from GitHub (official and trusted only) | D-5.02-5 |
| Add-ons | extensions.gnome.org `/extension-query/` and `/extension-info/`; installs through `org.gnome.Shell.Extensions` (`InstallRemoteExtension`); Will's plugins through `hermes plugins search|install|remove|update` | D-5.01-8 |
| Send to agent | Wisp: new `Ask(s prompt) -> b` method on `io.github.dinovlazar.Wisp.Chats` (extension `link.js`), which starts a background chat with a dot. Elsewhere: clipboard | D-5.01-5 |
| Icons | The desktop's icon theme (`gsettings get org.gnome.desktop.interface icon-theme`, Yaru on Wisp) where it has the app, from `~/.local/share/icons` and `/usr/share/icons` (scalable, then 256x256@2x and down); else Flathub's, Flatpak's or AppStream's own icon | D-5.02-7 |
| Test overrides | `WISP_STORE_ICON_THEME`, `WISP_STORE_ICON_DIR`, `WISP_STORE_FLATHUB_API`, `WISP_STORE_EGO`, `WISP_STORE_SKILLS_INDEX`, `WISP_STORE_APPSTREAM_DIR`, `WISP_STORE_ON_WISP` | — |
| Tested against | 22 Rust unit tests on saved Flathub, AppStream (Fedora XML, Debian YAML) and skills data; screens in a browser with the Tauri side mocked. Flathub, extensions.gnome.org and the skills index are blocked from the cloud, so nothing was installed for real yet | — |

## 2026-12-06 · Phase 5.03 Wisp Store as the default store

| What | Detail | Decision |
|---|---|---|
| Default apps | `/etc/xdg/gnome-mimeapps.list` (comes before Fedora's `/usr/share/applications/gnome-mimeapps.list`): `x-scheme-handler/appstream`, `x-scheme-handler/flatpak+https`, `application/vnd.flatpak.ref` → `io.github.dinovlazar.WispStore.desktop`; the launcher has `Exec=wisp-store %U` and those `MimeType`s; `build.sh` runs `update-desktop-database` | D-5.03-2 |
| One window | `tauri-plugin-single-instance` 2.5.5 (D-Bus on Linux): a second `wisp-store` run hands its links to the open window (event `open-links`) | D-5.03-2 |
| Hand-off | `gnome-software --details=<id>` or `--local-filename=<file>` for what the store doesn't offer; GNOME Software keeps `.flatpakrepo`, `.flatpak`, `.rpm` and firmware files | D-5.03-1 |
| Flathub lookup | `GET /api/v2/appstream/<id>`: 404 = not on Flathub, `is_free_license` = open source or not | D-5.03-2 |
| Tested against | 5 new Rust unit tests (link parsing, `.flatpakref` reading, Flathub check); the debug build run under Xvfb with a mock Flathub API: an `appstream://` link and a Flathub `.flatpakref` open GIMP's page, a second run goes to the open window, a non-free app, another source's `.flatpakref` and an unknown id open the hand-off page, and its button runs `gnome-software --local-filename=…`. `gio open` checked against a copy of the defaults file. Not yet in the VM | — |
| Icons (D-5.03-3) | `flathub::app_icon(id)`: icon theme, then the installed Flatpak's exported icon, then Flathub's `/appstream/<id>` `icon`, cached per run. Plugins: the catalog's `icon` / `icon_url` / `logo` when https, else the theme's icon for the plugin name, else `PLUGIN_APPS` in `addons.rs` (whole-word match) → `app_icon`. Tested under Xvfb with Yaru, a fake `hermes` and a mock Flathub giving Wisp-Flat SVGs as stand-in icons | D-5.03-3 |

## 2026-12-06 · Phase 2.06 Will's hands (desktop, browser, web search)

| What | Detail | Decision |
|---|---|---|
| Web search | Hermes's `web_search` / `web_extract` with no key: round-robin over the free tiers of Exa, Parallel, Firecrawl and Keenable (`web.keyless_fallback`, on by default). Keys in `~/.hermes/.env`: `TAVILY_API_KEY`, `PERPLEXITY_API_KEY`, `EXA_API_KEY`, `FIRECRAWL_API_KEY`, `BRAVE_SEARCH_API_KEY` (Hermes picks the first set in that order); Settings > Web search saves them through `hermes serve`'s `/api/env` | D-2.06-1 |
| Browser | Hermes's `browser_exec` (browser-harness over CDP) with pm's `chromium` 1254+158.0.8127.88 (Chrome for Testing), installed by `hermes-build.sh` into `/usr/lib/wisp/hermes/tools`, path in `/etc/hermes/chromium-executable-path`; headless, throwaway profile per chat; `BH_UPDATE_CHECK=0` | D-2.06-2 |
| Desktop | Wisp extension `desktop.js`: D-Bus `io.github.dinovlazar.Wisp.Desktop` at `/io/github/dinovlazar/Wisp/Desktop` on `org.gnome.Shell`; `Shell.Screenshot`, `Clutter` virtual pointer and keyboard, `Main.inputMethod.commit` for text in app text boxes. Hermes plugin `wisp-desktop` calls it with `busctl --user --json=short` and scales screenshots with Pillow to at most 1280 px | D-2.06-3 |
| Reading windows | Hermes `computer_use` with pm's `cua-driver` 0.52.0 (cua-driver-rs) and the `computer-use` extra (mcp 2.3.0); `computer_use.native_wayland: true`, `no_overlay: true`; cua's GNOME helper `winrects@cua` not installed (refused on GNOME 50+ by its makers) | D-2.06-3 |
| Engine environment | `wisp-engine.service`: `XDG_SESSION_TYPE=wayland`, `WAYLAND_DISPLAY=wayland-0`, `BH_UPDATE_CHECK=0`; `command_allowlist` gets `cua:{click,double_click,right_click,middle_click,drag,scroll,type,key,set_value,focus_app}:background` once (marker `~/.local/state/wisp/computer-use-rules`) | D-2.06-4 |
| Tested against | Headless GNOME Shell 46 (Ubuntu) with GNOME Text Editor and zenity: screenshots, window list, focus, click, typing with accents and ✓, line breaks, keys, Stop, password box refused, other callers refused; a real Hermes v0.23.6 with a stand-in model running a whole chat through `tool_call`; cua-driver reading GNOME Text Editor's buttons and text; `browser_exec` filling and clicking a local page with a local Chromium; Settings screens in a browser with the Tauri side mocked; `cargo check`, `svelte-check`, 54 Python tests (6 new for the plugin, 1 for the rules). Not tested: GNOME 51, the free search services and the Chromium download (blocked from the cloud) | — |


## 2026-12-06 · Audit batch A (D-0.00-12)

No new packages, crates or npm modules. What changed in the image's config, the apps' permissions and the files Wisp keeps at runtime:

| What | Value | Decision |
|---|---|---|
| Default language and keyboard | `/etc/locale.conf` `LANG=en_US.UTF-8`, `/etc/vconsole.conf` `KEYMAP=us` (from `system_files/etc/`; bootc's `/etc` merge keeps the installer's or the user's own); the ISO enables `org.fedoraproject.Anaconda.Modules.Localization` (`disk_config/iso.toml`); `build.sh` stops the build if `locale -a` has no en_US.UTF-8. No `glibc-langpack-en` | D-1.04-3 |
| User units | `ConditionUser=!@system` on `wisp-engine.service`, `wisp-window-effects.service`, `wisp-agent-folder.path` and `wisp-agent-folder.service`; `ExecCondition=/usr/bin/test %U -ge 1000 -a %U -lt 60000` on the three services (skips GDM's greeter and setup users); `wisp-engine.service` `StartLimitIntervalSec=10min`, `StartLimitBurst=20`; the app runs `systemctl --user reset-failed wisp-engine.service` before each restart | BLD-16 (no decision; technical) |
| Engine port | Unchanged: every account's engine listens on `127.0.0.1:8642`, so only one signed-in account at a time has a working Will. A port per account is waiting for the user | — |
| Link permission | `opener:allow-open-url` with `allow` `http://*`, `https://*`, `mailto:*` in `apps/wisp-chat` and `apps/wisp-store` `src-tauri/capabilities/default.json` | D-3.01-7 |
| Shared settings backend | `$XDG_RUNTIME_DIR/wisp/` (0700): `settings-backend.json` (0600, `{pid, port, token}`, written as `settings-backend.json.<pid>.tmp`, then renamed) and `settings-backend.lock` (flock); a window borrows only after an authenticated `GET /api/config` (3 s); off without `XDG_RUNTIME_DIR` or with `HERMES_HOME` set | D-4.04-7 |
| Engine restarts from the app | Before restarting `wisp-engine.service` the app asks the shell's dots (D-Bus `States`) and the engine's `GET /health/detailed` (`active_agents`); while Will is busy the window looks again every 15 s for up to 4 hours, then restarts once. Phone changes return a note instead of an error while they wait | CHB-07 (within D-4.04-5) |
| Projects file | `~/.config/wisp/projects.json.lock` (flock, 0600, no symlinks); saves write `projects.json.<pid>.tmp`, fsync, rename; a file that can't be read is left alone and copied once to `projects.json.broken-<unix seconds>`; the project commands run off the window's main thread | CHB-05 |
| Skills switch | `skills.disabled` read and written under one lock; `hermes config get` saying "Config key not set" counts as empty, any other failure is an error | CHB-06 |
| Memory and Self-building tags | New app command `memory_on` (`hermes config get memory --json`, never starts `hermes serve`); the harness panel reads it and `self_building` when it opens, the browser storage is only a cache | GAP1-11 |
| Shell extension | `"session-modes": ["user", "unlock-dialog"]` in `metadata.json` (stays on through a screen lock, hides itself while locked; `desktop.js` refuses Will's calls while locked); `St.BoxLayout` built with `orientation: Clutter.Orientation.VERTICAL` (GNOME Shell 51 has no `vertical` property); run event streams reconnect up to 3 times (after 1, 2, 4 s) with `Last-Event-ID`; one-off engine requests time out after 15 s; cron runs that fall off the newest page are looked up with `GET /api/sessions/{id}`; the allow/deny command box is at most 240 px tall and scrolls | EXT-02, EXT-11, EXT-04, EXT-17 |
| Test bed | The headless GNOME Shell 46 bed used since Phase 2.02 can no longer build the extension (`St.BoxLayout:orientation` arrived in GNOME 48); GNOME 51 is tested in the VM only. The batch's JS behaviour harnesses (stubbed GNOME modules, run with node) stayed out of the repo | — |
| Tested against | On the Mac, 2026-12-06: `python3 -m unittest discover -s tests` 47 tests, 1 known macOS-only failure (`/var` vs `/private/var`), 1 skipped; `svelte-check` 0 errors and `vite build` OK for both apps; `node --check` on all 9 extension modules; `bash -n build_files/build.sh`; JSON and TOML parse. Rust not compiled here (CI compiles it; nothing runs `cargo test` yet). Nothing in the VM yet | — |
| Hermes build stage (fixes the image build, broken on main since Phase 2.06) | The `hermes` stage in `Containerfile` also installs `libX11 libXi libXtst libXext libwayland-client libxkbcommon`, only so Hermes's package manager can run `cua-driver --version` when it stages it (CI failed with `libX11.so.6: cannot open shared object file`). Nothing from that stage but `/usr/lib/wisp/hermes` reaches the image; `build.sh` now fails the build if `cua-driver` misses a library in the image, as it does for Chromium | D-2.06-3 |

## 2026-12-06 · Audit batch B: Will's safety rules and approvals

| What | Value | Decision |
|---|---|---|
| Approval key | `/run/user/<uid>/wisp/approval.key`: 64 hex characters, mode 0600 in a 0700 folder, written new at every engine start by `wisp-engine-setup` (temp file, then rename). Sent as header `X-Wisp-Approval` on `POST /v1/runs/{id}/approval` by `engine.js` and the Wisp app's `engine.rs`, read fresh for each answer. The path is built from the uid, never `$XDG_RUNTIME_DIR` | D-2.05-5 |
| Approval guard | `wisp-autonomy/guard.py` replaces Hermes v0.23.6's `gateway.platforms.api_server_runs._handle_run_approval`; no key file, no header or a wrong key gets 403 `{"error": {"code": "wisp_approval_key", "type": "forbidden", …}}`. Covers the HTTP route only, not answers given inside Hermes (control socket `approval.respond`, phone, CLI, TUI) | D-2.05-5 |
| Always-ask rule keys | `wisp-always:<category>:<12 hex>`, new for each question; entries starting `plugin_rule:wisp-always` are removed from `command_allowlist` in `~/.hermes/config.yaml` whenever the plugin loads. New always-ask kind `unknown` ("Run a step Wisp could not check") | D-2.05-5 |
| Health check | `/usr/libexec/wisp/wisp-engine-check` (Python 3), `ExecStartPost=-` in `wisp-engine.service`, `TimeoutStartSec=150`; waits up to 90 s for the marker `/run/user/<uid>/wisp/autonomy-loaded.json` (written by the plugin only in the `hermes gateway` process, pid checked against `$MAINPID`), probing `/health` on the API server; writes `/run/user/<uid>/wisp/engine-status.json` (0600): `{version: 1, checked_at, engine_pid, safety: on/off/unknown, problems: [autonomy-off, approvals-not-manual, approval-guard-off], approvals_mode, approval_guard}`. Never fails the engine | D-4.03-7 |
| Safety warning | Extension `extension.js` watches `engine-status.json` (`Gio.FileMonitor`, 60 s poll if that fails); `widget.js` first row. App: `safety.rs` (`safety_status`, `fix_safety_rules`: `hermes plugins enable wisp-autonomy`, `hermes config set approvals.mode manual`, engine restart), `SafetyBanner.svelte` checks every 15 s and on focus | D-4.03-7 |
| Setup for older configs | `wisp-engine-setup` runs `hermes plugins enable wisp-autonomy --no-allow-tool-override` until `config.yaml` names it, then sets the marker `~/.config/wisp/.autonomy-enabled`; logs a warning when `approvals.mode` isn't manual | D-4.03-7 |
| Free folders | Built in: `~/Projects`, `~/Will` (`BUILTIN_FREE_FOLDERS` in `policy.py`), plus `free_folders` in `~/.config/wisp/autonomy.json`, plus the workshop while self-building is on; Will's own files in `~/Will` stay always-ask | D-2.05-7 |
| Autonomy settings file | Always `$HOME/.config/wisp/autonomy.json` for the plugin and the app (`XDG_CONFIG_HOME` no longer moves it); unreadable or broken JSON = Balanced, JSON that isn't an object = Careful; the app sets a broken file aside as `autonomy.json.broken` | D-2.05-3 |
| Removed overrides | No longer read: `WISP_AUTONOMY_SETTINGS`, `WISP_SELF_BUILDING_SWITCH`, `WISP_WORKSHOP_BIN` (plugins), `WISP_WORKSHOP`, `WISP_SYSTEM_EXTENSIONS` (`wisp-workshop`), `WISP_AGENT_FOLDER` (agent-folder plugin and helper). `WISP_HERMES_BIN` (Wisp app and Wisp Store), `WISP_WORKSHOP_BIN` (Wisp app) and `WISP_STORE_EGO` now work in debug builds only | — |
| Workshop | `wisp-workshop draft [--json]` writes `~/.local/state/wisp/asked-tree.json` (single use; apply commits only that tree); lock `~/.local/state/wisp/workshop.lock` (flock, 30 s, a draft 15 s); git run with `GIT_CONFIG_GLOBAL=/dev/null`, `GIT_CONFIG_NOSYSTEM=1`, `core.hooksPath=/dev/null`, `core.fsmonitor=false`; commits by `commit-tree` + `update-ref`. The autonomy plugin asks for the draft with a 25 s timeout | D-4.06-3 |
| Arming delay | 700 ms in `approvals.js` (`ARM_MS`) and `ApprovalCard.svelte` | D-2.05-6 |
| CI | `.github/workflows/build.yml` step "Run the Python tests" (`python3 -m unittest discover -s tests`), before the image build; 138 tests | — |
| New dependencies | None (no packages, crates or npm modules) | — |
| Tested against | Unit tests with stand-ins for Hermes, aiohttp and GNOME, on macOS (also with `TMPDIR` under `/tmp`, as on the CI runner); the hook, approval route, `computer_use` actions and terminal working folder checked by reading the Hermes v0.23.6 source; extension changes with a mock GNOME harness and `node --check`. Rust not compiled yet (CI); nothing tried in the VM | — |
| Desktop tool (Phase 2.06, after the rebase) | `policy.py` `_desktop()`: `screenshot`, `windows`, `wait` free; pointer actions Careful-only (scope `desktop`); `type` and `key` ask on Balanced (scopes `desktop-type`, `desktop-key`), typed commands checked; `desktop.js` refuses clicks and keys while `extension.questionWaiting()` (any queued question) | D-2.05-4, D-2.05-5 |

## 2026-12-06 · Audit batch C: recorder privacy, several screens and display scaling

No packages, crates or npm modules added.

| What | Value | Decision |
|---|---|---|
| D-Bus `Extend` | Now `Extend(u pid, b on, i side, i width) -> b` (was `Extend(u pid, b on, i side)`): `width` is the app's `window.innerWidth` in CSS px. `link.js` scales the panel width (and the 420 px floor when shrinking) by frame width / CSS width, snapped to a whole 1 to 4 when within 0.25, else 1. An app and extension of different versions get a D-Bus error and the app resizes itself | D-3.03-3, GAP2-07 |
| App capability | `core:window:allow-set-min-size` in `apps/wisp-chat/src-tauri/capabilities/default.json`: while extended the minimum is min(420 + 2 × 280, work-area width) × 480, back to 420 × 480 before shrinking | GAP2-11 |
| `recording.json` | Still version 1. Each step has `monitor` {x, y, width, height} (the recorded screen) and click `x`/`y` counted from its top-left corner; top-level `screen` is {x, y, width, height} of the recorded screen, `scale` dropped. Hidden `type` steps from a GNOME box that isn't a password box carry `"password": false` (missing = a password box). GNOME's modal dialogs are the place `{"app": "GNOME", "window": "System dialog"}`. `recordings.rs` and `wisp-recording` fall back to `screen` for older files | D-4.07-6, EXT-01 |
| Recorder capture | `Shell.Screenshot.screenshot_area()` of the recorded monitor only, into memory, then written with `replace_contents_bytes_async`; none while a `ModalDialog` is on `Main.modalActorFocusStack`; GNOME key focus written down only for the Wisp Super bar (`St.Entry` style class `wisp-entry`) and the overview search. 20 ms `PRIORITY_HIGH` pointer poll kept, removed while paused | D-4.07-4, D-4.07-6, EXT-01, PERF-17 |
| Recording files | `rec-*` folder set to 0700 (`unix::mode`, no symlink follow); shots `FileCreateFlags.PRIVATE`, `recording.json` `PRIVATE` + `REPLACE_DESTINATION` (0600). Throw away runs `rm -rf -- <folder>` through `Gio.Subprocess`, only for a `rec-*` folder directly inside `~/Will/Recordings` | SEC-23, PERF-17 |
| Recording notes | `wisp.json`: one process lock, strict reads for every change, written to `wisp.json.<pid>.<n>.tmp`, `sync_all`, rename | CHB-04 |
| Teach Will | At most 40 pictures and 15 MB, spread evenly (first and last kept). Skill names transliterated (accented Latin, Cyrillic, Greek), fallback `recorded-job-<last 6 of the id>`, `-2`, `-3` when taken; a re-taught recording reuses its name | CHB-30, CHB-11 |
| Skill Undo store | `~/.local/share/wisp/skill-undo/<ms>-<n>/` (`$XDG_DATA_HOME` respected; store and slots 0700): `undo.json` {skill, chat, at, existed, dir, undone} and a plain copy of the skill in `before/` (links left out); newest 50 kept. App commands `prepare_skill_undo`, `bind_skill_undo`, `taught_skill`, `undo_taught_skill`, `open_taught_skill` (`taught.rs`); `skills.rs`'s `skills_dir`, `front_matter`, `find_skill_files` now `pub(crate)` | D-4.07-5 |
| Live recording | The app reads the extension's `RecordingState` to tell the live recording from one cut off by a shell crash; deleting the live one is refused | CHB-V01, CHB-28 |
| Voice messages | `pw-record`/`arecord` spawned with `prctl(PR_SET_PDEATHSIG, SIGINT)` and a `getppid()` check; `voice::stop_now()` on `tauri::RunEvent::Exit`; transcription limit 600 s with a Cancel (tokio `Notify`), transcriber `kill_on_drop`; recording folder `$XDG_RUNTIME_DIR/wisp-chat`, else `$TMPDIR/wisp-chat-<uid>`, 0700, own and not a link | CHB-02, CHB-19 |
| Tested against | macOS only: `python3 -m unittest` 51 tests (1 known macOS-only failure, 1 skipped); svelte-check 0 errors (201 files); vite build; `node --check` on the five changed extension modules; Node harnesses with stand-in GNOME modules for the recorder, popup placement, record row and `link.js` (scratch, not in the repo); APIs checked against GNOME Shell 51.2 and mutter source. Rust not compiled here (the PR's image build compiles it; its unit tests are not run in CI). Not yet in GNOME 51 or the VM | — |

## 2026-12-07 · Audit batch D: untrusted content and app security

Nothing new in the image. Two dev-only npm packages for tests (D-0.00-14) and a new CI workflow; no new crates (the store's `quick-xml` version changed, to one already in its lock) and no other npm modules.

| What | Value | Decision |
|---|---|---|
| Dev-only test tools | `apps/wisp-chat` devDependencies `vitest` 5.1.2 and `happy-dom` 21.0.4 (exact versions, in `package-lock.json`); `npm test` = `vitest run`; `vitest.config.ts`: environment happy-dom, `src/**/*.test.ts`. happy-dom 21 can't run DOMPurify (its NodeIterator stops after a node is removed), so the two end-to-end sanitizer tests skip there with a warning | D-0.00-14 |
| CI workflow | New `.github/workflows/checks.yml` (`build.yml` unchanged): on pull_request, push to main, weekly (`17 5 * * 1`) and workflow_dispatch; `permissions: contents: read`; `ubuntu-26.04`; Node 24. Jobs: `chat-tests` (`npm ci --ignore-scripts`, `npm test -- --reporter=verbose`), `npm-audit` for wisp-chat and wisp-store (`npm audit --omit=dev --audit-level=high`, reads the lockfile only), `cargo-deny` for both (`advisories licenses bans sources` on `apps/<app>/src-tauri/Cargo.toml`; `check` takes no `--config`, a top-level option that would go before `check`; without it cargo-deny finds the root `deny.toml` itself, looking up from the manifest's folder). Actions pinned by commit: `actions/checkout` v7 (`3d3c42e5`), `actions/setup-node` v7.2.0 (`8fccf151`), `EmbarkStudios/cargo-deny-action` v2.1.5 (`bb119f76`; cargo-deny 0.22.2 on Rust 1.85.0; add `rust-version: stable` if a crate needs a newer Cargo). No `cargo test` job | D-0.00-14, GAP3-07, GAP3-10 |
| `deny.toml` (repo root) | cargo-deny 0.22 format: target `x86_64-unknown-linux-gnu`; `unmaintained = "workspace"` (Tauri's GTK 3 crates are reported, only direct dependencies fail); licences allowed: MIT, MIT-0, Apache-2.0 (also WITH LLVM-exception), BSD-2-Clause, BSD-3-Clause, ISC, Zlib, 0BSD, BSL-1.0, Unicode-3.0, Unicode-DFS-2016, MPL-2.0, CC0-1.0, Unlicense, CDLA-Permissive-2.0, confidence 0.8, the two app crates skipped (`[licenses.private] ignore`); duplicate versions warn; crates.io only, unknown registries and git sources denied. The list is the crates' licences, not Wisp's | D-0.00-14 |
| Answer rendering | `apps/wisp-chat/src/lib/markdown.ts`: a private `Marked` (gfm) whose `html` renderer escapes all raw HTML (a bare `<br>` stays); images become links (http/https) or their description; in code, U+061C, U+200E/F, U+202A to 202E and U+2066 to 2069 show as `⟨U+XXXX⟩`. DOMPurify 3.5.1 on its own instance (`DOMPurify(window)`) with `PURIFY`: tags p, br, hr, a, em, strong, del, s, code, pre, blockquote, ul, ol, li, h1 to h6, table, thead, tbody, tr, th, td, input; attributes href, align, start, type, checked, disabled; no data or aria attributes, no unknown protocols; hook `afterSanitizeAttributes` (`keepSafeAttributes`): an input is only a disabled checkbox, a link keeps an `http(s)` or `mailto` href, with title = `new URL(href).href` | CHF-01, SEC-10 |
| Chat app CSP | `default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; style-src-elem 'self'; style-src-attr 'unsafe-inline'; font-src 'self' data:; connect-src ipc: http://ipc.localhost; object-src 'none'; frame-src 'none'; base-uri 'none'; form-action 'none'`; new `devCsp`, the same with `style-src-elem 'self' 'unsafe-inline'` (applies only where Tauri serves the dev page itself) | CHF-01, SEC-10 |
| Navigation guard | Tauri plugin `wisp-stay-in-app` in `lib.rs` (`on_navigation`): only `tauri://localhost`, and in debug builds `http://localhost:1420` and `http://127.0.0.1:1420`; anything else does nothing | SEC-10 |
| Who may call the extension | `io.github.dinovlazar.Wisp.Chats` (`link.js`), signatures unchanged: every method handled as `<Name>Async(params, invocation)`; the caller's pid from `org.freedesktop.DBus.GetConnectionUnixProcessID`, its program from `/proc/<pid>/exe` (" (deleted)" dropped), counted only when `/proc/<pid>/ns/mnt` equals the shell's and `/proc/<pid>/root` is `/` (`callers.js`). `/usr/bin/wisp-chat`: every method but `Ask`; `/usr/bin/wisp-store`: `Ask` only; anything else `org.freedesktop.DBus.Error.AccessDenied` "Only the Wisp app may use this.". Lookups cached per bus name (32); calls answered in order; `Viewing`, `Extend` and `StartRecording` use the caller's pid. `WISP_LINK_CALLERS` (absolute paths, colon-separated, in gnome-shell's environment) only while `global.context.unsafe_mode` is on, each entry logged at enable. `desktop.js` (`Wisp.Desktop`) also needs the engine ancestor in the shell's mounts | EXT-V01, SEC-13 |
| Pictures the app reads | `engine.rs` `image_data_url` (`image_preview`, attachments in `send_message`): the real path; extension png, jpg, jpeg, gif, webp or bmp; opened `O_NOFOLLOW`, `O_NONBLOCK`, regular files only, checked again through `/proc/self/fd/N`; at most 15 MB; type from the first bytes (PNG, JPEG, GIF, WebP, BMP with a known header size); refused under `~/.config/wisp`, `$XDG_RUNTIME_DIR/wisp`, `/run/user/<uid>/wisp` and `~/.hermes`, except `cache/images`, `image_cache`, `cache/documents/native-inputs` and `document_cache/native-inputs` | CHB-13, SEC-20 |
| Ids and names | `engine::check_id`: 1 to 200 bytes of `A–Z a–z 0–9 _ . : @ -`, never `.` or `..`, before any engine URL or body ("That chat can’t be found."); odd ids dropped from lists. MCP server names (`settings.rs` `check_name`): not empty, not starting with `.` | CHB-14, SEC-20 |
| Installs | Plugins by catalog name `^[a-z0-9][a-z0-9._-]{0,63}$`, or the GitHub-link path; skills only by an identifier a hub search returned in this window (up to 500 kept), searches containing `://` or starting `http:`, `https:` or `well-known:` refused, `well-known` and `url` results dropped; MCP apps by a name in `/api/mcp/catalog`, with only that entry's `required_env` keys | CHB-17, D-4.03-3, D-4.03-4 |
| Phone chat | `wisp-engine-setup` adds `GATEWAY_ALLOW_ALL_USERS=false` to `~/.hermes/.env` and a top-level `unauthorized_dm_behavior: ignore` to `config.yaml`, each only when missing (`.env` appends first end an unterminated last line; `export KEY=` and `KEY = v` count as set); an allow-all value already there (`*_ALLOW_ALL_USERS` true, 1 or yes; `*` in `GATEWAY_ALLOWED_USERS`) is kept and logged. `TELEGRAM_`, `WHATSAPP_`, `SIGNAL_`, `DISCORD_` and `SLACK_ALLOWED_USERS` required; `*`, `[`, `]`, `"` and `\` refused; WhatsApp numbers stored as 6 to 15 digits, Signal numbers as `+` and digits. WhatsApp onboarding always sends `reset_session: true`; Forget revokes the app's pairings (`GET /api/pairing`, `POST /api/pairing/revoke`) and for WhatsApp also clears `WHATSAPP_ENABLED`, `WHATSAPP_MODE` and `WHATSAPP_DM_POLICY`; saving WhatsApp's fields sends no on/off. Telegram quick setup's owner id: 1 to 20 digits | D-4.04-8, SEC-15, CHB-27, CHB-17 |
| New dependencies | None in the image; vitest and happy-dom are dev-only (D-0.00-14); no new crates | — |
| Store AppStream parser | `apps/wisp-store/src-tauri` `quick-xml` 0.37 → 0.41 (0.41.0, already in the store's `Cargo.lock` through `wayland-scanner`; the 0.37.5 entry removed): the second cargo-deny run (47751567976) failed on RUSTSEC-2026-0194 (quadratic duplicate-attribute check) and RUSTSEC-2026-0195 (unbounded namespace bindings in `NsReader`), both fixed from 0.41.0. `appstream.rs` gathers a run of text across `Text` and `GeneralRef` events (quick-xml 0.38+ hands entity references over on their own) and handles it when the next tag comes; `&#…;` and XML's five named entities are resolved, any other name kept as written; attributes read with `normalized_value(XmlVersion::Implicit1_0)`. In ec84f17 (compiled in build-only run 47759629745): `allow_dangling_amp = true` (a stray bare `&` stays text instead of an error that ended the whole catalog there) and `tidy_description`, which strips spaces only next to `p`, `ul`, `ol` and `li` (the older blanket `.replace("> ", ">")` ran words together after `</em>` and `</code>`); test `stray_ampersand_and_inline_spaces` | RUSTSEC-2026-0194, RUSTSEC-2026-0195 |
| serde_json | Both apps' `Cargo.lock` 1.0.154 → 1.0.157 (same dependencies, minimum Rust 1.71) for RUSTSEC-2026-0649 and RUSTSEC-2026-0650, found by cargo-deny run 47847705106 after main was merged in | D-0.00-14 |
| Tested against | On the Mac, 2026-12-07: `python3 -m unittest discover -s tests` 161 tests OK (1 skipped); `vitest run` 34 passed, 2 skipped; svelte-check 0 errors (chat 355 files, store 184); `vite build`; `node --check` on `link.js`, `callers.js`, `desktop.js`; `bash -n`, YAML, JSON and TOML parse; the sanitizer and CSP in Chromium with the locked DOMPurify 3.5.1 and marked 18.4.0; Hermes behaviour read in the v0.23.6 source. Rust not compiled here; the app code of both apps compiled with `--locked` and no warnings in build-only run 47753403538 at a3643cb (`build.yml` doesn't run on PRs into the stacked base); the Rust test code is neither compiled nor run (Q35). CI: `checks` run 47753389352 at a3643cb passed all five jobs. Not yet in WebKitGTK, GNOME 51 or the VM | — |

## 2026-12-07 · Audit batch E: accessibility pass

No packages, crates or npm modules added; no Rust source, build script or workflow changed.

| What | Value | Decision |
|---|---|---|
| GSettings schema | New `org.gnome.shell.extensions.wisp-spotlight` (path `/org/gnome/shell/extensions/wisp-spotlight/`) in `/usr/share/glib-2.0/schemas/org.gnome.shell.extensions.wisp-spotlight.gschema.xml`: key `answer-will` (`as`, default `['<Super>y']`). Compiled by the `glib-compile-schemas /usr/share/glib-2.0/schemas/` line already in `build.sh`; `metadata.json` unchanged (the extension finds the schema through `Gio.SettingsSchemaSource.get_default()` and only logs a warning if it is missing). GNOME Shell 51's own schema binds nothing to Super+Y | D-2.05-9 |
| Shell shortcut and lists | `Main.wm.addKeybinding('answer-will', …, Shell.ActionMode.NORMAL \| Shell.ActionMode.OVERVIEW)`; a `Main.ctrlAltTabManager` group "Will needs your yes" while the popup shows; question notifications ("Will needs your yes", action Answer) from the extension's one "Will" `MessageTray.Source` | D-2.05-9 |
| GNOME settings read | `org.gnome.desktop.a11y.applications` `screen-reader-enabled`; `org.gnome.desktop.a11y.keyboard` `slowkeys-enable`, `bouncekeys-enable`, `stickykeys-enable`; `Clutter.Settings` `double_click_time` (read at each tap); `St.Settings` `enable-animations`, `reduced-motion` (GNOME 51's Reduced Motion, `org.gnome.desktop.a11y.interface reduced-motion`) and `high-contrast` | D-2.05-9, D-2.02-3, D-2.03-2, A11Y-24 |
| Shell styles | Every font size in pt (px × 0.75) in the spotlight's and the top bar's `stylesheet.css`; `stylesheet-high-contrast.css` loaded onto the current St theme while High Contrast is on (every declaration `!important`); dot classes `wisp-dot-working`, `-needs-you`, `-ready`, `-seen`, `-failed` plus `wisp-dot-held`, widget `wisp-widget-dot-{white,yellow,green,gray,red}`; one blink timer (600 ms, 120 ms fade, stops after 5 s); Blur my Shell frost 0.96; top-bar focus a `#7D90FF` border | D-2.03-2, D-7.02-9, EXT-12, EXT-10 |
| Design tokens | `tokens.json` and `tokens.css` v0.2 (2026-12-07): `text-tertiary` #6B6E76, `accent-strong` #3D55E6, `accent-strong-hover` #3347C7, `accent-strong-pressed` #2B3CB0, `success-text` #1B7A48, `warning-text` #946000, `danger-text` #A8361F, `control-edge` #8B8D94, `dot-red` #E5484D; nothing renamed or removed. Apps: `--t3: var(--wisp-text-tertiary)`; store `--ok` and `--danger` point at the text tokens | D-7.02-9 |
| App window zoom | `"zoomHotkeysEnabled": true` on the main window in both apps' `src-tauri/tauri.conf.json`; `core:webview:allow-set-webview-zoom` in both `src-tauri/capabilities/default.json` (Tauri's Linux zoom keys call `set_webview_zoom`). No zoom code in Rust: WebKitGTK follows GNOME's text-scaling-factor | A11Y-05 |
| App CSS | Global `:focus-visible` (2 px `accent-strong`, offset 2 px); `@media (prefers-reduced-motion: reduce)` stops every CSS animation and transition (0.001 ms, so end events still fire); `@media (prefers-contrast: more)` darker grays and edges and a 3 px ring, in both apps (whether WebKitGTK reports it is not known yet); `.sr-only` in the Wisp app | A11Y-06, A11Y-19, A11Y-24 |
| Tests | `tests/test_wisp_contrast.py` and `tests/test_wisp_shell_keys.py` (23 tests), run by CI's existing "Run the Python tests" step | — |
| Tested against | On the Mac, 2026-12-07: `python3 -m unittest discover -s tests` 174 tests OK, 1 skipped; `svelte-check` 0 errors and 0 warnings (Wisp app 204 files, Wisp Store 184) and `vite build` OK for both; `node --check` on the 10 spotlight modules and the top bar's `extension.js`; `glib-compile-schemas --strict --dry-run` OK; JSON valid. Node harnesses with stand-in GNOME modules and a stubbed browser build (scratch, not in the repo). Not yet in GNOME 51, with Orca or in the VM | — |

## 2026-12-07 · Audit batch F: updates, rollback and supply-chain guardrails

No packages, crates or npm modules added. The new workflows use only actions already pinned in `build.yml` (`actions/checkout`, `sigstore/cosign-installer` with cosign v3.1.5) and tools on the `ubuntu-26.04` runner (skopeo, jq, Python 3).

| What | Value | Decision |
|---|---|---|
| Signature policy | `/etc/containers/policy.json`, written at build by `build_files/signing-policy.py` from the base image's policy (Fedora 45 ships it only as `/usr/share/containers/policy.json`). Fedora's entries kept; `default` changed to `[{"type": "reject"}]`; every transport (docker, docker-daemon, docker-archive, oci, oci-archive, dir, containers-storage, tarball, sif, atomic, and any other the base names) gets a `""` catch-all copied from the old default (`insecureAcceptAnything`); `docker` → `ghcr.io/dinovlazar/distro`: `sigstoreSigned`, `keyPaths: ["/etc/pki/containers/wisp.pub"]`, `signedIdentity: matchRepository`. The build stops if any of that is not so | D-1.02-1 |
| Public key | `/etc/pki/containers/wisp.pub`, a copy of `cosign.pub` (Containerfile `COPY`) | D-1.02-1 |
| Signature location | `/etc/containers/registries.d/wisp.yaml`: `ghcr.io/dinovlazar/distro` with `use-sigstore-attachments: true` | D-1.02-1 |
| Installer switch | `bootc switch --mutate-in-place --enforce-container-sigpolicy --transport registry ghcr.io/dinovlazar/distro:stable` (`disk_config/iso.toml`); `bootc status --format=yaml` then shows `signature: containerPolicy` | D-1.02-1, D-1.02-2 |
| Image tags | The daily build pushes `:latest` and dated tags (testing). `:stable` is set only by `.github/workflows/promote-stable.yml` ("Promote a build to stable", `workflow_dispatch`, default branch only, input a `sha256:` digest or a dated tag): skopeo resolves the digest, `cosign verify --key cosign.pub --new-bundle-format=false`, `skopeo copy --preserve-digests` (with `--all` for a manifest list), `:stable` read back; the summary names the previous stable digest to undo with. `:stable` doesn't exist until the first promotion | D-1.02-2 |
| Disk images | `build-disk.yml`: the installer ISO from `:stable` (`ISO_TAG`; a hand run fails while `:stable` is missing, a pull request falls back to `:latest`), the qcow2 for the VM test from `:latest` | D-1.02-2 |
| CI | `build.yml`: new step "Check the signature" (`cosign verify --key cosign.pub --new-bundle-format=false <image>@<digest>`, after signing, default branch only); `id-token: write` removed (signing uses the key in `SIGNING_SECRET`); checkout with `fetch-depth: 0` and `filter: blob:none` so `tests/test_shipped_paths.py` can read `wisp.preinstall`'s history; the comment that said Renovate pins the actions now says they are pinned by commit and updated by hand | D-1.02-1, GAP1-07, BLD-23 |
| Updates | Drop-in `/usr/lib/systemd/system/bootc-fetch-apply-updates.service.d/50-wisp-stage-only.conf` (`ExecStart=/usr/bin/bootc upgrade --quiet`, no `--apply`); `build.sh` runs `systemctl enable bootc-fetch-apply-updates.timer` (Fedora's schedule kept) and only prints the state of `rpm-ostreed-automatic.timer` and `AutomaticUpdatePolicy` | D-1.02-3 |
| Update notice | User units `wisp-update-ready.timer` (`OnStartupSec=10min`, `OnUnitActiveSec=1h`) and `wisp-update-ready.service` → `/usr/libexec/wisp/wisp-update-check ready` (reads `rpm-ostree status --json`); `~/.local/state/wisp/update-notice.json`. Notifications go through `gdbus` to `org.freedesktop.Notifications` as `io.github.dinovlazar.Wisp` | D-1.02-3 |
| After-update check | User unit `wisp-after-update.service` (`WantedBy=graphical-session.target`, `TimeoutStartSec=300`) → `wisp-update-check after-update`: once per build, waits up to 180 s for this boot's `/run/user/<uid>/wisp/engine-status.json`; reads `engine-change.json` and the app's `went-back.json`; extensions through `gnome-extensions info` (`LC_ALL=C.UTF-8`), a problem only for ERROR, OUT OF DATE or UNINSTALLED; records `~/.local/state/wisp/last-image.json`, or `{pending, tries}` while a notification is retried (3 tries) | D-1.02-4 |
| Go back | `/usr/libexec/wisp/wisp-go-back` (`#!/usr/bin/python3 -I`): `info` (no root; JSON with `can_go_back`, `going_back`, `current`, `previous`, `previous_is_newer`, `staged_update`, `forgets`, `apps_removed`, `apps_removed_names`) and `apply` (root through pkexec, environment `PATH=/usr/sbin:/usr/bin`, `LC_ALL=C.UTF-8`; `bootc rollback`, or `rpm-ostree rollback` when a deployment's `.origin` has `[rpmostree]`, `[packages]`, `[overrides]` or `[modules]`). Polkit action `io.github.dinovlazar.wisp.go-back` in `/usr/share/polkit-1/actions/` (`auth_admin` for the active session only, `exec.path` plus `exec.argv1 = apply`). App commands `wisp_build`, `go_back_preview`, `go_back`, `restart_now` (`updates.rs`; restart through `gnome-session-quit --reboot`, else `systemctl reboot`); the app writes `~/.local/state/wisp/went-back.json` | D-1.02-4 |
| Image identity | `/usr/lib/wisp/image-info.json` (`build_files/image-info.sh`, its own Containerfile step after `build.sh`): `version` 1, `build_date`, `commit` (`-dirty` when the tree had changes), `base_image`, `base_digest`, `hermes_version`, `hermes_revision`, `hermes_config_version`, `gnome_version`, `extensions` {uuid: version; an extension from a Fedora package with no version in its `metadata.json`, such as AppIndicator, gets its package's version from `rpm -qf`}, `blur_my_shell_version`; keys are only ever added. os-release gains `IMAGE_ID=wisp` and `IMAGE_VERSION=<build date>.<first 12 of the commit>`; `NAME`, `PRETTY_NAME`, `ID` and `VERSION_ID` stay Fedora's. Build args `WISP_COMMIT`, `WISP_BUILD_DATE`, `WISP_BASE_IMAGE`, `WISP_BASE_DIGEST` come from `just build` ("unknown" without it) | D-1.02-4 |
| Base image and pins | Base images stay floating (`quay.io/fedora/fedora-silverblue:45`, `quay.io/fedora/fedora:45`, `bootc-image-builder:latest`, `chunkah:latest`) so Fedora's updates still arrive; `just build` pulls the base, records its name and digest as OCI labels `org.opencontainers.image.base.name` and `org.opencontainers.image.base.digest` and in `image-info.json`, and stops if the base changed during the build. `just ostree-rechunk` may drop the labels; `image-info.json` is the lasting record. GitHub Actions stay pinned by commit and are updated by hand (no Renovate or Dependabot; question with the user) | BLD-23 |
| Hermes pin | `ARG HERMES_TAG=v0.23.6` and `ARG HERMES_COMMIT=a6d60eda2aa6d0bf59189a79647ca8e35600a141`; `hermes-build.sh` stops with "Hermes <tag> is <commit>, expected <commit>" when the tag points elsewhere. Bump both together (`build_files/README.md`) | BLD-22, SEC-18 |
| Hermes settings version | `/usr/lib/wisp/hermes-config-version`: `DEFAULT_CONFIG["_config_version"]` of the pinned Hermes, written by `build.sh`; `wisp-engine-setup` puts `_config_version: <N>` in a new account's first `config.yaml` | GAP1-V02 |
| Hermes contract | `build_files/hermes-contract.py`, run by `build.sh` with Hermes's own Python (`-I -B`, `env -i`, an empty throwaway `HERMES_HOME`, no keys, `timeout 900`). The list below is its record | BLD-05, GAP1-16, GAP1-V01, GAP1-02 |
| Engine changes | `/usr/libexec/wisp/wisp-engine-migrate` (`prepare` from `wisp-engine-setup`, `commit` from `wisp-engine-check`, `defaults`). Stamp `~/.hermes/.wisp-engine-stamp.json` {version 1, hermes_version, hermes_revision, stamped_at, wisp_defaults}; change record `~/.local/state/wisp/engine-change.json` {version 1, from, to, direction up/down/revision/unknown, snapshot, at, state pending/done, noticed, and when they apply first_start, settings_failed, missing_keys}; both written whole, mode 0600. Snapshot: Hermes's `hermes_cli.backup.create_quick_snapshot` (label `wisp-<old>-to-<new>`, Hermes's default keep of 20, files up to 1 GiB, 120 s limit) into `~/.hermes/state-snapshots/`, once per change. Settings migration: Hermes's `scripts/docker_config_migrate.py` (60 s limit; Hermes backs up `config.yaml` and `.env` into `~/.hermes/backups/config` first). `wisp-engine.service` `TimeoutStartSec` 150 → 420 | GAP1-01, GAP1-02 |
| Engine defaults | `wisp-engine-setup` runs numbered default steps (`WISP_DEFAULTS_LATEST=1`; step 1 = the old memory, skills nudge, curator and computer_use blocks), records the last one that worked in the stamp's `wisp_defaults`, retries a failed one at the next start, and starts again from step 1 when it writes a new `config.yaml`. Every folder in `/usr/share/wisp/hermes-plugins` is linked into `~/.hermes/plugins` and enabled by one loop, unless `config.yaml` already names it (wisp-autonomy keeps its own block) | GAP1-06 |
| Safety rules | `wisp-autonomy/policy.py`: a missing, non-text or renamed argument that a rule reads (`terminal` command, `execute_code` code, `read_file`/`write_file` path, `patch` path and patch) is "Run a step Wisp could not check" on every level; `~/.hermes/state-snapshots` and `~/.hermes/backups` (and under `$HERMES_HOME`) are secret places; `wisp-engine-migrate`, `wisp-update-check`, `wisp-extensions-setup` and `wisp-go-back` are Wisp's own helpers (`wisp-go-back info` is a look, anything else is admin) | GAP1-V01, D-1.02-4 |
| New default extensions | User unit `wisp-extensions.service` (`Before=graphical-session-pre.target`) → `/usr/libexec/wisp/wisp-extensions-setup`: adds each default uuid from the image's `enabled-extensions` once, never one in the user's `disabled-extensions`, writes only when it added one; remembers them in `~/.config/wisp/extensions-seen.json` (`$XDG_CONFIG_HOME` respected) {version 1, seen} | BLD-33 |
| Build gates | `build.sh` stops the build when a key in `zz0-wisp.gschema.override` isn't in the installed schemas (`gsettings --schemadir … list-keys`), when an extension in the default `enabled-extensions` doesn't list the `gnome-shell` RPM's major version, or when a name in `build_files/shipped-paths.txt` (wallpapers, launchers, icon themes, extensions, user and system units, Flatpak ids) is missing from the image. No `--strict` on the whole schema folder | GAP1-08, GAP1-03, GAP1-09, GAP1-14 |
| Flathub remote file | `/usr/share/wisp/flatpak/flathub.flatpakrepo` now comes from the repo (`system_files/`; fetched 2026-12-07, 4040 bytes) instead of a download at build time; `build.sh` checks its sha256 `3371dd250e61d9e1633630073fefda153cd4426f72f4afa0c3373ae2e8fea03a` and its `GPGKey=` line. A Flathub key change updates the file and `FLATHUB_REPO_SHA256` together | BLD-42 |
| Preinstall list | `wisp.preinstall` gains an empty `# Retired` section; removing an entry would uninstall that app from every PC, so `tests/test_shipped_paths.py` fails when an id ever added is gone (needs full history) | GAP1-07 |
| Wisp's own files | `~/.config/wisp/projects.json`: `version` 1 and unknown keys kept (list and each project); a newer version is shown but not changed. Recording notes `wisp.json`: `version` 1, unknown keys kept. `recording.json` above version 1 is listed and deletable but not opened, changed or taught. `workshop.json` gains `skipped` [{key, why, at, before}]; `wisp-workshop status` adds `skipped`, `outdated_extensions` and `gnome` | GAP1-10, GAP1-13 |
| Hermes watch | `.github/workflows/hermes-watch.yml` ("Watch Hermes and its bundled runtimes", cron `17 6 1 * *` and by hand, `contents: read`) runs `.github/scripts/hermes_watch.py` (standard library; GitHub token sent only to api.github.com). Sources: GitHub's latest Hermes release, `pm/lock.json` at `HERMES_COMMIT`, endoflife.date (Python, ffmpeg, Node end of life), nodejs.org's release index, Chrome for Testing (Chromium, information only). Python build older than 120 days is flagged. Live run 2026-12-07: red (Python 3.14.9 vs 3.14.10, Node security release 26.13.1, ffmpeg 9.0.1 vs 9.0.3; Hermes v0.23.6 still the latest) | D-7.01-17 |
| Tested against | macOS, 2026-12-07: `python3 -m unittest discover -s tests` 296 tests OK (1 skipped; 151 before this batch); `svelte-check` 0 errors (205 files) and `vite build` for `apps/wisp-chat`; `bash -n` on the changed shell scripts; the workflows and `registries.d/wisp.yaml` parse as YAML, the polkit file as XML; the Flathub file's sha256 matches. Rust (`updates.rs`, `projects.rs`, `recordings.rs`) not compiled here. GitHub, build-only runs of `build.yml` (workflow_dispatch, no push or signing): 47751478714 at 736c215 compiled both apps with `--locked` and passed `build.sh` and the Hermes contract (64 checks), then stopped in `image-info.sh` (AppIndicator has no version in its `metadata.json`); 47753601873 at c238cea passed: 296 Python tests OK (5 skipped), both apps compiled with `--locked` and no warnings, `hermes-contract.py` passed all 64 checks against the real Hermes 0.23.6, `image-info.json` with AppIndicator 66 (package 66-1.fc45), Blur my Shell 78, Burn My Windows 49, the magic lamp 25, wisp-spotlight 0.3, wisp-topbar 0.1, GNOME 51.1, `IMAGE_VERSION=2026-12-07.c238cea504ae`, `bootc container lint` passed. Not run yet: pushing, signing and "Check the signature" (only on `main`), `promote-stable.yml`, `hermes-watch.yml`, `build-disk.yml` and the ISO, the Rust unit tests (`tauri build` doesn't compile them); nothing on an installed PC or in the VM yet | — |

**Signing key: backup and rotation (D-1.02-1).** The private key `cosign.key` (made with cosign v3.1.6 on the Mac, Phase 1.04) is in three places: git-ignored on the Mac, in the `SIGNING_SECRET` repo secret (which GitHub never shows again), and an offline copy in the user's password manager. Restore from the password manager if the Mac is lost. To replace the key (planned, or at once if it leaks):

1. Make a new key pair with cosign in a new folder, so the old pair stays. Save the new private key in the password manager straight away.
2. Ship the new public key next to the old one: add it to the repo (for example `cosign-next.pub`), copy it into the image (for example `/etc/pki/containers/wisp-next.pub`) and add that path to `keyPaths` in `build_files/signing-policy.py`. This build is still signed with the old key. Test it, promote it, and wait until PCs have updated to it.
3. Switch signing: put the new private key in `SIGNING_SECRET` and as `cosign.key` on the Mac, and make `cosign.pub` the new public key (CI's check and the promote workflow verify against it). Build, test in the VM, promote.
4. In a later build, remove the old key's path from `keyPaths` and the image.

A PC that never installed the build from step 2 can't check the new signatures and stops updating; it needs the new key and its policy entry added by hand (write those steps down when it happens). After a leak, images signed with the old key are still accepted until step 4 has reached every PC, so go through the steps without waiting.

**What Wisp relies on in Hermes (GAP1-16).** Checked by `build_files/hermes-contract.py` in every image build; its docstring is the master copy, keep this in step with it.
- (a) The tool arguments Will's safety rules read: `terminal.command` and `.workdir`, `read_file.path`, `write_file.path`, `patch.path`, `.patch` and `.mode`, `search_files.path`, `execute_code.code`, `process_manage.action`, `.data` and `.session_id`, `browser_navigate.url`, `computer_use.action`, `.text`, `.keys` and `.value`. A missing `terminal`, `read_file`, `write_file`, `patch` or `execute_code` stops the build.
- (b) The hooks: `pre_tool_call` and every hook a Wisp `plugin.yaml` provides.
- (c) Every Wisp plugin loads through Hermes's own loader and passes `hermes plugins doctor --ci`; `rm -rf ~/Documents` and a write to `/etc/passwd` come back as approve directives, and Hermes's gate holds such a step when no one is there to answer.
- (d) Every Hermes module and name the plugins import, and `speech.transcription.transcriber` (`transcribe_audio(source=)`), used by `voice.rs` and `wisp-recording`.
- (e) Will's notebooks (`memory.rs`): the entry delimiter `\n§\n`, limits 2200 (`MEMORY.md`) and 1375 (`USER.md`), `memories/USER.md` and `memories/MEMORY.md` under `HERMES_HOME`, and the flock on `<file>.lock`.
- (f) Skills (`skills.rs`): `skills/.bundled_manifest` with `name:hash` lines and `skills/.hub/lock.json` with an `installed` map.
- (g) What `wisp-engine-migrate` calls: `hermes_cli.backup.create_quick_snapshot` (label, hermes_home, keep, max_file_size) and `scripts/docker_config_migrate.py`.
- (h) Every config key `wisp-engine-setup` writes or `hermes config` gets or sets is one Hermes knows; Wisp's approvals read as manual with a one-hour window; `/usr/lib/wisp/hermes-config-version` matches `DEFAULT_CONFIG`.
- (i) A config as Wisp writes it, without `_config_version`, migrates with `docker_config_migrate.py` (exit 0, stamped, Wisp's settings kept), and one already at the current version is left alone.

## 2026-12-07 · Batches D and F together: the Phone chat default becomes setup step 2

Recorded when batch F was merged with main, which by then held batches A to E (D-0.00-15). No packages, crates or npm modules added.

| What | Value | Decision |
|---|---|---|
| Engine defaults | `WISP_DEFAULTS_LATEST=2` (was 1 in batch F's entry). Step 2, `wisp_defaults_2`, appends a top-level `unauthorized_dm_behavior: ignore` to `config.yaml` unless the key is already set at the top level or under `gateway:`. Batch D's line ran at every start; as a step it runs once per account, so a line the user takes out stays out. All steps run again when `config.yaml` is written new (a new account, or the file deleted). `GATEWAY_ALLOW_ALL_USERS=false` in `~/.hermes/.env` is still added at every start when missing | D-4.04-8, GAP1-06 |
| Hermes contract | `build_files/hermes-contract.py` also checks `unauthorized_dm_behavior`: in its key list, read by `gateway.config`, in Wisp's config and in the migrate check | D-4.04-8 |
| Tested against | On the Mac, 2026-12-07, the merged tree: `python3 -m unittest discover -s tests` 330 tests OK (1 skipped); svelte-check 0 errors (Wisp app 358 files, Wisp Store 184); vitest 34 passed, 2 skipped; `bash -n` on every script in `/usr/libexec/wisp` | — |


## 2026-12-07 · Phase 6.02 projects folder

| What | Value | Decision |
|---|---|---|
| Projects folder | `~/Projects`, made and pinned (gtk-3.0 bookmarks, once; state `~/.config/wisp/projects-folder-state.json`) by `/usr/libexec/wisp/wisp-projects-folder setup` from `wisp-engine-setup` | D-6.02-1 |
| Will's projects | Hermes plugin `wisp-projects`: tool `wisp_project` (`start` name [folder], `undo`) gets the chat's `session_id` from Hermes's dispatcher; writes `~/.config/wisp/projects.json` under `flock` on `projects.json.lock` (the app's `projects.rs` too, `std::fs::File::lock`); switch `~/.config/wisp/projects-folder.json` (`{"on": false}`, on when missing) | D-6.02-2 to 4 |
| Autonomy free folders | `BUILTIN_FREE_FOLDERS` (`~/Projects`, `~/Will`, D-2.05-7) plus the folder of every project in `$HOME/.config/wisp/projects.json` strictly inside the home folder (`project_folders()` in `policy.py`), plus `free_folders` in `~/.config/wisp/autonomy.json` | D-6.02-4 |
| Tested against (6.02) | After merging main with audit batches A to F: 346 Python tests (17 new), `cargo test --lib` (65 run, 3 ignored), vitest, `svelte-check`; a real Hermes Agent v0.23.6 with a stand-in model calling `wisp_project` (folder made, chat moved, note reached the model); app screens in a browser with the Tauri side mocked. Not tested: the VM (Files sidebar pin on GNOME 51, a real model choosing to make a project) | — |

## 2026-12-08 · Audit follow-ups: Phone chat's step 2, its Hermes check, the store's skill installer

The four points the review of the A to F merges left open (`completions/Audit-Followups-Completion.md`). No packages, crates or npm modules added.

| What | Value | Decision |
|---|---|---|
| Engine defaults | Still `WISP_DEFAULTS_LATEST=2`. Step 2 now calls `wisp-engine-migrate phone-default`, which runs in Hermes's Python and reads `config.yaml` with Hermes's own `hermes_yaml.safe_load` (ruamel's safe reader, YAML 1.1, if that import ever fails). The key counts as set at the top level or under `gateway:` in any spelling (quoted, a space before the colon, flow style); the file is then left byte for byte. A `config.yaml` Hermes can't read (a key twice, two documents, not a mapping) is left as it is, and so is one where the added lines would read differently (a flow-style top level): the step fails and runs again at the next start. Otherwise Wisp's lines go after the old bytes (the last line ended first, CRLF kept), the new file is checked to read as the old one plus `ignore`, then written whole (temp file, same mode, rename; a linked `config.yaml` stays a link) | D-4.04-8, SEC-15, GAP1-06 |
| Hermes contract | (h) `READERS` names `gateway.config_loader` for `unauthorized_dm_behavior` (its `_TOPLEVEL_BRIDGE` reads the top-level key), and a new check, "strangers ignored", asks Hermes's gateway (`load_gateway_config(strict=True)`, `get_unauthorized_dm_behavior`) for WhatsApp, Telegram, Signal, Discord and Slack with Wisp's config and wants `ignore`. New (j): `hermes_yaml.safe_load` imports, and `phone-default` on 13 sample configs (added: no key, CRLF, no final newline, empty; left alone: both quote styles, a space before the colon, block and flow `gateway:`, with the gateway then reading the user's `decline`; refused: a key twice, a flow-style top level, a list, two documents) | D-4.04-8, GAP1-16 |
| Wisp Store skills | `install_skill` adds only an identifier its Skills Index lists from a hub: never a website source (`well-known`, `url`), a link, `..`, spaces or control characters, for "Add anyway" too. Website-sourced rows are left out of the index the store shows | CHB-17, D-4.03-3, D-5.01-7 |
| Tested against | On the Mac, 2026-12-08, with main's Phase 6.02 merged in: `python3 -m unittest discover -s tests` 363 tests OK (10 skipped: the 9 new real-ruamel tests, as no Python here or on the CI runner has ruamel, and the PyYAML one); svelte-check 0 errors (Wisp app 358 files, Wisp Store 184); vitest 34 passed, 2 skipped; `bash -n` on `wisp-engine-setup`; `py_compile` on `wisp-engine-migrate` and `hermes-contract.py`. The contract and the store's Rust run only in the image build | — |

## 2026-12-08 · Phase 7.05 boot screen, login screen and name

| What | Value | Decision |
|---|---|---|
| Boot screen | Plymouth theme `wisp`, two-step plugin, 48 throbber frames (128 px, 1.6 s a breath), black background, no firmware logo; lock/entry/bullet/keyboard pictures copied from Fedora's spinner theme at build; default via `plymouth-set-default-theme wisp`; initramfs rebuilt in `build.sh` with `DRACUT_NO_XATTR=1 dracut --no-hostonly --reproducible --add ostree` | D-7.05-1 |
| Boot arguments | `usr/lib/bootc/kargs.d/10-wisp-boot-screen.toml`: `rhgb quiet` | D-7.05-1 |
| Login theme | Containerfile stage `login-theme` (Silverblue 45 + glib2-devel, not in the image) runs `build_files/login-theme.py`: `#lockDialogGroup` gets `/etc/wisp/login/background.jpg` in gnome-shell-dark.css and -light.css; `build.sh` checks the sha256 of the theme it started from | D-7.05-2 |
| Login picture | `wisp-login-background`: user unit `watch` (Gio settings, GdkPixbuf from python3-gobject, already in the image through GNOME Tweaks), 1920 x 1080 JPEG q88, blur by 48 x 27 and two bilinear steps up, darkened to luminance <= 0.178; drop folder `/var/lib/wisp/login-drop` 1733; root `apply` via a path unit, sandboxed, max 3 MB, owner = name = uid 1000 to 59999 | D-7.05-2 |
| Login logo | dconf gdm database `/etc/dconf/db/gdm.d/01-wisp-login`, `dconf update` at build; build stops if the gdm profile no longer reads `system-db:gdm` | D-7.05-2 |
| Name | os-release `NAME="Wisp"`, `PRETTY_NAME="Wisp 45"` (from VERSION_ID), `LOGO=wisp-logo-icon`, GitHub URLs; ID/VERSION_ID stay Fedora's; gnome-control-center's distributor logo files (found in its binary) replaced with Wisp's lockup | D-7.05-3 |
| Tested against | `python3 -m unittest discover -s tests`: 387 tests OK in the cloud (16 skipped; GdkPixbuf rendering only in the image build); `login-theme.py` on a hand-made gresource. Not built or booted yet | |

## 2026-12-08 · Phase 7.05 installer

| What | Value | Decision |
|---|---|---|
| Installer system | `installer/Containerfile`: `quay.io/fedora/fedora-bootc:45` + anaconda, anaconda-install-img-deps, anaconda-dracut, anaconda-webui, dracut-config-generic, dracut-network, dracut-live, net-tools, grub2-efi-x64-cdboot, cockpit-ws, cockpit-bridge, firefox, gnome-kiosk, mesa-dri-drivers, default-fonts-core-sans, rsms-inter-fonts, plymouth, plymouth-plugin-two-step, plymouth-theme-spinner, jq, xorriso, xorrisofs, squashfs-tools, isomd5sum (installer only, not in Wisp); set up by `installer/setup.sh` after osbuild's Anaconda WebUI example; initramfs `dracut --add "anaconda dmsquash-live plymouth"` | D-7.05-4 |
| Installer name and look | os-release in the installer: NAME Wisp, PRETTY_NAME "Wisp 45", VARIANT_ID wisp; `/.buildstamp` Product=Wisp, IsFinal=True; Anaconda profile `wisp.conf` (base fedora, Firefox, date-time page hidden); Cockpit branding `fedora-wisp` | D-7.05-4 |
| ISO | osbuild image-builder `ghcr.io/osbuild/image-builder-cli:v92.0.0` (pinned by digest), type `bootc-generic-iso`, `--bootc-installer-payload-ref ghcr.io/dinovlazar/distro:stable` (signature checked with cosign.pub first), `--bootc-default-fs ext4`, on ubuntu-24.04; label `Wisp-45-Installer`; kickstart `bootc --source-imgref containers-storage:…:stable` | D-7.05-4 |
| Tested against | `tests/test_wisp_installer.py` (13 tests) in the cloud; the container and ISO only in CI; not booted yet | |

## 2026-12-08 · Phase 7.04 themes (terminal, Files, Wisp app)

| What | Value | Decision |
|---|---|---|
| Wisp themes | Wisp Paper, Wisp Night, Forest, Dusk in `design/tokens/tokens.json` (tokens v0.3); generated by `design/tokens/build_tokens.py` into `tokens.css`, the extension's `stylesheet-theme-<name>.css` and `/usr/share/wisp/gtk-4.0/wisp.css` | D-7.04-7 |
| Theme choice | `~/.config/wisp/appearance.json` (`follow` by default); GNOME's Light/Dark from `org.freedesktop.portal.Settings` `org.freedesktop.appearance color-scheme` (zbus, `SettingChanged`); file polled every 2 s | D-7.04-7 |
| Terminal | Ptyxis (Fedora's); palettes `wisp` and `wisp-night` copied to `~/.local/share/org.gnome.Ptyxis/palettes/`; profiles `5769737000000000000000000000000a` (Wisp, default) and `…b` (Wisp Night glass, opacity 0.85) via `gsettings` by `wisp-look.service` | D-7.04-8 |
| Terminal font | JetBrains Mono 11, Fedora package `jetbrains-mono-fonts-all` (SIL OFL 1.1) | D-7.04-8 |
| Prompt | `/etc/profile.d/wisp-prompt.sh`, bash only, branch from git's `/usr/share/git-core/contrib/completion/git-prompt.sh` | D-7.04-8 |
| GNOME apps | libadwaita CSS variables in `~/.config/gtk-4.0/wisp.css`, imported by `gtk.css`; dark values in `@media (prefers-color-scheme: dark)` (GTK 4.16+); `flatpak override --user --filesystem=xdg-config/gtk-4.0:ro` | D-7.04-9 |
| Tested against | `python3 -m unittest discover -s tests`: 419 OK (16 skipped); svelte-check 0 errors and vite build in both apps; vitest 34 OK; `cargo test appearance` in both apps on Linux; the prompt in bash; app screenshots of all four themes with a mocked Tauri. Ptyxis, Files and the shell overlays not run yet (VM) | — |

## 2026-12-09 · More of Hermes (window reading in Wisp chats, cron to phone, backup model, helpers, pictures, Try again)

| What | Value | Decision |
|---|---|---|
| Window reading in Wisp chats | `hermes tools enable --platform api_server computer_use` once (`wisp-engine-setup` default step 4, `WISP_DEFAULTS_LATEST=4`) | D-2.06-5 |
| Cron to phone | job `deliver: "local,<app>"`; home channel `<APP>_HOME_CHANNEL` in `~/.hermes/.env` via `hermes config set` | D-4.03-8 |
| Backup model | `fallback_providers: [{provider, model}]` in config.yaml, through `hermes serve` `PUT /api/config` | D-4.04-9 |
| Helpers | `delegation.provider`, `.model`, `.reasoning_effort`, `.max_concurrent_children` (1–10), `.max_iterations` (10–1000) | D-4.04-9 |
| Pictures | Hermes's `image_gen` toolset; `hermes serve` `/api/tools/toolsets/image_gen/{config,models,env,provider,model}`; off = `image_gen` in `agent.disabled_toolsets`; makers "OpenAI (Codex auth)", "OpenAI" (OPENAI_API_KEY), "OpenRouter (image)" (OPENROUTER_API_KEY), "FAL.ai" (FAL_KEY) | D-4.04-9 |
| Try again / Edit | `/usr/libexec/wisp/wisp-chat-undo` with Hermes's Python: `persistence_assembly.open_persistence(profile_scope())`, `messages.read_transcript`, `messages.deactivate_message` | D-3.01-8 |
| Goals and loops | Hermes plugin `wisp-goals` (tools `wisp_goal`, `wisp_loop`); Hermes's `hermes_cli.goals.GoalManager` and `hermes_cli.loops.LoopManager` under the key `wisp:<chat>`; next turns through `POST /v1/runs`; `/run/user/<uid>/wisp/auto-runs.json` (`{"version":1,"runs":[{session,run,title,at}]}`, newest 30); `/usr/libexec/wisp/wisp-goals status|pause|resume|stop` | D-3.01-9 |
| Hey Will | Hermes extra `wake-sherpa` (sherpa-onnx 1.13.8, sentencepiece 0.2.2, pypinyin 0.55.0, pinned by Hermes's uv.lock); model `sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01.tar.bz2` from k2-fsa/sherpa-onnx `kws-models`, sha256 `f170013b4716e41b62b9bfd809687c207cef798ef9bc6534d524e17af9b6561a`, in `/usr/lib/wisp/hermes/wake-models/`; `wisp-wake.service` (not enabled by default); `~/.config/wisp/wake.json` `{on, phrase, sensitivity}`; the hermes build stage also installs curl, tar and bzip2 | D-2.02-4 |
| Tested against | Hermes v0.23.6 live in the cloud with a stand-in model (API server on 8642, `hermes serve`); `cargo test --lib` 91 OK; svelte-check 0 errors; vitest 44 OK; Python tests for engine-setup and chat-undo | — |

## 2026-12-09 · Phase 6.04 old chats for Will

| What | Value | Decision |
|---|---|---|
| Listing old chats | Hermes plugin `wisp-chats`, tool `wisp_chats`: `persistence_assembly.open_persistence_reader(get_hermes_home())`, `sessions.list_sessions(SessionQuery(order=LAST_ACTIVE, exclude_sources=(kanban, subagent, tool), include_archived=True), SessionWindow(limit=200, offset=…), compact_rows=True)`, at most 10,000 rows a call | D-6.04-2 |
| Reading one | Hermes `session_search` (v0.23.6): `session_id` alone reads it (first 20 + last 10 messages of a long one, 2,000 characters each), `around_message_id` scrolls (up to 20 each side); browse without a query stops at 10 | D-6.04-1 |
| Chat links | `@session:<profile>/<id>` (Hermes's `_session_link`); the Wisp app renders it as `#wisp-chat:<id>` | D-6.04-2 |
| Tested against | Hermes Agent v0.23.6 (a6d60ed) in the cloud: `hermes chat -q` and a run through the API server (`/v1/runs`) calling `wisp_chats`, with the project note and `[chat: …]` lines in the prompt; contract check (k) against a real store; `python3 -m unittest discover -s tests` 471 OK (17 skipped); vitest 49 OK; svelte-check and vite build; the links in Chromium with a mocked Tauri. Not in the VM yet | — |

## 2026-12-09 · Phase 7.04 dock, desktop add-ons and small settings

| What | Value | Decision |
|---|---|---|
| Dock | Dash to Dock 110, Fedora package `gnome-shell-extension-dash-to-dock` (`dash-to-dock@micxgx.gmail.com`, GNOME 45 to 51); settings in `zz0-wisp.gschema.override`; look from `wisp-topbar` (`stylesheet.css`, `dock.js`) | D-7.04-10 to 12 |
| Dock blur | Blur my Shell 78 `org.gnome.shell.extensions.blur-my-shell.dash-to-dock` `blur` true (Light), switched off in Dark by `dock.js`; `override-background` false | D-7.04-12 |
| Will's badge | Unity launcher entry `com.canonical.Unity.LauncherEntry.Update` for `application://io.github.dinovlazar.Wisp.desktop` on the session bus (`badge.js`) | D-7.04-11 |
| Keep awake while Will works | `org.gnome.SessionManager.Inhibit` flags 12 (suspend + idle), app id `io.github.dinovlazar.Wisp` (`awake.js`, `keep-awake-while-working`) | D-7.04-13 |
| Fedora add-ons | Caffeine 61 (`gnome-shell-extension-caffeine`), GPaste 51 (`gnome-shell-extension-gpaste`, `gpaste`), GSConnect 73 (`gnome-shell-extension-gsconnect`, off), Just Perfection 37 (`gnome-shell-extension-just-perfection`, off) | D-7.04-13 |
| extensions.gnome.org add-ons | Pinned in `build.sh` by e.g.o version, version_tag and sha256: Tiling Assistant 56 (76100), Alphabetical App Grid 46 (74604), Desktop Icons NG `ding@rastersoft.com` 105 (78123), Rounded Window Corners Reborn `rounded-window-corners@fxgn` 26 (78149), Bluetooth Battery Meter 50 (77299), Lock Keys 72 (75259); all list GNOME 51 | D-7.04-13 |
| Shortcuts | Ctrl+Alt+T: dconf `local` database, `/etc/dconf/db/local.d/01-wisp-shortcuts` (`ptyxis --new-window`); Super+E media-keys `home`; Super+V GPaste `show-history`; notification list `toggle-message-tray` Super+N / Super+M; GPaste `upload` off | D-7.04-15 |
| Icons | Wisp and Wisp Store hicolor icons scaled to Yaru's size (about 220 of 256 px) | D-7.04-11 |
| Tested against | Headless GNOME Shell 46 (Ubuntu 24.04, Ubuntu Dock = Dash to Dock) in the cloud: the Wisp menu, the dock's light and dark look with the new settings (renders in the project files `wisp-dock-v3/`); Fedora 45 packages, schemas and e.g.o pins read by a one-off GitHub Actions probe; not booted on GNOME 51 yet | |

## 2026-12-09 · Phase 1.05 apt and pacman

| What | Value | Decision |
|---|---|---|
| Distrobox | Fedora package `distrobox` (1.8.2.6 in Fedora 45 on 9 Dec 2026), podman from the Silverblue base | D-1.05-1 |
| Ubuntu box | container `ubuntu`, image `docker.io/library/ubuntu:26.04` (Docker Hub official) | D-1.05-3 |
| Arch box | container `arch`, image `docker.io/library/archlinux:latest`, made with `--additional-packages "git base-devel"`; yay and paru from the AUR (`yay-bin`, `paru-bin`) on first use | D-1.05-2 |
| BoxBuddy | Flathub `io.github.dvlv.boxbuddyrs` (MIT), in `wisp.preinstall` | D-1.05-1 |
| Exports | `distrobox-export --app <desktop file> --export-label "(Ubuntu)"` into `~/.local/share/applications/<box>-<file>`; `--bin <path> --export-path ~/.local/share/wisp/boxes/bin` (end of PATH) | D-1.05-2 |
| State | `~/.local/share/wisp/boxes/<box>/state.json` (container id, what the box held when made, what it exported) | D-1.05-2 |
| Tested against | `python3 -m unittest discover -s tests`: 491 OK (17 skipped), with fake podman and distrobox; box-state.sh against Ubuntu 24.04's real apt-mark and dpkg; the terminal names in bash. Real boxes only in the VM (the cloud can't reach the registries) | |


## 10 Dec 2026: GNOME Shell 51 check for the spotlight

| Item | Value | Ref |
|---|---|---|
| GNOME Shell in Fedora 45 | 51.1 (mutter 51.1, gjs 1.90.2) | |
| Removed in GNOME 51, used by the spotlight | `Clutter.get_default_backend()` (now `global.stage.get_context().get_backend()`), `Clutter.Settings.get_default()` (now `global.stage.get_context().get_settings()`); old calls kept only as fallback for GNOME 46 | `tests/test_wisp_gnome51.py` |
| Headless check | `quay.io/fedora/fedora:45` + gnome-shell + python3-dbusmock (logind template on a system bus), `gnome-shell --headless --wayland --no-x11 --unsafe-mode --virtual-monitor 1280x800` in `dbus-run-session`, Super tap by `global.display.emit('overlay-key')` over `org.gnome.Shell.Eval` | |

## 2026-12-15 · December audit remediation
- Store directly uses already-locked semver 1.0.28 for prerelease/build precedence.
- checks.yml adds headless Rust test jobs with GTK/WebKit development dependencies; not executed yet because branch publication requires approval.
- Standalone temporary Rust toolchain used for source syntax and pure-function testing; no compiler or runtime added to Wisp image.

2026-12-15 verification: user approved push; draft PR #57. checks run 49663845038 passed at ccba558, including both native Rust suites (Chat 95 passed/3 ignored; Store 40 passed). OS image build 49663845075 still in progress; no release promoted.
