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
- Containerfile — the image recipe; starts from quay.io/fedora/fedora-silverblue:45; copies the wallpapers from design/wallpapers/ into /usr/share/backgrounds/wisp/; ships cosign.pub as /etc/pki/containers/wisp.pub (D-1.02-1), pins Hermes by tag and commit (`HERMES_TAG`, `HERMES_COMMIT`, BLD-22) and runs build_files/image-info.sh after build.sh (D-1.02-4)
- build_files/build.sh — every change to the system image goes here (installs the tray icons and Blur my Shell extensions, downloads the pinned window-effect extensions (D-7.04-5), the terminal tools and Tweaks, copies system_files/, enables Wisp's services); since audit batch F also writes the signature policy, checks the Flathub file's sha256, stops on a missing GNOME setting key, an extension that doesn't list this GNOME or a missing shipped name, turns on staged updates, runs the Hermes contract (GAP1-03, GAP1-08, BLD-42, D-1.02-1, D-1.02-3)
- build_files/hermes-build.sh — builds Will's engine (Hermes Agent, pinned) into /usr/lib/wisp/hermes in its own Containerfile stage (D-7.01-13); stops if the tag doesn't point to `HERMES_COMMIT` (BLD-22)
- build_files/README.md — what is in build_files, how to bump Hermes, why shipped-paths.txt is API, and the plan for moving Wisp folders later (GAP1-15)
- build_files/hermes-contract.py — run by build.sh: checks that the pinned Hermes still has what Wisp needs (tool arguments, hooks, plugins loading, approve, the parts the app and helpers use, settings migration); its docstring is the list (BLD-05, GAP1-16, GAP1-V01)
- build_files/signing-policy.py — run by build.sh: writes /etc/containers/policy.json so installed PCs accept only Wisp images signed with Wisp's key, everything else as before (D-1.02-1)
- tests/test_signing_policy.py — tests for signing-policy.py on a Fedora-shaped root
- build_files/image-info.sh — writes /usr/lib/wisp/image-info.json and os-release's IMAGE_ID and IMAGE_VERSION: which Wisp build this is (D-1.02-4)
- build_files/shipped-paths.txt — names users' settings and data point to (wallpapers, launchers, icon themes, extensions, units, Flatpak ids); never remove a line; build.sh checks each is in the image (GAP1-09, GAP1-14)
- tests/test_shipped_paths.py — checks shipped-paths.txt against the repo and wisp.preinstall, and that no app was ever deleted from wisp.preinstall (GAP1-07)
- system_files/usr/share/flatpak/preinstall.d/wisp.preinstall — the Flathub apps Wisp preinstalls, one group per app with the decision that picked it (D-7.01-2 to 12); an entry is never deleted (that would uninstall the app from every PC): an app Wisp stops picking moves to the Retired section at the end (GAP1-07)
- system_files/usr/lib/systemd/system/wisp-flatpak-apps.service — runs wisp-flatpak-apps at every boot to catch up on anything missing from that list (D-7.01-14, D-7.01-15)
- system_files/usr/lib/systemd/user/wisp-engine.service — starts Will's engine (Hermes gateway and its local API server) at login (D-7.01-13), then runs wisp-engine-check (D-4.03-7)
- system_files/usr/libexec/wisp/wisp-flatpak-apps — sets up Flathub and installs the preinstall list with `flatpak preinstall`; run by the installer and the boot service (D-7.01-15)
- system_files/usr/libexec/wisp/wisp-engine-setup — first-start setup for the engine: API server key, autonomy plugin, first config.yaml (D-7.01-13), memory off when the config has no memory section (D-4.05-4), the self-building plugin and Hermes's learning loop off (D-4.06-3), Will's agent folder and its plugin (D-6.01-4), a new approval key in /run/user/<uid>/wisp at every start (D-2.05-5) and Wisp's safety plugin enabled once in an older config (D-4.03-7); since audit batch F runs wisp-engine-migrate first (GAP1-01), stamps a new config.yaml with Hermes's settings version (GAP1-V02), and applies Wisp's defaults as numbered steps and turns on every shipped plugin with one loop (GAP1-06)
- system_files/usr/libexec/wisp/wisp-engine-check — after each engine start, checks that Will's safety rules loaded and writes /run/user/<uid>/wisp/engine-status.json for the widget and the Wisp app (D-4.03-7); then runs `wisp-engine-migrate commit` (GAP1-01)
- system_files/usr/libexec/wisp/wisp-engine-migrate — when the Hermes in the image changes (up, down or another build): a snapshot of ~/.hermes, Hermes's own settings migration and a check that Wisp's off-settings still exist, then a stamp once the engine answers (GAP1-01, GAP1-02)
- system_files/usr/libexec/wisp/wisp-update-check — "Wisp update ready" when an update is staged (D-1.02-3), and the Wisp check after an update: one "Wisp needs a look" notification when Will's engine or safety rules don't work (D-1.02-4)
- system_files/usr/lib/systemd/user/wisp-update-ready.timer, wisp-update-ready.service — run `wisp-update-check ready` 10 minutes after login, then hourly (D-1.02-3)
- system_files/usr/lib/systemd/user/wisp-after-update.service — runs `wisp-update-check after-update` at login, once per Wisp build (D-1.02-4)
- system_files/usr/libexec/wisp/wisp-go-back — Go back to the previous Wisp: `info` says what going back forgets, `apply` (root, through pkexec) runs bootc rollback (D-1.02-4, GAP1-12)
- system_files/usr/share/polkit-1/actions/io.github.dinovlazar.wisp.go-back.policy — the polkit action for `wisp-go-back apply`: an administrator's password every time (D-1.02-4)
- system_files/usr/lib/systemd/system/bootc-fetch-apply-updates.service.d/50-wisp-stage-only.conf — updates download and stage in the background without --apply, so the PC never restarts on its own (D-1.02-3)
- system_files/etc/containers/registries.d/wisp.yaml — tells the PC to fetch Wisp's signatures from the registry (use-sigstore-attachments, D-1.02-1)
- system_files/usr/share/wisp/flatpak/flathub.flatpakrepo — Flathub's remote file, kept in the repo and checked by sha256 in build.sh instead of downloaded at build (BLD-42)
- system_files/usr/libexec/wisp/wisp-extensions-setup — at login, turns on default desktop add-ons a newer Wisp added for users who changed their list, once, never one they turned off (BLD-33)
- system_files/usr/lib/systemd/user/wisp-extensions.service — runs wisp-extensions-setup before GNOME Shell starts (BLD-33)
- system_files/usr/lib/systemd/user/wisp-window-effects.service — before GNOME Shell starts, gives each user Wisp's window effect once (D-7.04-5)
- system_files/usr/libexec/wisp/wisp-window-effects-setup — copies the Glide profile into ~/.config/burn-my-windows/profiles/ the first time, if none is there (D-7.04-4, D-7.04-5)
- system_files/usr/share/wisp/window-effects/wisp-glide.conf — Wisp's Burn My Windows profile: Glide when windows open and close (D-7.04-4)
- system_files/ — files copied into the image root
- system_files/usr/lib/bootc/install/20-distro.toml — sets the root filesystem to btrfs (Silverblue's default) so disk images can be built
- disk_config/iso.toml — installer ISO settings; the installed system follows ghcr.io/dinovlazar/distro:stable and accepts only images signed with Wisp's key (`--enforce-container-sigpolicy`, D-1.02-1, D-1.02-2), and the installer downloads the preinstalled apps (D-7.01-15)
- disk_config/disk.toml — VM disk image (qcow2) settings
- image-template.env — image name, owner, description
- Justfile — build commands used by the workflows (and locally with `just`)
- .github/workflows/build.yml — builds, signs and pushes the image to ghcr.io on every push to main (not for docs-only changes) and daily; runs the Python tests in tests/ first (audit batch B); checks the signature after signing (D-1.02-1) and checks out the whole history for the preinstall test (GAP1-07)
- .github/workflows/build-disk.yml — builds the ISO and qcow2 when run by hand: the ISO from :stable (none until the first promotion), the qcow2 for the VM test from :latest (D-1.02-2)
- .github/workflows/promote-stable.yml — "Promote a build to stable", run by hand: checks a tested build's signature and points :stable at the same digest (D-1.02-2)
- .github/workflows/hermes-watch.yml — "Watch Hermes and its bundled runtimes", monthly: fails when a newer Hermes is out or its bundled Python, Node or ffmpeg is behind; never changes the repo (D-7.01-17)
- .github/scripts/hermes_watch.py — the check that workflow runs (standard library only)
- tests/test_hermes_watch.py — tests for hermes_watch.py, no network
- cosign.pub — public signing key (the private key is `cosign.key`, git-ignored, kept on the Mac and in the SIGNING_SECRET repo secret, with an offline copy in the user's password manager, D-1.02-1); shipped in the image as /etc/pki/containers/wisp.pub (D-1.02-1); backup and rotation in _project-state/00_stack-and-config.md
- .gitignore — keeps cosign.key and build output out of git
- .dockerignore — keeps local app build leftovers (node_modules, dist, target) out of the image build context
- LICENSES/ublue-os-image-template-Apache-2.0.txt — licence of the template the build files come from (not the distro's own licence)

## apps/ (Wisp's own programs)
- apps/wisp-chat/ — chat-view (Phase 3.01, D-3.01-1 to 4): Tauri 2 + Svelte 5 app `wisp-chat`. README.md (what it does, build, open ends), package.json and package-lock.json, vite.config.ts, svelte.config.js, tsconfig.json, index.html, src/ (App.svelte, components/ incl. ModelPicker.svelte, ChatList.svelte (All chats, Phase 3.02; extended-view's left panel since 3.03) and HarnessPanel.svelte (extended-view's right panel, Phase 3.03; part pages inside it, 4.01) and ProjectList.svelte (Projects in the left panel, Phase 4.01; real projects 4.02) and ProjectPage.svelte (a project's page in the left panel, Phase 4.02) and ChatMenu.svelte (a chat's rename, pin, move and delete menu, Phase 4.02) and CronsPage.svelte, SkillsPage.svelte, PluginsPage.svelte, Switch.svelte (the Crons, Skills and Plugins pages, Phase 4.03) and UsagePage.svelte, ActivityPage.svelte, PhonePage.svelte, SettingsPage.svelte (Usage, Activity, Phone chat and Settings, Phase 4.04) and MemoryPage.svelte (Memory, Phase 4.05) and SelfBuildingPage.svelte (Self-building, Phase 4.06) and RecordingPage.svelte (checking a skill recording, Phase 4.07) and SafetyBanner.svelte ("Will’s safety rules are off" with its fix button, D-4.03-7), harness.css (their shared look), lib/ incl. models.ts, chats.ts, link.ts (Phase 3.02) and extend.ts (window growth for extended-view, Phase 3.03) and parts.ts (the harness parts and their page texts, Phase 4.01) and projects.ts (projects, Phase 4.02) and harness.ts (crons, skills and plugins, Phase 4.03; usage, activity, phone chat and settings, Phase 4.04; memory, Phase 4.05; self-building, Phase 4.06; skill recordings, Phase 4.07) and motion.ts (how panels, pages, menus and messages move, D-7.04-6) and safety.ts (the safety rules' status and fix, D-4.03-7), assets/will-avatar.png, app.css), src-tauri/ (Cargo.toml, Cargo.lock, tauri.conf.json, capabilities/default.json, icons/ from the Wisp app icon, src/lib.rs, engine.rs, voice.rs, link.rs (D-Bus link to the taskbar dots, Phase 3.02), projects.rs (the project list in ~/.config/wisp/projects.json and project folders, Phase 4.02), crons.rs, skills.rs, plugins.rs and hermes.rs (Crons, Skills and Plugins; hermes.rs runs Hermes's command line, Phase 4.03), harness_tests.rs (4.03 tests), backend.rs (starts and stops `hermes serve`, Hermes's desktop backend, Phase 4.04), usage.rs, activity.rs, phone.rs and settings.rs (Usage, Activity, Phone chat and Settings, Phase 4.04), memory.rs (Memory: the switch and Will's two notebooks, Phase 4.05), selfbuild.rs (Self-building: the switch, Will's changes and undo, Phase 4.06), recordings.rs (skill recordings: start and stop, check, teach, Phase 4.07), safety.rs (reads the engine's health check and turns Will's safety rules back on, D-4.03-7), live_tests.rs (4.04 and 4.05 tests against a real Hermes, run by hand with WISP_LIVE_HERMES=1), main.rs; test-fixtures/ fake_hermes_api.py and fake_hermes_cli.py, stand-ins for Hermes in the 4.03 tests)
- apps/wisp-chat/src-tauri/src/taught.rs — Undo for the skill Will saves after Teach Will: keeps the skill as it was in `~/.local/share/wisp/skill-undo/`, then View and Undo for the chat (audit batch C, D-4.07-5)
- apps/wisp-chat/src/components/TaughtSkill.svelte — the card under a Teach Will chat: "Will saved a skill", what it does, View and Undo (D-4.07-5)
- apps/wisp-chat/src/lib/taught.ts — the app's calls for that card into taught.rs (D-4.07-5)
- apps/wisp-chat/src-tauri/src/updates.rs — Settings > Updates: this build from /usr/lib/wisp/image-info.json, Go back through `wisp-go-back` and pkexec, Restart now (D-1.02-4)
- apps/wisp-chat/src/components/UpdatesSection.svelte — the Updates area at the end of Settings: This Wisp, Go back to the previous Wisp and its card (D-1.02-4)
- apps/wisp-chat/src/lib/updates.ts — the app's calls for that area into updates.rs (D-1.02-4)
- apps/wisp-store/ — Wisp Store, the app store (Phase 5.02, D-5.02-1 to 6): Tauri 2 + Svelte 5 app `wisp-store`. README.md (what it does, build, test overrides, open ends), package.json and package-lock.json, vite.config.ts, svelte.config.js, tsconfig.json, index.html, src/ (App.svelte: window, sidebar and page stack; components/ HomePage, AppsPage, CategoryPage, SkillsPage, AddonsPage, SearchPage, AppPage, SkillPage, AddonPage, InstalledPage, UpdatesPage, plus CardTile, Section, Actions (Download, Send to agent, progress), DetailHeader, Info, Shots, Description, ItemIcon, Icon; LinkPage (a link to something the store doesn't offer, Phase 5.03); lib/ api.ts (every command and type), jobs.svelte.ts (installs in progress and the toast), motion.ts (copy of the Wisp app's); assets/will-avatar.png, app.css), src-tauri/ (Cargo.toml, Cargo.lock, tauri.conf.json, capabilities/default.json, icons/ from wisp-store.svg, src/lib.rs, main.rs, platform.rs (what the computer has), apps.rs (Home, categories, search, app pages, install routing), flathub.rs (Flathub API), flatpak.rs (the flatpak command), appstream.rs (the distro's AppStream catalog, open-source check), packagekit.rs (PackageKit D-Bus), rpmostree.rs (rpm-ostree D-Bus on image-based Fedora), skills.rs (skills index, Hermes or folder download), addons.rs (extensions.gnome.org, GNOME Shell's extensions D-Bus, Will's plugins), library.rs (Installed and Updates), agent.rs (Send to agent), links.rs (store links and .flatpakref files, one window, hand-off to GNOME Software, Phase 5.03), hermes.rs (runs Hermes's command line), model.rs, error.rs, net.rs, proc.rs, icons.rs; test-fixtures/ saved Flathub, AppStream and skills data and a Flathub .flatpakref for the unit tests)

## system_files/ (Wisp's own pieces, Phase 2.02)
- system_files/usr/share/icons/Wisp-Flat/, Wisp-Facet/ — Wisp's two optional icon themes (index.theme, scalable/apps, places, devices, mimetypes; aliases are symlinks), generated by design/icons/src/build-theme.js
- system_files/usr/share/gnome-shell/extensions/wisp-spotlight@dinovlazar.github.io/ — the Super spotlight (Phase 2.02): extension.js (Super key, bar, autofill, fly animation, chat states), dots.js (the taskbar dots, Phase 2.03), widget.js (the chat widget over the dots, Phase 2.04), approvals.js (the allow/deny popups, Phase 2.05), crons.js (dots and notifications for scheduled-job runs, Phase 4.03), desktop.js (Will's eyes and hands: screenshots, clicks, typing, the "Will is using your computer" glow with Stop, Phase 2.06), link.js (D-Bus link with the Wisp app, linked chats, Phase 3.02; grows the app's window for extended-view, Phase 3.03), search.js (apps and files), engine.js (talks to Hermes Agent), stylesheet.css, wisp-mark.svg, will-icon.svg (copy of design/character/icon/will-icon.svg), metadata.json, README.md (how to connect the engine and debug)
- system_files/usr/share/wisp/hermes-plugins/wisp-autonomy/ — Hermes Agent plugin for the autonomy levels (Phase 2.05, D-2.05-3): plugin.yaml, __init__.py (the pre_tool_call hook; single-use keys for always-ask steps, D-2.05-5), policy.py (which steps ask on Careful, Balanced and Free), guard.py (the approval key check on Hermes's approval route, clearing remembered always-ask answers and the marker for wisp-engine-check, D-2.05-5, D-4.03-7), README.md (how to install it into Hermes)
- system_files/usr/share/wisp/hermes-plugins/wisp-desktop/ — Hermes Agent plugin for Will's desktop tool (Phase 2.06, D-2.06-3): plugin.yaml, __init__.py (the `desktop` tool over D-Bus and the once-per-chat note), README.md
- system_files/usr/share/wisp/hermes-plugins/wisp-self-building/ — Hermes Agent plugin for self-building (Phase 4.06, D-4.06-3): plugin.yaml, __init__.py (Will's build tools and the once-per-chat note), README.md
- system_files/usr/share/wisp/hermes-plugins/wisp-agent-folder/ — Hermes Agent plugin for Will's agent folder (Phase 6.01, D-6.01-4): plugin.yaml, __init__.py (passes Instructions.md and How I use Wisp.md on to Will), README.md (what is in ~/Will and how Hermes reaches it)
- system_files/usr/libexec/wisp/wisp-agent-folder — makes ~/Will, links it into ~/.hermes, pins it in Files, writes Crons.md and MCP apps.md (Phase 6.01, D-6.01-1 to 4)
- system_files/usr/lib/systemd/user/wisp-agent-folder.path, wisp-agent-folder.service — rewrite the two lists in ~/Will when Hermes's jobs or config change (D-6.01-4)
- tests/test_wisp_agent_folder.py — tests for wisp-agent-folder, its plugin and the autonomy rules for ~/Will
- system_files/usr/libexec/wisp/wisp-workshop — Will's workshop: applies, lists and undoes his changes to Wisp and switches self-building on or off (Phase 4.06, D-4.06-3); `draft` records the change the user is asked about, so apply commits only that (audit batch B); skips a GNOME setting that is gone or changed after an update instead of stopping, and reports add-ons Will built that may not run on this GNOME (GAP1-13)
- tests/test_wisp_desktop.py — tests for the wisp-desktop plugin (scaling, actions), with the D-Bus side faked
- tests/test_wisp_self_building.py — tests for wisp-workshop and the wisp-self-building plugin
- system_files/usr/libexec/wisp/wisp-recording — skill recordings' small pictures, what was said (Hermes's local speech-to-text) and the pictures for Will (Phase 4.07, D-4.07-4)
- tests/test_wisp_recording.py — tests for wisp-recording
- tests/test_wisp_autonomy.py — tests for the wisp-autonomy rules (`python3 -m unittest discover -s tests`)
- tests/test_wisp_autonomy_adversarial.py — the ways around the wisp-autonomy rules found in the code audit, row by row at every level, and everyday steps that must stay free (SEC-P1)
- tests/test_wisp_autonomy_plugin.py — tests for the wisp-autonomy plugin: single-use keys, the approval key guard, clearing remembered answers and the marker (D-2.05-5)
- tests/test_wisp_engine_setup.py — tests for wisp-engine-setup (the approval key, enabling the safety plugin) and wisp-engine-check (D-4.03-7)
- tests/test_wisp_engine_migrate.py — tests for wisp-engine-migrate and wisp-engine-setup's numbered default steps (GAP1-01, GAP1-02, GAP1-06, GAP1-V02)
- tests/test_wisp_autonomy_args.py — the safety rules fail closed when a tool's argument is missing or renamed, and the snapshot and backup folders count as secrets (GAP1-V01)
- tests/test_wisp_update_check.py — tests for wisp-update-check (D-1.02-3, D-1.02-4)
- tests/test_wisp_go_back.py — tests for wisp-go-back (D-1.02-4, GAP1-12)
- tests/test_wisp_extensions_setup.py — tests for wisp-extensions-setup (BLD-33)
- tests/test_wisp_workshop_compat.py — wisp-workshop after a GNOME update: settings gone or changed, add-ons that may not run (GAP1-13)
- system_files/usr/share/gnome-shell/extensions/wisp-topbar@dinovlazar.github.io/ — the Ubuntu-style top bar (D-7.04-1): stylesheet.css (the whole look), extension.js (empty), metadata.json, README.md
- system_files/usr/share/applications/io.github.dinovlazar.Wisp.desktop — the "Wisp" launcher for chat-view (Phase 3.01)
- system_files/usr/share/icons/hicolor/scalable/apps/io.github.dinovlazar.Wisp.svg — its icon: Will's head (copy of the Wisp-Flat icon, D-7.03-7)
- system_files/usr/share/applications/io.github.dinovlazar.WispStore.desktop — the "Wisp Store" launcher (Phase 5.02, D-5.02-4); takes store links and .flatpakref files (Phase 5.03)
- system_files/etc/xdg/gnome-mimeapps.list — Wisp Store is the default for appstream:// and flatpak+https:// links and .flatpakref files (Phase 5.03, D-5.03-1, D-5.03-2)
- system_files/etc/locale.conf — Wisp's default language, LANG=en_US.UTF-8; the installer's or the user's choice replaces it (D-1.04-3)
- system_files/etc/vconsole.conf — Wisp's default keyboard, KEYMAP=us; the installer's or the user's choice replaces it (D-1.04-3)
- system_files/usr/share/icons/hicolor/scalable/apps/io.github.dinovlazar.WispStore.svg — its icon: a blue bag with the Prompt chevron (copy of the Wisp-Flat icon drawn in design/icons/src/theme.js, D-5.02-6)
- system_files/usr/share/gnome-background-properties/wisp.xml — lists the Wisp wallpapers in Settings > Appearance (Glass and Ripple as light/dark pairs; names numbered so they come first, D-7.03-8, D-7.03-9)
- system_files/usr/share/glib-2.0/schemas/zz0-wisp.gschema.override — Wisp's GNOME defaults: turns on the spotlight, the top bar, the tray icons (AppIndicator) and Blur my Shell extensions, sets which parts Blur my Shell blurs (D-7.01-1), and sets the Glass wallpaper as the default (D-7.03-8); turns on Burn My Windows and the magic lamp and adds the minimise button (D-7.04-3)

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
- design/icons/ — icon themes (D-7.03-4, D-7.03-5): README (icon list, switching, regenerating), wisp-flat-sheet.png and wisp-facet-sheet.png (every icon), flat/ and facet/preview.png (first previews), options-v1-overview.png (the three styles offered); src/ (icons.js, theme.js, build-theme.js, render.js)
- design/onboarding/ — onboarding mockups v1: 12 PNG screens (Part 1 setup, Part 2 meet Will), README, and src/ (HTML, render script, wallpaper and fox images used to draw them)
- design/chat-view/ — previews of chat-view v0.1 (new chat, conversation, attachments, allow/deny, voice, model picker), with a README
- design/spotlight/ — screenshots of spotlight v0.1 from a test GNOME Shell session, with a README
- design/wallpapers/ — Wisp wallpapers (4K PNG: silk, lowpoly-fox, night-valley, fox-moon, green-valley, hills-* in 6 colourways, ferns, floating-isle, ripple-light/dark, glass-light/dark, storybook-stream, storybook-waterfall), README, and src/ (HTML generators + render.js); the PNGs are copied into the image at /usr/share/backgrounds/wisp/ (D-7.03-8)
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
- completions/Part-5-Phase-01-Completion.md — app store design: code in apps/wisp-store, Tauri + Svelte, apps from Flathub and distro packages, skills and add-ons sections
- completions/Audit-Batch-A-Completion.md — audit batch A, fixes before the VM test (D-0.00-12): every finding's outcome, the checks run and the VM checklist
- completions/Audit-Batch-B-Completion.md — code audit batch B: Will's safety rules and approvals hardened (D-2.05-4 to 7, D-4.03-7), every finding's outcome and the VM checklist
- completions/Audit-Batch-C-Completion.md — audit batch C: recorder privacy, several screens and display scaling (D-2.05-8, D-4.07-5, D-4.07-6), with its VM checklist and questions for the user
- completions/Audit-Batch-F-Completion.md — audit batch F: updates, rollback and supply-chain guardrails (D-1.02-1 to 4, D-7.01-17), every finding's outcome, the VM checklist and questions for the user
