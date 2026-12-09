# roadmap.md — distro

**Status: DRAFT.** A proposed order of work for the user to confirm, reorder or cut. Nothing here is decided until the user says so. The live NEXT step is the first line of `_project-state/current-state.md` and wins over this file. What each feature does is in `product-spec.md`. Parts 2 to 7 follow the user's six parts of the distro (Part 1 is the foundation they all sit on).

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
| 1.01 | Desktop environment | GNOME, stock for now (KDE Plasma tried and dropped) | Done 2026-12-04 (D-1.01-2) |
| 1.02 | How to build the image | Image-based, Fedora Silverblue 45, Universal Blue template | Done 2026-12-04 (D-0.00-10) |
| 1.03 | Test VM | VirtualBox VM on the Ubuntu PC | In use 2026-12-04 |
| 1.04 | First bootable image | The recipe in this repo, a GitHub Actions build of a plain Silverblue image and ISO, booting in the VM | Done 2026-12-04 (boots in VirtualBox) |
| 1.05 | apt and pacman | Built 2026-12-09 (D-1.05-1 to 4), waiting for the VM test: `sudo apt install` and `pacman -S` (and yay for the AUR) install into Ubuntu 26.04 and Arch boxes made with Distrobox on first use; their apps show in the app grid; BoxBuddy preinstalled | Picked 2026-12-09: build it in, Ubuntu 26.04 LTS (D-1.05-1, D-1.05-3) |

## Part 2 — The built-in AI (spotlight, dots, widget)

| # | Name | What it delivers |
|---|---|---|
| 2.01 | AI app architecture | Done 2026-12-04: providers, Hermes Agent engine, Tauri chat app, GNOME Shell extension, autonomy levels (D-2.01-1 to 4) |
| 2.02 | Spotlight | Built 2026-12-05 (D-2.02-1, D-2.02-2), waiting for the VM test: Super tap opens it, double tap the overview; apps and files open; a prompt plus Enter starts a chat in Hermes Agent |
| 2.03 | Taskbar dots | The prompt animates into the taskbar's right corner as a dot; two rows of dots, coloured by progress |
| 2.04 | Small widget | Opens on hover or click over the dots; active and recent chats; click opens chat-view |
| 2.05 | Agent actions and safety | Built 2026-12-05 (D-2.05-1 to 3), waiting for the VM test: allow/deny popups under the dots (Deny, Allow, Always allow), and the Careful / Balanced / Free rules as a Hermes plugin |
| 2.06 | Will's hands | Built 2026-12-06 (D-2.06-1 to 4), waiting for the VM test: Will sees and uses the GNOME desktop through the Wisp extension (screenshots, clicks, typing, a glow with Stop) and reads windows through Hermes's computer_use; browses with Hermes's own Chromium; searches the web for free, with a key optional in Settings |

## Part 3 — Chat-view

| # | Name | What it delivers |
|---|---|---|
| 3.01 | Clean chat | Built 2026-12-05 (D-3.01-1 to 5), waiting for the VM test: one chat, no side panels; add folder, file, image, voice message; model and effort picker (`apps/wisp-chat/`) |
| 3.02 | Linked chats | Built 2026-12-05 (D-3.02-1 to 3), waiting for the VM test: every chat, however started, opens in the Wisp app (live if Will is still on it); All chats list; chats from the app get taskbar dots |
| 3.03 | Switch button | Built 2026-12-05 (D-3.03-1 to 3), waiting for the VM test: the top-left button (or Ctrl+B) turns chat-view into extended-view, the window grows out on both sides, chats panel on the left, the harness parts (greyed until Part 4) on the right |

## Part 4 — Extended-view (harness mode)

| # | Name | What it delivers |
|---|---|---|
| 4.01 | Side panels | Built 2026-12-05 (D-4.01-1 to 4), waiting for the VM test: left panel New chat, Projects (built in 4.02), Chats; right panel the harness parts in three groups (Work, Will, Setup), each opening as a page inside the panel |
| 4.02 | Old chats and projects | Built 2026-12-05 (D-4.02-1 to 5), waiting for the VM test: rename, pin, move and delete chats from their menu; a project is a folder with its chats (`~/Projects/<name>` for now), its own New chat and notes Will reads in every chat |
| 4.03 | Crons, plugins and skills | Skills added by D-4.01-2. Built 2026-12-05 (D-4.03-1 to 6), waiting for the VM test |
| 4.04 | Settings, usage, activity and phone chat | API keys or subscription, MCPs, and more; Usage, Activity and Phone chat added by D-4.01-2. Built 2026-12-06 (D-4.04-1 to 6), waiting for the VM test |
| 4.05 | Memory (off by default) | Built 2026-12-06 (D-4.05-1 to 4): the Memory page in extended-view, Hermes's notes on this PC, off by default |
| 4.06 | Self-building (off by default) | Built 2026-12-06 (D-4.06-1 to 3): one switch for Will improving Wisp (add-ons and fixes, each asked first, Undo on the page) and himself (skill learning); off keeps what he built. Waiting for the VM test |
| 4.07 | Skill recording | Built 2026-12-06 (D-4.07-1 to 4): record a job (steps, screenshots, your voice), check every step, Will saves it as a skill at once; recordings kept on the PC. Waiting for the VM test |

## Part 5 — The app store (standalone, all distros)

| # | Name | What it delivers |
|---|---|---|
| 5.01 | App store design | Done 2026-12-06 (D-5.01-1 to 8): code in `apps/wisp-store/` until the Flathub release, Tauri + Svelte, apps from Flathub and each distro's packages (open-source only, Flathub first), Send to agent copies the prompt on other distros; Skills and Add-ons sections (desktop add-ons and Will's plugins) |
| 5.02 | App store | Built 2026-12-06 (D-5.02-1 to 7), waiting for the VM test: Wisp Store in `apps/wisp-store/`, sidebar layout, Home from Flathub's lists, Apps, Skills, Add-ons, search, item pages with Download and Send to agent, Installed and Updates; installs from Flathub, the distro's packages (PackageKit, rpm-ostree on Wisp), the skills hubs, extensions.gnome.org and Hermes's plugin catalog; in the image next to GNOME Software |
| 5.03 | Default store on the distro | Built 2026-12-06 (D-5.03-1, D-5.03-2), waiting for the VM test: Wisp Store opens store links and `.flatpakref` files; GNOME Software stays in the app grid and keeps background updates |

## Part 6 — File management

| # | Name | What it delivers |
|---|---|---|
| 6.01 | Agent folder | Built 2026-12-06 (D-6.01-1 to 4), waiting for the VM test: `~/Will`, pinned in Files, with Will's personality, instructions, how you use Wisp, notebooks, skills, recordings and lists of his crons and MCP apps; the files are live; keys stay hidden |
| 6.02 | Projects folder | Built 2026-12-07 (D-6.02-1 to 4), waiting for the VM test: `~/Projects`, pinned in Files, there from first boot; when a chat turns into new work Will makes a project with its own folder there and says so; opt out with another folder per project or a Settings switch |
| 6.03 | Recent memory and context files | Built 2026-12-09 (D-6.03-1 to 5), waiting for the VM test: `~/Will/Current.md`, what you and Will did lately and where, written by Wisp after each chat with work in it and read by every new chat, older weeks in `~/Will/History/`; `Projects.md` and `Skills.md` lists; each project's hidden `.will` folder with its instructions and recent work, plus its AGENTS.md or CLAUDE.md; memory and Will learning from his work on by default, Will changing Wisp a separate switch, off |
| 6.04 | Old chats for Will | Built 2026-12-09 (D-6.04-1, D-6.04-2), waiting for the VM test: Will lists and reads every old chat (Wisp app, Super bar, phone, scheduled jobs, terminal) by project, source and time; recent-memory lines name their chat; project chats know the project's other chats; Will's chat links open the chat in the Wisp app |

## Part 7 — The distro look and onboarding

| # | Name | What it delivers |
|---|---|---|
| 7.01 | App list | The user chooses every preinstalled app, one by one. Picked: Blur my Shell (D-7.01-1), the app list and Hermes in the image (D-7.01-2 to 14) |
| 7.02 | Name and logo | The user picks the name; logo made |
| 7.03 | Wallpapers and icons | Icons 2026-12-05: Yaru by default, Wisp Flat and Wisp Facet as options (D-7.03-4 to D-7.03-6). Wallpapers 2026-12-06: all 19 in the image, Glass logo wallpaper the default (D-7.03-1 to 3, D-7.03-8) |
| 7.04 | Look and themes | Ubuntu-style top bar and tray icons (built 2026-12-05, D-7.04-1, D-7.04-2); the dock, desktop add-ons, the Wisp menu and small settings (D-7.04-10 to 15, built 2026-12-09, Q30); window effects and smoother motion (D-7.04-3 to 6, built 2026-12-06); terminal, file manager and AI app themes (D-7.04-7 to 9, built 2026-12-08) |
| 7.05 | Boot and installer branding | Boot splash, login screen, installer. Picked 2026-12-08: the Wisp mark with a breathing blue dot (D-7.05-1), the last person's wallpaper blurred on the login screen (D-7.05-2), "Wisp 45" (D-7.05-3), Fedora's installer dressed as Wisp (D-7.05-4), built |
| 7.06 | Onboarding | Ubuntu-style distro setup (API key or subscription), then the agent's introduction chat in chat-view. Picked 2026-12-08: Wisp's own full-screen setup at the first login (D-7.06-2), Standard steps (D-7.06-3), a Look page (D-7.06-4), Claude by API key only (D-7.06-5), Meet Will live with answer cards (D-7.06-6) and its questions (D-7.06-7), built |

## Later

- File manager changes
- Browser changes
- Theme switching
- Licence, release process and a public download
