NEXT: Boot-test Phases 2.02 to 2.05 in the VM once the image is built: tap Super, double-tap Super, open an app and a file, send a few prompts (needs Hermes set up per the extension README, with the wisp-autonomy plugin turned on) and watch the dots: white while working, green when done, gray after you open it, yellow and blinking when Will asks for a yes. Hover or click the dots for the chat widget. Ask Will to install an app and to delete a file: the allow/deny popup should drop down under the dots (Deny / Allow / Always allow, or Deny / Allow once for the delete). Check the Ubuntu-style top bar and tray icons in the same boot, and that the Yaru icons show in the app grid, Files and the dash; then try Wisp Flat and Wisp Facet with `gsettings set org.gnome.desktop.interface icon-theme 'Wisp-Flat'` (or `'Wisp-Facet'`). Then file the completion reports for Phases 2.02 to 2.05 and move to Part 3 (chat-view).

# current-state.md — distro (working name)

Last updated: 2026-12-05 (Phase 2.02 spotlight, the Ubuntu-style top bar, the Phase 2.03 taskbar dots, the Phase 2.04 chat widget and the Phase 2.05 allow/deny popups built, waiting for the VM test)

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
| Desktop environment | GNOME, stock except an Ubuntu-style top bar with tray icons (D-7.04-1, D-7.04-2, waiting for the VM test). Left dock later (Q30). KDE Plasma tried and dropped 2026-12-04 |
| 1. Built-in AI: spotlight, taskbar dots, widget | Spotlight v0.1 (D-2.02-1, D-2.02-2) and taskbar dots (D-2.03-1) built, tested in a headless GNOME Shell 46 session with a stand-in engine, waiting for the VM test. The chat widget (D-2.04-1) drops down from the dots; until chat-view exists, clicking a chat shows its answer as a notification, and "Show all chats" waits for the harness app (Part 4). Allow/deny popups (D-2.05-1, D-2.05-2) built: they drop down under the dots without taking the keyboard, with Deny / Allow / Always allow. Tested end to end in a headless GNOME Shell 46 against a real Hermes Agent with a stand-in model |
| 2. Chat-view | Not started |
| 3. Extended-view (harness mode) | Not started |
| 5. Agent folder and projects folder | Not started |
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
