# roadmap.md — distro

**Status: DRAFT.** This is a proposed order of work for the user to confirm, reorder or cut. Nothing here is decided until the user says so. The live NEXT step is the first line of `_project-state/current-state.md` and wins over this file.

Work is split into **Parts** (a big goal) and **Phases** (one step, small enough to finish, test and report on). Phase IDs look like `1.02`. Each finished phase gets a completion report in `_project-state/completions/`.

Every phase that changes the system ends with a boot test in the VM on the Ubuntu PC.

## Part 0 — Project setup

| # | Name | What it delivers | Status |
|---|---|---|---|
| 0.01 | Repo | Public repo, README, CLAUDE.md | Done 2026-12-04 |
| 0.02 | Project documents | `_project-state/`, roadmap, open questions, facts, brand | Done 2026-12-04 (waiting for the user's review) |

## Part 1 — Foundations (decisions and a first bootable image)

| # | Name | What it delivers | Needs from the user |
|---|---|---|---|
| 1.01 | Desktop environment | The user picks the desktop, after a comparison of the options for a Super-key chat bar | The choice |
| 1.02 | How to build the image | The user picks how the distro image is built (and from which Fedora release and variant) | The choice |
| 1.03 | Test VM | A VM on the Ubuntu PC that can boot test images, and a way to get images from the Mac to it | Hypervisor choice, access to the Ubuntu PC |
| 1.04 | First bootable image | A plain image built the chosen way, booting to the chosen desktop in the VM | Package manager and init confirmation |

## Part 2 — The chat bar

| # | Name | What it delivers |
|---|---|---|
| 2.01 | Chat bar design | How the bar looks and behaves, and what it is built with (the user decides) |
| 2.02 | Super key opens the bar | A bar that opens on Super and talks to an AI model |
| 2.03 | Agent actions | The agent can act on the computer (run commands, open apps, change settings) with clear permission prompts |
| 2.04 | Safety | What the agent may do without asking, what always needs a yes, and how to undo |

## Part 3 — The full chat app

| # | Name | What it delivers |
|---|---|---|
| 3.01 | Maximised view | The bar grows into a full chat app |
| 3.02 | Chat history | Old chats, saved and searchable |
| 3.03 | API keys and providers | Adding and storing API keys safely |
| 3.04 | MCP servers | Adding and managing MCPs |
| 3.05 | Memory (off by default) | Opt-in memory |
| 3.06 | Self-building (off by default) | Opt-in ability for the agent to change and extend the system |

## Part 4 — Preinstalled apps

| # | Name | What it delivers |
|---|---|---|
| 4.01 | App list | The user chooses every preinstalled app, one by one |
| 4.02 | Image with the apps | The chosen apps built into the image and tested |

## Part 5 — Branding and onboarding

| # | Name | What it delivers |
|---|---|---|
| 5.01 | Name and logo | The user picks the name; logo made |
| 5.02 | Wallpapers and icon pack | |
| 5.03 | Themes | Terminal, file manager and AI app themes |
| 5.04 | Onboarding flow | An easy first-boot setup for people with little PC skill |
| 5.05 | Boot and installer branding | Boot splash, login screen, installer |

## Later

- App store with "agent command" installs
- File manager changes
- Browser changes
- Theme switching
- Licence, release process and a public download
