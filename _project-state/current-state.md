NEXT: Boot-test the spotlight (Phase 2.02) in the VM once this PR's image is built: tap Super, double-tap Super, open an app and a file, send a prompt (needs Hermes set up per the extension README). Check the Ubuntu-style top bar and tray icons in the same boot. Then file Part-2-Phase-02-Completion.md and move to Phase 2.03 (taskbar dots, Q15 first). Phase 1.04's completion report is owed if the VM boot thread has not filed it.

# current-state.md — distro (working name)

Last updated: 2026-12-05 (Phase 2.02 spotlight and the Ubuntu-style top bar built, waiting for the VM test)

This file is the snapshot of where the project stands **right now**. Update it at the end of every step. When it disagrees with another document about what exists, check the repo and fix whichever is wrong.

## Summary (plain language)

- **What exists.** A public GitHub repo (github.com/DinovLazar/distro) with a README, CLAUDE.md, a product spec (`product-spec.md`) and this set of project documents. A plain, unchanged Fedora Silverblue 45 (GNOME) image now builds on GitHub (`ghcr.io/dinovlazar/distro:latest`, signed), and a hand-run workflow makes an installer ISO and a qcow2 VM disk. The earlier Kinoite (KDE) build was booted in the VirtualBox VM; the user then switched to GNOME. The first Wisp code is in the image recipe: the Super spotlight, a GNOME Shell extension (Phase 2.02), tested in a headless GNOME Shell 46 session in the cloud but not yet in the VM. Will's engine (Hermes Agent) is not in the image yet; for testing it is installed by hand.
- **What is decided.** The name Wisp and its look (D-7.02-1 to 5), Fedora as the base, GNOME as the desktop (stock for now; polish target macOS / Ubuntu level), an image-based build from Fedora Silverblue 45 with the Universal Blue template, x86_64 only, open source, development on the Mac and testing in a VM on the Ubuntu PC. The user picks every preinstalled app. Memory and self-building will be off by default. The AI app plan (Phase 2.01): providers, an engine built on Hermes Agent, a Tauri chat app, a GNOME Shell extension for the spotlight, dots, widget and allow/deny popups, and three autonomy levels (D-2.01-1 to 4). See `decisions.md`.
- **What is not decided.** Licence, the init system (to confirm), every preinstalled app, and the rest of the branding (wallpapers, icons, dark theme, other themes). Name, logo, fonts and style are chosen: see `design/design-language.md`. See `open-questions.md`.

## Built

| Area | State |
|---|---|
| Repo and docs | Done. README, CLAUDE.md, product spec, project-state files, roadmap, facts, brand placeholder |
| Build system (making an ISO or image) | Working: image on every push and daily; ISO and qcow2 by hand (run 47358449784, 4 Dec 2026). Not booted yet |
| Test VM on the Ubuntu PC | Not started |
| Desktop environment | GNOME, stock except an Ubuntu-style top bar with tray icons (D-7.04-1, D-7.04-2, waiting for the VM test). Left dock later (Q30). KDE Plasma tried and dropped 2026-12-04 |
| 1. Built-in AI: spotlight, taskbar dots, widget | Spotlight v0.1 built (D-2.02-1, D-2.02-2), waiting for the VM test; a single stand-in dot and a notification show Will's answer until the dots (2.03), widget (2.04) and chat-view exist. Dots and widget not started |
| 2. Chat-view | Not started |
| 3. Extended-view (harness mode) | Not started |
| 5. Agent folder and projects folder | Not started |
| Skill recording | Not started |
| Agent actions on the computer | Not started |
| Memory and self-building (off by default) | Not started |
| 6. Distro look (name, logo, wallpapers, icons, apps, themes) | Name Wisp and the Prompt logo chosen; the character Will (fox, and the AI agent's name) drawn and animated in `design/character/`; fonts, light colours, soft style and app style set in `design/` (Phase 7.02 closed). Wallpapers postponed. Nothing in the image yet |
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
