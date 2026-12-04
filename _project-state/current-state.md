NEXT: Proposed, waiting for the user's yes: Phase 1.04 part 1, put the Universal Blue template's recipe and build workflow in this repo and get GitHub to build a plain Fedora Kinoite 45 image and ISO. Then 1.03, the test VM on the Ubuntu PC.

# current-state.md — distro (working name)

Last updated: 2026-12-04 (product spec restructured into the six parts)

This file is the snapshot of where the project stands **right now**. Update it at the end of every step. When it disagrees with another document about what exists, check the repo and fix whichever is wrong.

## Summary (plain language)

- **What exists.** A public GitHub repo (github.com/DinovLazar/distro) with a README, CLAUDE.md, a product spec (`product-spec.md`) and this set of project documents. Nothing is built yet: there is no image, no installer, no chat bar and no code.
- **What is decided.** Fedora as the base, KDE Plasma as the desktop, an image-based build from Fedora Kinoite 45 with the Universal Blue template, x86_64 only, open source, development on the Mac and testing in a VM on the Ubuntu PC. The user picks every preinstalled app. Memory and self-building will be off by default. See `decisions.md`.
- **What is not decided.** Name, licence, the init system (to confirm), every preinstalled app, which AI models and providers the agent uses, and all branding. See `open-questions.md`.

## Built

| Area | State |
|---|---|
| Repo and docs | Done. README, CLAUDE.md, product spec, project-state files, roadmap, facts, brand placeholder |
| Build system (making an ISO or image) | Chosen (Kinoite 45, Universal Blue template); not set up |
| Test VM on the Ubuntu PC | Not started |
| Desktop environment | KDE Plasma chosen; nothing built |
| 1. Built-in AI: spotlight, taskbar dots, widget | Not started |
| 2. Chat-view | Not started |
| 3. Extended-view (harness mode) | Not started |
| 5. Agent folder and projects folder | Not started |
| Skill recording | Not started |
| Agent actions on the computer | Not started |
| Memory and self-building (off by default) | Not started |
| 6. Distro look (name, logo, wallpapers, icons, apps, themes) | Not started |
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
