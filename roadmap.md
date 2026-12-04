# roadmap.md — distro

**Status: DRAFT.** A proposed order of work for the user to confirm, reorder or cut. Nothing here is decided until the user says so. The live NEXT step is the first line of `_project-state/current-state.md` and wins over this file. What each feature does is in `product-spec.md`.

Work is split into **Parts** (a big goal) and **Phases** (one step, small enough to finish, test and report on). Phase IDs look like `1.02`. Each finished phase gets a completion report in `_project-state/completions/`. Every phase that changes the system ends with a boot test in the VM on the Ubuntu PC.

## Part 0 — Project setup

| # | Name | What it delivers | Status |
|---|---|---|---|
| 0.01 | Repo | Public repo, README, CLAUDE.md | Done 2026-12-04 |
| 0.02 | Project documents | `_project-state/`, roadmap, open questions, facts, brand | Done 2026-12-04 |
| 0.03 | Product spec | `product-spec.md` from the user's design | Done 2026-12-04 |

## Part 1 — Foundations (a first bootable image)

| # | Name | What it delivers | Needs from the user |
|---|---|---|---|
| 1.01 | Desktop environment | KDE Plasma | Done 2026-12-04 (D-0.00-8) |
| 1.02 | How to build the image | Image-based, Fedora Kinoite 45, Universal Blue template | Done 2026-12-04 (D-0.00-10) |
| 1.03 | Test VM | A VM on the Ubuntu PC that boots test images, and a way to get images from the Mac to it | Hypervisor choice, access to the Ubuntu PC |
| 1.04 | First bootable image | The recipe in this repo, a GitHub Actions build of a plain Kinoite image and ISO, booting in the VM | Signing key added as a GitHub secret; init confirmation |

## Part 2 — Search bar and agent basics

| # | Name | What it delivers |
|---|---|---|
| 2.01 | AI app architecture | What the AI app and its agent are built with, and which models and providers (the user decides) |
| 2.02 | Super-key search bar | Opens apps and files; sends sentences to the AI app |
| 2.03 | Clean chat | The simple chat view talking to the agent |
| 2.04 | Agent actions and safety | The agent can act on the computer, with clear rules for what needs a yes |
| 2.05 | Agent folder | The desktop folder with the agent's documentation and brain, there from first boot |

## Part 3 — The full AI app

| # | Name | What it delivers |
|---|---|---|
| 3.01 | Linked chats | Every chat, however started, saved and visible everywhere |
| 3.02 | Taskbar icon | Yellow, green and gray dots for all chats |
| 3.03 | Widget | Chat names and how long each has been working |
| 3.04 | Full harness | The maximised harness, similar to Nous Research's Hermes Agent |
| 3.05 | API keys, subscription and MCPs | Settings for providers and MCP servers |
| 3.06 | Memory and crons (memory off by default) | Stored in the agent folder |
| 3.07 | Self-building (off by default) | |
| 3.08 | Skill recording | Screen-record a job, send it to the agent, keep the learned skill in the agent folder |

## Part 4 — Onboarding

| # | Name | What it delivers |
|---|---|---|
| 4.01 | Distro onboarding | Ubuntu-style first-run setup, including API key or subscription |
| 4.02 | Agent onboarding chat | The agent introduces itself and asks about personality, the user and how they will use the OS; saves to the agent folder |

## Part 5 — Preinstalled apps

| # | Name | What it delivers |
|---|---|---|
| 5.01 | App list | The user chooses every preinstalled app, one by one |
| 5.02 | Image with the apps | Built into the image and tested |

## Part 6 — App store (standalone, all distros)

| # | Name | What it delivers |
|---|---|---|
| 6.01 | App store design | Repo, tooling and the source of the app list (the user decides) |
| 6.02 | App store | Open-source apps only; Download and Send to agent buttons |
| 6.03 | Default store on the distro | Preinstalled and set as the default |

## Part 7 — Branding

| # | Name | What it delivers |
|---|---|---|
| 7.01 | Name and logo | The user picks the name; logo made |
| 7.02 | Wallpapers and icon pack | |
| 7.03 | Themes | Terminal, file manager and AI app themes |
| 7.04 | Boot and installer branding | Boot splash, login screen, installer |

## Later

- File manager changes
- Browser changes
- Theme switching
- Licence, release process and a public download
