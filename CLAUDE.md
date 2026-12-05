# CLAUDE.md

Guidance for Claude Code working in this repository.

## Project

An AI-powered, Fedora-based Linux distro, built step by step with the user's input at every step. See README.md for the concept and `product-spec.md` for the detailed design.

- Super opens a Spotlight-like search bar: apps and files open, sentences go to the AI agent, which can act on the whole computer. The AI app has a clean chat, a widget, taskbar progress dots and a full harness; all chats are linked. Details in `product-spec.md`.
- Memory and self-building exist but are off by default.
- Later: themes, an app store with "agent command" installs, file manager and browser changes.
- Planned branding: logo, wallpapers, icon packs, terminal and file manager themes, AI app themes, custom onboarding flow.
- Goals: portfolio piece, fun to build, used daily by the user. Open source.
- Audience: AI builders, Jarvis fans, people with little PC skill.

## Decisions so far

- Base: Fedora.
- Architecture: x86_64 only. No ARM.
- Desktop environment: GNOME, stock for now (D-1.01-2; KDE Plasma was dropped). Do not customise GNOME until the user asks. Asked so far: an Ubuntu-style top bar with tray icons (D-7.04-1, D-7.04-2); a left dock is for later (Q30). Preinstalled: Blur my Shell, blurring only the overview and lock screen (D-7.01-1). Polish target: macOS / Ubuntu level.
- Name: Wisp (wordmark lowercase `wisp`). Logo: the Prompt mark. Fonts: Inter + JetBrains Mono. Style: soft + depth, light. Rules in `design/design-language.md`.
- Character: Will, a low-poly fox made of light, is the AI agent (D-7.02-7, D-7.02-8). Rules in `design/character/README.md`.
- AI (Phase 2.01): providers by API key (Claude, OpenAI, Gemini, OpenRouter), Sign in with ChatGPT, local models, and Claude Pro/Max only through the official Claude Code program, never a Wisp-made Claude login (D-2.01-1). Engine built on Hermes Agent, every screen Wisp's own (D-2.01-2). Chat app in Tauri; spotlight, dots, widget and allow/deny popups in a GNOME Shell extension (D-2.01-3). Autonomy: Careful / Balanced (default) / Free (D-2.01-4).
- Spotlight (Phase 2.02): one tap of Super opens it, a double tap opens GNOME's overview, Super+A the apps view (D-2.02-1). Apple-style results: gray autofill, suggestions below, Tab or mouse to pick, "Ask Will" always the last row (D-2.02-2). Code in `system_files/usr/share/gnome-shell/extensions/wisp-spotlight@dinovlazar.github.io/`.
- Taskbar dots (Phase 2.03): white = working, yellow blinking = needs you, green = answer ready, gray = seen (D-2.03-1). Same extension, `dots.js`.
- Chat widget (Phase 2.04): drops down from the dots on hover or click; 5 newest chats, then "Show all chats" opens the harness app (D-2.04-1). `widget.js`.
- Allow/deny popups (Phase 2.05): drop down under the dots by themselves without taking the keyboard (D-2.05-2); Deny / Allow / Always allow, always-ask steps only Deny / Allow once (D-2.05-1). `approvals.js`. Which steps ask: the `wisp-autonomy` Hermes plugin in `system_files/usr/share/wisp/hermes-plugins/` (D-2.05-3).
- Chat-view (Phase 3.01): Tauri app in `apps/wisp-chat/`, screens in Svelte + TypeScript (D-3.01-1); voice messages become text on the PC with Hermes's local speech-to-text, never an online service (D-3.01-2); compiled inside the image build, launcher "Wisp" (D-3.01-3); a model and effort picker in the message box (D-3.01-5).
- Licence: NOT decided. Do not add a LICENSE file until the user picks one.
- Build: image-based (bootc) from Fedora Silverblue 45, using the Universal Blue template, built on GitHub Actions. Apps mostly as Flatpaks.
- Init system and every preinstalled app: ask the user when we get there.
- Development machine: Mac (this repo lives at ~/Projects/distro on the Mac).
- Test machine: Ubuntu PC, running the distro in a VM. Only the VM runs there.
- Repo: github.com/DinovLazar/distro (public).

## Project documents

Read these before starting any step, and update them before calling a step finished:

- `_project-state/current-state.md` — where things stand; its first line is the NEXT step
- `_project-state/decisions.md` — append-only log of every decision
- `_project-state/00_stack-and-config.md` — append-only stack and versions log
- `_project-state/file-map.md` — every file, one line each
- `_project-state/completions/` — one report per finished phase (copy the template)
- `product-spec.md` — what the distro does, in the user's design
- `roadmap.md` — the order of work (draft until the user confirms it)
- `open-questions.md` — everything still waiting for the user
- `facts.md` and `brand.md` — the only sources for names, wording and branding

## Working rules

- Go one step at a time.
- Ask the user before every significant decision.
- Never choose packages, apps, the licence, the name or the desktop environment on the user's behalf. Present options with a recommendation and let them pick.
- Record each decision in `_project-state/decisions.md` once the user makes it, and update this file's list of decisions.
- A phase is finished only when its completion report is filed and the state files match reality.
