NEXT: Boot-test in the VM once the image is built. Phases 2.02 to 2.05: tap Super, double-tap Super, open an app and a file, send a few prompts (needs Hermes set up per the extension README, with the wisp-autonomy plugin turned on and the `voice` extra) and watch the dots: white while working, green when done, gray after you open it, yellow and blinking when Will asks for a yes. Hover or click the dots for the chat widget. Ask Will to install an app and to delete a file: the allow/deny popup should drop down under the dots. Phase 3.01: open "Wisp" from the apps view, chat with Will, add a file, folder and picture, record a voice message (the speech model downloads the first time), and say yes or no to a delete inside the chat. Phase 3.02: click a working chat in the widget (it opens in the Wisp app and keeps streaming), press "Show all chats" (the app opens in extended-view with every chat on the left), send a message from the app and watch its dot, and check that a question asks in the app while it is in front and over the dots when it is not. Phase 3.03: press the top-left button in a chat (and Ctrl+B): the window should grow out on both sides with the chat staying put, chats on the left, greyed harness parts on the right; press it again and the window should go back exactly; try it near a screen edge, on a maximised window and on a window too wide to fit. Check the Ubuntu-style top bar and tray icons in the same boot, that Blur my Shell is on (the overview shows a blurred wallpaper, the top bar stays black), and that Yaru icons show in the app grid, Files and the dash; then try `gsettings set org.gnome.desktop.interface icon-theme 'Wisp-Flat'` (or `'Wisp-Facet'`). Phase 4.01: in extended-view, check New chat, Projects and Chats on the left; on the right the harness parts under Work, Will and Setup; click each one (its page opens inside the panel), go back with the arrow and with Esc. Phase 4.02: in extended-view, rename, pin, move and delete a chat from its "…" menu and by right-clicking; make a new project (its folder should appear in ~/Projects), start a chat in it and ask Will where it is working, write notes for Will and check that Will follows them, move an old chat in and out, open the folder from the project page, and remove the project (its chats and folder stay). Phase 4.03 (Hermes must be in the image or set up by hand): in extended-view open Crons, make a job with the form ("every 2m" is quick to test), watch its taskbar dot go white then green and a notification pop up, click it (the run opens in the app, read-only), pause, resume, run now and delete a job; try "Or just ask Will in a chat". Open Skills: switch a skill off and on, add one from "Add skills" (try an official one and a community one), press "Teach Will a new skill". Open Plugins: switch disk-cleanup on and off, try turning off Wisp autonomy (it should ask first), add a plugin from the catalog. Then file the completion reports for Phases 2.02 to 2.05, 3.01 to 3.03, 4.01, 4.02 and 4.03, and move to 4.04 (settings, usage, activity and phone chat).

# current-state.md — distro (working name)

Last updated: 2026-12-05 (Phases 2.02 to 2.05, the Phase 3.01 chat-view, Phase 3.02 linked chats, the Phase 3.03 switch button, the Phase 4.01 side panels, Phase 4.02 old chats and projects and Phase 4.03 crons, skills and plugins built, Blur my Shell preinstalled (D-7.01-1), waiting for the VM test)

This file is the snapshot of where the project stands **right now**. Update it at the end of every step. When it disagrees with another document about what exists, check the repo and fix whichever is wrong.

## Summary (plain language)

- **What exists.** A public GitHub repo (github.com/DinovLazar/distro) with a README, CLAUDE.md, a product spec (`product-spec.md`) and this set of project documents. A plain, unchanged Fedora Silverblue 45 (GNOME) image now builds on GitHub (`ghcr.io/dinovlazar/distro:latest`, signed), and a hand-run workflow makes an installer ISO and a qcow2 VM disk. Both the earlier Kinoite (KDE) build and the plain GNOME build boot in the VirtualBox VM on the Ubuntu PC (Phase 1.04 closed). Known issues: bootloader-update.service fails each boot, a vmwgfx warning, and no default locale. The first Wisp code is in the image recipe: the Super spotlight and the taskbar dots, a GNOME Shell extension (Phases 2.02 and 2.03), tested in a headless GNOME Shell 46 session in the cloud but not yet in the VM. Will's engine (Hermes Agent) is not in the image yet; for testing it is installed by hand.
- **What is decided.** The name Wisp and its look (D-7.02-1 to 5), Fedora as the base, GNOME as the desktop (stock for now; polish target macOS / Ubuntu level), an image-based build from Fedora Silverblue 45 with the Universal Blue template, x86_64 only, open source, development on the Mac and testing in a VM on the Ubuntu PC. The user picks every preinstalled app. Memory and self-building will be off by default. The AI app plan (Phase 2.01): providers, an engine built on Hermes Agent, a Tauri chat app, a GNOME Shell extension for the spotlight, dots, widget and allow/deny popups, and three autonomy levels (D-2.01-1 to 4). See `decisions.md`.
- **What is not decided.** Licence, the init system (to confirm), every preinstalled app, and the rest of the branding (wallpapers, dark theme, other themes). Name, logo, fonts and style are chosen: see `design/design-language.md`. See `open-questions.md`.

## Built

| Area | State |
|---|---|
| Repo and docs | Done. README, CLAUDE.md, product spec, project-state files, roadmap, facts, brand placeholder |
| Build system (making an ISO or image) | Working: image on every push and daily; ISO and qcow2 by hand (GNOME run 47425141854, 4 Dec 2026). The plain GNOME build boots in the VM (Phase 1.04 closed) |
| Test VM on the Ubuntu PC | In use: distro-gnome and distro-kde (comparison) in VirtualBox |
| Desktop environment | GNOME, stock except an Ubuntu-style top bar with tray icons (D-7.04-1, D-7.04-2, waiting for the VM test) and Blur my Shell, which blurs the overview and lock screen (D-7.01-1, waiting for the VM test). Left dock later (Q30). KDE Plasma tried and dropped 2026-12-04 |
| 1. Built-in AI: spotlight, taskbar dots, widget | Spotlight v0.1 (D-2.02-1, D-2.02-2) and taskbar dots (D-2.03-1) built, tested in a headless GNOME Shell 46 session with a stand-in engine, waiting for the VM test. The chat widget (D-2.04-1, calm-list look D-2.04-2) drops down from the dots; clicking a chat opens it in the Wisp app and "Show all chats" opens its All chats list (Phase 3.02). Allow/deny popups (D-2.05-1, D-2.05-2) built: they drop down under the dots without taking the keyboard, with Deny / Allow / Always allow. Tested end to end in a headless GNOME Shell 46 against a real Hermes Agent with a stand-in model |
| 2. Chat-view | Phase 3.01 built (D-3.01-1 to 5): the Tauri + Svelte app `apps/wisp-chat/`, launcher "Wisp", compiled in the image build. One clean chat with Will, Markdown answers, stop, allow/deny inside the chat, files, folders and pictures, voice messages turned into text on the PC, a model and effort picker (D-3.01-5). Tested in the cloud against Hermes with a stand-in model (not real speech-to-text); waiting for the VM test. Phase 3.02 linked chats built (D-3.02-1 to 3): the widget opens chats in the app (live if Will is still on them), "Show all chats" opens an All chats list, chats from the app get dots. Tested in a headless GNOME Shell 46 with Hermes and a stand-in model; waiting for the VM test. Phase 3.03 switch button built (D-3.03-1 to 3): the top-left button or Ctrl+B opens extended-view, the window grows out on both sides; waiting for the VM test |
| 3. Extended-view (harness mode) | Phase 4.01 side panels built (D-4.01-1 to 4), waiting for the VM test: left panel New chat, Projects (built in 4.02) and every chat; right panel Crons, Activity, Usage, Skills, Plugins, Memory, Self-building, Settings and Phone chat under three headings, each opening as a page inside the panel that says what it will hold and which phase brings it (4.03 to 4.06). Phase 4.02 old chats and projects built (D-4.02-1 to 5), waiting for the VM test: each chat's menu renames, pins, moves or deletes it; a project is a folder with its chats (`~/Projects/<name>` for now), with its own New chat and notes Will reads in every chat. Phase 4.03 crons, skills and plugins built (D-4.03-1 to 6), waiting for the VM test: the Crons page makes jobs from a short form or a chat, pauses, runs and deletes them and opens their runs; a finished run gets a green taskbar dot and a notification; Skills switches skills on and off, adds them from the official skills and community hubs (safety-scanned) and asks Will to make new ones; Plugins switches add-ons on and off and adds them from Hermes's catalog or a GitHub link. Tested against stand-ins for Hermes (the cloud could not install Hermes this time), not against a real Hermes yet |
| 5. Agent folder and projects folder | Projects folder started by Phase 4.02: each project gets a folder in `~/Projects` for now (D-4.02-1, Q23 open). Agent folder not started |
| Skill recording | Not started |
| Agent actions on the computer | Hermes Agent's own tools (shell, files, browser, computer use). The Careful / Balanced / Free rules (D-2.01-4) are the `wisp-autonomy` Hermes plugin (D-2.05-3), in the image under `/usr/share/wisp/hermes-plugins/` but turned on by hand until Hermes ships in the image. Free folders wait for Q20 and Q23 |
| Memory and self-building (off by default) | Not started |
| 6. Distro look (name, logo, wallpapers, icons, apps, themes) | Name Wisp and the Prompt logo chosen; the character Will (fox, and the AI agent's name) drawn and animated in `design/character/`; fonts, light colours, soft style and app style set in `design/` (Phase 7.02 closed). Yaru icons by default, with Wisp Flat and Wisp Facet as options (D-7.03-4 to D-7.03-6, waiting for the VM test); wallpapers in their own PR |
| Onboarding (distro setup, then agent chat) | Not started |
| 4. App store (standalone, all distros, Send to agent) | Not started |
| File manager and browser changes | Not started |

## Machines

| Machine | Role |
|---|---|
| Mac (`~/Projects/distro`) | All development, git, Claude Code |
| Ubuntu PC (user-OptiPlex-3000) | Runs the distro in a VM for testing. Nothing else |

## Owed by the user

Things only the user can do or decide. Remove a line when it is done.

- Pick the first step to work on.
- Answer the open questions as each one comes up (`open-questions.md`).

## Placeholder register

Every visible placeholder anywhere in the project (`[PLACEHOLDER: …]`) is listed here until it is filled.

| Where | What is missing |
|---|---|
| `facts.md` | Distro name, tagline, licence |
| `brand.md` | Everything: logo, colours, fonts, wallpapers, icon pack, themes |
