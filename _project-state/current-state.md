NEXT: Boot the first GNOME (Silverblue 45) build in the VirtualBox test VM on the Ubuntu PC and report what works. Then close Phases 1.03 and 1.04 with completion reports.

# current-state.md — distro (working name)

Last updated: 2026-12-04 (first image, ISO and VM disk built)

This file is the snapshot of where the project stands **right now**. Update it at the end of every step. When it disagrees with another document about what exists, check the repo and fix whichever is wrong.

## Summary (plain language)

- **What exists.** A public GitHub repo (github.com/DinovLazar/distro) with a README, CLAUDE.md, a product spec (`product-spec.md`) and this set of project documents. A plain, unchanged Fedora image now builds (Silverblue 45 from D-1.03-1; the first build was Kinoite 45) on GitHub (`ghcr.io/dinovlazar/distro:latest`, signed), and a hand-run workflow makes an installer ISO and a qcow2 VM disk. The Kinoite build booted in a VirtualBox VM on the Ubuntu PC on 2026-12-04. There is no chat bar or other code.
- **What is decided.** The name Wisp and its look (D-7.02-1 to 5), Fedora as the base, GNOME as the desktop (D-1.03-1, replaced KDE Plasma), an image-based build from Fedora Silverblue 45 with the Universal Blue template, x86_64 only, open source, development on the Mac and testing in a VM on the Ubuntu PC. The user picks every preinstalled app. Memory and self-building will be off by default. See `decisions.md`.
- **What is not decided.** Licence, the init system (to confirm), every preinstalled app, which AI models and providers the agent uses, and the rest of the branding (wallpapers, icons, dark theme, other themes). Name, logo, fonts and style are chosen: see `design/design-language.md`. See `open-questions.md`.

## Built

| Area | State |
|---|---|
| Repo and docs | Done. README, CLAUDE.md, product spec, project-state files, roadmap, facts, brand placeholder |
| Build system (making an ISO or image) | Working: image on every push and daily; ISO and qcow2 by hand (run 47358449784, 4 Dec 2026). Not booted yet |
| Test VM on the Ubuntu PC | Not started |
| Desktop environment | GNOME (stock Silverblue 45) chosen after testing Kinoite in the VM, D-1.03-1 |
| 1. Built-in AI: spotlight, taskbar dots, widget | Not started |
| 2. Chat-view | Not started |
| 3. Extended-view (harness mode) | Not started |
| 5. Agent folder and projects folder | Not started |
| Skill recording | Not started |
| Agent actions on the computer | Not started |
| Memory and self-building (off by default) | Not started |
| 6. Distro look (name, logo, wallpapers, icons, apps, themes) | Name Wisp and the Prompt logo chosen; fonts, light colours, soft style and app style set in `design/` (Phase 7.02 closed). Wallpapers postponed. Nothing in the image yet |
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
