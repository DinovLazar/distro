NEXT: Not chosen yet. The user picks the first real step. The likely candidates are in `roadmap.md` (Part 1) and `open-questions.md`; the desktop environment is the decision most later work depends on.

# current-state.md — distro (working name)

Last updated: 2026-12-04 (project documentation written)

This file is the snapshot of where the project stands **right now**. Update it at the end of every step. When it disagrees with another document about what exists, check the repo and fix whichever is wrong.

## Summary (plain language)

- **What exists.** A public GitHub repo (github.com/DinovLazar/distro) with a README, CLAUDE.md and this set of project documents. Nothing is built yet: there is no image, no installer, no chat bar and no code.
- **What is decided.** Fedora as the base, x86_64 only, open source, development on the Mac and testing in a VM on the Ubuntu PC. The user picks every preinstalled app. Memory and self-building will be off by default. See `decisions.md`.
- **What is not decided.** Desktop environment, name, licence, how the image is built, package manager and init (to ask, even though Fedora ships its own), every preinstalled app, which AI models and providers the agent uses, and all branding. See `open-questions.md`.

## Built

| Area | State |
|---|---|
| Repo and docs | Done. README, CLAUDE.md, project-state files, roadmap, facts, brand placeholder |
| Build system (making an ISO or image) | Not started |
| Test VM on the Ubuntu PC | Not started |
| Desktop environment | Not chosen |
| Super-key chat bar | Not started |
| Full chat app (chats, API keys, MCPs) | Not started |
| Agent actions on the computer | Not started |
| Memory and self-building (off by default) | Not started |
| Branding (name, logo, wallpapers, icons, themes) | Not started |
| Onboarding flow | Not started |
| App store with "agent command" installs | Not started |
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
