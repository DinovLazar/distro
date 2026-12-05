# file-map.md — distro

Every meaningful file or folder, one line each. Update on every add, rename or delete. A stale map lies.

## Root
- README.md — what the project is, for visitors to the GitHub repo
- CLAUDE.md — standing rules for Claude Code in this repo; points to the documents below
- product-spec.md — what the distro does, as the user described it
- roadmap.md — the proposed order of work, in Parts and Phases (draft until the user confirms it)
- open-questions.md — every decision still waiting for the user, with options when known
- facts.md — the only source of facts about the distro (name, tagline, licence, audience); placeholders for anything not decided
- brand.md — branding: logo, colours, fonts, wallpapers, icons, themes (all placeholders for now)

## Image build (Phase 1.04, adapted from ublue-os/image-template)
- Containerfile — the image recipe; starts from quay.io/fedora/fedora-silverblue:45
- build_files/build.sh — every change to the system image goes here (installs the tray icons and Blur my Shell extensions, copies system_files/)
- system_files/ — files copied into the image root
- system_files/usr/lib/bootc/install/20-distro.toml — sets the root filesystem to btrfs (Silverblue's default) so disk images can be built
- disk_config/iso.toml — installer ISO settings; the installed system follows ghcr.io/dinovlazar/distro:latest
- disk_config/disk.toml — VM disk image (qcow2) settings
- image-template.env — image name, owner, description
- Justfile — build commands used by the workflows (and locally with `just`)
- .github/workflows/build.yml — builds, signs and pushes the image to ghcr.io on every push to main (not for docs-only changes) and daily
- .github/workflows/build-disk.yml — builds the ISO and qcow2 when run by hand
- cosign.pub — public signing key (the private key is `cosign.key`, git-ignored, kept only on the Mac and in the SIGNING_SECRET repo secret)
- .gitignore — keeps cosign.key and build output out of git
- .dockerignore — keeps local app build leftovers (node_modules, dist, target) out of the image build context
- LICENSES/ublue-os-image-template-Apache-2.0.txt — licence of the template the build files come from (not the distro's own licence)

## apps/ (Wisp's own programs)
- apps/wisp-chat/ — chat-view (Phase 3.01, D-3.01-1 to 4): Tauri 2 + Svelte 5 app `wisp-chat`. README.md (what it does, build, open ends), package.json and package-lock.json, vite.config.ts, svelte.config.js, tsconfig.json, index.html, src/ (App.svelte, components/ incl. ModelPicker.svelte, lib/ incl. models.ts, assets/will-avatar.png, app.css), src-tauri/ (Cargo.toml, Cargo.lock, tauri.conf.json, capabilities/default.json, icons/ from the Wisp app icon, src/lib.rs, engine.rs, voice.rs, main.rs)

## system_files/ (Wisp's own pieces, Phase 2.02)
- system_files/usr/share/gnome-shell/extensions/wisp-spotlight@dinovlazar.github.io/ — the Super spotlight (Phase 2.02): extension.js (Super key, bar, autofill, fly animation, chat states), dots.js (the taskbar dots, Phase 2.03), widget.js (the chat widget over the dots, Phase 2.04), approvals.js (the allow/deny popups, Phase 2.05), search.js (apps and files), engine.js (talks to Hermes Agent), stylesheet.css, wisp-mark.svg, will-icon.svg (copy of design/character/icon/will-icon.svg), metadata.json, README.md (how to connect the engine and debug)
- system_files/usr/share/wisp/hermes-plugins/wisp-autonomy/ — Hermes Agent plugin for the autonomy levels (Phase 2.05, D-2.05-3): plugin.yaml, __init__.py (the pre_tool_call hook), policy.py (which steps ask on Careful, Balanced and Free), README.md (how to install it into Hermes)
- tests/test_wisp_autonomy.py — tests for the wisp-autonomy rules (`python3 -m unittest discover -s tests`)
- system_files/usr/share/gnome-shell/extensions/wisp-topbar@dinovlazar.github.io/ — the Ubuntu-style top bar (D-7.04-1): stylesheet.css (the whole look), extension.js (empty), metadata.json, README.md
- system_files/usr/share/applications/io.github.dinovlazar.Wisp.desktop — the "Wisp" launcher for chat-view (Phase 3.01)
- system_files/usr/share/icons/hicolor/scalable/apps/io.github.dinovlazar.Wisp.svg — its icon (copy of design/logo/variants/wisp-app-icon.svg)
- system_files/usr/share/glib-2.0/schemas/zz0-wisp.gschema.override — Wisp's GNOME defaults: turns on the spotlight, the top bar, the tray icons (AppIndicator) and Blur my Shell extensions, and sets which parts Blur my Shell blurs (D-7.01-1)

## design/ (brand, Phase 7.02)
- design/README.md — what is in the design folder
- design/design-language.md — the Wisp design language: name, logo rules, type, colour, shape, app style, open items
- design/logo/ — Prompt mark SVG masters (light, on-dark), PNGs at 1024–16 px, and mark-plus-wordmark lockup PNGs
- design/logo/variants/ — four logo variants (mono black, mono white, blue, app icon on a dark tile) as SVG and PNG, plus a preview PNG
- design/logo/animation/ — the 3-second "wink" loop of the mark as GIF, MP4, transparent WebM and animated SVG
- design/ascii/ — ASCII versions of the mark (blocks, braille, classic), as .txt and fastfetch-ready .fastfetch.txt, plus wisp-ascii-preview.png
- design/character/README.md — Will, the Wisp fox and AI agent: story, personality, voice, look rules, files, proposals for where Will appears
- design/character/v2/ — current Will: idle, working and sleeping PNGs, round avatar; animation/ has the three 6-second loops as transparent WebM, animated WebP and preview GIFs
- design/character/icon/ — small Will icon (front-facing low-poly head) as SVG and PNGs at 16–256 px, used on the spotlight's Ask Will row
- design/character/v1/ — first fox drawing: sitting, sleeping, avatar, flat silhouettes (light and dark)
- design/character/src/ — generators: will.html (v2), fox-v1.html (v1) and render.js (Playwright renderer)
- design/onboarding/ — onboarding mockups v1: 12 PNG screens (Part 1 setup, Part 2 meet Will), README, and src/ (HTML, render script, wallpaper and fox images used to draw them)
- design/chat-view/ — previews of chat-view v0.1 (new chat, conversation, attachments, allow/deny, voice, model picker), with a README
- design/spotlight/ — screenshots of spotlight v0.1 from a test GNOME Shell session, with a README
- design/tokens/tokens.json — design tokens (colours, fonts, radii, shadows, spacing)
- design/tokens/tokens.css — the same tokens as CSS variables

## _project-state/
- current-state.md — the live snapshot; its first line is the NEXT step
- decisions.md — append-only decisions log
- 00_stack-and-config.md — append-only stack and versions log
- file-map.md — this file
- completions/ — one completion report per finished phase
- completions/Completion-Report-Template.md — the template to copy
- completions/Part-1-Phase-04-Completion.md — first bootable image (GNOME boots in VirtualBox)
- completions/Part-7-Phase-02-Completion.md — name and logo (Wisp, Prompt mark), plus fonts, style and app style
- completions/Part-2-Phase-01-Completion.md — AI app architecture: providers, Hermes Agent engine, Tauri chat app, GNOME Shell extension, autonomy levels
