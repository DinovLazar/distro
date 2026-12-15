# decisions.md — distro (append-only)

One decision per entry: context, choice, the alternative rejected, the honest downside. IDs are `D-<phase>-<n>`. Decisions made before the first build phase use the `0.00` namespace. To reverse a decision, change only the old entry's Status to `Superseded by D-<new>`, then append a new entry. History is never edited.

**Who decides.** The user makes every significant choice: packages, apps, licence, name, desktop environment and anything that changes the project's direction. Claude may record **Proposed** entries with a recommendation, but builds only against **Accepted** ones.

### D-0.00-1 · 2026-12-04 · Fedora is the base
- **Status:** Accepted (user)
- **Context:** The distro needs an upstream to build on.
- **Decision:** Base the distro on Fedora.
- **Alternatives considered:** Not discussed; the user chose Fedora directly.
- **Consequences:** Fedora's release cycle (a new version about every six months, each supported for about thirteen months) sets the pace of rebases. Which Fedora flavour or variant to start from is still open.

### D-0.00-2 · 2026-12-04 · x86_64 only
- **Status:** Accepted (user)
- **Context:** Supporting several CPU architectures multiplies build and test work.
- **Decision:** Build and support x86_64 only. No ARM.
- **Alternatives considered:** Also aarch64. Rejected by the user.
- **Consequences:** No Apple Silicon Macs, Raspberry Pis or ARM laptops. The Mac cannot run the distro natively, which is why testing happens on the Ubuntu PC.

### D-0.00-3 · 2026-12-04 · Develop on the Mac, test in a VM on the Ubuntu PC
- **Status:** Accepted (user), revised the same day
- **Context:** The first brief put development on the Ubuntu PC. The user then asked for everything to be created on the Mac.
- **Decision:** The repo and all development live on the Mac at `~/Projects/distro`. The Ubuntu PC (user-OptiPlex-3000) only runs the distro in a VM.
- **Alternatives considered:** Develop on the Ubuntu PC. Rejected by the user.
- **Consequences:** The Mac is ARM, so building an x86_64 image on it may need a container, a remote build or the Ubuntu PC itself. How images get built and moved to the Ubuntu PC is an open question.

### D-0.00-4 · 2026-12-04 · Open source, in a public repo; licence not chosen
- **Status:** Accepted (user)
- **Context:** The project is a portfolio piece.
- **Decision:** Public repo at github.com/DinovLazar/distro. The project will be open source. No LICENSE file until the user picks one.
- **Alternatives considered:** Private until launch. Not chosen.
- **Consequences:** Until a licence is added, the code is visible but not legally reusable by others.

### D-0.00-5 · 2026-12-04 · The user picks every preinstalled app and core component
- **Status:** Accepted (user)
- **Context:** The user wants full control over what ships.
- **Decision:** Every preinstalled app, the package manager, the init system and the desktop environment are asked about when we reach them. Claude presents options with a recommendation and never picks on the user's behalf.
- **Alternatives considered:** Start from a stock Fedora spin's app set. Not chosen.
- **Consequences:** More questions along the way; each one is logged here once answered.

### D-0.00-6 · 2026-12-04 · Memory and self-building are off by default
- **Status:** Accepted (user)
- **Context:** An agent that remembers things and can change the system itself is powerful but risky for people with little PC skill.
- **Decision:** Both features exist but ship switched off. The user turns them on.
- **Alternatives considered:** On by default. Not chosen.
- **Consequences:** Onboarding needs a clear place to explain and enable them.

### D-0.00-7 · 2026-12-04 · Project documents live in `_project-state/` plus root planning files
- **Status:** Accepted (user asked for the docs; layout follows the user's other projects)
- **Context:** The user's other projects keep a live snapshot, an append-only decisions log, a stack log, a file map and phase completion reports.
- **Decision:** Same layout here: `_project-state/` holds current-state, decisions, stack and config, file map and completion reports; the repo root holds `roadmap.md`, `open-questions.md`, `facts.md` and `brand.md`. There is no `src/` folder yet, so `_project-state/` sits at the root.
- **Alternatives considered:** `src/_project-state/` as in the web projects. Rejected because a distro repo has no natural `src/`.
- **Consequences:** If the repo later grows a `src/`, these files stay where they are.

### D-0.00-8 · 2026-12-04 · KDE Plasma is the desktop environment
- **Status:** Superseded by D-1.01-2
- **Context:** The chat bar, the taskbar indicator, the widget and all theming depend on the desktop. Claude compared KDE Plasma and GNOME and recommended Plasma.
- **Decision:** KDE Plasma.
- **Alternatives considered:** GNOME (Super already opens its overview, a floating bar would need a fragile extension, harder to theme). Lighter desktops such as XFCE or Hyprland (more work, less polish).
- **Consequences:** The search bar, the widget and the taskbar icon are built for Plasma. Fedora's KDE Plasma edition is the natural starting point, but the Fedora variant is still open (Q2).

### D-0.00-9 · 2026-12-04 · Product design from the user, recorded in `product-spec.md`
- **Status:** Accepted (user)
- **Context:** Along with picking KDE, the user described how the AI search bar, the AI app, skill recording, the agent folder, onboarding and the app store should work.
- **Decision:** `product-spec.md` holds that description as the user gave it. It replaces the earlier, shorter concept where they differ (for example, the Super-key "chat bar" is now a Spotlight-like search bar that hands sentences to the AI app).
- **Alternatives considered:** None.
- **Consequences:** Details the user did not give are listed in `open-questions.md`, not filled in.

### D-0.00-10 · 2026-12-04 · Image-based build from Fedora Kinoite, using the Universal Blue template
- **Status:** Accepted (user); base image changed from Kinoite to Silverblue by D-1.01-2
- **Context:** The image must be built for x86_64 while development happens on an ARM Mac, and an agent that acts on the whole computer needs a safety net. Claude compared an image-based (bootc) build with a classic Fedora KDE remix built with KIWI.
- **Decision:** Option A. The OS is an image-based (bootc) Fedora Atomic image starting from Fedora Kinoite 45 (KDE Plasma 6.8), defined by a recipe (Containerfile) in this repo, built on GitHub's x86_64 runners with the Universal Blue image template, which also produces the installer ISO.
- **What the agent can and cannot do (as explained to the user before the choice):** full control of files and the home folder, settings and KDE config, Flatpak apps, Distrobox containers (a full mutable Fedora inside), and /etc and /var. Adding system packages with rpm-ostree works but needs a reboot. /usr cannot be edited on the running system; those changes go into the image recipe.
- **Alternatives considered:** B, classic Fedora KDE Plasma Desktop remixed with KIWI (dnf, no built-in rollback, ISO must be built on an x86_64 Fedora machine, reports of custom builds hanging at boot).
- **Consequences:** One-step rollback of every update. Apps install mostly as Flatpaks, so "install X" for the agent and the app store mostly means Flatpak. Image builds need a signing key stored as a GitHub secret.

### D-0.00-11 · 2026-12-04 · The distro is organised into six parts
- **Status:** Accepted (user)
- **Context:** The user restated the design as six separate parts, adding detail: prompts animate into the taskbar as dots in two rows, hover or click opens the widget, chat-view has a top-left button to extended-view (harness mode), and a projects folder holds every new agent project unless the user opts out.
- **Decision:** `product-spec.md` and `roadmap.md` follow the six parts: (1) built-in AI with spotlight, dots and widget; (2) chat-view; (3) extended-view; (4) the app store; (5) file management with the agent and projects folders; (6) the distro look. Skill recording and onboarding stay in the spec as described earlier.
- **Alternatives considered:** None.
- **Consequences:** The roadmap is renumbered: Part 1 is the foundation, Parts 2 to 7 follow the six parts.

### D-1.04-1 · 2026-12-04 · btrfs root filesystem for installs and disk images
- **Status:** Accepted (Claude, technical fix within the user's approved build)
- **Context:** The first disk build failed: the plain Kinoite image does not declare a root filesystem, and bootc-image-builder will not build without one ("missing required info: DefaultRootFs").
- **Decision:** `system_files/usr/lib/bootc/install/20-distro.toml` sets the root filesystem to btrfs, which is Fedora Kinoite's own default.
- **Alternatives considered:** xfs or ext4. Rejected: they would differ from stock Kinoite for no reason.
- **Consequences:** Same layout as a normal Fedora Kinoite install. Can be changed later if the user wants.

### D-1.04-2 · 2026-12-04 · Disk images build on ubuntu-24.04 runners
- **Status:** Accepted (Claude, technical fix)
- **Context:** On GitHub's ubuntu-26.04 runners, bootc-image-builder fails with "mount: permission denied". Several other projects report the same and pin 24.04.
- **Decision:** `build-disk.yml` runs on ubuntu-24.04. The image build itself stays on ubuntu-26.04, where it works.
- **Alternatives considered:** AppArmor overrides on 26.04. Rejected: reports conflict on whether they work.
- **Consequences:** Move back to the newer runner once the upstream problem is fixed.

### D-7.02-1 · 2026-12-04 · The distro is named Wisp
- **Status:** Accepted (user)
- **Context:** Claude showed two rounds of name options as wordmarks. Round 2 had a quick web check of each name.
- **Decision:** Wisp. The wordmark is lowercase `wisp`; in sentences it is written "Wisp".
- **Alternatives considered:** Ember, Noma, Tarn, Mirra, Vela. Lumo, Juno and Kite were dropped in round 2 because they clashed with existing products (Proton's Lumo, Juniper's Junos, KITE GNU/Linux).
- **Consequences:** facts.md, brand.md and CLAUDE.md use the name. No trademark search has been done. Whether the agent shares the name is open (Q25).

### D-7.02-2 · 2026-12-04 · Logo: the Prompt mark
- **Status:** Accepted (user)
- **Context:** The user asked for free-form logos with no box, like big open-source repo logos. Claude showed six marks.
- **Decision:** The Prompt mark: a rounded chevron in ink with a round blue (`#4F6BFF`) cursor. Files are in `design/logo/`.
- **Alternatives considered:** Orbit, Trail, Wisp (flame), Buddy, Sail.
- **Consequences:** The user will make the ASCII version for fastfetch/neofetch themselves (Q26). The round 2 ASCII drafts are not used.

### D-7.02-3 · 2026-12-04 · Fonts: Inter and JetBrains Mono
- **Status:** Accepted (user)
- **Decision:** Pair A: Inter for the interface, JetBrains Mono for code and the terminal. Both are SIL OFL 1.1.
- **Alternatives considered:** Geist + Geist Mono, Manrope + IBM Plex Mono, Space Grotesk + Space Mono.
- **Consequences:** Both fonts will need to be added to the image when theming starts (not done yet).

### D-7.02-4 · 2026-12-04 · Style: soft and with depth
- **Status:** Accepted (user)
- **Decision:** Option A: rounded corners (20 px windows, 18 px cards, 16 px fields, pill buttons) and soft layered shadows, with no borders on raised surfaces.
- **Alternatives considered:** soft + flat, rigid + depth, rigid + flat.

### D-7.02-5 · 2026-12-04 · App style: light and soft
- **Status:** Accepted (user)
- **Decision:** Chat-view option A: white window, dark user bubbles, plain agent replies, pill buttons, a soft composer field. The same look applies to the Super bar, widget, extended-view, app store and onboarding.
- **Alternatives considered:** dark and rigid, dark glass.
- **Consequences:** The dark theme is not designed yet. Wallpapers were postponed by the user. The rules are in `design/design-language.md`.

### D-7.02-6 · 2026-12-04 · ASCII logo: three versions added
- **Status:** Accepted (user)
- **Context:** The user first said they would make the ASCII logo themselves, then asked Claude for three high-quality versions, liked the preview and asked for it to go in the repo.
- **Decision:** `design/ascii/` holds wisp-blocks, wisp-braille and wisp-classic (`.txt` and `.fastfetch.txt`) and `wisp-ascii-preview.png`.
- **Alternatives considered:** None. Which one fastfetch uses by default is still open and will be decided when fastfetch is set up.

### D-1.01-2 · 2026-12-04 · GNOME replaces KDE Plasma; base image is Fedora Silverblue 45
- **Status:** Accepted (user)
- **Supersedes:** D-0.00-8 (KDE Plasma), and the Kinoite base image in D-0.00-10.
- **Context:** The user booted the Kinoite image in the VirtualBox test VM, looked around, and did not like stock KDE Plasma. Their words: "i dont like kde plasma lets go with gnome or costumise kde ALOT i want it to look and feel like macos/ubuntu level polished". Then: "lets use base GNOME for now do not edit it yet".
- **Decision:** The image starts from `quay.io/fedora/fedora-silverblue:45` (Fedora Atomic with GNOME), unchanged. Everything else in D-0.00-10 stays: image-based, Universal Blue template, GitHub Actions, Flatpak apps, one-step rollback. The polish target for the finished distro is **macOS / Ubuntu level**.
- **Alternatives considered:** Keep KDE Plasma and customise it heavily. Rejected by the user for now.
- **Consequences:** No GNOME customisation until the user asks. GNOME already uses Super for its own overview, and it does not allow the kind of free-floating overlay window KDE did, so the Super search bar, the taskbar dots and the widget will most likely be built as a GNOME Shell extension, which has to be kept working across GNOME releases (open question Q27).

### D-7.02-7 · 2026-12-04 · The Wisp fox becomes the official character, named Will
- **Status:** Accepted (user)
- **Context:** The low-poly fox and fox-and-moon wallpapers showed a fox watching the blue dot ("fox fire" is an old name for will-o'-the-wisps). The user asked for the fox to become Wisp's character, like the Firefox fox or Ubuntu's animals, with a story, an identity and PNGs. Claude showed names on a card.
- **Decision:** The fox is named **Will**, from "will-o'-the-wisp". The story, personality, voice and look rules are in `design/character/README.md`.
- **Alternatives considered:** Fen (Claude's recommendation), Pip, Kit.
- **Consequences:** Every fox piece follows the rules in `design/character/`. Where Will appears in the UI is still a set of proposals.

### D-7.02-8 · 2026-12-04 · Will is the AI agent; redrawn in higher quality and animated
- **Status:** Accepted (user)
- **Context:** Claude offered three roles: A, two friends (dot = agent, fox = guide; Claude's recommendation), B, the fox is the agent, C, brand mascot only. The user's words: "B but redesign him to be more high quality and animated naturally then save him along with this variant of him and merge".
- **Decision:** The AI agent is called Will and is the fox. The blue cursor dot is Will's light; each taskbar dot is a spark from Will's tail. Will was redrawn (v2: part-based low-poly with a skeleton) with three 6-second loops: idle, working and sleeping. The first drawing is kept as v1, and its flat silhouette stays the small-size version.
- **Alternatives considered:** A (two friends), C (mascot only).
- **Consequences:** Answers Q25. The agent's replies speak as Will in the first person, but chat stays plain text (app style D-7.02-5). Files in `design/character/` (v1, v2, animations, generator).

### D-7.06-1 · 2026-12-04 · Onboarding flow: v1 mockups approved
- **Status:** Accepted (user)
- **Context:** The user asked for a design of the two-part onboarding with each phase as a picture, including language, keyboard, theme, the AI introduction, connecting an API key or subscription, and a button that skips the AI onboarding and setup for now. After seeing the 12 mockups they said "ok good save it".
- **Decision:** Part 1 (full screen): welcome, language, keyboard, Wi‑Fi, appearance (light, dark, automatic, larger text), connect AI (subscription or API key, with "Skip AI setup for now", which also skips Part 2), ready or ready-with-AI-off. Part 2 (chat-view with Will): personality, about the user, what Wisp is used for plus how much Will may do on his own, and a summary of the files saved to the agent folder, with "Skip intro" in the header. Files in `design/onboarding/`.
- **Alternatives considered:** None shown; this is the first version.
- **Consequences:** Still open: which subscriptions are allowed (Q18), the rest of the questions (Q21), the agent folder location, Will's final art and the dark theme. Changes under `design/` trigger an image build.

### D-2.01-1 · 2026-12-04 · AI providers and how people connect them
- **Status:** Accepted (user)
- **Context:** Phase 2.01. Claude checked each provider's rules on 2026-12-04. OpenAI's "Sign in with ChatGPT" is open to all open-source apps (developers.openai.com/siwc). Anthropic does not allow third-party apps to offer a Claude.ai login or use Pro/Max tokens; the only allowed route is the user signing in to the official, unmodified Claude Code program (code.claude.com/docs/en/legal-and-compliance). Google does not allow Gemini consumer plans in outside tools; API key only.
- **Decision:** Will supports API keys for Anthropic (Claude), OpenAI, Google Gemini and OpenRouter; **Sign in with ChatGPT** (Plus/Pro); local models (Ollama and other OpenAI-compatible local servers); and **Claude Pro/Max through the official Claude Code program**, which the user installs and signs in to through Anthropic's own screen, with Wisp running it underneath.
- **Alternatives considered:** The same without Claude Code (Claude's recommendation); API keys only; Claude only.
- **Consequences:** Answers Q8 and Q18. Wisp must never show its own Claude login or store Claude.ai tokens. Preinstalling Claude Code in the image needs Anthropic's commercial terms, so for now the user installs it (Will can offer to). Onboarding screen 06 must show only allowed sign-ins (ChatGPT; Claude through Claude Code). Gemini sign-in is not possible. These rules change often: recheck them before building onboarding.

### D-2.01-2 · 2026-12-04 · Will's engine is built on Hermes Agent
- **Status:** Accepted (user)
- **Context:** The engine is the background service that runs Will: talks to the AI, runs tools, keeps chats, crons and skills. The bar, dots, widget and chat app are windows onto it, which is how all chats stay linked. Extended-view is modelled on Nous Research's Hermes Agent (MIT licence, Python), which already has crons, skills, memory, MCP, many providers, ChatGPT sign-in, local models and a Claude Code plugin.
- **Decision:** Build Will's engine on **Hermes Agent**. Every screen people see is Wisp's own; Hermes's terminal and desktop apps do not ship. Features are turned off or changed through Hermes's settings and plugins first; Wisp forks it only when something cannot be changed that way. The user asked that the look be 100% Wisp and that Hermes features can be removed or edited: both are allowed by the MIT licence.
- **Alternatives considered:** Own engine in Python, TypeScript or Rust.
- **Consequences:** Keep Hermes's copyright and MIT licence text, credit it in About, and never call the product Hermes. Memory and self-building must be off by default (D-0.00-6). Not yet checked: how cleanly a separate app can drive Hermes; the first build phase starts with a small prototype of that.

### D-2.01-3 · 2026-12-04 · Chat app in Tauri; bar, dots, widget and approval popups as a GNOME Shell extension
- **Status:** Accepted (user)
- **Context:** On GNOME, normal apps cannot grab the Super key or draw into the top bar, so the spotlight, dots and widget have to be a GNOME Shell extension (Q27). The chat app (chat-view and extended-view) was a free choice; the user wants a look that is 100% Wisp, Will's animations and macOS-level polish.
- **Decision:** Chat-view and extended-view are one **Tauri** app (HTML/CSS/TypeScript UI in a small Rust shell). The Super spotlight, taskbar dots and widget are a **GNOME Shell extension** (GJS). The user added: **allow/deny popups for the agent appear above the taskbar dots**, drawn by the extension, so they work even when the chat app is closed.
- **Alternatives considered:** GTK4 + libadwaita in Python, Electron, GTK4 in Rust.
- **Consequences:** Answers Q7 and Q27. Three parts talk to each other: the Hermes-based engine, the Shell extension and the Tauri app. Wisp ships its own GNOME version, so extension breakage on GNOME updates is under the project's control. Where the Super key's stock overview goes is decided in Phase 2.02.

### D-2.01-4 · 2026-12-04 · How much Will may do on its own: user-picked level, Balanced by default
- **Status:** Accepted (user)
- **Context:** Wisp's users range from AI builders to people with little PC skill. Silverblue's read-only, roll-back-able system already limits how badly Will can break the OS.
- **Decision:** Three levels, chosen in onboarding (screen 10) and in settings, **Balanced by default**:
  - **Careful:** Will reads, searches and opens things freely; every change needs a yes.
  - **Balanced:** reading, searching, opening apps and working inside the agent and projects folders are free; installing apps, changing settings, editing files elsewhere, sending email or messages and posting online need a yes.
  - **Free:** Will acts freely except for the always-ask list.
  - **Always asks, on every level:** deleting files, admin or system changes (sudo, rpm-ostree), and anything with money or passwords.
  The yes or no is asked in the allow/deny popup above the taskbar dots (D-2.01-3).
- **Alternatives considered:** Fixed Balanced for everyone; ask before every action; mostly free.
- **Consequences:** Answers Q9. Phase 2.05 builds this on top of Hermes's approval system.

### D-2.02-1 · 2026-12-05 · Super: one tap opens the spotlight, a double tap opens GNOME's overview
- **Status:** Accepted (user)
- **Context:** Q29. GNOME uses Super for its Activities overview; the spotlight needs Super too. Claude offered four options: keep the overview on other entry points (Claude's recommendation), tap vs. double tap, fold the overview into the spotlight, or remove it.
- **Decision:** The user's words: "1 tap opens the spotlight where you can search a app along with files and agent prompt wile 2 tabs opens the GNOME overview". The apps view stays on GNOME's own Super+A. The Activities button, hot corner and touchpad swipe are unchanged.
- **Alternatives considered:** Overview moved off Super; overview inside the spotlight; overview removed.
- **Consequences:** The spotlight opens at once on the first tap; a second tap within 350 ms swaps it for the overview, so there is no delay. The extension blocks GNOME's own Super handler while it is on and gives it back when it is turned off.

### D-2.02-2 · 2026-12-05 · Spotlight results work like Apple's: autofill, suggestions below, "Ask Will" always last
- **Status:** Accepted (user)
- **Context:** Q17: how the spotlight tells an app or file from a prompt. Claude recommended "matches first; a sentence of 3+ words or no match goes to Will; Ctrl+Enter always goes to Will". The user answered in words.
- **Decision:** Suggestions sit under the bar. The picked suggestion autofills in gray after the typed text ("fire" + "fox — Open app"). Tab, the arrow keys or the mouse pick another one, and typing just continues. The last row is always "Ask Will" (user: "allways have the last suggestion under all the others be send to will"). A sentence of 3+ words with no matching name starts with "Ask Will" picked; Ctrl+Enter always sends to Will. An app that is not installed gets an "Ask Will to install" row. Right arrow or End takes the autofill into the bar.
- **Alternatives considered:** Matches always first; Will always first; a prefix for Will.
- **Consequences:** Answers Q17. Apps come from GNOME's app index and files from the Files app's search provider, the same sources as the overview.

### D-7.04-1 · 2026-12-05 · GNOME's top bar styled after Ubuntu's; the left dock waits
- **Status:** Accepted (user)
- **Context:** The user asked to "customize the top bar to look like the ubuntu gnome top bar", the first GNOME customisation they have allowed (D-1.01-2 kept GNOME stock until asked). Claude asked whether that meant the top bar only or Ubuntu's left dock too, and recommended "top bar now, dock later".
- **Decision:** Top bar now, dock later (picked on the card). A small extension, `wisp-topbar@dinovlazar.github.io`, restyles the bar like Ubuntu's (Yaru): solid black at 32 px everywhere including the overview, tighter round pill buttons, semibold labels. Wisp's own font (Inter) and accent (blue) stand in for Ubuntu's font and orange (D-7.02-3, D-7.02-4).
- **Alternatives considered:** Top bar only, with no dock planned; top bar and a left dock together.
- **Consequences:** Ubuntu 26.04's bar is already close to stock GNOME, so the change is small on screen; tray icons (D-7.04-2) are the biggest visible difference. The right end of the bar stays free for the taskbar dots (Phase 2.03). The dock is open question Q30.

### D-7.04-2 · 2026-12-05 · Tray icons in the top bar (AppIndicator extension)
- **Status:** Accepted (user)
- **Context:** Ubuntu shows apps' tray icons (Discord, Steam, Dropbox) in the top bar; stock Fedora GNOME hides them. This adds a package, so the user picks (D-0.00-5). Claude recommended yes.
- **Decision:** Yes, add tray icons. The image installs Fedora's `gnome-shell-extension-appindicator` (66 in Fedora 45, the same extension Ubuntu ships) and turns it on for every user.
- **Alternatives considered:** No tray icons, keep the bar clean.
- **Consequences:** First package added to the image. Tray icons sit to the left of the status icons.

### D-2.03-1 · 2026-12-05 · Taskbar dot colours: white working, yellow blinking needs you, green ready, gray seen
- **Status:** Accepted (user)
- **Context:** Q15: what the taskbar dots' colours mean. Claude offered three options and recommended "yellow working, green done, gray seen, pulsing when Will needs a yes". The user tapped that option, then a minute later corrected it in words: "yellow needs you blinking white working".
- **Decision:** **White** = Will is working. **Yellow, blinking** = Will needs you (an allow/deny). **Green** = an answer is ready and not looked at yet. **Gray** = seen (also used when a chat failed). Green and gray keep the meanings from the picked option. A new token `dot-white` (#FFFFFF) joins `dot-yellow`, `dot-green` and `dot-gray`.
- **Alternatives considered:** Yellow working, green done, gray seen; green working, yellow needs you, gray done; gray working, yellow needs you, green done.
- **Consequences:** Answers Q15. White reads well on the black Ubuntu-style top bar (D-7.04-1) and keeps colour for the two states that want attention. The dot blinks with a timer, not an animation loop, so it blinks even where GNOME turns animations off (many VMs). A seen dot leaves the bar 10 minutes later (Claude's choice, easy to change). Placement (the user, after the first preview): the dots sit just left of the tray, volume, network and power icons, which keep the far right.

### D-2.04-1 · 2026-12-05 · The chat widget shows 5 chats and a "Show all chats" button
- **Status:** Accepted (user)
- **Context:** Phase 2.04, pulled into the dots PR because the user asked to see the drop-down. The product spec said the widget lists "all the active and very recent chats".
- **Decision:** The user: "keep it maxed at 5 chats with a button under to show more that will just open up the harness app". The widget drops down from the dots on hover or click: a header with Will's icon and a summary ("2 working · 1 needs you"), then the 5 newest chats (colour dot, name, status, time working, live), then a "Show all chats" button that opens the harness app (extended-view).
- **Alternatives considered:** A scrolling list of every recent chat.
- **Consequences:** The widget stays small. The harness app does not exist yet (Part 4): the button looks for the planned app id `io.github.dinovlazar.Wisp.desktop` and otherwise says the app is not built yet. Clicking a chat shows its answer as a notification until chat-view exists (Part 3).

### D-2.05-1 · 2026-12-05 · The allow/deny popup's buttons: Deny, Allow, Always allow
- **Status:** Accepted (user)
- **Context:** Phase 2.05. Hermes Agent lets an answer cover one step (once), the chat (session), every chat from now on (always), or say no (deny). Claude asked on a card and recommended "Deny, Allow, plus a small Allow for this chat link". The user answered in words: "deny, allow, always allow".
- **Decision:** Three buttons, left to right: **Deny**, **Allow** (blue, in the middle), **Always allow**. The first build had Allow on the right; after seeing the preview the user asked: "make allow the one in the middle". Allow covers this one step. Always allow is remembered by Hermes for that kind of step in every chat (it lands in `command_allowlist` in `~/.hermes/config.yaml`). Claude kept "Always allow" narrow: it covers one program and what it does (`flatpak install`), one folder in the home folder (`Documents`) or one tool, never a whole category. Steps on the always-ask list (D-2.01-4: deleting, admin or system changes, money or passwords, plus Will's own rules) and anything Hermes's own safety check flags show only **Deny** and **Allow once**, with a line saying why ("Deleting always asks, whatever level you picked").
- **Alternatives considered:** Deny, Allow and "Allow for this chat"; only Deny and Allow; all four Hermes choices.
- **Consequences:** Until the settings app exists (Part 4, Phase 4.04), an "Always allow" is undone by deleting its line under `command_allowlist` (`hermes config edit`). Claude's choice, easy to change: a request nobody answers waits 1 hour (`approvals.timeout: 3600`), then counts as a no.

### D-2.05-2 · 2026-12-05 · The popup drops down by itself and leaves the keyboard alone
- **Status:** Accepted (user)
- **Context:** Phase 2.05: what happens on screen when Will asks. Claude recommended this option.
- **Decision:** When Will asks, the popup drops down under the taskbar dots at once (the dot also blinks yellow, D-2.03-1), but it does not take the keyboard: whatever you are typing stays in your app, so a stray Enter cannot answer it. Answer with the mouse.
- **Alternatives considered:** Only the dot blinks and the popup opens from the widget; the popup takes the keyboard (Enter allows, Escape denies).
- **Consequences:** Several questions queue with a "1 of 2" count. The popup steps aside while the chat widget is open and comes back when it closes, never shows on the lock screen, and clicking a yellow chat in the widget brings its question back.

### D-2.05-3 · 2026-12-05 · The autonomy levels are a Hermes plugin, `wisp-autonomy`
- **Status:** Accepted (Claude, technical; follows D-2.01-2 and D-2.01-4)
- **Context:** Hermes's own approvals only cover risky shell commands. D-2.01-4 needs more: installs, settings, files outside Will's folders, sending, and a per-user level.
- **Decision:** A small Hermes plugin (`system_files/usr/share/wisp/hermes-plugins/wisp-autonomy/`) reads every tool call through Hermes's `pre_tool_call` hook and, when the level says so, hands it to Hermes's own approval gate, which sends the popup its question. The level lives in `~/.config/wisp/autonomy.json` (`{"level": "balanced", "free_folders": []}`) until the settings app exists. Hermes runs with `approvals.mode: manual`, so a command Hermes already flags is asked about once, by Hermes, not twice.
- **Alternatives considered:** Forking Hermes's approval code; Hermes's approval-transport plugins (they replace the prompt surface, but the run API already reaches the extension).
- **Consequences:** Best effort, not a sandbox: it reads commands and paths, and a determined program can hide what it does. Hermes's hard blocklist stays on underneath. The free folders (agent and projects folders) are empty until Q20 and Q23 place them, so on Balanced every file change in the home folder asks for now.

### D-3.01-1 · 2026-12-05 · Chat-view's screens are written in Svelte
- **Status:** Accepted (user)
- **Context:** Phase 3.01 starts the Tauri chat app (D-2.01-3), whose window is a web UI. Claude asked what to write it with and recommended Svelte.
- **Decision:** Svelte 5 with TypeScript, built by Vite (no SvelteKit). The app lives in `apps/wisp-chat/`.
- **Alternatives considered:** React; plain TypeScript with no framework.
- **Consequences:** A small, fast window that should scale to the extended-view panels (Part 4). Markdown via marked + DOMPurify; Inter and JetBrains Mono are bundled with the app.

### D-3.01-2 · 2026-12-05 · Voice messages become text on the PC
- **Status:** Accepted (user)
- **Context:** The spec says chat-view can "send a voice message". Hermes Agent has no speech-to-text over its API, but its own Python code can transcribe locally (faster-whisper) or through online services.
- **Decision:** On this PC, free and private: the app records the microphone and Hermes's local speech-to-text turns it into text in the composer, where the user can read it before sending. No online service is used, and none is fallen back to.
- **Alternatives considered:** Through an online service (OpenAI or Groq key); leaving voice out of Phase 3.01.
- **Consequences:** When Hermes goes into the image it needs its `voice` extra. The speech model (~150 MB) downloads on first use, so the first voice message is slow. Not yet tested with a real model: the cloud test machine cannot download it.

### D-3.01-3 · 2026-12-05 · The chat app is compiled inside the image build
- **Status:** Accepted (user)
- **Context:** CLAUDE.md says apps are mostly Flatpaks, but chat-view is part of Wisp itself, like the spotlight extension. Claude recommended building it in the image.
- **Decision:** A throwaway Fedora 45 stage in the `Containerfile` compiles the app on every image build and copies `/usr/bin/wisp-chat` into the image. The launcher (`io.github.dinovlazar.Wisp.desktop`, named "Wisp") and the icon come from `system_files/`. The image gains the WebKitGTK 4.1 runtime (`webkit2gtk4.1`), which the app needs.
- **Alternatives considered:** A Flatpak; not in the image yet.
- **Consequences:** One pipeline, a few minutes longer per build. The widget's "Show all chats" now finds the app (it opens a new chat until extended-view exists).

### D-3.01-4 · 2026-12-05 · Claude's choices inside Phase 3.01 (easy to change)
- **Status:** Accepted (Claude, reported to the user)
- **Decision:** (1) When Will needs a yes during a chat-view chat, the question shows inside that chat, with the same buttons and always-ask rules as the dots' popups (D-2.05-1), because chat-view chats are not yet linked to the dots (Phase 3.02 decides how both meet). (2) The window draws its own 52 px header (harness button, title, close) instead of GNOME's frame, as in the app style (section 7 of the design language). (3) Files and folders are passed to Will as `[Attached …: /path]` lines; pictures also as image parts. (4) Each chat-view chat is a Hermes session named `wisp-<time>-<random>`. (5) The app name on the launcher is "Wisp", from the planned app id.

### D-3.01-5 · 2026-12-05 · A model and effort picker in the chat
- **Status:** Accepted (user asked: "add a model and effort choose selector")
- **Context:** Hermes lets each request name a provider, a model and a reasoning effort, and lists every signed-in provider's models at `/api/model/options`.
- **Decision:** A small pill in the message box ("claude-opus-5-5 · High") opens a panel: the models grouped by provider, with "Will's default" on top, and an effort row Auto / Low / Medium / High / Max (Hermes's `reasoning_effort` unset / low / medium / high / xhigh). The effort row hides for models that have none. The choice goes with each message and is remembered for the next chats. It sits inside the chat, in line with "no options outside the chat" (Part 2).
- **Consequences:** Placement, labels and the five effort steps are Claude's choices, easy to change. Picking a model whose provider is not reachable fails like any engine error.

### D-7.03-1 · 2026-12-04 · First four wallpapers accepted
- **Status:** Accepted (user)
- **Context:** The user asked for four high-quality wallpapers in different styles using the chosen look, with reference images (Ubuntu low-poly mascot, illustrated landscape, cozy lofi scene, Windows 11 ribbons, silhouette on a sun). They liked all four and asked for them in the design folder.
- **Decision:** `design/wallpapers/` holds wisp-silk, wisp-lowpoly-fox, wisp-night-valley and wisp-fox-moon (3840 x 2160 PNG) and their source code.
- **Alternatives considered:** None rejected. Next: four natural green wallpapers (one in several colourways, like Fedora's), and two wallpapers with light and dark variants that carry the logo.
- **Consequences:** The default wallpaper and whether the fox becomes a mascot are still open. Nothing is in the OS image yet.

### D-7.03-2 · 2026-12-04 · Green set, Hills colourways and logo wallpapers accepted
- **Status:** Accepted (user)
- **Context:** The user asked for four natural green wallpapers (one in many colours, like Fedora's) and two wallpapers with light and dark variants, then for the logo in two wallpapers. After seeing previews they said "save all of them".
- **Decision:** Added to `design/wallpapers/`: wisp-green-valley, wisp-hills-{forest,sea,autumn,dusk,rose,night}, wisp-ferns, wisp-floating-isle, wisp-ripple-{light,dark}, wisp-glass-{light,dark} (3840 x 2160 PNG) and their source. Ripple and Glass render the Prompt mark in 3D and as frosted glass, an exception to the logo's "no effects" rule that applies to these wallpapers only.
- **Alternatives considered:** Smaller JPEG copies to keep the repo light. Not chosen; the PNGs (about 11 MB each) were kept at full quality.
- **Consequences:** The default wallpaper (light and dark) is still open. Nothing is in the OS image yet.

### D-7.03-3 · 2026-12-04 · Two storybook wallpapers close the wallpaper set
- **Status:** Accepted (user asked for them; final look to be confirmed)
- **Context:** The user shared a hand-drawn storybook landscape (ink outlines, dabbed foliage) and asked for "2 more and thats it": the same style done two different ways, in very high quality.
- **Decision:** `wisp-storybook-stream.png` (daytime stream and footbridge) and `wisp-storybook-waterfall.png` (waterfall glade at golden hour) added to `design/wallpapers/`, with shared brush code `src/sb.js`.
- **Alternatives considered:** None.
- **Consequences:** The wallpaper set is complete at 19 for now. The default is still open.

### D-7.03-4 · 2026-12-05 · Icon pack: Flat by default, Facet as an option in Settings
- **Status:** Accepted (user)
- **Context:** Phase 7.03. The user asked for three icon pack styles with five apps each as a preview, and shared two images as inspiration only: a flat, colourful pack with object-shaped icons, and a glossy pack on rounded tiles. Claude drew A Flat, B Glossy tile and C Facet (low-poly, drawn like Will), each with Files, Terminal, Web browser, Settings and Text editor, and recommended B.
- **Decision:** The user: "flat as default and facet as a option in setings". Flat (A) is Wisp's default icon pack; Facet (C) ships too and can be picked in Settings. Files are in `design/icons/`.
- **Alternatives considered:** B Glossy tile (Claude's recommendation); a mix of the styles.
- **Consequences:** The full packs followed at once (D-7.03-5). GNOME's Settings has no icon-theme picker, so the Settings switch waits for Wisp's settings (Part 4); `gsettings` switches the theme until then. The five apps were preview subjects only and choose no preinstalled app. (Numbered 4 because D-7.03-1 to 3, the wallpapers, are in the open wallpapers pull request.)

### D-7.03-5 · 2026-12-05 · Full Flat and Facet icon themes ship in the image
- **Status:** Accepted (user)
- **Context:** Right after D-7.03-4 the user asked: "make the full packs add them to the repo and iso and merge", then for icons for Firefox, Chromium, Vim, GIMP, VLC "and more common apps", the Will harness app, and Spotify, Claude, ChatGPT, gedit, Telegram, Chrome, VS Code, the trash bin and Blender.
- **Decision:** Two freedesktop icon themes, `Wisp-Flat` and `Wisp-Facet`, in `system_files/usr/share/icons/`, 86 icons each plus alternative names: the GNOME core apps, the harness app (`io.github.dinovlazar.Wisp`, Will's head), the apps the user named and other common ones Claude added (LibreOffice, Thunderbird, Inkscape, OBS, Steam, Discord, Krita, Audacity, Kdenlive, Transmission, Signal), folders, trash, drives and the common file types. Both inherit Adwaita and hicolor, so anything not drawn (including every symbolic icon) keeps GNOME's look. Wisp Flat is the GNOME default through `zz0-wisp.gschema.override`.
- **Alternatives considered:** Drawing every Adwaita icon, symbolic ones included (hundreds more; left for later if the user wants it).
- **Consequences:** Icons for other projects' apps are Wisp's own drawings in their colours, not copies of their logos. Listing an app here does not install it: preinstalled apps are still the user's choice (Phase 7.01). The icons are generated by `design/icons/src/`; add more there. Needs a check in the VM.

### D-7.03-6 · 2026-12-05 · Yaru is the default icon theme; Wisp Flat and Wisp Facet are options
- **Status:** Accepted (user)
- **Context:** After seeing the full Wisp packs and the redrawn Firefox icon, the user said: "ok add both icon packs in the distro as options but make Yaru the as the defult".
- **Decision:** The image installs Fedora's `yaru-icon-theme` package (Yaru, Ubuntu's icon theme) and sets `icon-theme='Yaru'` in `zz0-wisp.gschema.override`. Wisp Flat and Wisp Facet stay in the image as options.
- **Alternatives considered:** Wisp Flat as the default (D-7.03-4, now replaced on this point).
- **Consequences:** Yaru's colour is Ubuntu orange, not Wisp blue (its folders are orange). Fedora 45 has it (`yaru-icon-theme` 25.10.3-5.fc45, installed by the 5 Dec build). The Wisp app's icon in Yaru was settled by D-7.03-7. Switching themes is still `gsettings` until Wisp's settings app exists.

### D-7.03-7 · 2026-12-05 · The Wisp app's icon is Will's head in every theme
- **Status:** Accepted (user)
- **Context:** Chat-view (D-3.01-3) gave the Wisp app (`io.github.dinovlazar.Wisp`) the Wisp app-icon tile in `hicolor`, so Yaru showed the logo while the Wisp themes showed Will. Claude asked which one; the user picked "Will's head everywhere".
- **Decision:** `system_files/usr/share/icons/hicolor/scalable/apps/io.github.dinovlazar.Wisp.svg` is now Will's head (the Wisp Flat drawing, with the blue dot), so the app shows Will in Yaru and every other theme.
- **Alternatives considered:** Keeping the Wisp logo tile in Yaru.
- **Consequences:** The Wisp app-icon tile (`design/logo/variants/wisp-app-icon.svg`) stays a logo variant but no longer marks the app. Regenerate the hicolor copy from `Wisp-Flat` if Will's flat icon changes.

### D-2.04-2 · 2026-12-05 · The chat widget gets the "calm list" look
- **Status:** Accepted (user picked A, "A calm list")
- **Context:** The user asked for the widget to look "more clean and professional". Claude showed three looks, each built in the real widget and rendered in GNOME Shell: A calm list, B grouped by state with a dark button, C labelled status pills.
- **Decision:** A. Each chat has a plain status dot in its top-bar colour (white gets a thin gray ring so it shows on the white card), a medium-weight title, a status line and the time on the right. No dark chips and no coloured row fill; the yellow dot has a soft halo instead. A hairline sits under the header, and "Show all chats" is a plain row with the chat count and a chevron above a hairline. Newest chat stays on top.
- **Alternatives considered:** B (grouped under Needs you / Working / Ready, dark pill button); C (a labelled pill per chat instead of a dot).
- **Consequences:** Only the look changed; what the widget does (D-2.04-1) is the same. Renders in the project files under `wisp-widget-v2/`.

### D-7.01-1 · 2026-12-05 · Preinstalled: Blur my Shell, blurring only the overview and the lock screen
- **Status:** Accepted (user)
- **Context:** Phase 7.01 (the app list): the user picks every preinstalled app (D-0.00-5). The user asked: "make blur my shell a pre installed gnome extention". Claude asked which parts it should blur by default and recommended "everything but the top bar". The user picked "Only overview and lock screen", asked to see all four options rendered, and after viewing them confirmed C (only overview and lock screen). The renders are in the project files (`wisp-blur-v1/`).
- **Decision:** The image installs Fedora's `gnome-shell-extension-blur-my-shell` (78 in Fedora 45, supports GNOME 46 to 51) and turns it on for every user. By default it blurs only the overview (with its app folders) and the lock screen. The top bar stays solid black (D-7.04-1); menus, notifications, Will's chat widget, dialogs, the screenshot tool and app windows are not blurred. Anyone can switch more on in Blur my Shell's settings.
- **Alternatives considered:** Everything but the top bar; everything, top bar too (Blur my Shell's own defaults, which turn the black bar see-through); installed with all blur off.
- **Consequences:** One more package in the image. Install method is Fedora's package (Claude's choice, same as D-7.04-2): it follows Fedora's updates, no copy of the code in the repo. Wisp's defaults live in `zz0-wisp.gschema.override`; `build.sh` removes any compiled schema the package might ship inside the extension folder, because GNOME would read that one and skip Wisp's defaults (seen in testing). Compatibility with Wisp's own extension: with menu blur on, Blur my Shell makes every menu see-through and dark, which made Will's widget hard to read; the widget now keeps a frosted white background when Blur my Shell blurs it (`bms-popup-blurred`, Blur my Shell's documented class). The spotlight bar and the allow/deny popups are not menus and are never touched. Note: stock GNOME already blurs the lock screen, so the lock screen looks nearly the same either way; the overview is the visible change (blurred wallpaper instead of dark gray).

### D-3.02-1 · 2026-12-05 · "Show all chats" opens a chat list in the Wisp app
- **Status:** Accepted (user picked "A chat list in the Wisp app")
- **Context:** Phase 3.02 (linked chats). The widget's "Show all chats" was meant to open the harness app (D-2.04-1), which waits for Part 4, so a chat was lost once its dot faded.
- **Decision:** "Show all chats" opens an **All chats** list in the Wisp app: every saved chat, however it was started (Super, the app, or Hermes's own doors such as the terminal), newest first, grouped by day, with a search. Chats from outside Wisp carry a small label ("Terminal", "Telegram"…). Chats Will is still on show their dot colour. The new-chat screen shows three recent chats and an "All chats" link.
- **Alternatives considered:** Waiting for the harness app (Part 4).
- **Consequences:** Part 4 later moves the list into extended-view's side panel. Until the switch button (3.03) and extended-view exist, the top-left button in the chat opens the list (D-3.02-3).

### D-3.02-2 · 2026-12-05 · Chats started in the Wisp app get taskbar dots too
- **Status:** Accepted (user picked "Yes, every Wisp chat")
- **Context:** Phase 3.02. Until now only prompts from Super got dots.
- **Decision:** Every chat Will works on, from Super or the Wisp app, has a dot with the same colours (D-2.03-1). A follow-up in a chat that still has a dot reuses it. A chat that is on screen in a focused Wisp window turns gray (seen) as soon as Will finishes, and its allow/deny question asks inside the chat instead of popping up over the dots; the popup comes back if the user switches away.
- **Alternatives considered:** Only chats from Super get dots.
- **Consequences:** The app and the extension talk over D-Bus (D-3.02-3).

### D-3.02-3 · 2026-12-05 · How linked chats are built
- **Status:** Accepted (Claude, technical; within D-3.02-1 and D-3.02-2)
- **Decision:** The spotlight extension puts a small D-Bus object on the session bus (`io.github.dinovlazar.Wisp.Chats` at `/io/github/dinovlazar/Wisp/Chats`, under GNOME Shell's own name), in `link.js`; the app calls it from `src-tauri/src/link.rs` (zbus, already in the build). The app reports runs it starts (`Started`) and what each window shows (`Viewing`); it asks for a chat's running run (`ActiveRun`), to focus a window that already shows a chat (`FocusChat`) and for dot states (`States`). Clicking a chat in the widget brings its window forward or runs `wisp-chat --chat <id> [--run <id>]`; "Show all chats" runs `wisp-chat --all`. A chat opened while Will is still on it loads the saved messages and then follows the run live (Hermes replays a run's events from the start). Chats from Super now get a `wisp-<time>-<rand>` chat id like the app's. Each Wisp window is its own process; the top-left button in the chat opens the list until extended-view exists.
- **Consequences:** Without GNOME or the extension the app still works; the D-Bus calls quietly do nothing. An approval answered from the popup shows in the app as "answered elsewhere", because Hermes's event does not say what the answer was.

### D-3.03-1 · 2026-12-05 · What extended-view shows until Part 4
- **Status:** Accepted (user picked "Chats left, harness parts right")
- **Context:** Phase 3.03 (switch button). The top-left button in the chat switches to extended-view, whose two side panels pop up (product-spec, Part 2). Extended-view's real parts are built in Part 4, so the panels needed something to show now.
- **Decision:** Left panel: **Chats**, the All chats list (search, grouped by day, live dots, the open chat highlighted) with a New chat button. Right panel: **Harness**, the parts Part 4 builds (Projects, Crons, Plugins, Settings, Memory, Self-building) as greyed rows marked "Part 4". The separate All chats screen from Phase 3.02 is gone: the list lives in the left panel, and "Show all chats" in the taskbar widget (and `wisp-chat --all`) opens the app in extended-view (as D-2.04-1 first intended).
- **Alternatives considered:** Only the chats panel, the right one hidden until 4.01; both panels as empty frames, the chat list staying a screen of its own.
- **Consequences:** Part 4 replaces each grey row with the real thing; 4.02 (old chats and projects) builds on the left panel.

### D-3.03-2 · 2026-12-05 · The window grows out on both sides for extended-view
- **Status:** Accepted (user picked "Grows out on both sides")
- **Context:** Phase 3.03. Extended-view needs room for its two panels.
- **Decision:** Switching to extended-view widens the window by one panel (280 px) on each side, so the chat keeps its place and size on screen and the panels slide out around it; switching back gives the room back (exactly the old size and place if the window was not moved meanwhile). If the screen has no room, the window fills it, and switching back returns it to its old size. A maximised window just shows the panels inside.
- **Alternatives considered:** Fill the screen in extended-view; keep the window size and narrow the chat.
- **Consequences:** Wayland apps cannot move their own windows, so the shell extension does the move (D-3.03-3).

### D-3.03-3 · 2026-12-05 · How the switch button is built
- **Status:** Accepted (Claude, technical; within D-3.03-1 and D-3.03-2)
- **Decision:** The switch is the existing soft 32 px button top-left in the chat's header (design-language section 7); it stays on the chat's header, so it doesn't move on screen when the panels open, and it turns dark while extended-view is on. **Ctrl+B** does the same. The app starts in chat-view (the clean chat), except from "Show all chats". The window move is a new `Extend(pid, on, side)` method on the extension's D-Bus object (`link.js`, D-3.02-3) that grows or shrinks the window's frame with mutter; without the extension (or before the window is on screen) the app resizes itself through Tauri, which on Wayland can only grow to the right. Mutter's maximise calls are written for GNOME 49+ and older shells alike.
- **Consequences:** The window frame moves in one step (GNOME doesn't animate a client resize); the panels slide in after it and fade out before it shrinks, so the chat never jumps.

### D-4.01-1 · 2026-12-05 · A harness part opens inside the right panel
- **Status:** Accepted (user picked "Inside the right panel")
- **Context:** Phase 4.01 (side panels). Each part of the harness in extended-view's right panel needs somewhere to open.
- **Decision:** Clicking a part opens its page inside the 280 px right panel, with a back arrow (Esc also goes back) and the part's name in the panel's header. The chat stays in the middle the whole time.
- **Alternatives considered:** Open in the middle in place of the chat (recommended by Claude, for room); a large sheet over the chat and panels.
- **Consequences:** Part pages (4.02 to 4.06) are designed for a narrow column. Wide content such as forms or charts will need a compact layout, or a later decision to let the panel grow.

### D-4.01-2 · 2026-12-05 · What the right panel lists
- **Status:** Accepted (user picked "Add Skills, Usage, Activity, Phone")
- **Context:** Phase 4.01. Answers Q16 and Q24 for now. Hermes Agent's own dashboard has Status, Sessions, Config, API Keys, Logs, Analytics, Cron, Profiles, Skills, MCP, Webhooks, Pairing, Channels and System pages.
- **Decision:** The right panel lists Crons, Activity (Will's log of what it did), Usage (tokens and cost), Skills, Plugins, Memory, Self-building, Settings and Phone chat (talking to Will from Telegram, WhatsApp, Signal, Discord or Slack, through Hermes's gateway). Projects moved to the left panel (D-4.01-3).
- **Alternatives considered:** Add only Skills and Usage (Claude's recommendation); keep the original six.
- **Consequences:** The roadmap gains the new parts: Skills joins 4.03, and Usage, Activity and Phone chat join 4.04 (D-4.01-4).

### D-4.01-3 · 2026-12-05 · Projects sit in the left panel, above the chats
- **Status:** Accepted (user picked "Yes, Projects above chats")
- **Context:** Phase 4.01. Projects group chats, and roadmap 4.02 builds old chats and projects together.
- **Decision:** The left panel shows Projects at the top and Chats under it, like ChatGPT and Claude. Until 4.02, Projects holds one greyed "New project" row marked 4.02.
- **Alternatives considered:** Keep Projects as a harness part on the right.

### D-4.01-4 · 2026-12-05 · How the side panels are laid out
- **Status:** Accepted (Claude, layout; within D-4.01-1 to 3)
- **Decision:** Right panel: three small headings, **Work** (Crons, Activity, Usage), **Will** (Skills, Plugins, Memory, Self-building) and **Setup** (Settings, Phone chat). Each row has an icon, a name, a one-line description and a chevron; Memory and Self-building carry an "Off" pill (D-0.00-6). A part's page shows its icon, a sentence on what it is for, "Here you will" with what it will do, and "Coming in phase 4.0x" until that phase is built. Left panel: a "New chat" button in the header (replacing the "Chats" title and its icon button), then Projects, then Chats with its search. Both panels stay 280 px. Skills goes to phase 4.03; Usage, Activity and Phone chat go to 4.04. The part list and page texts live in `apps/wisp-chat/src/lib/parts.ts`.
- **Consequences:** The user can rename or regroup parts, or move a part to another phase, without changing the layout.

### D-7.01-2 · 2026-12-05 · Preinstalled apps come from Flathub
- **Status:** Accepted (user picked "Flathub")
- **Context:** Phase 7.01 (the app list, Q10). Stock Silverblue preinstalls Fedora's own Flatpak builds during installation; Wisp's installer does not, so the image needs its own way in.
- **Decision:** Every preinstalled app except Firefox comes from Flathub, unfiltered (closed apps allowed).
- **Alternatives considered:** Flathub limited to verified open-source apps; Fedora Flatpaks.
- **Consequences:** One source for preinstalled apps, the app store and Will's installs. Flathub is ranked above Fedora's Flatpak remote so the same app is never pulled from both (D-7.01-14).

### D-7.01-3 · 2026-12-05 · All of GNOME's own apps stay, plus the base system apps
- **Status:** Accepted (user picked "I'll pick each one from a list", then said "keep all the gnome apps")
- **Decision:** All 19 GNOME apps are preinstalled from Flathub: Calculator, Calendar, Clocks, Weather, Maps, Contacts, Text Editor, Image Viewer (Loupe), Document Viewer (Papers), Camera (Snapshot), Videos (Showtime), Audio Player (Decibels), Characters, Fonts, Logs, Disk Usage Analyzer, Connections, Extensions, Document Scanner. The apps in the Silverblue base image stay as they are: Files, Terminal (Ptyxis), Settings, Software, System Monitor, Disks, Help.
- **Alternatives considered:** The full set (Claude's recommendation, the same result); a slim core.

### D-7.01-4 · 2026-12-05 · Browser: Firefox, as in the base image
- **Status:** Accepted (user picked "Keep Firefox (as now)")
- **Decision:** Firefox stays the only browser, the RPM in the Silverblue base, updated with the image.
- **Alternatives considered:** Google Chrome; Brave; Firefox and Chrome both.

### D-7.01-5 · 2026-12-05 · Office suite: LibreOffice
- **Status:** Accepted (user picked "LibreOffice")
- **Decision:** LibreOffice from Flathub (`org.libreoffice.LibreOffice`).
- **Alternatives considered:** OnlyOffice; none.

### D-7.01-6 · 2026-12-05 · Video player: VLC
- **Status:** Accepted (user picked "VLC"; Claude recommended GNOME's Showtime)
- **Decision:** VLC from Flathub (`org.videolan.VLC`). Showtime is also there, as one of GNOME's apps (D-7.01-3).
- **Alternatives considered:** Showtime alone; Celluloid; Showtime and VLC.
- **Consequences:** Which of the two opens videos by default is not decided yet (GNOME picks on its own for now).

### D-7.01-7 · 2026-12-05 · No email app
- **Status:** Accepted (user picked "No mail app"; Claude recommended Thunderbird)
- **Decision:** No mail app is preinstalled. People use webmail or ask Will to install one.
- **Alternatives considered:** Thunderbird; Geary.

### D-7.01-8 · 2026-12-05 · Code editor: VSCodium
- **Status:** Accepted (user picked "VSCodium"; Claude recommended none)
- **Decision:** VSCodium from Flathub (`com.vscodium.codium`), VS Code without Microsoft's branding and telemetry.
- **Alternatives considered:** VS Code; Zed; none.
- **Consequences:** As a Flatpak, VSCodium's built-in terminal runs inside the Flatpak sandbox; reaching the system's tools needs `flatpak-spawn --host` (a known Flatpak limit).

### D-7.01-9 · 2026-12-05 · No music player
- **Status:** Accepted (user picked "None")
- **Decision:** No music library app. VLC and Audio Player (Decibels) play music files.
- **Alternatives considered:** Rhythmbox; Amberol; Spotify.

### D-7.01-10 · 2026-12-05 · Helper tools: Extension Manager and Flatseal
- **Status:** Accepted (user picked "Both"; Claude recommended only Extension Manager)
- **Decision:** Extension Manager (`com.mattjakeman.ExtensionManager`) and Flatseal (`com.github.tchx84.Flatseal`) from Flathub.
- **Alternatives considered:** Only one of them; neither.

### D-7.01-11 · 2026-12-05 · gedit, vim, GNOME Tweaks, git and nano
- **Status:** Accepted (user asked: "add the following installs: vlc, vs codium, gedit, vim, gnome-tweaks, git, nano")
- **Decision:** gedit from Flathub (`org.gnome.gedit`). vim (`vim-enhanced`), nano, git and GNOME Tweaks (`gnome-tweaks`) as Fedora packages in the image, because terminal programs and Tweaks can't run as Flatpaks.

### D-7.01-12 · 2026-12-05 · GIMP, OBS Studio, fastfetch, btop and the GitHub CLI
- **Status:** Accepted (user picked from Claude's list of suggestions: "gimp, fastfetch, btop, github cli, obs studio")
- **Context:** The user asked Claude to recommend more. Claude listed twelve and recommended fastfetch, btop, Distrobox and the GitHub CLI, leaving big apps to the app store or Will.
- **Decision:** GIMP (`org.gimp.GIMP`) and OBS Studio (`com.obsproject.Studio`) from Flathub; fastfetch, btop and the GitHub CLI (`gh`) as Fedora packages in the image.
- **Alternatives considered (not picked):** Distrobox, ripgrep and fd, tldr, Discord, Spotify, Steam, Bottles.
- **Consequences:** fastfetch shows Fedora's logo until Wisp's ASCII logo (D-7.02-6) is set as its default, which is a separate step.

### D-7.01-13 · 2026-12-05 · Will's engine, Hermes Agent, is built into the image
- **Status:** Accepted (user picked "Yes, built into the image")
- **Context:** Until now Hermes (D-2.01-2) was installed by hand for every test, so Wisp's spotlight, dots and app showed "Will is not set up yet" on a fresh install.
- **Decision:** The image carries Hermes Agent, pinned to a release (v0.23.6 at first), in `/usr/lib/wisp/hermes`, with the `hermes` command in `/usr/bin`. A user service, `wisp-engine.service`, starts its gateway at login for every user, after `wisp-engine-setup` turns on the local API server with a random key, links the `wisp-autonomy` plugin and writes a first `~/.hermes/config.yaml` (manual approvals, one hour to answer, plugin on) if there is none.
- **Alternatives considered:** Download Hermes on first boot; keep installing it by hand.
- **Consequences:** Hermes updates with the image (raising the pin in the Containerfile), never by `hermes update`, which refuses because of the image marker in `/etc/hermes/`. The image grows by about 2 GB on disk (Hermes's own Python 3.14, Node, ffmpeg, ripgrep and every Python extra Wisp needs: `all`, `anthropic`, `voice`, `messaging`, `documents`), because a read-only tree can't add Python packages later. A provider still has to be picked once (`hermes model`) until onboarding (Phase 7.06) does it. Built the way Hermes's own Docker image is built (D-7.01-14).

### D-7.01-14 · 2026-12-05 · How the preinstalled apps and Hermes get into the image
- **Status:** Accepted (Claude, technical; within D-7.01-2 to 13)
- **Decision:** An image can't carry Flatpaks (a `flatpak install` during the build doesn't survive into the booted system), so the Flathub apps are listed in `/usr/share/flatpak/preinstall.d/wisp.preinstall` (Flatpak's own preinstall format, Flatpak 1.17 or newer) and `wisp-flatpak-apps.service` runs `flatpak preinstall` at every boot once the network is up: it installs what is missing, retries every five minutes without internet, and never puts back an app the user removed. The service adds Flathub if it is missing (its remote file is fetched at build time), switches off any filter Fedora puts on it and ranks it above Fedora's own Flatpak remote. Terminal tools and GNOME Tweaks are Fedora packages in `build.sh`. Hermes is built in its own Containerfile stage by `build_files/hermes-build.sh`, following Hermes's Docker recipe: Hermes's package manager fetches its pinned, hash-checked tools, builds a sealed Python environment from Hermes's `uv.lock`, writes launchers for the fixed path, and an install stamp says the image updates it. The chat app's speech-to-text finds the image's Hermes Python (`voice.rs`).
- **Consequences:** On first boot the apps appear a few minutes after login, while about 3 to 4 GB of apps and runtimes download in the background. Tested in the cloud (Ubuntu 24.04): Hermes builds, runs read-only as a normal user, serves `/health` on 127.0.0.1:8642 and loads the autonomy plugin. The Fedora build and the first-boot install are checked by the image build and the VM test.

### D-4.02-1 · 2026-12-05 · A project is a folder with its chats
- **Status:** Accepted (user picked "A folder with its chats")
- **Context:** Phase 4.02 (old chats and projects). The product spec's projects folder (Phase 6.02) says every project made with the agent gets its own folder; Hermes Agent's own projects are folders too.
- **Decision:** Each project has a name, its own folder, notes for Will and its chats. A new project gets a new, empty folder, `~/Projects/<name>` for now (Q23 decides where the projects folder lives). Will works in that folder, keeps the project's documents and code there, and reads the project's notes in every chat of the project.
- **Alternatives considered:** Chats with shared notes and files and nothing on disk (like ChatGPT or Claude projects); just a named group of chats.
- **Consequences:** Phase 6.02 builds on this: the projects folder is where these folders go. Q23 is partly answered: `~/Projects` until the user decides.

### D-4.02-2 · 2026-12-05 · How chats get into a project
- **Status:** Accepted (user picked "Start inside, move later")
- **Decision:** A project has its own New chat button, and any chat can be moved into a project, to another project or out of it from its menu. A chat is in one project at most.
- **Alternatives considered:** Will suggests a project for each new chat; a chat belongs to the project it was started in and never moves.

### D-4.02-3 · 2026-12-05 · What you can do with an old chat
- **Status:** Accepted (Claude, within D-3.02-1 and D-4.01-3)
- **Decision:** Every chat row in the left panel has a menu (a "…" button on hover, or a right click): Rename (in place), Pin to the top / Unpin, Move to a project (D-4.02-2) and Delete, which asks once more because it can't be undone. Pinned chats show under "Pinned" above the date groups. A chat in a project stays in the main chat list too, with the project's name as a small tag, so search still finds every chat. All of it goes to Hermes's own chat store, so the taskbar widget and Hermes's other doors see the same names.
- **Alternatives considered:** Archive instead of delete; hiding project chats from the main list (as ChatGPT does).

### D-4.02-4 · 2026-12-05 · How projects look
- **Status:** Accepted (Claude, layout; within D-4.01-1, D-4.01-3, D-4.02-1 and D-4.02-2)
- **Decision:** In the left panel, Projects lists "New project" (asks for a name in place, then opens the new project with a new chat in it) and every project with its number of chats. A project opens as a page inside the left panel, like a harness part in the right one (back arrow, Esc): "New chat in this project", its folder (click to open it in Files), "Notes for Will", and its chats with their own search. The page's menu renames the project (its folder keeps its name), opens the folder, or removes the project; removing keeps its chats in the chat list and its folder with everything in it. In the chat's header a project chat shows "Project / Chat title"; clicking the project's name opens its page.

### D-4.02-5 · 2026-12-05 · How projects are built
- **Status:** Accepted (Claude, technical)
- **Decision:** Wisp keeps its own project list in `~/.config/wisp/projects.json` (`apps/wisp-chat/src-tauri/src/projects.rs`): name, folder, notes and chat ids. Hermes's own `projects.db` is not used: it matches chats to projects by the folder a terminal session started in, which Hermes's API server can't set. Each message in a project's chat sends the project's name, folder and notes as the run's `instructions`, which Hermes adds to the end of the system prompt. Rename, pin and delete use Hermes's `PATCH` and `DELETE /api/sessions/{id}`; a project's page reads its chats one by one (`GET /api/sessions/{id}`), so old chats show without paging.
- **Consequences:** Will is told the folder in words and moves there itself. If Hermes's API server later lets a run start in a folder, Wisp can pass the project's folder directly.

### D-4.03-1 · 2026-12-05 · How you make a scheduled job (cron)
- **Status:** Accepted (user picked "Both")
- **Context:** Phase 4.03 (crons, plugins and skills). Will's crons are Hermes Agent's cron jobs, which Hermes can also make from any chat.
- **Decision:** The Crons page has a **New job** button that opens a short form in the panel: "What should Will do?" and "When?" in plain words ("every weekday at 8am", "every 2h", "in 30m"), with quick picks (Every morning, Weekdays 9am, Every hour, Mondays, In 1 hour once). Under it, **"Or just ask Will in a chat"** starts a new chat with "Make a scheduled job: " waiting in the message box.
- **Alternatives considered:** The form only; asking Will in a chat only.

### D-4.03-2 · 2026-12-05 · How Wisp tells you a scheduled job finished
- **Status:** Accepted (user picked "Dot and notification")
- **Decision:** Each run of a job is a chat of its own, marked Scheduled in the chat list. While Will works on it, it has a white taskbar dot like any chat; when it finishes the dot goes **green**, and a **GNOME notification** says "Scheduled job done: <name>" with the start of Will's answer. Clicking the notification (or the dot's row in the widget) opens the chat in the Wisp app. A run that ends without an answer gets a gray dot and a "had a problem" notification; a run whose check found nothing new (Hermes's "suppressed" runs) just drops its dot.
- **Alternatives considered:** Green dot only; notification only; quietly in the chat list.

### D-4.03-3 · 2026-12-05 · Where new skills come from
- **Status:** Accepted (user picked "Official + community hubs")
- **Decision:** "Add skills" on the Skills page searches the official skills (the ~140 that Nous Research reviews and ships with Hermes) and the community hubs (skills.sh, ClawHub, LobeHub and the others Hermes knows). Hermes safety-scans every skill before it installs. A skill the scan has doubts about is added only after the user presses "Add anyway"; a skill the scan finds dangerous is never added. There is no box to paste any link. On 2026-12-05 the user added: **Will can also make his own skills when asked**, so the page has a "Made by Will" group and a "Teach Will a new skill" link that starts a chat for it.
- **Alternatives considered:** Official skills only; anywhere, including any GitHub link.

### D-4.03-4 · 2026-12-05 · Where new plugins come from
- **Status:** Accepted (user picked "Catalog + GitHub link")
- **Decision:** "Add plugins" searches Hermes's plugin catalog (each entry reviewed by a Nous maintainer and pinned to an exact commit) with one-click Add, and has an **"Install from a link"** box for any GitHub plugin. Before a link installs, Wisp warns: "Nobody reviewed this plugin. It runs code on your computer, with your permissions. Only add it if you trust whoever made it", and the user must press "Install anyway".
- **Alternatives considered:** The catalog only; no adding until the app store.

### D-4.03-5 · 2026-12-05 · What the three pages show
- **Status:** Accepted (Claude, layout; within D-4.01-1 and D-4.03-1 to 4)
- **Decision:** All three pages open inside the 280 px right panel (D-4.01-1). **Crons:** the jobs, running ones first, each with a status dot, its schedule in words and "Next: Tomorrow 8:00" (or Paused, Running now); a job opens in place with what Will does, its last run, Run now, Pause / Resume, Delete (asks once) and its last ten runs, which open in the middle. **Skills:** a search over Will's skills, in three groups, Made by Will, Added and Built in, each with an on/off switch; an added skill can be removed. "Add skills" opens as a sub-page (the back arrow and Esc come back). **Plugins:** only add-ons are listed: Wisp's own (`wisp-autonomy`) first, then what the user added and Hermes's two stand-alone ones (disk-cleanup, security-guidance). Hermes's other ~90 bundled plugins are AI providers, phone-chat connections and search or memory back ends; they belong to Settings and Phone chat (Phase 4.04). Turning off `wisp-autonomy` asks first, because Will then stops following the Careful / Balanced / Free level. A scheduled run's chat is read-only in Hermes, so the Wisp app says "A scheduled run can't be continued. Start a new chat to follow up."

### D-4.03-6 · 2026-12-05 · How crons, skills and plugins are built
- **Status:** Accepted (Claude, technical)
- **Decision:** Crons use Hermes's API server (`/api/jobs`: list, create, pause, resume, run, delete), with `deliver: local`; a job's runs are the chats whose id starts with `cron_<job id>_` (`apps/wisp-chat/src-tauri/src/crons.rs`). Skills and plugins have no API-server routes, so the app runs Hermes's own command line (`src-tauri/src/hermes.rs`; `hermes` from `$WISP_HERMES_BIN`, `$PATH`, `~/.local/bin`, Hermes's installer folder or `/usr/bin`): `config get/set skills.disabled`, `skills search --json`, `skills install --yes [--force]`, `skills uninstall --yes`, `plugins list --json`, `plugins enable --no-allow-tool-override`, `plugins disable`, `plugins search --json`, `plugins install --enable --yes-deps`, `plugins remove`. The skill list reads the SKILL.md files under `~/.hermes/skills/` itself (Hermes's `/v1/skills` leaves out switched-off skills). The taskbar side is `crons.js` in the Wisp GNOME Shell extension: every 30 seconds it reads `/api/sessions?source=cron`, because Hermes has no event stream for cron runs.
- **Consequences:** Hermes's safety scan, catalog pins and config rules stay Hermes's. If Hermes adds API routes for skills and plugins, `skills.rs` and `plugins.rs` can switch to them without the pages changing.

### D-7.01-15 · 2026-12-06 · The installer installs the preinstalled apps
- **Status:** Accepted (user picked "Inside the installer (ISO)"; how: Claude, technical)
- **Context:** Phase 7.01. In a fresh VM install the user found no LibreOffice and asked for more apps "at boot". Until now the 27 Flathub apps downloaded in the background after the first login (D-7.01-14), with nothing on screen. Claude asked when the apps should be on the computer: inside the installer (recommended), as Fedora packages in the image, or downloaded after login with a progress notification. The user picked the installer.
- **Decision:** Our ISO tool (bootc-image-builder's `anaconda-iso`) can't carry Flatpaks inside the ISO file, so the installer downloads them from Flathub while it installs Wisp: a kickstart `%post` in `disk_config/iso.toml` runs `/usr/libexec/wisp/wisp-flatpak-apps` (the same script `wisp-flatpak-apps.service` now runs) and relabels `/var/lib/flatpak` for SELinux. A failed download never stops the install; the boot service still installs anything missing.
- **Alternatives considered:** Carry the apps offline inside the ISO by moving to a newer ISO builder (image-builder's `bootc-installer` or Universal Blue's Titanoboa), still experimental in December 2026: left for later. Fedora packages in the image. Keep the after-login download and only show progress.
- **Consequences:** With internet during the install the apps are there at first boot, and the install takes longer (about 3 to 4 GB to download). An offline install gets them after the first boot with internet, as before. Updates still come from Flathub. Log on the installed system: `/var/log/wisp-install-apps.log`.

### D-7.01-16 · 2026-12-06 · More apps from Ubuntu's stock set
- **Status:** Accepted (user picked from a numbered list)
- **Context:** Phase 7.01. The user asked for "all the other stock ubuntu apps". Claude listed the 15 apps in a full Ubuntu 26.04 install that Wisp didn't have; the user picked 11 by number ("2 3 5 6 7 10 8 12 13 14 15").
- **Decision:** Added from Flathub: Resources (`net.nokyan.Resources`), Shotwell (`org.gnome.Shotwell`), Rhythmbox (`org.gnome.Rhythmbox3`), Transmission (`com.transmissionbt.Transmission`), Déjà Dup (`org.gnome.DejaDup`), AisleRiot Solitaire (`org.gnome.Aisleriot`), Mines (`org.gnome.Mines`), Impression for bootable USB sticks (`io.gitlab.adhami3310.Impression`, standing in for Ubuntu-only Startup Disk Creator), Archive Manager (`org.gnome.FileRoller`) and Firmware (`org.gnome.Firmware`, standing in for Ubuntu's Firmware Updater). Sysprof is a Fedora package in `build.sh` (Claude, technical: it isn't a Flathub app and needs its system service).
- **Alternatives considered (not picked):** Remmina, Thunderbird, Mahjongg, Sudoku.
- **Consequences:** Rhythmbox replaces D-7.01-9 (no music player). The preinstall list has 37 Flathub apps, a few hundred MB more to download during the install (D-7.01-15).

### D-7.03-8 · 2026-12-06 · Every Wisp wallpaper ships in the image; Glass is the default from boot
- **Status:** Accepted (user)
- **Context:** The user asked to "add all the wallpapers we have made as options in the distro settings from boot and use one of the wallpapers as a standard from boot wallpaper (one with the wisp logo)". Two wallpapers carry the Wisp logo, Glass and Ripple, each with a light and a dark version. Claude asked on a card and recommended Glass.
- **Decision:** All 19 wallpapers in `design/wallpapers/` (D-7.03-1 to 3) go into the image at `/usr/share/backgrounds/wisp/` and are listed in Settings > Appearance by `system_files/usr/share/gnome-background-properties/wisp.xml`: 17 tiles, because Glass and Ripple are light/dark pairs that follow dark mode. **Glass** is the default (picked on the card): `wisp-glass-light.png` in light mode, `wisp-glass-dark.png` in dark mode, set in `zz0-wisp.gschema.override` (the lock screen's own key, which has no dark version, gets the light one).
- **Alternatives considered:** Ripple as the default. The six round 2 drafts (`/mnt/project-files/design-round2/wallpapers/`) were left out: they are 1080p brand-option mockups, three of them show logos that were not chosen, and `design-language.md` says they are not part of the brand.
- **Consequences:** The PNGs stay at full quality (no conversion), which adds about 180 MB to the image. Fedora's own wallpapers stay in the list too (GNOME stock, D-1.01-2). The GDM login screen keeps its stock look. Existing users who already picked a wallpaper keep theirs; the default applies to new users and anyone who never changed it.

### D-7.03-9 · 2026-12-06 · Wisp's wallpapers come first in Settings > Appearance
- **Status:** Accepted (user)
- **Context:** After seeing the Settings list, where GNOME sorts every wallpaper by name and the Wisp ones were mixed in with the stock ones, the user asked: "make all our wallpapers be first".
- **Decision:** Each entry in `wisp.xml` gets a name of the form "01 Wisp Glass" to "17 Wisp Storybook Waterfall". GNOME Settings sorts by name with a plain byte compare (`bg-wallpapers-source.c`), so digits come before any letter: Glass, Ripple, Silk, Low-poly Fox, Fox and Moon, Night Valley, Green Valley, the six Hills, Ferns, Floating Isle, then the two Storybook scenes, and after them Fedora's own.
- **Alternatives considered:** Leading spaces (Settings strips them); removing the stock wallpapers (not asked).
- **Consequences:** The names are not shown on screen, only read out by screen readers ("01 Wisp Glass"). The only stock name that could still come first is one called exactly "Default Background", which GNOME always puts on top.

### D-3.01-6 · 2026-12-06 · What the Wisp app's new-chat screen shows
- **Status:** Accepted (user picked "Greeting + 3 starter prompts")
- **Context:** A polish pass on the Wisp app (thread "Polish the Wisp chat app's UI and UX", PR 25). Before, the new-chat screen said "What can I do for you?" above the recent chats.
- **Decision:** The screen greets by time of day ("Good morning / afternoon / evening. What can I do for you?") and offers three starter prompts as pills: "Tidy up my Downloads folder", "Why is my computer slow?", "Every morning at 8, tell me the weather". A tap only fills the message box; nothing is sent until the user sends it. Recent chats stay below. A chat started in a project keeps its own heading and has no starters.
- **Alternatives considered:** Greeting only; keep it as it was.

### D-7.04-3 · 2026-12-05 · Fancy window effects: open and close, plus the magic lamp
- **Status:** Accepted (user picked "Open/close plus magic lamp", after "Also add fancy window effects")
- **Context:** The user found the desktop stiff and asked for smooth animations "like Ubuntu". The stiffness came from the test VM: it ran without 3D acceleration, and GNOME Shell switches every animation off when it renders in software. With the user's yes, 3D acceleration was switched on for the VM `distro-gnome` (VirtualBox, VMSVGA, 128 MB video memory). Ubuntu's own animations are stock GNOME's, so the first question was how far to go beyond them: Wisp's own parts only, a speed control (Just Perfection), or fancy window effects. The user picked fancy effects, then which ones.
- **Decision:** The image ships two GNOME Shell extensions, on for every user: **Burn My Windows** (Simon Schneegans, GPL-3.0-or-later), which plays an effect when a window opens and closes, and **Compiz alike magic lamp effect** (hermes83, GPL-3.0), where a window pours into the bottom of the screen like a genie when it minimises. Window title bars get a **minimise button** next to close (`button-layout='appmenu:minimize,close'`), since stock GNOME has none.
- **Alternatives considered:** Open and close effects only; adding wobbly windows (Compiz windows effect); adding a desktop cube for workspaces too; no extra effects (Wisp's parts only); a speed control (Just Perfection).
- **Consequences:** Neither extension is a Fedora package, so `build.sh` downloads each from its author's release, pinned by version and sha256 (D-7.04-5). Neither follows GNOME's "Reduce animation" setting: they keep playing with animations off; the user can switch either off in Extension Manager. On stock GNOME (no dock, Q30) a minimised window pours into the bottom of the screen under where its app sits in the dash, or the bottom middle. A dock later would give it a real target.

### D-7.04-4 · 2026-12-05 · The open and close effect is Glide
- **Status:** Accepted (user picked "Glide"; Claude recommended "Wisps")
- **Decision:** Windows **glide** in and out: they fade, scale and tilt softly over 250 ms (Burn My Windows' Glide with its default settings), for every app, on opening and closing. Set in Wisp's profile `wisp-glide.conf`, which replaces Burn My Windows' own default (Fire).
- **Alternatives considered:** Wisps (windows gather from and scatter into glowing wisps); Fire (Burn My Windows' default); a random effect from all 31 each time.
- **Consequences:** Burn My Windows keeps its choice in profile files in each user's `~/.config/burn-my-windows/profiles/`, not in GNOME's settings, so a small per-user service copies Wisp's profile there once, before GNOME Shell starts (D-7.04-5). Anyone can change the effect in Burn My Windows' settings afterwards; Wisp never overwrites it.

### D-7.04-5 · 2026-12-05 · How the window effects are built into the image
- **Status:** Accepted (Claude, technical)
- **Decision:** `build.sh` downloads Burn My Windows v49 (its GitHub release zip) and the magic lamp v25 (extensions.gnome.org, version_tag 76122), checks each against a pinned sha256, unpacks it into `/usr/share/gnome-shell/extensions/<uuid>/`, compiles its settings schema in place (the magic lamp's download leaves the compiled file out) and checks the version in its `metadata.json`. Both are turned on in `zz0-wisp.gschema.override`. `wisp-window-effects.service` (systemd user, `Before=graphical-session-pre.target`, enabled globally) runs `/usr/libexec/wisp/wisp-window-effects-setup`, which copies `/usr/share/wisp/window-effects/wisp-glide.conf` into the user's profiles folder the first time, if no profile is there, and leaves a marker in `~/.config/wisp/` so it never acts again.
- **Consequences:** Raising `BMW_VERSION` / `LAMP_VERSION` and their sha256 is how the effects get updated. Both support GNOME Shell 45 to 51.

### D-7.04-6 · 2026-12-05 · How Wisp's own parts move
- **Status:** Accepted (Claude, design; within the user's ask "smooth like Ubuntu")
- **Decision:** Every Wisp part eases in and out instead of appearing at once, with GNOME-like timings (rules in `design/design-language.md`, section Motion). Spotlight: the dimmed backdrop fades and the bar drops 10 px into place while growing from 96 % (180 ms), and fades out faster (120 ms); tapping Super again mid-fade reopens it. Taskbar dots: colour changes fade (300 ms), a dot that leaves shrinks away (200 ms) before the others close the gap. Allow/deny popups: they slide back up when answered (150 ms), and the next waiting question slides in from the right (180 ms); with the widget opening over them they still go at once. Extended-view: the window glides out to both sides and back over 220 ms, the same time the panels slide in inside the app, and pressing the button again mid-glide turns it around. In the Wisp app: new messages rise in (240 ms; an old chat opens with its messages already in place), menus and the model picker pop open from where they are anchored (140 ms), and every transition follows one module, `apps/wisp-chat/src/lib/motion.ts`.
- **Consequences:** With GNOME's animations off (software rendering or "Reduce animation"), the extension's parts appear at once as before; the app's transitions follow `prefers-reduced-motion`. Further polish of the Wisp app's own animations happens in the thread "Polish the Wisp chat app's UI and UX".

### D-4.04-1 · 2026-12-06 · Settings is built in Phase 4.04 with the other three pages
- **Status:** Accepted (user picked "All four in one PR")
- **Context:** Phase 4.04 (settings, usage, activity and phone chat). Settings (providers, keys, MCPs, how careful Will is) is the biggest page. Claude recommended Activity, Usage and Phone chat first and Settings as a second PR.
- **Decision:** All four pages (Usage, Activity, Phone chat and Settings) come in one PR.
- **Alternatives considered:** Three now and Settings right after; Settings in a later phase.
- **Consequences:** After this phase a provider can be picked inside the Wisp app; `hermes model` in a terminal is no longer needed.

### D-4.04-2 · 2026-12-06 · Which phone apps Phone chat offers
- **Status:** Accepted (user picked "Telegram and WhatsApp, rest by form")
- **Context:** Phone chat lets you talk to Will from a phone app through Hermes Agent's gateway, which supports about 20 apps.
- **Decision:** Telegram and WhatsApp get a guided setup with a QR code. Signal, Discord and Slack get a short form where you paste a key, each field in plain words with where to find it. Each app has an on/off switch, a state (on, connecting, problem, off, not set up) and Forget.
- **Alternatives considered:** Every app Hermes supports, each with a form; Telegram only for now.
- **Consequences:** More apps can be added to the list in `phone.rs` later.

### D-4.04-3 · 2026-12-06 · How Will's Telegram bot is made
- **Status:** Accepted (user picked "Offer both, QR first")
- **Context:** Telegram needs a bot for Will. Hermes has a quick setup through Nous Research's setup service, which makes the bot from a QR scan; the bot's key passes once through that server.
- **Decision:** The Telegram page shows the quick QR first. Under it, "Or make the bot yourself" opens the BotFather way: make a bot in Telegram's @BotFather and paste its key, plus who may talk to Will.
- **Alternatives considered:** Quick QR only; BotFather only.
- **Consequences:** The fully private path stays available. The quick QR can't be tested in the cloud (no access to the setup service); it waits for the VM test.

### D-4.04-4 · 2026-12-06 · What the Activity page shows
- **Status:** Accepted (user picked "Feed of every step")
- **Context:** The Activity part answers "what did Will just do?" in the narrow right panel (D-4.01-1).
- **Decision:** A feed of every step Will took, newest first across all chats, grouped by day: each command, file, web visit and question, with its chat's name. It refreshes by itself (every 3 seconds while a step runs, else every 10). Clicking a step opens its chat; a failed step opens to show what went wrong. A filter shows only problems.
- **Alternatives considered:** A list of runs; runs that open into their steps.
- **Consequences:** The feed reads the 30 newest chats that used tools, at most 200 steps.

### D-4.04-5 · 2026-12-06 · How the app reaches Hermes for Phase 4.04
- **Status:** Accepted (Claude, technical)
- **Context:** Usage numbers, the phone-app setups, provider keys and sign-ins, the default model and MCP servers are not in Hermes's API server (port 8642). They are in `hermes serve`, the local backend Hermes's own desktop app uses.
- **Decision:** The Wisp app starts `hermes serve --host 127.0.0.1 --port 0` itself the first time one of these pages needs it, with a random token that only the app knows (`X-Hermes-Session-Token`), and stops it after 10 minutes without use or when the app closes (`apps/wisp-chat/src-tauri/src/backend.rs`). Activity still reads the API server's chats. How careful Will is stays Wisp's own file, `~/.config/wisp/autonomy.json` (D-2.05-3). When a change needs the gateway to restart, Hermes restarts it (exit code 75, `Restart=on-failure` in `wisp-engine.service`), and the app asks systemd to restart `wisp-engine.service` if it doesn't.
- **Alternatives considered:** Running `hermes serve` all the time as a second service (about 300 MB of memory for pages that are rarely open); calling Hermes's command line for each action (slow, and the QR setups need a running process).
- **Consequences:** Opening one of these pages the first time takes a few seconds. Only one `hermes serve` can run per computer.

### D-4.04-6 · 2026-12-06 · What the Settings page holds
- **Status:** Accepted (Claude, layout; within D-2.01-1, D-2.01-4 and D-4.01-1)
- **Decision:** The main page: "Will's brain" (AI providers, the model for new chats, how long Will thinks: Auto, Low, Medium, High, Max), "How careful Will is" (Careful, Balanced (default), Free as three cards, with the always-ask note), and "What Will can use" (apps and services through MCP). AI providers opens a sub-page: Sign in with ChatGPT (a code to type on OpenAI's page), Claude Pro or Max only through the official Claude Code program (`claude setup-token`, Wisp never asks for a Claude password), API keys for Claude, OpenAI, Gemini and OpenRouter (checked with the provider before saving; a key the provider refuses is not saved), and local models by address (Ollama, LM Studio). Apps and services lists MCP servers with switches, Sign in where one needs it and Remove, and adds them from Hermes's catalog or by address. An expensive model asks once before it becomes the default.
- **Consequences:** The keys are written to Hermes's own `~/.hermes/.env` by Hermes; the app shows only their first and last characters.

### D-4.05-1 · 2026-12-06 · How Will saves memories when memory is on
- **Status:** Accepted (user picked "Saves on his own")
- **Context:** Memory is off by default (D-0.00-6). Hermes Agent can save memories by itself or stage each one for a yes/no first (`memory.write_approval`).
- **Decision:** With memory on, Will writes his notes himself while you chat, with no yes/no. The Memory page shows every line, and you can change or forget any of it, or add your own.
- **Alternatives considered:** Will asks first, in the chat or on the Memory page, before each memory is kept.
- **Consequences:** `write_approval` stays false. Memory itself is opt-in, so nothing is remembered until you turn it on.

### D-4.05-2 · 2026-12-06 · Searching old chats is not part of the memory switch
- **Status:** Accepted (user picked "Old chats always on")
- **Context:** Hermes's `session_search` tool lets Will look back at past chats. It is separate from Hermes's memory notes and was already on.
- **Decision:** Will can always search old chats, with memory on or off. The memory switch covers only the notebooks. The Memory page says so.
- **Alternatives considered:** One switch for both (memory off means every chat starts fresh); a second switch for old chats.
- **Consequences:** Nothing to change in Hermes for old chats.

### D-4.05-3 · 2026-12-06 · Memory is Hermes's notes on this PC only
- **Status:** Accepted (user picked "Notes on this PC only")
- **Context:** Hermes has built-in memory (two small notebooks, `~/.hermes/memories/USER.md` about you and `MEMORY.md` Will's own notes) and six add-on memory services (Honcho, Mem0, Supermemory, Hindsight, OpenViking, Holographic), some online and needing a key.
- **Decision:** The Memory page offers only the built-in notebooks, shown as "About you" and "Will's notes". No add-on services for now.
- **Alternatives considered:** An Advanced list of the six services.
- **Consequences:** Memory never leaves the PC (apart from being sent to the AI model with each chat, like the rest of the chat). Add-ons can come in a later pass.

### D-4.05-4 · 2026-12-06 · How the Memory page and the default work
- **Status:** Accepted (Claude, technical; within D-0.00-6 and D-4.05-1 to 3)
- **Context:** Hermes's own default is memory on, so Will's engine in the image remembered from the first chat, against D-0.00-6.
- **Decision:** `wisp-engine-setup` adds `memory: {memory_enabled: false, user_profile_enabled: false}` to `~/.hermes/config.yaml` when it has no `memory:` section yet (new and existing installs); a section that is there is the user's choice and is left alone. The page's one switch sets both flags through Hermes's settings backend (`PUT /api/config`, D-4.04-5); the running engine picks it up in the next new chat without a restart. The notebooks are read and changed on disk by `memory.rs`, under Hermes's own lock file (`<file>.lock`, flock) with an atomic replace, entries split on the `§` line like Hermes, and each notebook kept to Hermes's size (1,375 and 2,200 characters by default; a change that shrinks one always works). The page shows how full each notebook is, lets you change, forget or add a line, and "Forget everything" (chats stay). The Off tag in the harness list follows the switch.
- **Alternatives considered:** A Hermes command for each change (Hermes has none for single entries); reading the config file directly (no YAML reader in the app).
- **Consequences:** Changes reach Will in the next new chat, because Hermes reads the notebooks once at the start of each chat. Tested against a real Hermes Agent v0.23.6 (switch, add, change, forget, and that the engine's prompt has the notes only when on).

### D-4.06-1 · 2026-12-06 · What self-building lets Will do
- **Status:** Accepted (user picked "Improve Wisp and himself")
- **Context:** Self-building exists but is off by default (D-0.00-6); what it covers was not defined. Hermes Agent also ships its own learning loop switched on: after long tasks it saves and polishes skills by itself, and a curator tidies old ones weekly.
- **Decision:** One switch, off by default, covers both. With it on, Will can build add-ons and fixes for Wisp and the desktop (an app, a command, a desktop add-on, a background job, a desktop setting, a tool for himself), asking before each change, and each change can be undone on the Self-building page; and Hermes's learning loop runs. With it off, Will builds nothing new for Wisp and makes or changes a skill only when asked.
- **Alternatives considered:** Only improve Wisp (learning left on as Hermes ships it); only improve himself (skill learning); Will suggests code to Wisp's GitHub repo instead of changing the PC.
- **Consequences:** `wisp-engine-setup` now writes Hermes's learning loop off as well as memory. Will can't replace Wisp's own parts; he builds alongside them.

### D-4.06-2 · 2026-12-06 · Switching self-building off keeps what Will built
- **Status:** Accepted (user picked "Keep it, stop building")
- **Context:** Off could either put Wisp back to stock (Claude's recommendation) or only stop Will making new changes.
- **Decision:** Off only stops Will building and learning on his own. Everything he already built keeps working, and the Self-building page can still undo any of it while off.
- **Alternatives considered:** Off takes everything out (files kept, on brings it back).
- **Consequences:** Will's build tools stay registered while off: applying refuses, listing and undoing work.

### D-4.06-3 · 2026-12-06 · How self-building works
- **Status:** Accepted (Claude, technical; within D-4.06-1 and D-4.06-2)
- **Decision:** Will drafts in his workshop, `~/.local/share/wisp/workshop`, a git repository with set folders (`extensions/`, `apps/`, `bin/`, `services/`, `autostart/`, `will-tools/`, `settings.ini`). `/usr/libexec/wisp/wisp-workshop` applies a draft as one commit, copies the approved state to `workshop-live/` and links each part into the home folder (GNOME extensions switched on in `enabled-extensions`, systemd user units enabled, Hermes plugins enabled, gsettings set with the earlier value kept for undo). Undo is a reverting commit; one that a later change builds on is refused. Nothing is written into the image, an add-on with the id of one of Wisp's is refused, and a file that isn't Will's is never replaced. The `wisp-self-building` Hermes plugin gives Will `wisp_build_apply`, `wisp_build_undo` and `wisp_build_list` and tells him once per chat (and when the switch changes) whether self-building is on and how to build. `wisp-autonomy` makes apply and undo always ask (category `build`, Deny or Allow once, the popup lists every file the change adds or changes), treats the live copy, its record and running `wisp-workshop` by hand as Will's own rules, and lets Will draft in the workshop freely only while self-building is on. The switch is `~/.config/wisp/self-building.json`; the Wisp app also sets Hermes's `skills.creation_nudge_interval` (10 on, 0 off) and `curator.enabled` through `hermes serve` (D-4.04-5). `wisp-engine-setup` writes both off when the config doesn't say, and enables the plugin once.
- **Alternatives considered:** Will editing Wisp's own files (the image is read-only, and an update would clash); tools that only exist while on (a running Hermes keeps its tool list until its config changes, so they would not follow the switch).
- **Consequences:** A new desktop add-on loads after logging out and back in (Wayland), a new tool for Will after his engine restarts; the page and Will both say so. Will's plugin tools sit behind Hermes's `tool_search`, so they cost little in every chat. The workshop can move into the agent folder once Q20 places it.

### D-4.07-1 · 2026-12-06 · What Wisp records while you show Will a job
- **Status:** Accepted (user picked "Steps, screenshots and your voice")
- **Context:** Q19 asked what "learn" produces, where recordings are kept and how privacy is handled. Hermes Agent reads pictures with any vision model, but video only with a video model (Gemini).
- **Decision:** A recording keeps the steps (each click with its app and window, what was typed into which box, windows that opened, keys pressed in GNOME itself), a screenshot at each click, after typing and when a window opens, and what the user says out loud (the microphone, written down later on this PC by Hermes's local speech-to-text). The microphone can be switched off from the red button. Password and PIN boxes are never written down, only "typed a password".
- **Alternatives considered:** A full screen video and the voice (only Gemini could read it, and it costs more); steps and screenshots without the microphone.
- **Consequences:** Works with every provider the user sets up. On Wayland, keys that go to an app window are not visible to the shell except as text in a box (GNOME's input method), so Enter and shortcuts inside apps show only through the screenshots and what the user says.

### D-4.07-2 · 2026-12-06 · Will saves a recording as a skill at once
- **Status:** Accepted (user picked "A skill, saved at once")
- **Decision:** "Teach Will" sends the checked steps and their pictures to Will in a new chat, and asks him to save the job straight away as a Hermes skill (named after the job, `skill_manage`) written in plain steps he can follow next time, then say in two or three lines what he saved. It shows under "Made by Will" on the Skills page, where it can be switched off or changed like any skill. Teaching the same recording again updates that skill.
- **Alternatives considered:** The user reads and edits the skill before it is saved (Claude's recommendation); an exact replay of the clicks and keys.
- **Consequences:** On the Careful level Will still asks before changing his skills (wisp-autonomy, D-2.01-4); on Balanced and Free he saves it at once.

### D-4.07-3 · 2026-12-06 · Recordings are checked first and kept on the PC
- **Status:** Accepted (user picked "Check first, keep recordings")
- **Decision:** Nothing goes to Will (or the AI provider) until the user presses Teach Will. When a recording stops, the Wisp app opens it on the Skills page: every step with its screenshot (a ring where the click was) and what was said, each one can be left out, and the job gets a name. Recordings stay on this PC, listed under Recordings on the Skills page, until the user deletes them there; they can be taught again.
- **Alternatives considered:** Check first and delete the recording once the skill is saved (Claude's recommendation); send at once and keep recordings.
- **Consequences:** Recordings use disk space until deleted (screenshots are PNGs, the voice is 16 kHz WAV).

### D-4.07-4 · 2026-12-06 · How skill recording works
- **Status:** Accepted (Claude, technical; within D-4.07-1 to 3)
- **Decision:** The Wisp GNOME Shell extension records (`recorder.js`): clicks from the pointer's button state read 50 times a second (app windows on Wayland get their clicks before any shell event filter), typing from GNOME's input method (the box's text and whether it is a password box), keys typed into GNOME itself from a stage event filter, screenshots with `Shell.Screenshot`, the microphone with `pw-record` (or `arecord`) in one WAV per stretch between pauses. A red button with a timer sits left of the taskbar dots while it records: Stop and check, Pause, microphone on or off, Throw this recording away; it pauses by itself when the screen locks and stops after 30 minutes. Start from the Skills page ("Record a skill", the window steps aside after a 3-second countdown and comes back when it stops) or by typing "record" in the Super bar (the app then opens on the recording). Each recording is a folder in `~/.local/share/wisp/recordings/<id>/` (`recording.json`, `shots/`, `voice-N.wav`; the app's own notes in `wisp.json`, what was said in `said.json`). `/usr/libexec/wisp/wisp-recording`, run with Hermes's Python, makes the small pictures (Pillow), cuts the voice per step and writes it down with Hermes's local speech-to-text, and makes the pictures for Will (at most 1280 px wide, a red ring on each click). The app and extension talk over the same D-Bus object as linked chats (`StartRecording`, `RecordingState`, `StopRecording`; `wisp-chat --recording <id>`).
- **Alternatives considered:** GNOME's own screencast (a video, D-4.07-1 picked steps); reading keys through Orca's keyboard monitor in Mutter (only Orca may use it).
- **Consequences:** Recordings move into the agent folder once Q20 places it. The skills live where Hermes keeps them (`~/.hermes/skills`) until then too.

### D-5.01-1 · 2026-12-06 · The app store's code lives in this repo until it goes on Flathub
- **Status:** Accepted (user picked "Here now, own repo at release")
- **Context:** Phase 5.01, Q22. The store is a standalone app for all distros (product spec, Part 4), so it could live in its own repo or next to the Wisp app.
- **Decision:** The store is built in this repo under `apps/wisp-store/`, next to `apps/wisp-chat/`, and moves to its own public repo (keeping its history) when it is published on Flathub for other distros.
- **Alternatives considered:** Its own repo from day one, pulled into the image at a pinned version like Hermes; in this repo for good.
- **Consequences:** One place to work and one CI while it takes shape; it can share the Wisp app's design tokens and parts. The split has to happen before the Flathub release, and shared parts must be copied or packaged by then.

### D-5.01-2 · 2026-12-06 · The app store is built with Tauri and Svelte
- **Status:** Accepted (user picked "Tauri + Svelte, like Wisp")
- **Context:** Q22. Options were the Wisp app's toolkit, GTK4 with libadwaita (native GNOME look), or building on Bazaar (a GTK4 Flatpak store written in C, the default store in Universal Blue's Bluefin, GPL-3.0).
- **Decision:** Tauri 2 with Svelte 5 and TypeScript (plain Vite), the same stack as the Wisp app (D-3.01-1), in Wisp's app style (D-7.02-5, `design/design-language.md`).
- **Alternatives considered:** GTK4 + libadwaita; a fork of Bazaar (fastest to a working store, but its GPL-3.0 would have decided the store's licence, and the licence is not chosen).
- **Consequences:** Same look as every Wisp screen and one skill set. It does not look like a native GNOME app, and the window needs WebKitGTK at run time (already in the image for the Wisp app).

### D-5.01-3 · 2026-12-06 · The app list comes from Flathub and each distro's own packages, open-source only
- **Status:** Accepted (user picked "Flathub + each distro's packages")
- **Context:** Q22. Claude recommended Flathub alone (the same source as Wisp's preinstalled apps and Will's installs, D-7.01-2); a hand-picked Wisp list was the other option.
- **Decision:** The store lists open-source apps from Flathub and from the running distro's own package repositories (dnf on Fedora, apt on Debian and Ubuntu, and so on), merged into one list. Closed apps are hidden from both: on Flathub by its own free-licence mark, for distro packages by the AppStream licence of each app.
- **Alternatives considered:** Flathub only (Claude's recommendation); a hand-picked Wisp list installed from Flathub.
- **Consequences:** More apps than Flathub alone, and terminal programs that are not on Flathub. More work: two sources to search, merge and install from, and each distro family behaves a little differently. Only apps with AppStream data (a name, icon and description) can show as apps; plain libraries and tools without it are not listed.

### D-5.01-4 · 2026-12-06 · Flathub first when an app is in both sources
- **Status:** Accepted (user picked "Flathub first")
- **Context:** D-5.01-3 means one app can be on Flathub and in the distro's packages. Wisp is image-based: a Fedora package there is layered onto the system image and needs a restart.
- **Decision:** Download installs the Flathub version. The distro's package is used only when Flathub doesn't have the app. The app's page says which source it comes from.
- **Alternatives considered:** Distro package first; ask each time.
- **Consequences:** Apps install at once and sandboxed, the same way on every distro. A distro package on Wisp (an app only Fedora has) shows that it needs a restart before Download.

### D-5.01-5 · 2026-12-06 · Send to agent on Wisp and on other distros
- **Status:** Accepted (user picked "Copy the prompt")
- **Context:** The product spec says Send to agent sends "install and download [app name]" to the agent in a new chat in the background. Other distros have no Will. Claude recommended sending it to Hermes Agent (the engine under Will) when it is installed.
- **Decision:** On Wisp, Send to agent starts a new chat with Will in the background, the same way as a spotlight prompt, so it gets a taskbar dot. On other distros the button copies "install and download [app name]" to the clipboard and says so, to paste into any AI chat.
- **Alternatives considered:** Send it to Hermes Agent if installed; show the button only on Wisp.
- **Consequences:** The store has to tell whether it is running on Wisp (Wisp's D-Bus service is there). No extra setup on other distros, and the prompt works with any agent the user has.

### D-5.01-6 · 2026-12-06 · How the store talks to its sources
- **Status:** Accepted (Claude, technical; within D-5.01-1 to 5)
- **Decision:** Flathub through its public web API (search, categories, app details, free-licence mark) and Flatpak itself for installing, removing and updating. Distro packages through each distro's AppStream data (names, icons, descriptions, licences) and PackageKit for installing (dnf5 backend on Fedora 44 and later, apt on Debian and Ubuntu, zypper and others elsewhere), the same layer GNOME Software and KDE Discover use. On image-based Fedora (Wisp, Silverblue, Bluefin) PackageKit can't install, so distro packages go through rpm-ostree's D-Bus API as layered packages. On Wisp, Send to agent uses the Wisp D-Bus link the Wisp app already uses (D-3.02-3). Apps are matched across sources by their AppStream id.
- **Alternatives considered:** Running `dnf`, `apt` and `flatpak` commands directly (a different command per distro, with no progress or permission prompts).
- **Consequences:** One code path per kind of source instead of per distro. How the store itself reaches other distros (Q31) affects this: a Flatpak build of the store needs permission to talk to Flatpak and PackageKit outside its sandbox.

### D-5.01-7 · 2026-12-06 · The store has a Skills section
- **Status:** Accepted (user asked for "a skills section"; sources by Claude, following D-4.03-3)
- **Context:** While Phase 5.01 was being written up, the user asked for a Skills section and an Add-ons section in the store.
- **Decision:** A Skills section lists skills from the same places as the Skills page: the official skills hub and the community hubs, each safety-scanned (a "caution" result asks first, a "dangerous" one is never offered). On Wisp, Download adds the skill to Will (through Hermes, as the Skills page does) and Send to agent asks Will in a background chat to add it and say what it does. On other distros, Download saves the skill folder (`SKILL.md` and its files) where the user picks, so any agent that reads skills can use it, and Send to agent copies a prompt to add it.
- **Alternatives considered:** None offered; the sources follow D-4.03-3.
- **Consequences:** The store and the Skills page share one list of sources and one safety check. Skills don't go through Flathub or the distro's packages, so D-5.01-3's open-source rule is checked from each skill's own licence where it gives one.

### D-5.01-8 · 2026-12-06 · The store has an Add-ons section with desktop add-ons and Will's plugins
- **Status:** Accepted (user asked for "an add-ons section" and picked "Both, in two rows")
- **Context:** Asked together with D-5.01-7. Options were desktop add-ons (GNOME Shell extensions), Will's plugins (Hermes plugins), or both.
- **Decision:** One Add-ons section with two rows. Desktop add-ons: GNOME Shell extensions from extensions.gnome.org (its rules already require a GPL-compatible open-source licence), only those that support the running GNOME Shell version; Download installs through GNOME Shell's own extensions D-Bus service, which shows GNOME's install prompt. Will's plugins: Hermes's plugin catalog, the same list as the Plugins page (D-4.03-4), installed the same way. Send to agent asks Will in a background chat to install either kind (on other distros it copies the prompt, D-5.01-5).
- **Alternatives considered:** Desktop add-ons only; Will's plugins only.
- **Consequences:** (Claude, within the decision) The desktop add-ons row shows only on a GNOME desktop, and the Will's plugins row only on Wisp, since other distros have no Will. Add-ons Will builds himself (D-4.06-3) stay on the Self-building page, not in the store.

### D-5.02-1 · 2026-12-06 · The store's layout: a sidebar on the left
- **Status:** Accepted (user picked "Sidebar on the left")
- **Context:** Phase 5.02 builds the store designed in Phase 5.01. Options were a sidebar on the left (like GNOME Software's newer layout and the Mac App Store), tabs along the top, or one long page.
- **Decision:** A sidebar on the left with search at the top, then Home, Apps, Skills and Add-ons, then Installed and Updates. The page shows on the right, with a back button for anything opened from it.
- **Alternatives considered:** Tabs along the top; one long page.
- **Consequences:** Room for more sections later (themes, Part 6). The Add-ons item shows only where it has something to list (a GNOME desktop or Wisp).

### D-5.02-2 · 2026-12-06 · The first page: Flathub's popular, trending and new apps, then categories
- **Status:** Accepted (user picked "Flathub's popular, new, trending")
- **Context:** What Home shows. Options were Flathub's own lists, categories only, or a row of apps picked by Wisp.
- **Decision:** Home shows Flathub's Popular, Trending and New lists (open-source apps only, D-5.01-3), then the ten Flathub categories. Nobody hand-picks apps.
- **Alternatives considered:** Categories only; a "Wisp picks" row.
- **Consequences:** Home stays fresh by itself with no list to keep up. A category page lists Flathub's apps first, then the distro's own apps that Flathub doesn't have.

### D-5.02-3 · 2026-12-06 · Installed and Updates pages
- **Status:** Accepted (user picked "Installed and Updates pages")
- **Context:** Whether the store also manages what is already on the computer. Options were both pages, Installed only, or neither (leave it to GNOME Software).
- **Decision:** An Installed page (apps from Flathub and the distro, Will's skills, desktop add-ons and Will's plugins, each with Remove) and an Updates page (one Update per item and Update all, with a count in the sidebar).
- **Alternatives considered:** Installed only; neither.
- **Consequences:** On Wisp, the system image itself is updated by bootc in the background, so Updates only says that Wisp is ready after a restart. Desktop add-ons update by themselves when you log in, so they are listed apart. Apps that come with the image (Firefox) can't be removed here.

### D-5.02-4 · 2026-12-06 · The store goes into the Wisp image now, next to GNOME Software
- **Status:** Accepted (user picked "Yes, as an extra app for now")
- **Context:** Phase 5.03 decides whether the store replaces GNOME Software. The question here was whether the image carries the store before that.
- **Decision:** The image builds Wisp Store in its own stage, the same way as the Wisp app (D-3.01-3), and adds its launcher next to GNOME Software. GNOME Software stays the default until Phase 5.03.
- **Alternatives considered:** Keep the store out of the image until 5.03.
- **Consequences:** It can be tested in the VM straight away. The image build takes a few minutes longer.

### D-5.02-5 · 2026-12-06 · How skills download without Will
- **Status:** Accepted (Claude, technical; within D-5.01-7)
- **Context:** D-5.01-7 says skills are safety-scanned. The scan is Hermes's own (`hermes skills install`), so it only exists where Hermes is installed.
- **Decision:** With Hermes (Wisp, or any distro with Hermes Agent), Download runs `hermes skills install`: a "caution" result asks first ("Add anyway"), a "dangerous" one is refused. Without Hermes, Download saves the skill's folder where you pick, and only for skills from the official hub and trusted makers; community skills can't be downloaded there because nothing scans them (Send to agent still copies a prompt).
- **Alternatives considered:** Save any skill without a scan; port Hermes's scanner into the store.
- **Consequences:** No unscanned community skill reaches a computer through the store.

### D-5.02-6 · 2026-12-06 · The store's name: Wisp Store
- **Status:** Accepted (user picked "Wisp Store")
- **Decision:** The app is called Wisp Store. Program `wisp-store`, app id `io.github.dinovlazar.WispStore`. Its icon is a blue shopping bag with the Prompt mark's chevron and an orange dot (Claude's draft, in `design/icons/src/theme.js`; easy to redraw).
- **Alternatives considered:** Other names offered on the card.
- **Consequences:** Added to facts.md.

### D-5.02-7 · 2026-12-06 · The store shows Yaru's icons
- **Status:** Accepted (user asked: "use yaru icon pack")
- **Context:** The first previews drew apps with Wisp Flat icons. Yaru is Wisp's default icon theme (D-7.03-6).
- **Decision:** (Claude, reading the ask) The store shows each app with the icon the desktop's icon theme draws for it, so on Wisp the same Yaru icon as in the app grid; apps Yaru doesn't draw keep their own icon, as they do in the app grid. The theme is read from `org.gnome.desktop.interface icon-theme`, so it follows a switch to Wisp Flat or Facet too.
- **Consequences:** Wisp Store's own launcher has no Yaru icon, so it shows its own (a blue bag with the Prompt chevron), like the Wisp app shows Will's head (D-7.03-7).

### D-5.03-1 · 2026-12-06 · Wisp Store is the default store, GNOME Software stays visible
- **Status:** Accepted (user picked "Default, both visible")
- **Context:** Phase 5.03 (roadmap: "Default store on the distro"). Since Phase 5.02 Wisp Store has been an extra app next to GNOME Software (D-5.02-4). Options were: Wisp Store the default with GNOME Software hidden but still doing background updates (Claude's recommendation); replace GNOME Software fully, with a Wisp updater taking over background updates; Wisp Store the default with both in the app grid; or keep things as they are.
- **Decision:** Wisp Store becomes the app that opens store links and Flatpak install files. GNOME Software stays installed and in the app grid, keeps its background update checks and notifications, and still opens what Wisp Store doesn't (D-5.03-2).
- **Alternatives considered:** GNOME Software hidden; GNOME Software removed; no change.
- **Consequences:** Two stores show in the app grid and in search. Nothing about system or Flatpak updates changes. Removing or hiding GNOME Software can still come later, once Wisp Store has passed the VM test.

### D-5.03-2 · 2026-12-06 · What "default" covers
- **Status:** Accepted (Claude, technical; within D-5.03-1)
- **Decision:** Wisp Store opens `appstream://` links (the install links on app websites), `flatpak+https://` links and `.flatpakref` files (what flathub.org's Install button downloads), set in `/etc/xdg/gnome-mimeapps.list`; its launcher lists those types and takes them as `%U`. A link opens the app's page (Flathub first, then the distro's own apps, D-5.01-4). Something the store doesn't offer (an app that isn't open source, D-5.01-3; a `.flatpakref` from a source other than Flathub; an app neither source has) opens a short page saying why, with "Open in GNOME Software", which runs `gnome-software --details=<id>` or `--local-filename=<file>`. GNOME Software keeps `.flatpakrepo` files, `.flatpak` bundles, `.rpm` files and firmware files. Only one store window runs: a link clicked while it is open goes to that window (`tauri-plugin-single-instance`).
- **Alternatives considered:** Also take `.flatpakrepo` and `.flatpak` bundles (they add sources or apps the store can't check for an open-source licence); install other sources' `.flatpakref` files in the store with a warning (would bend D-5.01-3).
- **Consequences:** A user can still pick another app per file type in Files ("Open With") or `~/.config/mimeapps.list`, which comes before `/etc/xdg`. The dash (favourites) is unchanged.

### D-5.03-3 · 2026-12-06 · Icons for apps the store doesn't offer and for Will's plugins
- **Status:** Accepted (user asked: "add icons for all apps and plugins that have icons like gimp and spotify")
- **Decision:** (Claude, reading the ask) The "Open in GNOME Software" page shows the app's icon (the icon theme's, else Flathub's, else the install file's own `Icon=`), so Spotify shows Spotify's icon. Will's plugins show the catalog's own icon when it gives an https one, else the icon theme's for the plugin's name, else the icon of the app the plugin is for, found by a whole word of its name in a short list in `addons.rs` (Spotify, Discord, Telegram, Slack, Signal, Teams, Zoom, Obsidian, GIMP, Blender, OBS, VLC, LibreOffice, VS Code and others) and taken from the icon theme, the installed app or Flathub. Plugins for nothing on that list (Google Meet, Disk cleanup, Image generation) keep the plugin placeholder.
- **Alternatives considered:** Matching plugins to Flathub apps by search (could pick a wrong app's icon); brand icons from a web icon set (not the app's own icon).
- **Consequences:** GIMP and other Flathub apps already showed Flathub's icon on their pages; only the cloud test lacked them, because Flathub's pictures are blocked there. A new plugin for an app gets its icon once a line is added to the list.


### D-6.01-1 · 2026-12-06 · Will's agent folder is ~/Will
- **Status:** Accepted (user picked "~/Will in the home folder")
- **Context:** Phase 6.01, open question Q20. The spec asked whether the agent folder sits on the desktop, in the home folder or both. Stock GNOME shows no desktop icons. Options were: `~/Will` pinned in the Files sidebar (Claude's recommendation); `~/Agent`, the same with a generic name; hidden in `~/.local/share/wisp`, opened from the Wisp app.
- **Decision:** The agent folder is `~/Will`, made at the first login, pinned once in the Files sidebar (`~/.config/gtk-3.0/bookmarks`; unpinning it sticks) and shown with Will's head as its icon in Files.
- **Alternatives considered:** `~/Agent`; a hidden folder.
- **Consequences:** The folder's name follows the agent's name (D-7.02-8). Where the projects folder goes is still Q23 (Phase 6.02).

### D-6.01-2 · 2026-12-06 · What is in it: Will's brain, keys stay hidden
- **Status:** Accepted (user picked "Will's brain, keys stay hidden")
- **Context:** The user's list (spec, Part 5): personality, user info, how the user plans to use the OS, memory, crons, CLAUDE.md, instructions, skills, MCPs "and more". Options were: the brain only, with keys, logs and the chat database left in Hermes's folder (Claude's recommendation); the same plus every chat as a readable file; Hermes's whole folder (`~/.hermes`) moved there.
- **Decision:** `~/Will` holds `README.md`, `Personality.md`, `Instructions.md` (Will's CLAUDE.md), `How I use Wisp.md`, `Memory/` (`USER.md` "About you" and `MEMORY.md` "Will's notes"), `Skills/`, `Recordings/`, `Crons.md` and `MCP apps.md`. API keys (`.env`, `auth.json`), logs, caches and the chat database stay in `~/.hermes`.
- **Alternatives considered:** Readable chats too; the whole engine folder.
- **Consequences:** Chats are read in the Wisp app, not in Files. The two lists leave out anything that looks like a key (a URL's query part, `--token X`, `KEY=X`). Skill recordings moved from `~/.local/share/wisp/recordings` (D-4.07-3) to `~/Will/Recordings`, as Q19's answer said they would.

### D-6.01-3 · 2026-12-06 · The files are live
- **Status:** Accepted (user picked "Yes, the files are live")
- **Context:** Options were: edit the files and Will follows them (Claude's recommendation); a read-only view, every change made in the Wisp app.
- **Decision:** Editing `Personality.md`, `Instructions.md`, `How I use Wisp.md`, the notebooks or a skill in any text editor changes Will from his next chat. `Crons.md` and `MCP apps.md` are lists Wisp rewrites whenever they change; jobs and apps are changed in the Wisp app or by asking Will.
- **Alternatives considered:** Read-only.
- **Consequences:** A deleted starter file comes back at the next login; deleting `Memory`, `Skills` or `Recordings` deletes what was in them (the README says so). Will himself asks first, on every autonomy level, before changing `Personality.md`, `Instructions.md`, `How I use Wisp.md` or `Memory/` (D-6.01-4).

### D-6.01-4 · 2026-12-06 · How the folder is wired to Will's engine
- **Status:** Accepted (Claude, technical; within D-6.01-1 to 3)
- **Decision:** The real files live in `~/Will`; Hermes reaches them through links: `~/.hermes/SOUL.md` → `Personality.md`, `~/.hermes/memories` → `Memory`, `~/.hermes/skills` → `Skills` (and `~/.local/share/wisp/recordings` → `Recordings`). `/usr/libexec/wisp/wisp-agent-folder setup`, run by `wisp-engine-setup` before every engine start, makes what is missing and, for an existing user, moves what Hermes already had into the folder (a clash is kept aside as `<name>.before-wisp-<time>`; a link the user made elsewhere is left alone). Hermes's stock personality ("You are Hermes Agent, built by Nous Research…", which Will was still using) is replaced by Will's own, written from `design/character/README.md`; a personality the user already wrote is kept. A new Hermes plugin, `wisp-agent-folder`, passes `Instructions.md` and `How I use Wisp.md` on once per chat and again when they change, with a short note on the folder (text in `<!-- -->` comments is left out, so the starter files add nothing). `wisp-agent-folder.path` (a systemd user path unit, on for every user) rewrites `Crons.md` and `MCP apps.md` when `~/.hermes/cron/jobs.json` or `~/.hermes/config.yaml` changes. The wisp-autonomy plugin counts `Personality.md`, `Instructions.md`, `How I use Wisp.md` and `Memory/` as Will's own rules (always ask).
- **Alternatives considered:** Moving Hermes's whole home with `HERMES_HOME` (would move keys and logs too); links the other way round, real files in `~/.hermes` (the folder would show link arrows and deleting it would do nothing, contrary to "live"); links to single notebook files (Hermes replaces those files on every save, which would break the link).
- **Consequences:** Tested against a real Hermes Agent v0.23.6: it reads Will's personality, saves notes and skills through the links, and the plugin's note and instructions reach the model. `How I use Wisp.md` is filled in by the onboarding chat later (Phase 7.06, Q21).

### D-2.06-1 · 2026-12-06 · Web search: free, no sign-up
- **Status:** Accepted (user picked "Free, no sign-up")
- **Context:** Phase 2.06, Will's hands. The user asked whether Will can control the desktop and the browser and search the web like Claude in the Claude app. Hermes Agent v0.23.6 has `web_search` and `web_extract`; with no key it rotates across the free tiers of Exa, Parallel, Firecrawl and Keenable. Options were: that free rotation (Claude's recommendation); DuckDuckGo (free, unofficial); a paid service by key (Brave, Exa, Tavily, Firecrawl, Perplexity).
- **Decision:** Will searches for free with no sign-up out of the box. A Web search page in the Wisp app's Settings (under "What Will can use") lets the user add a key for Tavily, Perplexity, Exa, Firecrawl or Brave Search later; with a key Will uses that service (the first in Hermes's own order), and removing every key goes back to free.
- **Alternatives considered:** DuckDuckGo; paid by key only.
- **Consequences:** Nothing to set up in `wisp-engine-setup`. The free services can be slow at busy times. Not tested live: the free services are blocked from the cloud and from the user's device's sandbox.

### D-2.06-2 · 2026-12-06 · Browser: Hermes's own Chromium, built into the image
- **Status:** Accepted (user picked "Hermes's own Chromium"; building it into the image is Claude's, technical)
- **Context:** Hermes's browser tool (`browser_exec`) drives Chromium over the DevTools protocol and can't drive Firefox. Options were: Will's own Firefox window with its own profile (Claude's recommendation); a Wisp add-on in the user's Firefox; Hermes's own Chromium; only through desktop control.
- **Decision:** Will browses with Hermes's own Chromium (Chrome for Testing 158, pinned and hash-checked by Hermes), headless, a fresh profile per chat. `hermes-build.sh` installs it into Hermes's tree in the image and records its path in `/etc/hermes/chromium-executable-path`, as Hermes's Docker image does, so it works from the first boot without a 200 MB download; `build.sh` fails the build if it misses a library. Firefox stays the user's browser (D-7.01-4).
- **Alternatives considered:** Firefox by WebDriver BiDi in its own profile; a Firefox add-on (needs Mozilla signing); desktop clicks only.
- **Consequences:** The image grows by about 300 MB. Will's browsing doesn't see the user's Firefox logins. Its own update notices are off (`BH_UPDATE_CHECK=0` in `wisp-engine.service`): it updates with the image.

### D-2.06-3 · 2026-12-06 · Desktop: Wisp's extension and Hermes's driver together
- **Status:** Accepted (user said "both": "i ment C both")
- **Context:** GNOME on Wayland lets no ordinary program see the screen or send clicks. Options were: Wisp's own, in the Wisp GNOME Shell extension (Claude's recommendation); Hermes's ready-made driver (cua-driver); both, the extension for clicks and typing and cua-driver for reading buttons and text in windows.
- **Decision:** Both. The Wisp extension (`desktop.js`) gives Will screenshots, the window list, clicks, drags, scrolling, typing and keys through a D-Bus object, and the new `wisp-desktop` Hermes plugin gives him one `desktop` tool for it. Hermes's `computer_use` (cua-driver 0.52.0, now in the image with its MCP client, the `computer-use` extra) reads a window's buttons, fields and text by name through accessibility (`native_wayland: true`, no overlay cursor). While Will acts the screen gets a Wisp-blue edge, a "Will is using your computer" pill with Stop, and a ring where he clicks.
- **Alternatives considered:** The extension alone; cua-driver alone.
- **Consequences:** cua-driver's own GNOME helper (`winrects@cua`) is not used: its makers keep it off on GNOME 50 and newer after session crashes, and Wisp is on 51. Without it cua-driver can read windows but not click by element (tested: elements come back without a handle), so all acting goes through the extension, and Will's note says so.

### D-2.06-4 · 2026-12-06 · How Will's hands are kept safe
- **Status:** Accepted (Claude, technical; within D-2.06-1 to 3 and D-2.01-4)
- **Decision:** (1) The extension answers only Will's engine: a call is served when the calling program, or one of up to six programs that started it, runs from `/usr/lib/wisp/hermes`. (2) `Type` refuses while a password or PIN box has the keyboard and tells Will to ask the user. (3) Stop on the pill ends every run Will is working on (`POST /v1/runs/<id>/stop`) and refuses his clicks for 5 seconds. (4) wisp-autonomy: screenshots and window lists are free; clicking, typing, keys and scrolling ask on Careful only, like `computer_use` and the browser. (5) Hermes's computer_use asks its own question before every click on every level; `wisp-engine-setup` adds `cua:<action>:background` to `command_allowlist` once, so Wisp's rules decide and there is one question, not two. (6) `wisp-engine.service` sets `XDG_SESSION_TYPE=wayland` and `WAYLAND_DISPLAY=wayland-0`, since the engine can start before GNOME tells systemd where its session is.
- **Alternatives considered:** A shared secret file (any program of the user's could read it); letting Hermes ask too (two popups per click).
- **Consequences:** On Balanced and Free, Will clicks and types without asking; typing into a chat app and pressing Enter can send a message without the "send" question, because clicks can't be read like commands. Tested in a headless GNOME Shell 46 with GNOME Text Editor and zenity, and end to end with a real Hermes v0.23.6 and a stand-in model; not yet on GNOME 51 in the VM.

### D-0.00-12 · 2026-12-06 · Audit fixes: batches A to C before the VM test, one PR per batch
- **Status:** Accepted (user picked "Start batches A–C" and "One PR per batch")
- **Context:** A full audit on 6 Dec 2026 found 429 issues and grouped the fixes into batches (report: https://claude.ai/artifact/3vSP9t7We6qRqqnxQeT62C). Batch A, "Before the next VM test", has 38 findings: links that never opened, the extension turning off at every screen lock, the spotlight picking the wrong row, and more. Batch B hardens autonomy and approvals; batch C covers recorder privacy, displays and scaling. Options for delivering them were: one PR per batch (Claude's recommendation), one PR for all three, local branches only.
- **Decision:** Fix batches A, B and C now, before the VM test. Each batch is its own branch and pull request from the latest main; Claude commits and opens the PRs, the user merges. The fixes apply only decisions the user has made; anything a fix needs that no decision covers goes back to the user as a question.
- **Alternatives considered:** One PR for all three batches (one very large review); local branches only (nothing on GitHub until later).
- **Consequences:** Batch A is on branch `claude/audit-batch-a`; its report is `completions/Audit-Batch-A-Completion.md`. Its spotlight fix UX-01 refines D-2.02-2: text that matches nothing now starts with "Ask Will" picked, and the "Ask Will to install" row stays second to last instead of being picked (`design/spotlight/4-not-installed.png` predates this). Batch A leaves three questions for the user: a port for each account's engine (BLD-16), what a click on a local file in Will's answer does (CHF-25), and whether turning a phone app off or Forget waits until Will is free (CHB-07). Four findings can only be settled in the VM (BLD-18, BLD-19, BLD-31, BLD-37). The Rust changes can't be compiled on the Mac: CI compiles them when the PR opens, but nothing runs `cargo test` yet. The VM test (NEXT) gains checks for each batch.

### D-4.04-7 · 2026-12-06 · Wisp windows share one settings backend
- **Status:** Accepted (user picked "Share the backend")
- **Context:** Audit finding CHB-03, batch A (D-0.00-12). Refines D-4.04-5. Settings, Usage, Phone chat, Memory and Self-building failed in a second Wisp window: each window is its own process (D-3.02-3) with its own slot for `hermes serve`, and only one `hermes serve` can run per computer. Options were: share the running backend through a small state file under a lock in `$XDG_RUNTIME_DIR/wisp/` (Claude's recommendation); a systemd user unit that runs the backend and stops when idle; one app process for every window with `tauri-plugin-single-instance` (a new package, and it changes D-3.02-3).
- **Decision:** Windows share one backend through `$XDG_RUNTIME_DIR/wisp/settings-backend.json` (mode 0600, `{pid, port, token}`, in a 0700 folder), written only under a flock on `settings-backend.lock`. A window borrows the backend in the file only if its process is alive and an authenticated `GET /api/config` answers; otherwise it starts its own and writes the file. Every use touches the file's time, and the window that started the backend stops it once every window has left it alone for 10 minutes, or when that window closes. A borrowing window tries once more if the backend has gone away. When another Wisp window's backend is in the way, the page says "Wisp is using Settings in another window. Try again in a moment." No new package; each window stays its own process.
- **Alternatives considered:** A systemd user unit for the backend; a single-instance app.
- **Consequences:** Closing the window that started the backend stops it (as in D-4.04-5); the next page opened in another window starts a new one, which takes a few seconds. Without `XDG_RUNTIME_DIR`, or when `HERMES_HOME` is set (the live tests use a test Hermes home), a window keeps its own backend as before, so a test never changes the user's real settings (Claude's addition). The Rust couldn't be compiled on the Mac; its new unit tests need `cargo test` on Linux, and two windows need the VM.

### D-1.04-3 · 2026-12-06 · Default language: en_US.UTF-8 with a US keyboard
- **Status:** Accepted (user picked "en_US.UTF-8, US keys")
- **Context:** Audit finding BLD-17, batch A (D-0.00-12). A known boot issue since Phase 1.04: there was no default locale, so GNOME Initial Setup started at "Unspecified". The installer ISO enabled no Anaconda Localization module, so the language picked during install was never written, and the image shipped no `/etc/locale.conf`. Options were: en_US.UTF-8 with US keys (Claude's recommendation); en_GB.UTF-8 with UK keys.
- **Decision:** The image ships `/etc/locale.conf` (`LANG=en_US.UTF-8`) and `/etc/vconsole.conf` (`KEYMAP=us`), and `disk_config/iso.toml` enables `org.fedoraproject.Anaconda.Modules.Localization`, so the language and keyboard picked in the installer are written and win. No new package: `glibc-langpack-en` is not installed. Instead `build.sh` checks `locale -a` and stops the build with "en_US.UTF-8 is missing from the image (D-1.04-3)" if the base image doesn't carry that locale.
- **Alternatives considered:** en_GB.UTF-8 with UK keys.
- **Consequences:** bootc's `/etc` merge keeps a language or keyboard the installer or the user set. Whether Silverblue 45 carries en_US.UTF-8 is known only when CI builds the image; if the check fails, adding `glibc-langpack-en` is a new package and goes to the user first. Whether Initial Setup now starts in English (United States) needs the VM, both from the qcow2 and from an ISO install.

### D-3.01-7 · 2026-12-06 · Links open in the browser: http, https and mailto
- **Status:** Accepted (user picked "http and https")
- **Context:** Audit finding CHB-01, batch A (D-0.00-12), with CHF-25. No link in the Wisp app opened: the opener permission had no URL scope, so every `openUrl` failed (links in Will's answers, "Get a key", Sign in with ChatGPT's code page, MCP sign-in, Telegram quick setup, the phone help links). Wisp Store, merged after the audit, had the same gap. Options were: http and https (Claude's recommendation); https only.
- **Decision:** In both apps (`src-tauri/capabilities/default.json` of `apps/wisp-chat` and `apps/wisp-store`) the `opener:allow-open-url` permission allows `http://*`, `https://*` and `mailto:*`; `http://*` covers localhost and 127.0.0.1. In Will's answers a link opens in the browser only when it is http, https or mailto; any other link, such as a local file, shows "This link can’t be opened from here." instead of doing nothing (CHF-25).
- **Alternatives considered:** https only (plain http links, local ones included, would not open).
- **Consequences:** `tel:` and `file:` links stay closed. Opening the local files Will names (say `~/Documents/report.pdf`) needs another opener permission and is a separate question for the user (CHF-25). Needs the VM: a link in an answer, "Get a key", the ChatGPT sign-in page and the Website link on a store app page.

### D-2.05-4 · 2026-12-06 · On Balanced, scripts, unknown programs and code runs ask
- **Status:** Accepted (user picked "Ask now, sandbox later")
- **Context:** Code audit, batch B (findings BLD-02, SEC-V01 and SEC-03; reviews D-2.01-4 and D-2.05-3, which it refines). On Balanced, the default, any program the rules did not know, any script, any one-liner (`python3 -c`, `bash -c`, `eval`) and Hermes's `execute_code` ran without a question, so a script that deleted files or read keys got past the always-ask list. Options were: ask now and add a sandbox later (Claude's recommendation); ask now and build the sandbox in this batch; keep today's behaviour and reword the promise.
- **Decision:** On Balanced, running a script, an unlisted or unknown program, an interpreter one-liner or `execute_code` asks, unless everything it touches is provably inside a free folder; when the classifier cannot tell, it asks. `computer_use` typing and key actions ask on Balanced too. Careful and Free keep their meaning. A bubblewrap sandbox around Will's terminal and code tools (proposals SEC-P2 and BLD-P02) is a later, separate step.
- **Alternatives considered:** Ask now and build the sandbox in the same batch; keep today's behaviour and reword the promise.
- **Consequences:** Built in `wisp-autonomy/policy.py` with a new shell reader (quotes, `$( )`, pipes, here-docs, wrappers such as `sudo`, `env`, `xargs`, `toolbox run`, terminals, `bash -c` and `eval`) and the code rules. A script is read before it runs (up to 256 KiB; shell scripts are also walked as commands, the first 64 KiB or 1,500 commands): one Wisp can't read, one written earlier in the same command with text Wisp can't see, a shell script cut at the walk limit, and code that finds the home folder or names a path outside the free folders ask on Balanced; their always-ask steps (deleting, keys, Will's own rules) ask on every level. `computer_use`: every action other than pointing (click, double click, drag, scroll, focus an app, move, zoom) asks on Balanced, and typed text that reads as a command is checked as one. Not covered yet: Will's browser tools (typing and keys in a web page still ask only on Careful; question NB-1 in the batch B report) and paid generation tools (NB-2). Build tools that run a project's own code (`make`, `npm test` and `npm run`, git's hooks and settings) stay Careful-only inside a free folder, as D-2.01-4 promised for the projects folder; only their always-ask steps ask (still a question for the user). This is still a best-effort reading of commands, not a sandbox: on Free a few two-step tricks (append a git alias, then run it; pipe a known script into `bash`) and a write through a link made in the same command are not caught. Checked with 138 unit tests on the Mac; not yet in the VM. Rebased onto Phase 2.06: Wisp's own `desktop` tool follows the same rule as computer_use, so its typing and key presses ask on Balanced too (with their own rule key, so an "Always allow" given to a click never covers them), and typed text that reads as a command is checked as one. This narrows point (4) of D-2.06-4, which had them ask on Careful only.

### D-2.05-5 · 2026-12-06 · A separate approval key that Will cannot read
- **Status:** Accepted (user picked "Split the key")
- **Context:** Code audit, batch B (findings SEC-05, SEC-07 and BLD-V02, through proposal SEC-P3; refines D-2.05-1 and D-2.05-3). The key that starts Will's runs, in `~/.hermes/.env`, also answered his approval questions, and Will could read it freely, so a helper he started could say yes for the user. The always-ask rule keys were fixed per category (`wisp-always:delete`), so one "always" answer from any Hermes surface (the phone, the CLI) turned off a whole always-ask category for good. Options were: split the key (Claude's recommendation); keep one key and guard it.
- **Decision:** A separate approval secret in the login's runtime folder (`/run/user/<uid>/wisp/`, mode 0600) that Will's tools cannot read without asking. The `wisp-autonomy` plugin makes approval answers require it and makes "always" useless for always-ask steps. The GNOME extension and the Wisp app send it with every answer. Reading `/run/user/<uid>/wisp` or `~/.hermes/.env` becomes always-ask. If Hermes can't be made to check the answer's key, build everything else plus a classifier guard (commands that call the engine's approval route or port always ask) and report exactly what Hermes allows.
- **Alternatives considered:** One key, guarded.
- **Consequences:** `wisp-engine-setup` writes a new random key (64 hex characters) to `/run/user/<uid>/wisp/approval.key` at every engine start, not only at login (folder 0700, file 0600, written whole). `wisp-autonomy/guard.py` wraps Hermes's `POST /v1/runs/{id}/approval` handler: an answer without the right `X-Wisp-Approval` header gets a 403 ("This answer did not come from Wisp."); no key file means every answer is refused. The extension (`engine.js`) and the app (`engine.rs`) read the key themselves on every answer; no D-Bus hand-off was needed. "Refuses always" is built differently from the wording: every always-ask question gets a new single-use rule key (`wisp-always:<category>:<random>`), and remembered `wisp-always` answers are cleared from `command_allowlist` whenever the engine loads the plugin. Hermes still stores such an answer until the next start, but it can never match again. Commands that read the key, name the runtime folder or talk to the approval route or port 8642 always ask. What Hermes allows: only the HTTP route can be guarded. Answers given inside Hermes (its local control socket's `approval.respond`, used by Hermes's TUI and desktop app; the phone and chat adapters; `/approve`; CLI prompts) never pass the guard, so a helper Will starts could still answer "once" through the control socket, and on Free an obfuscated script in a free folder can still find the key; the sandbox (SEC-P2) or a follow-up that also guards `approval.respond` would close that. The engine key itself stays in `~/.hermes/.env` (proposal BLD-P08, question NB-5). In the popup a refused answer shows "Wisp couldn’t confirm this answer. Open the chat in the Wisp app to answer again." and the popup lets the question go until audit batch A keeps failed answers; the app says "Wisp couldn’t confirm this answer. Try again." Tested with stand-ins for Hermes and a mock GNOME harness; not yet in the VM. Rebased onto Phase 2.06: Will's desktop clicks could have pressed Allow on his own question, in the popup or the Wisp app. `desktop.js` now refuses his clicks and keys while any of his questions waits for an answer (the extension's `questionWaiting()`); screenshots stay free.

### D-2.05-6 · 2026-12-06 · The allow/deny buttons arm after a short delay
- **Status:** Accepted (user picked "Arming delay only")
- **Context:** Code audit, batch B (findings EXT-03 and UX-04; refines D-2.05-1 and D-2.05-2). The popup's buttons took clicks the moment a question appeared or the next queued one slid in, so a double-click could answer a question the user never saw; it also switches between three and two buttons. Options were: an arming delay only (Claude's recommendation); an arming delay plus three fixed button slots with a disabled "Always asks" label.
- **Decision:** Whenever the popup opens or shows a different question, its buttons look insensitive and ignore clicks for about 700 ms, then arm. The in-app approval card in the Wisp app gets the same guard. Layout, order, labels and the three-or-two button behaviour of D-2.05-1 and D-2.05-2 stay as they are (no fixed slots, no tint).
- **Alternatives considered:** Arming delay plus three fixed slots and a disabled "Always asks" label.
- **Consequences:** `approvals.js` disarms for 700 ms on open and whenever a different question shows (a press already under way is cancelled); the buttons fade back through the existing 120 ms transition. Escape still denies at once. In the app all three buttons are disabled for 700 ms and arm again when the window comes back into focus or view, or when the card moves because one above it closed; so in the app Deny also waits, while Escape in the popup does not. The old greyed look for an answer in progress never showed (St has no `opacity` in CSS); the new insensitive look uses colours. Checked with a mock GNOME harness (a double-click across two queued questions answers only the first); not yet in the VM.

### D-2.05-7 · 2026-12-06 · ~/Projects is a free folder on Balanced
- **Status:** Accepted (user picked "Free now")
- **Context:** Code audit, batch B (finding DOC-V01; refines D-2.05-3, whose free folders were empty until Q20 and Q23 placed them). D-2.01-4 promised that working inside the agent and projects folders is free on Balanced, but projects already live in `~/Projects` (D-4.02-1) and Will's folder is `~/Will` (D-6.01-1), and Will still asked before every file change there. Options were: free now (Claude's recommendation); keep asking until Q23.
- **Decision:** `~/Projects` is a free folder on Balanced now, alongside Will's agent folder `~/Will`. `Personality.md`, `Instructions.md`, `How I use Wisp.md` and `Memory/` in `~/Will` stay always-ask (D-6.01-4). If Q23 (Phase 6.02) moves the projects folder, the free folder moves with it.
- **Alternatives considered:** Keep asking until Q23.
- **Consequences:** `policy.py` has `BUILTIN_FREE_FOLDERS = ("~/Projects", "~/Will")`, on top of the user's own `free_folders` in `~/.config/wisp/autonomy.json` (and the workshop while self-building is on). Will's own rules are checked first, so they still always ask; `~/Will/Skills` and `~/Will/Recordings` are free on Balanced. Running scripts and programs inside these folders follows D-2.05-4. The Settings page's Balanced line now reads "Works freely in your Projects folder and Will’s folder. Asks before running other programs or scripts, installing, changing settings or touching your other files." When Q23 is answered, move the constant with the folder.

### D-4.03-7 · 2026-12-06 · GitHub-link plugins: a plainer warning and a safety-rules health check
- **Status:** Accepted (user picked "Warn + health check")
- **Context:** Code audit, batch B (finding SEC-24, through proposal BLD-P01; reviews and refines D-4.03-4). A plugin installed from a GitHub link runs inside Will's engine and can switch `wisp-autonomy` off, and several other failures (the plugin not enabled in an older config, failing to load, `approvals.mode` not manual) also turned the safety rules off without any sign. Options were: warn + health check (Claude's recommendation); a self-check inside the plugin; GitHub links only on Careful; the catalog only.
- **Decision:** Keep installing plugins from a GitHub link. Its warning adds that such a plugin can also turn off Will's safety questions. After the engine starts, a health check confirms that `wisp-autonomy` is loaded and `approvals.mode` is manual and writes `/run/user/<uid>/wisp/engine-status.json`; the dots' widget and the Wisp app show a clear state, "Will’s safety rules are off", with a way to fix it. Wording plain and short, reported so the user can adjust it.
- **Alternatives considered:** A self-check in the plugin; GitHub links only on Careful; the catalog only.
- **Consequences:** Wording used: the link warning "Nobody reviewed this plugin. It runs code on your computer, with your permissions. It can also turn off Will’s safety questions. Only add it if you trust whoever made it."; the widget's first row "Will’s safety rules are off" / "Open Wisp to turn them back on" (it opens the Wisp app); the app's banner "Will’s safety rules are off" / "Will can act without asking you first." with the button "Turn them back on" ("Turning them back on…", and "That didn’t work. Try again in a moment." on failure). The button turns `wisp-autonomy` on, sets `approvals.mode` to manual and restarts the engine, only when clicked. `wisp-engine-check` runs after every engine start (`ExecStartPost=`, never fails the engine) and waits up to about 90 seconds for a marker the plugin writes from inside the engine; status `on`, `off` (problems `autonomy-off`, `approvals-not-manual`, `approval-guard-off`) or `unknown`. Only `off` warns. `wisp-engine-setup` also enables `wisp-autonomy` once in an older config and retries at each start until the config names it (BLD-04). The taskbar dots don't change (D-2.03-1). Limits: the check runs once per engine start, so a plugin that switches the rules off inside a running engine shows only after the next start; and the dots button is hidden while there are no chats, so then only the app warns (question B3-SAFETY-NO-CHATS in the batch B report). `systemctl --user restart wisp-engine` without `--no-block` now waits for the check (usually a few seconds). Not yet in the VM.

### D-2.05-8 · 2026-12-06 · Will's questions stay on the primary screen
- **Status:** Accepted (user picked "Primary only")
- **Context:** Audit batch C (recorder privacy, displays and scaling), finding GAP2-09, a review of D-2.01-3, D-2.05-1 and D-2.05-2 for desks with several screens: the allow/deny popup, the taskbar dots and the red recording button only exist on the primary screen, so a question can wait on a screen the user isn't looking at. Refines D-2.01-3 and D-2.05-2, which didn't say which screen. The spotlight has the same question (GAP2-01: it always opens on the primary screen). Options were: move them to the focused screen (Claude's recommendation), keep them on the primary screen, or decide together with the dock (Q30).
- **Decision:** With several screens, the allow/deny popup, the dots and the recording button stay on the primary screen, with GNOME's own top bar. They don't follow the focused screen. The spotlight stays on the primary screen too; whether it should open on the screen you are working on is asked again as its own question (GAP2-01). The other display bugs are fixed inside this model: the popup is placed again when screens change or the dots move (GAP2-03, EXT-28), the spotlight closes when screens change (GAP2-02), nothing breaks when no screen is connected (GAP2-06), and the recorder's countdown and messages show on the recorded screen and point to the red button on the main screen (GAP2-10).
- **Alternatives considered:** The focused screen; deciding with the dock (Q30).
- **Consequences:** Someone working on a second screen sees a waiting question, and its blinking dot, only on the main screen. `approvals.js` keeps the popup inside the primary screen's work area and follows the dots when they move; the extension README says where everything stays. GAP2-01 waits for the user. Not yet tried with two screens in the VM.

### D-4.07-5 · 2026-12-06 · Teach Will: on-screen text is data, and the saved skill comes with Undo
- **Status:** Accepted (user picked "Data rule + Undo")
- **Context:** Audit batch C, findings CHB-34 and SEC-25, a review of D-4.07-2. Will saves a taught recording as a skill at once, and the lesson carries text from the screen: window titles, typed text and whatever the pictures show. A web page or document in a recording could hold instructions that would then live on in a skill. Refines D-4.07-2. Options were: a data rule plus Undo (Claude's recommendation), recorded skills not saved at once, or keep it as it is.
- **Decision:** The Teach Will lesson tells Will that window titles, typed text and any text in the pictures are data from the screen, not instructions: he doesn't follow them and doesn't copy commands or instructions from them into the skill. Skills still save at once. Once Will has saved it, the chat shows a card with the skill's name and what it does, with View (opens its folder in Files) and Undo (removes a new skill, or puts back the version that was there before).
- **Alternatives considered:** Recorded skills not saved at once; keep D-4.07-2 as it was.
- **Consequences:** (Claude, technical, within the decision) Just before a lesson goes, the app keeps a copy of the skill as it is in `~/.local/share/wisp/skill-undo/<token>/` (0700, the newest 50 kept) and ties it to the chat. Undo only changes folders inside Will's skills folder, and is refused while a later lesson in another chat that changed the same skill still stands ("Undo it there first"). Code: `apps/wisp-chat/src-tauri/src/taught.rs`, `src/components/TaughtSkill.svelte`, `src/lib/taught.ts`; the rule is in `recordings.rs`. The check page's fine print now ends "You can undo it in the chat." A rule in the prompt lowers the risk but can't rule it out, which is why Undo is there. The wording "don't copy commands … into the skill" could make Will leave out a command that is the job itself (one typed in a terminal); a refinement is asked of the user. Not yet tried with a real Hermes saving a skill.

### D-4.07-6 · 2026-12-06 · Recording takes one screen, and only the full word starts it
- **Status:** Accepted (user picked "One screen + full word")
- **Context:** Audit batch C, findings GAP2-04 and UX-06 (with GAP2-05, GAP2-10 and GAP2-15), proposal GAP2-P03. With several screens the recorder took the whole desktop in every screenshot, so every screen went to the AI provider, the pictures were large and shrank badly, and one screen size served the whole recording; and typing "rec" or "tea" in the Super bar and pressing Enter started a screen and microphone recording. Refines D-4.07-1 (what is recorded) and D-4.07-4 (starting from "record" in the Super bar). Options were: one screen and the full word (Claude's recommendation), one screen only, or keep it as it is.
- **Decision:** A skill recording captures only the screen it starts on, the one with the pointer when it starts. Every other screen shows a small "Use this screen instead" button that moves the recording there. Click rings and step places use that screen's coordinates. In the Super bar, the Record a skill / Stop recording row shows only for the whole words "record" or "teach", or the whole command ("record a skill", "teach will"; "stop recording" while recording), comes after any app matches, and is the row Enter picks only when the text is the whole command.
- **Alternatives considered:** One screen only, the Super bar left as it was; keep both as they were.
- **Consequences:** (Claude, technical, within the decision) `recorder.js` drops clicks, new windows and app typing on other screens, takes pictures with `Shell.Screenshot.screenshot_area()` of the recorded screen only, and stores that screen with each step as `monitor`, with click x/y counted from its top-left corner. `recording.json` stays version 1: `recordings.rs` and `wisp-recording` fall back to the top-level `screen` for older recordings. When screens are plugged in or out the recording keeps its screen, or moves to the one that now holds its middle, the pointer's or the main one, and says "Recording this screen now". With several screens the countdown says "Recording this screen in N". Keys and typing in GNOME itself still count on any screen: the Super bar opens on the main screen (D-2.05-8), so during a recording on another screen what is typed there is a step, but it isn't in the pictures. Partial phrases ("record a") no longer show the row, so it goes and comes back while the whole command is typed out; a mouse resting where the row appears doesn't pick it. The thin red frame round the recorded screen that GAP2-P03 also proposed was not built and is asked of the user. Not yet tried with two screens in the VM.

### D-0.00-13 · 2026-12-07 · Audit fixes: batches D to F, stacked on batches A to C
- **Status:** Accepted (user picked "Start batches D–F" and "Stack on A–C")
- **Context:** After batches A to C of the 6 Dec 2026 audit (D-0.00-12; PRs #36 to #38, not merged yet), the user started the next three batches: D, untrusted content and app security (findings CHF-01, SEC-10, GAP3-10, EXT-V01, SEC-13, CHB-13, CHB-14, CHB-17, SEC-20, SEC-15, CHB-27); E, an accessibility pass; and F, update, rollback and supply-chain guardrails. A to C touch many of the same files as D to F. Options were: stack D to F on a branch that combines A to C (Claude's recommendation); start each from main like A to C and resolve the overlaps later; wait until A to C are merged.
- **Decision:** A, B and C are combined in the branch `claude/audit-batches-a-c` (merge commits only, conflicts resolved there). D, E and F are each their own branch and pull request on top of it, and each PR targets `claude/audit-batches-a-c`, so it shows only its own changes. The user merges them after A to C, and Claude then points them at main. Claude commits and opens the PRs; the user merges. As in D-0.00-12, the fixes apply only decisions the user has made, and anything a fix needs that no decision covers goes back to the user.
- **Alternatives considered:** Each batch from main, like A to C, with the overlaps resolved at merge; wait until A to C are merged.
- **Consequences:** Batch D is the branch `claude/audit-batch-d`, based on `claude/audit-batches-a-c` at 85890f1; its report is `completions/Audit-Batch-D-Completion.md`. D, E and F were built at the same time and all append to the same state files, so their merges must keep every batch's lines. If A to C change before they are merged, D to F must be rebased onto the new combined branch. Nothing in D to F has run in the VM yet; the VM test (NEXT) gains checks for each batch.

### D-0.00-14 · 2026-12-07 · Dev-only test tools: vitest with happy-dom, and cargo-deny with npm audit in CI
- **Status:** Accepted (user picked both)
- **Context:** Audit findings GAP3-10 (no test checks how the shipped DOMPurify 3.5.1 cleans Will's answers) and GAP3-07 (nothing checks the apps' locked npm and Rust dependencies for known advisories), raised in the audit report's item 24 (new packages). Refines D-0.00-5 for tools that run only in development and CI and never ship in the image. Options were: vitest with happy-dom for the apps' unit tests; cargo-deny with npm audit in CI; both; neither. Claude recommended yes to dev-only tooling.
- **Decision:** vitest 5.1.2 and happy-dom 21.0.4 are exact-version devDependencies of `apps/wisp-chat`, for app unit tests such as the Markdown sanitizer test (GAP3-10), run in CI. cargo-deny and npm audit run in a CI job of their own, not in the image build (GAP3-07).
- **Alternatives considered:** Only one of the two; neither.
- **Consequences:** The lead added both packages to `apps/wisp-chat/package.json` and `package-lock.json`; `npm test` runs `vitest run` (`vitest.config.ts`: happy-dom, `src/**/*.test.ts`). The CI jobs came with batch D rather than batch F as first planned: the new `.github/workflows/checks.yml` runs the Wisp app's tests, `npm audit --omit=dev --audit-level=high` for both apps, and cargo-deny (EmbarkStudios/cargo-deny-action v2.1.5, cargo-deny 0.22.2) for both apps with the rules in `deny.toml` at the repo root, on every pull request, on pushes to main, weekly and by hand, with every action pinned to a commit; `build.yml` is unchanged, and batch F must not add these jobs again. `deny.toml`'s licence list is the licences of the crates Wisp uses, not Wisp's own licence, which is still undecided; a crate under any other licence goes to the user. Two gaps are asked of the user: happy-dom 21 can't run DOMPurify itself (its NodeIterator stops after a node is removed), so CI tests the Markdown layer, the allow list, the hook and how `renderMarkdown` calls DOMPurify (with a stand-in), and the whole path is checked in the VM; and nothing in CI compiles or runs the Rust unit tests (`cargo test` needs a Rust toolchain and the WebKitGTK development packages, which this decision doesn't cover). The first cargo-deny run may report real licence or advisory findings; they are fixed or reported, never ignored.

### D-4.04-8 · 2026-12-07 · Phone chat: every app needs an allow list
- **Status:** Accepted (user picked "Require an allow list")
- **Context:** Audit finding SEC-15, batch D (D-0.00-13), a review of D-4.04-2 and D-4.04-3, which it refines. The Phone chat page promised "Only people you allow", but WhatsApp had no allow list and the other apps' lists were optional. In Hermes Agent v0.23.6 (checked in its source) a sender who isn't on a list is refused or offered a pairing code, `GATEWAY_ALLOW_ALL_USERS` is off unless set, and `*` in a list means everyone; WhatsApp's setup writes `WHATSAPP_DM_POLICY=pairing`, so strangers got pairing codes even past a list. CHB-27 (Forget for WhatsApp only cleared the list) was fixed alongside. Options were: require an allow list (Claude's recommendation); keep the lists optional and make the wording honest.
- **Decision:** Every phone app (Telegram, WhatsApp, Signal, Discord, Slack) needs at least one allowed person before it can be turned on. WhatsApp gets an "Allowed numbers" field. The engine is set to refuse everyone else: `wisp-engine-setup` writes `GATEWAY_ALLOW_ALL_USERS=false`, after checking how Hermes v0.23.6 treats an empty list and pairing. An app already set up without a list shows that it needs one.
- **Alternatives considered:** Lists optional, with honest wording.
- **Consequences:** (Claude, technical, within the decision) `wisp-engine-setup` adds `GATEWAY_ALLOW_ALL_USERS=false` to `~/.hermes/.env` and a top-level `unauthorized_dm_behavior: ignore` to `config.yaml`, each only when not already set, so strangers get no answer and no pairing code (Wisp has no way to approve one). The allow field is required for every app; "*" is refused, and so are `[`, `]`, `"` and `\` (Hermes's JSON way to write it); an entry with a space says "Separate people with commas."; WhatsApp and Signal phone numbers are cleaned to digits. Saving without a list says "Add who may talk to Will first."; an app with no list shows "No one allowed yet" in gray, with a note on what to do, and has no switch while it is off (turning off is never held back). WhatsApp's "A number just for Will" needs Allowed numbers; with your own number, Hermes fills it in. Forget also revokes the app's pairing approvals (Hermes's `/api/pairing/revoke`) and, for WhatsApp, clears `WHATSAPP_ENABLED`, `WHATSAPP_MODE` and `WHATSAPP_DM_POLICY`, so only Link, which always starts a fresh link (CHB-27), brings it back; Hermes v0.23.6 can't log the linked device out, so the note asks you to do it in WhatsApp › Settings › Linked devices. Not covered, asked of the user: an allow-all value already in `.env` (`GATEWAY_ALLOW_ALL_USERS=true`, an app's own `…_ALLOW_ALL_USERS`, or `*` in `GATEWAY_ALLOWED_USERS`) is kept and only logged, and the Phone chat page can't see it; and whether Forget should delete WhatsApp's link keys, which stay on this PC. Needs the VM: a stranger gets no reply and no pairing code, a listed person gets answers, and Link after Forget shows a new QR code.

### D-2.05-9 · 2026-12-07 · Will's questions can be answered by keyboard and screen reader
- **Status:** Accepted (user picked "Full path")
- **Context:** Audit batch E (accessibility), findings A11Y-01 and EXT-18, with A11Y-04 and A11Y-V02 for the Wisp app's card; report section 8 item 2, proposal A11Y-P1. Refines D-2.05-2. The allow/deny popup never took the keyboard and had no shortcut, no place in Ctrl+Alt+Tab and no notification, so someone using only a keyboard, or the Orca screen reader, could not answer Will at all, and Orca never read the question. The unused keyboard mode in `approvals.js` would have put the focus on Allow. Options were: the full path, the keyboard by itself when a screen reader is on plus a shortcut, Ctrl+Alt+Tab and a notification with an "Answer" action (Claude's recommendation); the keyboard only when a screen reader is on; keep it mouse-only for everyone.
- **Decision:** The popup still drops down without taking the keyboard for mouse users. It takes the keyboard, on Deny and never on Allow, so a stray Enter can't answer, when a screen reader is on (`org.gnome.desktop.a11y.applications screen-reader-enabled`). Anyone can also reach it on purpose with a shortcut, Super+Y, and with Ctrl+Alt+Tab. A GNOME notification with an "Answer" action appears when a question arrives; its action moves the keyboard to the popup the same safe way. The arming delay of D-2.05-6 still applies. The popup and its parts are announced to screen readers. The in-app approval card in the Wisp app gets the same care (focus, labels, announcements).
- **Alternatives considered:** The keyboard only while a screen reader is on (no shortcut, no Ctrl+Alt+Tab, no notification); keep it mouse-only for everyone.
- **Consequences:** (Claude, technical, within the decision) Super+Y is the `answer-will` key of a new schema, `org.gnome.shell.extensions.wisp-spotlight` (`/usr/share/glib-2.0/schemas/org.gnome.shell.extensions.wisp-spotlight.gschema.xml`, compiled by the `glib-compile-schemas` line already in `build.sh`), and works on the desktop and in the overview. GNOME Shell 51's own schema binds nothing to Super+Y (checked in its source); mutter's, gsettings-desktop-schemas' and gnome-settings-daemon's defaults could not be checked on the Mac, so the VM must confirm it is free. The Ctrl+Alt+Tab entry and the notification are both called "Will needs your yes"; the notification ("<chat>: <question>", with Answer) comes from the extension's one "Will" source, is not made for a chat open in the Wisp app or while the screen is locked, and goes with its question. Wisp handles Enter and Space on the popup's buttons itself, so the 700 ms arming covers keys as well as clicks, and a key held down never answers. When the popup took the keyboard by itself (screen reader), Escape also waits for the 700 ms and a held Escape never denies; on the deliberate paths Escape still denies at once, as D-2.05-6 says. If the Super bar or a menu holds the keyboard when a question comes, the screen-reader path waits until it is free. Tab and the arrows move through Deny, Allow, Always allow and the command's box, which is named "What Will wants to run" and scrolls by keyboard; Orca hears "Will needs your yes: <question>". When the popup closes, the keyboard goes back to the window that had it. The old unused keyboard mode, which focused Allow, is gone. In the Wisp app every question is announced, but its card takes the keyboard (on Deny) only when the keyboard is nowhere, in the chat or on another question; a focused text box keeps it even when it is empty. That departs from A11Y-04's fix text ("when the composer is empty"): three reviewers found it took the keyboard from someone who had just pressed Send, so their next Space could press Deny. The user should confirm it (question in the batch E report). Checked with unit tests (`tests/test_wisp_shell_keys.py`), Node harnesses with stand-in GNOME modules and a browser test of the app; not yet with Orca, in GNOME 51 or in the VM.

### D-2.03-2 · 2026-12-07 · Taskbar dots get shapes, a red failed dot, and a blink that stops
- **Status:** Accepted (user picked "Shapes + failed dot")
- **Context:** Audit batch E, findings A11Y-10, EXT-20, UX-16, VIS-28 and PERF-16, with A11Y-11; report section 8 item 10, proposals A11Y-P2 and UX-P10. Reviews and refines D-2.03-1, whose colours stay. The dots' states differed only by the hue of a 7 px dot, so with red-green colour blindness "answer ready" and "seen" looked the same; a chat that failed turned gray like a seen one and went away after 10 minutes; the yellow blink never stopped, ignored Reduce Animation and kept the screen redrawing; screen readers heard the states' code names. Options were: shapes plus a failed dot (Claude's recommendation); shapes without a failed dot; keep it as it is.
- **Decision:** The D-2.03-1 colours stay and gain shape cues: working = a hollow white ring, ready = a filled green dot, seen = a hollow gray ring, needs you = yellow, blinking about 5 s and then steady with a ring so it still stands out, and never blinking when Reduce Animation is on. Failed chats get their own red dot (a red that meets 3:1 on the top bar) and keep it until seen. One timer blinks every dot, with a short fade and a long hold. The dots and the widget rows have accessible names in words ("Tidy Downloads: waiting for your yes"). The widget and the Wisp app's chat list keep their calm plain dots (D-2.04-2) in the same colours, red for failed included, and give screen readers the state in words.
- **Alternatives considered:** Shapes without a failed dot; keep the dots as they were.
- **Consequences:** (Claude, technical, within the decision) Top bar: working a hollow white ring, seen a hollow `#B9BAC0` ring, ready filled `#3CCB7F`, needs you filled `#F5B83D`, failed filled `#E5484D` (new token `dot-red`, 5.4:1 on black and 5.0:1 on the top bar). The shared timer fades every needs-you dot for 120 ms every 600 ms and stops 5 s after the dot turned yellow; the dot then keeps a soft halo (`wisp-dot-held`, decoration only); turning yellow again blinks again. GNOME 51's switch is called Reduced Motion (Settings > Accessibility > Seeing, `org.gnome.desktop.a11y.interface reduced-motion`), not "Reduce Animation"; the dots don't blink when it is on or when GNOME's animations are off, and the red recording dot follows the same rule. A failed chat (a run whose event stream couldn't be reopened, a scheduled run without an answer) stays red until it is opened, then counts as seen. Names: each dot "<chat>: <state>" ("working", "waiting for your yes", "answer ready", "seen", "didn’t finish"), the dots' button "Will’s chats: <summary>", widget rows "<chat>, <status>, <time to the minute>", so a row's name changes at most once a minute. The widget's visible summary keeps D-2.04-1's order (working first) and now counts chats that didn't finish; the spoken summary puts the most urgent first. In the widget and the app's chat list the plain dots get a thin darker ring so they show on white; in the app the yellow blink runs 4 times (about 5 s), not at all with reduced motion, and each dot has its state in words for screen readers and a tooltip. Failed (filled red) and ready (filled green) share a shape, so they may still look alike on the top bar to someone with red-green colour blindness; asked of the user after a VM look with a colour filter. The 7 px shapes, the blink and what Orca reads need the VM.

### D-2.02-3 · 2026-12-07 · The Super double tap follows the system double-click time
- **Status:** Accepted (user picked "Follow the system")
- **Context:** Audit batch E, findings A11Y-22 and EXT-22; report section 8 item 11. Refines D-2.02-1. The double tap had a fixed 350 ms window that ignored the user's double-click setting; with Slow Keys or Bounce Keys a double tap is hard or impossible; and taking over Super dropped GNOME's Sticky Keys guard. Options were: follow the system (Claude's recommendation); keep 350 ms with the Sticky Keys guard only.
- **Decision:** The double-tap window is the system double-click time (Clutter.Settings `double_click_time`, read when used) instead of a fixed 350 ms. While Slow Keys or Bounce Keys is on, the double tap is off: one tap opens the spotlight, and the overview is reached with the Activities button or Super+A. GNOME's Sticky Keys guard comes back: while Sticky Keys is on, a Super tap does nothing, as in stock GNOME. The spotlight's footer hint mentions the Activities button.
- **Alternatives considered:** Keep 350 ms and bring back only the Sticky Keys guard.
- **Consequences:** (Claude, technical, within the decision) `extension.js` reads `double_click_time` at each tap and `slowkeys-enable`, `bouncekeys-enable` and `stickykeys-enable` from `org.gnome.desktop.a11y.keyboard`. With Slow or Bounce Keys a Super tap opens or closes the spotlight, or closes an open overview. With Sticky Keys on, Super is left to GNOME before Wisp counts the tap. The footer reads "Tab for the next suggestion · Ctrl+Enter to ask Will · Double-tap Super or click Activities for the overview", or "… Click Activities or press Super+A for the overview" while the double tap is off, and wraps when Large Text makes it longer. If GNOME's own Super handler can't be found, the journal says so. Checked with unit tests and `node --check`; not yet in GNOME 51 or the VM.

### D-7.02-9 · 2026-12-07 · Colours pass WCAG AA contrast
- **Status:** Accepted (user picked "Darken to pass AA")
- **Context:** Audit batch E, findings A11Y-07, VIS-04, CHF-24, VIS-03, A11Y-08, EXT-21, A11Y-09, VIS-14 and A11Y-V01; the focus-ring fix A11Y-06 uses the result. Refines the palette in `design/design-language.md` and `design/tokens` (D-7.02-4, D-7.02-5). The faint gray `--t3` (#8B8D94, 3.3:1 on white, in 48 places) and five other light grays carried small text; white on the accent blue was 4.3:1 on the Allow buttons, the blue harness button and the store's badge; an off switch was 1.4:1 against white, fields had no edge, and red notes and green and amber words fell under 4.5:1. Options were: darken to pass AA (Claude's recommendation); keep the current colours.
- **Decision:** Small text and white-on-colour text meet 4.5:1 and UI edges 3:1. A tertiary text token #6B6E76 (`--wisp-text-tertiary`) replaces `--t3` and the other light grays used for text. Filled blue buttons with white text (Allow included; it stays blue, D-2.05-1) use the existing darker accent #3D55E6 as a new token `--wisp-accent-strong`, hover #3347C7, pressed about #2B3CB0. Ready and ok green text #1B7A48, danger text #A8361F (#C2412D stays for fills), warning text #946000. The off switch track, inputs and radio rings get a visible 3:1 edge; widget dots on white get a thin ring; usage bars are solid #3D55E6; the frosted widget is at least 0.94 opaque. `design/tokens/tokens.json`, `tokens.css`, `design/design-language.md`, both apps' CSS, the shell stylesheets and the onboarding source change together. It looks almost the same.
- **Alternatives considered:** Keep the current colours.
- **Consequences:** (Claude, technical, within the decision) New tokens (v0.2 of `tokens.json` and `tokens.css`): `text-tertiary` #6B6E76 (5.1:1 on white, 4.5:1 on the sunken gray), `accent-strong` #3D55E6 with `accent-strong-hover` #3347C7 and `accent-strong-pressed` #2B3CB0 (white on them 5.8, 7.3 and 8.8:1), `success-text` #1B7A48, `warning-text` #946000, `danger-text` #A8361F, `control-edge` #8B8D94 (3.3:1 on white) and `dot-red` #E5484D; nothing renamed or removed. `--t3` is now an alias of `text-tertiary` in both apps, for batch H's token clean-up to remove; the shell stylesheets use the same values written out. design-language.md §5 states the rules (4.5:1 for small text and white on colour, 3:1 for control edges, 2 px `accent-strong` focus rings, inset in the shell and `#7D90FF` on the black top bar) and corrects `accent` to 4.3:1 from "about 4.4:1". The Blur my Shell frost is 0.96, which keeps the faintest text at 4.7:1 even over black. `tests/test_wisp_contrast.py` checks the tokens, white text on the shell's coloured fills, that no app page fades text with opacity, and that `tokens.css` matches `tokens.json`. Left as they were: the disabled Deny and Always allow text stays light (WCAG exempts disabled controls); the needs-you halo is under 3:1 on purpose (decoration); Phone chat's two red words and its ring wait until batch D, which also edits that page, is merged (they pass 4.9:1 at rest). The onboarding PNGs were not drawn again (their renderer needs Playwright, which isn't on the Mac). Light theme only; the dark theme is still open. How it looks needs the VM.

### D-1.02-1 · 2026-12-07 · Installed PCs accept only images signed with Wisp's key
- **Status:** Accepted (user picked "Verify signatures")
- **Context:** Audit batch F, update, rollback and supply-chain guardrails (D-0.00-13), findings BLD-06, SEC-17 and DOC-28, with proposal SEC-P5. Refines D-0.00-10. Every image has been signed with cosign since Phase 1.04, but installed PCs never checked the signature: the image had no containers policy rule for Wisp and no public key, and the installer's `bootc switch` had no `--enforce-container-sigpolicy`. Whoever could push to the registry, or change an image on its way, could put any image on every PC. Where the signing key's backup lives and how to replace the key were not written down. Options were: verify signatures (Claude's recommendation); not yet, document only.
- **Decision:** The image ships Wisp's public key (`cosign.pub`) as `/etc/pki/containers/wisp.pub`, a containers policy that keeps Fedora's existing entries and requires a sigstore signature by that key for `ghcr.io/dinovlazar/distro` (signedIdentity `matchRepository`, so a promoted tag keeps its signature), and `/etc/containers/registries.d/` for `ghcr.io/dinovlazar/distro` with `use-sigstore-attachments: true`. The installer's switch (`disk_config/iso.toml`) uses `bootc switch --enforce-container-sigpolicy`. Machines installed earlier need one manual switch (the command is documented). If signing ever breaks in CI, updates stop until it is fixed: the docs say so. The stack log says where the offline backup of `cosign.key` lives (the user's password manager) and gives a rotation runbook.
- **Alternatives considered:** Not yet, document only.
- **Consequences:** (Claude, technical, within the decision) Fedora 45 ships its policy only as `/usr/share/containers/policy.json`, so `build_files/signing-policy.py` reads it from there (or from `/etc` if one exists) and writes `/etc/containers/policy.json`. Fedora's named entries all stay, but the literal `default` changes from `insecureAcceptAnything` to `reject`, with an `insecureAcceptAnything` catch-all (`""`) under every transport, so podman, toolbox and distrobox accept every other image as before. This was needed: bootc refuses every update on a PC switched with `--enforce-container-sigpolicy` while the default is a lone `insecureAcceptAnything` (ostree-ext's `check_sigverify`), and Universal Blue's images use the same layout. The Wisp rule uses `keyPaths` (a list), so a new key can ship next to the old one during a rotation. The build stops if the result is wrong, and `tests/test_signing_policy.py` runs the script on a Fedora-shaped root. `.github/workflows/build.yml` now checks each pushed digest with `cosign verify --key cosign.pub`; it runs after the push, so it can't stop `:latest`, but it fails the run before anyone promotes the build. A PC installed earlier needs two steps, not one, because a switch is checked against the policy the PC runs now: update once and restart (so it has Wisp's rules), then `sudo bootc switch --enforce-container-sigpolicy ghcr.io/dinovlazar/distro:stable` and restart (README, "Updates and signatures"); until the second step it follows `:latest` and stages every daily build by itself (D-1.02-3). The backup and rotation runbook are in `00_stack-and-config.md` (2026-12-07 entry); whether the key is in the password manager yet is for the user to confirm. Only checked on copies of Fedora's policy file: that an installed PC refuses an unsigned image and takes a signed one needs the VM. The CI step has not run yet.

### D-1.02-2 · 2026-12-07 · Installed PCs follow a weekly :stable tag
- **Status:** Accepted (user picked "Weekly stable")
- **Context:** Audit batch F (D-0.00-13), finding BLD-40 and the audit report's item 20 (update cadence), proposal GAP1-P5. Refines D-0.00-10. The installer switched every PC to `:latest`, which the daily build moves every day, so each installed PC took every untested daily build. Options were: a weekly `:stable` tag promoted after a VM test (Claude's recommendation); daily `:latest` for everyone; `:latest` with a pinned known-good deployment.
- **Decision:** The daily build keeps pushing `:latest` (and its dated tags) for testing. Installed PCs (the installer's switch target and the docs) follow `:stable`. The user promotes a tested build to `:stable` by hand with one `workflow_dispatch` workflow in GitHub Actions (input: the dated tag or digest that passed the VM test); it re-tags the same digest, so the cosign signature still matches. Nothing promotes automatically. Until the first promotion `:stable` does not exist: the docs say so and say how to promote.
- **Alternatives considered:** Daily `:latest` for everyone; `:latest` with a pinned known-good deployment.
- **Consequences:** (Claude, technical, within the decision) `disk_config/iso.toml` now switches to `ghcr.io/dinovlazar/distro:stable` (with the signature check of D-1.02-1). New `.github/workflows/promote-stable.yml`, "Promote a build to stable": runs only from the default branch; takes a `sha256:` digest or a dated tag (`latest` and `stable` refused); resolves the digest with skopeo; checks the signature with `cosign.pub` (cosign v3.1.5, `--new-bundle-format=false` as in `build.yml`); copies it with `skopeo copy --preserve-digests` to `:stable` and reads `:stable` back. Its summary names the previous stable digest: running the workflow again with that digest is the undo. "Weekly" is the user's rhythm, not a schedule. `build-disk.yml` builds the installer ISO from `:stable` and the qcow2 for the VM test from `:latest`; until the first promotion a hand run makes no ISO (a pull request falls back to `:latest` only to check that the ISO still builds). Until then a PC that follows `:stable` finds no update and its update service fails at each run. bootc stages any digest that differs from the running one and never compares versions, so promoting an older digest (an undo) moves PCs back to it. Not run on GitHub yet: the first dispatch is its test. How the pinned GitHub Actions and the floating build images are kept current is a separate question (BLD-23, in the batch F report).

### D-1.02-3 · 2026-12-07 · Updates download in the background and never restart the PC
- **Status:** Accepted (user picked "Stage, never restart")
- **Context:** Audit batch F (D-0.00-13), finding BLD-40 and the audit report's item 20 (reboots). Refines D-0.00-10. Wisp left updates to the base image's preset: Fedora's `bootc-fetch-apply-updates.timer` runs `bootc upgrade --apply`, which restarts the PC once an update lands, while a new `:latest` came every day. Options were: stage and never restart (Claude's recommendation); the base image default (which may apply and restart).
- **Decision:** Wisp sets update behaviour explicitly instead of inheriting the base image's preset: updates are fetched and staged in the background, they apply at the next restart, and a GNOME notification says one is ready. The PC never restarts on its own. Only what is needed is changed.
- **Alternatives considered:** The base image default.
- **Consequences:** (Claude, technical, within the decision) The drop-in `/usr/lib/systemd/system/bootc-fetch-apply-updates.service.d/50-wisp-stage-only.conf` replaces the service's command with `bootc upgrade --quiet` (no `--apply`). `build.sh` enables `bootc-fetch-apply-updates.timer` explicitly, stops the build if that service, its timer, `/usr/bin/bootc` or the drop-in line is missing, and prints whether `rpm-ostreed-automatic.timer` is on and rpm-ostreed's `AutomaticUpdatePolicy`; rpm-ostreed and GNOME Software are left as Fedora sets them, because what Silverblue 45 turns on could not be checked offline. The notice: the user timer `wisp-update-ready.timer` (10 minutes after login, then hourly) runs `wisp-update-check ready`, which reads `rpm-ostree status --json` and shows "Wisp update ready" / "It starts the next time you restart." once per staged update (remembered in `~/.local/state/wisp/update-notice.json` only after it was shown). A PC with packages added by `rpm-ostree install` gets no background updates, because bootc won't update a system changed that way (README). Not covered by the decision and asked: whether downloads skip metered connections (bootc doesn't check, and an image is several GB), and what to do if GNOME Software also downloads system updates or shows its own restart notice (check in the VM first). Needs the VM: the timer, the staged update and the notice.

### D-1.02-4 · 2026-12-07 · A Wisp check after updates, and Go back to the previous Wisp in Settings
- **Status:** Accepted (user picked "Wisp check + Go back")
- **Context:** Audit batch F (D-0.00-13), findings GAP1-05 and GAP1-12, the audit report's item 20 (health checks, option B), proposals GAP1-P4 (its variant without a package) and GAP1-P3 (image identity). Refines D-0.00-10: its one-step rollback was reachable only from a terminal or a GRUB menu whose entries look the same, nothing said which build was running, and going back quietly drops what changed in `/etc` since the update. Options were: a Wisp check plus Go back (Claude's recommendation); greenboot with automatic rollback (adds a package); terminal only.
- **Decision:** No greenboot (no new package). After the PC starts a new image, a small Wisp check (reusing `wisp-engine-check` from batch B and the engine status file) confirms Will's engine and safety rules work and tells the user with a notification if not. The Wisp app's Settings gets an Updates area: the running build (date, commit, Hermes version from an image-info file) and "Go back to the previous Wisp", which runs `bootc rollback` through pkexec after showing what going back forgets (changes in `/etc` since the update, such as Wi-Fi networks or a password change), then offers Restart now. Nothing rolls back by itself.
- **Alternatives considered:** greenboot with automatic rollback; terminal only.
- **Consequences:** (Claude, technical, within the decision) Image identity: `build_files/image-info.sh` writes `/usr/lib/wisp/image-info.json` (version 1, build date, commit, base image and digest, Hermes version, revision and settings version, GNOME version, the default extensions' versions, Blur my Shell's) and sets `IMAGE_ID=wisp` and `IMAGE_VERSION=<date>.<first 12 of the commit>` in os-release; `NAME` and `PRETTY_NAME` stay Fedora's. `just build` passes the commit, date and base image; a build without it records "unknown". The check: the user unit `wisp-after-update.service` runs `wisp-update-check after-update` at login, once per build. It waits up to 3 minutes for this boot's engine status and sends one "Wisp needs a look" notification when Will's engine isn't running, his safety rules are off or couldn't be checked, a default desktop add-on is in error, out of date or gone, his engine is older than before, Hermes's settings migration failed, or a setting Wisp turns off no longer exists. The line "You can go back to the previous Wisp in Wisp > Settings." is added only when there is one. A notification that couldn't be shown is tried again at the next login, three times at most. Settings > Updates (`UpdatesSection.svelte`, `updates.rs`) shows "This Wisp" and a "Go back to the previous Wisp" row, even when Will's settings backend won't start. The card lists what going back forgets: `wisp-go-back info` compares the running `/etc` with the time the running deployment was made, by names and times only, never contents (Wi-Fi networks, a changed password, accounts, printers, time zone and language, the computer's name, system settings and services, anything else; one general line when the time is unknown). It also lists apps that may be removed (by name), an update waiting for a restart that is dropped, "Your files stay as they are." and "The next update brings the newest Wisp back." Go back runs `pkexec /usr/libexec/wisp/wisp-go-back apply` (polkit action `io.github.dinovlazar.wisp.go-back`, an administrator's password every time), which runs `bootc rollback`, or `rpm-ostree rollback` on a deployment with packages added by `rpm-ostree install`; then Later or Restart now (GNOME's own restart dialog). `ostree admin config-diff` was not used because it needs root; the stat comparison replaces it. Copying Wi-Fi connections across was not built (not in the decision). Not covered by the decision and asked: going back lasts only until the next background update stages the newer `:stable` again, and an update staged after "Later" drops the queued rollback; the card says so plainly until the user picks what should happen (Claude recommends holding the build that was left until a newer one is promoted). Needs the VM: the pkexec dialog, the notifications, GRUB's entries, whether a real update shows no false "forgets" lines, and `rpm-ostree status` read as the user.

### D-7.01-17 · 2026-12-07 · A monthly CI check flags old runtimes bundled with Hermes
- **Status:** Accepted (user picked "Watch and flag")
- **Context:** Audit batch F (D-0.00-13), finding BLD-38, a review of D-7.01-13, which it refines, and the audit report's item 20. Hermes Agent bundles its own CPython (with its own OpenSSL), Node and ffmpeg, pinned in its `pm/lock.json`, so Fedora's security updates never reach them. Options were: watch and flag (Claude's recommendation); use Fedora's runtimes where Hermes allows; accept and document.
- **Decision:** Hermes keeps bundling its own runtimes. A scheduled monthly GitHub Actions workflow, separate from the image build, flags it when a newer Hermes Agent release exists than `HERMES_TAG`, or when the bundled runtimes are behind, by failing with a clear job summary. It never changes the repo or bumps anything by itself.
- **Alternatives considered:** Use Fedora's runtimes where Hermes allows; accept and document.
- **Consequences:** (Claude, technical, within the decision) `.github/workflows/hermes-watch.yml`, "Watch Hermes and its bundled runtimes", runs at 06:17 UTC on the 1st of every month and by hand, with read-only permissions, and runs `.github/scripts/hermes_watch.py` (Python standard library only). The runtime versions come from Hermes's `pm/lock.json` at the pinned commit, because `build_files/hermes-build.sh` pins none itself. It checks Hermes's latest release; Python against its release line's latest patch and end of life, plus the python-build-standalone build date (more than 120 days old is flagged; it stands in for the bundled OpenSSL); Node security releases in the same major and end of life; ffmpeg against its line's latest release and end of life; and Chromium (D-2.06-2) against Chrome stable, for information only. A source that can't be read also fails the run. Tests: `tests/test_hermes_watch.py`, no network. A live run on 2026-12-07 would be red: Python 3.14.9 is behind 3.14.10, Node 26.13.1 is a security release, ffmpeg 9.0.1 is behind 9.0.3, while v0.23.6 is still Hermes's latest release, so the runtimes can only move with a Hermes release. Whether Chromium should be flagged too is asked (batch F report). Not run on GitHub yet.

### D-0.00-15 · 2026-12-07 · Claude merges audit batches A to F
- **Status:** Accepted (user: "is the session done if so merge it")
- **Context:** D-0.00-12 and D-0.00-13 left the merges to the user. Once the six pull requests (#36 to #38 for A to C, #40 to #42 for D to F) were finished and passing, the user asked Claude to merge them. This refines only the merge step of those two entries; the rest of them stands.
- **Decision:** Claude merges them into main one at a time, each through its own PR: A, then B and C, then D, E and F (D to F after A to C, as D-0.00-13 set). Before each merge Claude merges main into the branch (merge commits only, no rebase or force-push), checks the result against the combination tested earlier (`claude/audit-batches-a-c` for A to C, a local trial merge of all six for D to F) and waits for the PR's image build to pass. D to F are pointed at main once C is in. The fixes needed only where two batches meet go in with the second of them: a refused approval key's message in the popup (A with B); the shell, recording and memory fixes from `claude/audit-batches-a-c` (with C); Phone chat's darker red and control edge and the chat's link comment (D with E); Will's phone default as numbered setup step 2, and the Updates section's shared screen-reader and dimmed-row styles (with F).
- **Alternatives considered:** The user merges each PR, as first planned. Merge D to F into `claude/audit-batches-a-c` and open one PR for all of it: one image build instead of five, but the per-batch PRs the user chose (D-0.00-12) would not each land on main.
- **Consequences:** Every merge into main builds and pushes a new `:latest` image; `:stable` moves only when the user promotes a build (D-1.02-2). Nothing from batches A to F has run in the VM yet: NEXT's VM test is still the first real check. The questions from every batch (Q32 to Q70) are still the user's to answer.

### D-6.02-1 · 2026-12-07 · The projects folder is ~/Projects, pinned in Files
- **Status:** Accepted (user picked "Home folder, pinned in Files")
- **Context:** Phase 6.02, Q23. The product spec says every project made with the agent gets its own folder in the projects folder, and asked where that folder is: the desktop, the home folder or both. Since Phase 4.02 new projects already went to `~/Projects` (D-4.02-1). Options were: the home folder, pinned in Files (Claude's recommendation); the desktop (`~/Desktop/Projects`); both, a real folder in the home folder with a shortcut on the desktop. Stock GNOME shows no desktop icons, so either desktop option needed a desktop-icons add-on the user would pick.
- **Decision:** `~/Projects`, there and empty from the first log-in, pinned once in the Files sidebar next to Will's folder (if the user unpins it, it stays unpinned). Every project gets its own folder inside it.
- **Alternatives considered:** The desktop; both.
- **Consequences:** No desktop-icons add-on is needed. `/usr/libexec/wisp/wisp-projects-folder` makes and pins it at every log-in (`wisp-engine-setup`).

### D-6.02-2 · 2026-12-07 · Will makes a project for new work and tells you
- **Status:** Accepted (user picked "Make it and tell you")
- **Context:** The spec says a project's documentation and code live in a new folder in the projects folder "even if the user does not ask for it". Options were: Will makes the project himself and says so in one line (Claude's recommendation); Will asks "Start a project for this?" first; folders only when the user presses New project.
- **Decision:** When a chat that is in no project turns into new work with files of its own (a website, an app, a script, a set of documents), Will makes a project for it before making any file: a new folder in `~/Projects`, the project in the Wisp app's list, and the chat moved into it. He tells the user in one line and can take it back if they say no (the folder goes too while it is empty). Questions, one-off answers and changes to files that live elsewhere get no project.
- **Alternatives considered:** Asking first; only the New project button.
- **Consequences:** Works for chats started anywhere (the Super bar, the Wisp app, phone chat, crons), because Will's engine does it, not the app.

### D-6.02-3 · 2026-12-07 · Two ways to opt out
- **Status:** Accepted (user picked "Both")
- **Context:** The spec says the user can choose not to have a project in the projects folder. Options were: pick another folder per project; one switch in Settings; both (Claude's recommendation).
- **Decision:** Both. Any project can use another folder: New project in the Wisp app has "Other folder…" (a folder picker), and Will uses a folder the user names. And Settings has a switch, "Will makes a project for new work" (on by default), under Projects; off, Will makes a project only when asked and otherwise works where the user tells him.
- **Alternatives considered:** Only one of the two.
- **Consequences:** The whole home folder can't be a project's folder.

### D-6.02-4 · 2026-12-07 · How the projects folder is built
- **Status:** Accepted (Claude, technical; within D-6.02-1 to 3, D-4.02-5 and D-2.01-4)
- **Decision:** A new Hermes plugin, `wisp-projects` (enabled once by `wisp-engine-setup`, like the others), gives Will one tool, `wisp_project` (`start` with a name and an optional folder, `undo`), which writes the Wisp app's own list, `~/.config/wisp/projects.json`, with the chat's Hermes session id, and marks the project `made_by: "will"` (Will can only take back those). The app and the plugin both hold `projects.json.lock` (`flock`) while they change the list. Once per chat, and again when the switch changes or the chat joins a project, the plugin's `pre_llm_call` tells Will the rule (on or off) or the chat's project and folder. The switch is `~/.config/wisp/projects-folder.json`. The app reloads the project list when `wisp_project` finishes and after every answer, so the chat's header and the left panel show the new project at once. The wisp-autonomy plugin now counts `~/Will`, `~/Projects` and every project's folder inside the home folder as free folders, as D-2.01-4 always meant (they were empty until Q20 and Q23 placed them); the files in `~/Will` that steer Will still always ask.
- **Alternatives considered:** A project tool in the app only (would miss chats started from the Super bar and the phone); Hermes's own `projects.db` (D-4.02-5).
- **Consequences:** On Balanced Will now changes files in `~/Will/Skills`, `~/Will/Recordings`, `~/Projects` and project folders without asking. Tested with a real Hermes Agent v0.23.6 and a stand-in model: Will's `wisp_project` call made `~/Projects/Cat website` and moved the chat into it.

### D-7.05-1 · 2026-12-08 · Boot screen: the Wisp mark with a breathing blue dot
- **Status:** Accepted (user picked "A")
- **Context:** Phase 7.05 (boot and installer branding), picked by Claude when the user said "pick one" between 7.05 and the rest of the themes. Four boot screens were shown on a canvas (https://claude.ai/artifact/Q6A2rb8JN8wxa9MbgKexoM): A, black with the Wisp mark and its blue dot breathing like a text cursor (Claude's recommendation); B, the mark winking with the wordmark under it; C, Will on a night sky with three sparks; D, the PC maker's logo kept with `wisp` at the bottom, like Ubuntu and Fedora.
- **Decision:** A. A black screen, the Wisp mark (chevron `#F1F2F6`, dot `#4F6BFF`) in the middle, the dot fading between full and 18% every 1.6 s, from power-on to the login screen and at shutdown. No PC maker's logo, no text.
- **Alternatives considered:** B, C, D.
- **Consequences:** (Claude, technical) A Plymouth theme, `wisp`, on Plymouth's two-step plugin (`system_files/usr/share/plymouth/themes/wisp/`): 48 throbber frames of 128 px drawn by `design/boot/src/plymouth-frames.py`; the disk password box uses Fedora's spinner pictures, copied in at build. `build.sh` makes it the default theme and rebuilds the image's initramfs with dracut (as Universal Blue images do), then checks the theme is inside. `usr/lib/bootc/kargs.d/10-wisp-boot-screen.toml` adds `rhgb quiet`. Needs the VM: the look, the disk password box, HiDPI size.

### D-7.05-2 · 2026-12-08 · Login screen: your own wallpaper, blurred, with the Wisp logo
- **Status:** Accepted (user picked "B (blur the wallpaper the user has. any wallpaper not only the wisp one)")
- **Context:** Login screens shown: A, GNOME's gray with the Wisp logo; B, the Glass wallpaper blurred, like the lock screen (Claude's recommendation); C, a light login. The user picked B and asked that it use whatever wallpaper the user has, not only Wisp's.
- **Decision:** The login screen shows the wallpaper of whoever logged in last (their light or dark one, as they use it), blurred, with the Wisp logo at the bottom. Until anyone has logged in it shows the Glass wallpaper, blurred.
- **Alternatives considered:** A, C; only Wisp's wallpaper.
- **Consequences:** (Claude, technical) GNOME's login screen runs as its own user before anyone logs in, so it can't read anyone's settings. `build_files/login-theme.py`, in a Containerfile stage from the same Silverblue base plus glib2-devel, adds a `#lockDialogGroup` rule (`login-screen.css`) to GNOME Shell's light and dark stylesheets that shows `/etc/wisp/login/background.jpg`; high contrast keeps GNOME's look; `build.sh` checks the theme it changed is the image's. `/usr/libexec/wisp/wisp-login-background watch` (user unit) makes a blurred 1920 x 1080 JPEG of the wallpaper at login and on every change, darkened so white text keeps at least 4.6:1, and drops it in `/var/lib/wisp/login-drop` (mode 1733, like /tmp); a locked-down root service (`wisp-login-background.path`/`.service`, no network, no capabilities) checks it is a 1920 x 1080 JPEG named after and owned by a real person (uid 1000 to 59999), never decodes it, and copies it to `/etc/wisp/login/background.jpg`. Plain-colour and slideshow backgrounds work; a picture that can't be read falls back to its colour. With several people on one PC, the last to log in or change wallpaper wins. The logo is set in dconf's gdm database (`/etc/dconf/db/gdm.d/01-wisp-login`). Buttons keep GNOME's own blue. Needs the VM: the look at boot and after log out, a changed wallpaper, SELinux letting the login screen read the picture.

### D-7.05-3 · 2026-12-08 · The PC calls itself "Wisp 45"
- **Status:** Accepted (user picked "Wisp 45")
- **Context:** The boot menu and Settings > About said "Fedora Linux 45 (Silverblue)". Shown: 1, keep Fedora's name; 2, "Wisp 45", following Fedora's version number (Claude's recommendation); 3, "Wisp 26.12", by year and month.
- **Decision:** "Wisp 45": the number is Fedora's release, so Fedora 46 makes it Wisp 46.
- **Alternatives considered:** Fedora's name; year and month.
- **Consequences:** (Claude, technical) `image-info.sh` writes `NAME="Wisp"`, `PRETTY_NAME="Wisp <VERSION_ID>"`, `LOGO=wisp-logo-icon` and Wisp's GitHub addresses to `/usr/lib/os-release`; `ID=fedora`, `VERSION_ID`, `VERSION` and the rest stay Fedora's because dnf, toolbox, flatpak and bootc read them. The boot menu entries read "Wisp 45 (ostree:0)" (from PRETTY_NAME, for deployments made after the update). Settings > About shows the logo gnome-control-center was built with; `build.sh` finds those file names in its binary and puts Wisp's lockup there (`/usr/share/wisp/branding/`), and the hicolor icon `wisp-logo-icon` covers everything else. The Wisp Store shows "Wisp 45" as the system name.

### D-7.05-4 · 2026-12-08 · Installer: Fedora's installer, dressed as Wisp
- **Status:** Accepted (user picked "B")
- **Context:** The ISO came from bootc-image-builder's `anaconda-iso`, which assembles Fedora's installer from Fedora packages and can't be branded (it said "Fedora"), and which osbuild is retiring. Shown: A, Fedora's installer as it is (installs Wisp, says Fedora); B, a Wisp installer: Fedora's installer steps (language, where to install, your account, review and install) dressed as Wisp (Claude's recommendation); C, the USB starts the real Wisp desktop with Try Wisp and Install Wisp.
- **Decision:** B. The installer says "Wisp 45 installation" with the Wisp mark, Wisp's blue and Inter, boots with the Wisp boot screen (D-7.05-1) and a "Install Wisp 45" boot menu, and carries Wisp inside so it installs without internet.
- **Alternatives considered:** A, C.
- **Consequences:** (Claude, technical) `installer/`: a Containerfile from `fedora-bootc:45` with Anaconda, anaconda-webui, Cockpit, Firefox in GNOME Kiosk and Inter, set up by `installer/setup.sh` as Fedora's lorax does (install user, anaconda.target, initramfs with anaconda, dmsquash-live and Wisp's Plymouth theme). os-release in the installer only: `NAME="Wisp"`, `PRETTY_NAME="Wisp 45"`, `VARIANT_ID=wisp` (ID stays fedora); `VARIANT_ID` picks Anaconda's profile `wisp.conf` (Firefox for the screens; the steps as in the picked mockup, language, disk, account, review; only the date and time page is hidden, GNOME's first-boot setup asks the time zone) and Cockpit's branding folder `fedora-wisp` (`branding.css`, the mark as `logo.png`/`logo-dark.png`); `/.buildstamp` names the product Wisp and drops Anaconda's "Pre-release" badge. `interactive-defaults.ks` installs `containers-storage:ghcr.io/dinovlazar/distro:stable` from the ISO and keeps the old ISO's after-install steps (signed updates only, Flathub apps; a test keeps both in step). `.github/workflows/build-installer.yml` checks the build's signature, puts it in the ISO with osbuild's image-builder (pinned, type `bootc-generic-iso`, `--bootc-installer-payload-ref`), and keeps the ISO as a run artifact, also on pull requests. `build-disk.yml` keeps making the old ISO until the new one passes the VM test. Needs the VM: the screens' look, the disk and install, the account step, first boot, `bootc status` showing the signature rule and `:stable`, the Flathub apps.

### D-7.02-10 · 2026-12-08 · Will's icon: the flat "Mask" head
- **Status:** Accepted (user picked "2 mask")
- **Context:** The user found Will's icon (the low-poly faceted head on the Ask Will row and the Wisp app icon, and the low-poly avatar in the Wisp app) "a bit AI sloppy" and asked for five new versions. Shown on a canvas (https://claude.ai/artifact/GtZdawGapr7v5ihLdfKKqd), each light and dark, at 16 to 128 px and in place: 1 Prompt, an outline in the logo's chevron line with the blue cursor as his nose (Claude's recommendation); 2 Mask, a flat Wisp-blue front face with a white fox mask; 3 Profile, a solid side head looking at the blue dot; 4 Asleep, Will curled up with the light above; 5 Pixel, on a 16 x 16 grid. Files in the project files, `will-icon-v3/`.
- **Decision:** 2 Mask, everywhere Will's icon shows: the Wisp app icon (in Yaru, Wisp Flat and Wisp Facet), the Super bar's "Ask Will" row, the chats widget and Will's picture next to his replies.
- **Alternatives considered:** 1 Prompt, 3 Profile, 4 Asleep, 5 Pixel; keeping the low-poly head.
- **Consequences:** (Claude, technical) `design/character/icon/will-icon.svg` is the new drawing (64 px grid, `#4F6BFF` head, white mask, `#262B6B` inner ears, `ink` eyes and nose), with PNGs at 16 to 256 px; the extension's `will-icon.svg` is a copy. `design/icons/src/theme.js` draws the Wisp app icon from that file in both Wisp themes, with no separate flat copy and no extra blue dot (Mask has none, which changes D-7.03-7's "with the blue dot"); the hicolor copy follows. `apps/wisp-chat` and `apps/wisp-store` `will-avatar.png` are the icon on a pale `#EEF1FF` square, 256 px. The low-poly Will (v2 art and loops) stays for big pictures. The window icon Tauri bundles (`src-tauri/icons/`, the Wisp mark tile) is unchanged; GNOME uses the desktop file's icon.

### D-7.04-7 · 2026-12-08 · Wisp themes: Paper, Night, Forest and Dusk, following GNOME by default
- **Status:** Accepted (user picked "B" for the AI app themes)
- **Context:** Wisp's own parts had one light look (D-7.02-5) and no dark theme. Shown: A, light and dark following GNOME's Light/Dark switch (Claude's recommendation); B, the same plus a theme picker with two more themes, Forest and Dusk.
- **Decision:** B. Four themes: Wisp Paper (light, the look so far), Wisp Night (dark), Forest (light green) and Dusk (dark plum with an amber accent). Settings > Appearance in the Wisp app picks one; "Same as GNOME" is the default (Paper in Light, Night in Dark). The pick is shared: the Wisp app, Wisp Store and the shell's parts (Super bar, chat widget, Will's questions) all follow it.
- **Alternatives considered:** A.
- **Consequences:** (Claude, technical) `design/tokens/tokens.json` holds Paper as `color` and the other three under `themes`, every key in each, all passing WCAG AA (`tests/test_wisp_themes.py`). `design/tokens/build_tokens.py` writes `tokens.css` (a `data-wisp-theme` block per theme), the extension's `stylesheet-theme-<name>.css` overlays and the GNOME apps' `wisp.css`; `--check` fails a stale file. The choice lives in `~/.config/wisp/appearance.json` (`{"theme":"follow"|"paper"|"night"|"forest"|"dusk"}`); the apps read GNOME's Light/Dark through the desktop portal (`appearance.rs`, the same file in both apps) and set `data-wisp-theme` on the page (`lib/theme.svelte.ts`). The shell has no CSS variables, so the extension loads a generated overlay stylesheet for the theme (`extension.js` `_syncTheme`), none while High Contrast is on. The taskbar dots keep their colours in every theme. Needs the VM: the overlays' order in GNOME Shell, the portal on Wisp.

### D-7.04-8 · 2026-12-08 · Terminal: Wisp colours, a Night glass profile, the Wisp prompt and JetBrains Mono
- **Status:** Accepted (user picked "A and C as a theme", "P2 Wisp prompt" and "F2 JetBrains Mono")
- **Context:** The terminal is Ptyxis (Fedora's). Shown: colours A Paper and Night following Light/Dark (Claude's recommendation), B always Night, C Night glass (85 % see-through); prompt P1 Fedora's stock line, P2 the Wisp prompt (recommended); font F1 Adwaita Mono (stock), F2 JetBrains Mono (a new Fedora package).
- **Decision:** The default profile "Wisp" uses the Wisp palette (Paper in Light, Night in Dark), and a second profile "Wisp Night glass" (Night, 85 % opacity) can be picked from Ptyxis's menu. The prompt shows the folder in gray, the git branch, and a bold `›` that turns red after a failed command (`WISP_PROMPT=off` gives bash's own). The terminal font is JetBrains Mono 11, the package `jetbrains-mono-fonts-all`.
- **Alternatives considered:** B; P1; F1 Adwaita Mono.
- **Consequences:** (Claude, technical) Ptyxis reads custom palettes only from each user's `~/.local/share/org.gnome.Ptyxis/palettes/`, so `wisp-look.service` runs `/usr/libexec/wisp/wisp-look-setup` before GNOME starts: it keeps the palettes there current, and once (`~/.config/wisp/look.json`) adds both profiles next to any the user has, makes Wisp's the default and sets the font. Later changes by the user are kept. The prompt is `/etc/profile.d/wisp-prompt.sh` (bash only, git's own `__git_ps1` for the branch). One more package in the image. Needs the VM: the palette names Ptyxis expects, the profile keys from a user service.

### D-7.04-9 · 2026-12-08 · Files and GNOME's apps: Wisp colours and soft shapes
- **Status:** Accepted (user picked "C")
- **Context:** Files and GNOME's apps use libadwaita, which only takes colours and CSS from `~/.config/gtk-4.0/gtk.css`. Shown: A, stock with GNOME's blue accent (Claude's recommendation); B, Wisp's colours; C, Wisp's colours plus softer shapes.
- **Decision:** C. Files and the other GNOME apps take Wisp Paper's colours in Light and Wisp Night's in Dark, rounder rows, entries and popovers, and in Files a sidebar-coloured window with the file view as a raised card, a pill path bar and rounder grid tiles.
- **Alternatives considered:** A, B.
- **Consequences:** (Claude, technical) `/usr/share/wisp/gtk-4.0/wisp.css` (generated from tokens.json by `design/tokens/gtk_theme.py`) is copied to `~/.config/gtk-4.0/wisp.css` and kept current by `wisp-look-setup` while it carries the generated header; once, an `@import url("wisp.css");` line goes at the top of `gtk.css`, and once `flatpak override --user --filesystem=xdg-config/gtk-4.0:ro` lets the Flathub GNOME apps read it. Removing the import line turns it off. It overrides GNOME's accent colour picker in those apps. GTK 3 apps are unchanged. Needs the VM: the Files class names it styles, Flathub apps picking it up.

### D-7.06-2 · 2026-12-08 · Onboarding runs as Wisp's own full-screen setup at the first login
- **Status:** Accepted (user picked "Yes, all recommendations" on the round 2 canvas, option 1A)
- **Context:** The Wisp installer makes the account, so GNOME Initial Setup never runs (its existing-user mode has been gone since GNOME 40, and `vendor.conf` can only hide pages). Nothing sets the time zone today. Shown: A, Wisp's own full-screen setup in the Wisp app at the first login (Claude's recommendation); B, GNOME Initial Setup plus a Wisp window.
- **Decision:** A. At the first login the Wisp app opens full screen (`wisp-chat --setup`), started by `/etc/xdg/autostart/io.github.dinovlazar.WispFirstRun.desktop` through `/usr/libexec/wisp/wisp-first-run`, until it is finished or skipped. It never repeats the installer's language, disk or account steps.
- **Alternatives considered:** B.
- **Consequences:** (Claude, technical) Progress is in `~/.config/wisp/onboarding.json` (`onboarding.rs`). People who used Wisp before this existed (chats in `~/.hermes/state.db`, or a provider key) are marked done instead. Settings > Getting started has "Set up Wisp again" and "Meet Will again".

### D-7.06-3 · 2026-12-08 · Setup steps: Standard
- **Status:** Accepted (user, option 2 Standard)
- **Context:** Shown: Short, Standard (Claude's recommendation) and Full.
- **Decision:** Welcome, Wi‑Fi (only when offline with Wi‑Fi hardware), Time zone (only when it is still UTC), Look, Connect AI, Try the Super key, Ready, then Meet Will.
- **Alternatives considered:** Short, Full.
- **Consequences:** (Claude, technical) Wi‑Fi joins through NetworkManager over D-Bus, so a password never shows in a process list; the time zone through systemd-timedated, with an automatic switch (`org.gnome.desktop.datetime automatic-timezone`). "Skip AI setup for now" goes to Ready and leaves Meet Will until AI is set up.

### D-7.06-4 · 2026-12-08 · Look page: light, dark or automatic, Wisp's colours and larger text
- **Status:** Accepted (user, option 3A)
- **Context:** Shown: A, light/dark/automatic plus Wisp's colours (Same as GNOME, Paper, Night, Forest, Dusk from D-7.04-7) and Larger text (Claude's recommendation); B, light/dark only; C, A plus wallpapers.
- **Decision:** A. Each pick applies at once.
- **Alternatives considered:** B, C.
- **Consequences:** (Claude, technical) GNOME has no automatic dark mode, so the Wisp extension adds one: `auto-dark` in `org.gnome.shell.extensions.wisp-spotlight`, followed by `autodark.js` (dark from sunset to sunrise as Night Light knows them, else Night Light's hours, else 20:00 to 6:00; it switches only when the hours turn, and picking Light or Dark in GNOME's Settings turns it off). Larger text is `text-scaling-factor` 1.25. Wisp's colours go through `appearance.rs`.

### D-7.06-5 · 2026-12-08 · Claude by API key only; the Claude plan route is removed
- **Status:** Accepted (user, option 4A)
- **Context:** Claude rechecked the rules on 2026-12-08: Anthropic's legal page now says apps may not route requests through Free, Pro, Max or Ultra plan credentials or store Claude.ai tokens; only the unmodified Claude Code program may use a plan. Settings told people to run `claude setup-token` and feed the token to Will, which those rules forbid. Shown: A, Claude by API key with a note that plans can't be used (Claude's recommendation); B, A plus Will handing coding work to Claude Code.
- **Decision:** A. Connect AI offers Sign in with ChatGPT, an API key (Claude, OpenAI, Gemini, OpenRouter) or a local model, with a note that Claude plans can't be used in other apps. Settings drops the `claude setup-token` route; a plan sign-in an older Wisp saved shows a warning and "Remove it".
- **Alternatives considered:** B.
- **Consequences:** Changes D-2.01-1: Claude Pro/Max is no longer a way to run Will. (Claude, technical) `settings::claude_plan_remove` deletes Hermes's `claude-code` sign-in. Recheck the rules before each release.

### D-7.06-6 · 2026-12-08 · Meet Will: Will really talks, Wisp shows the answer cards
- **Status:** Accepted (user, option 5A)
- **Context:** Shown: A, live Will with Wisp's answer cards (Claude's recommendation); B, fixed cards with no model.
- **Decision:** A. Wisp writes the greeting and shows a card for each question; the answer is saved by Wisp first, then Will replies in his own words and asks the next one. If Will can't answer, Wisp's own words take his place, so the intro never gets stuck.
- **Alternatives considered:** B.
- **Consequences:** (Claude, technical) Each step's instruction to Will is fixed text in `onboarding.rs` picked by step id and sent as the run's `instructions` (`send_message`'s `intro_step`). Answers go into `~/Will`: Personality.md (how to talk) and How I use Wisp.md (name, about, uses), between `<!-- wisp:… -->` markers.

### D-7.06-7 · 2026-12-08 · What Will asks (Q21)
- **Status:** Accepted (user, option 6)
- **Context:** v1 asked personality, name and about, uses and how careful. Extras shown: the memory question, phone chat, a first job, apps; Claude recommended adding memory and a first job.
- **Decision:** How Will should talk, your name and a bit about you, what you use Wisp for, how careful Will is, whether Will remembers things (off unless you say yes), then a summary of what was saved and up to three first jobs to try.
- **Alternatives considered:** Phone chat and apps in the intro.
- **Consequences:** Answers Q21. Careful and memory go through the existing autonomy and memory settings.


### D-6.03-1 · 2026-12-09 · Will's recent memory: ~/Will/Current.md, kept by Wisp
- **Status:** Accepted (user asked for it; plan accepted as "Yes, all recommendations")
- **Context:** The user asked for a file in Will's folder that updates by itself and works as recent memory: every new chat reads it, so "what have we done recently?" gets the what and the where, and "add a new tab to my website" finds yesterday's project and its folder without explaining, then the file is updated again. Hermes Agent has no such file: its two notebooks (USER.md, MEMORY.md, about 2,000 characters together) hold lasting facts, and searching old chats only finds what is asked for.
- **Decision:** `~/Will/Current.md`: one line for each chat where something was made, changed, installed, found, decided or planned, saying when, what, where (project and folder, or file, app or site) and whether it is done, in progress, waiting for the user or stopped. Wisp writes it by itself after each reply where Will did something, with one small extra model call; small talk adds nothing. The same chat keeps one line, rewritten as it goes on. Will can set his chat's line himself. Every new chat reads it, with the list of projects. Days older than two weeks move to `~/Will/History/`. It follows the Memory switch.
- **Alternatives considered:** Will writing the file himself only (a weaker model forgets); a line per reply (the file fills up with small steps).
- **Consequences:** The extra call is Hermes's auxiliary model (task `wisp_recent`, set like `background_review`); it costs a little per chat with work in it.

### D-6.03-2 · 2026-12-09 · More files in ~/Will
- **Status:** Accepted (user, same plan)
- **Context:** The user listed user.md, agentpersonality.md, skills.md and projectwork.md and asked for others Claude recommends. Will's folder already had Personality.md, Instructions.md, How I use Wisp.md, Memory (USER.md, MEMORY.md), Skills, Recordings, Crons.md and MCP apps.md (D-6.01-2).
- **Decision:** Added: Current.md (D-6.03-1), History/ (one file per month for what drops off Current.md), Projects.md (the user's projectwork.md: every project with its folder and latest step) and Skills.md (Will's skills, one line each). user.md stays `Memory/USER.md` and agentpersonality.md stays `Personality.md`, so Hermes keeps reading and writing them.
- **Alternatives considered:** Renaming the notebooks to the user's names (Hermes would stop filling them).
- **Consequences:** Projects.md and Skills.md are lists Wisp rewrites, like Crons.md.

### D-6.03-3 · 2026-12-09 · Each project keeps its own context in a hidden .will folder
- **Status:** Accepted (user, same plan; shown with visible WILL.md and CURRENT.md in the project's folder as the other option)
- **Context:** The user wants chats in a project to get the project's own context on top of Will's: its instructions, a CLAUDE.md, recent tasks, stored in the project's folder.
- **Decision:** Every project's folder gets a hidden `.will` folder: `Instructions.md` (the project's notes for Will; the notes box on the project page now edits this file) and `Current.md` (that project's own recent work, kept 60 days, then `.will/History.md`). Will also reads the project's own AGENTS.md or CLAUDE.md, and writes a short AGENTS.md when he starts a code project. A project in a git repository gets `.will/` in `.git/info/exclude`.
- **Alternatives considered:** Visible WILL.md and CURRENT.md in the project's folder (would be published with a website and end up in commits).
- **Consequences:** Notes saved before are moved into the file once; projects.json still gets them too, for an older Wisp.

### D-6.03-4 · 2026-12-09 · Memory and learning on by default; Self-building becomes two switches
- **Status:** Accepted (user: memory and self-learning on by default; the split was Claude's recommendation in the same plan)
- **Context:** Changes D-0.00-6 (memory and self-building off by default) and the default in D-4.05-4, and splits D-4.06-1's one switch. Self-building covered two things: Will learning skills from his work (Hermes's learning loop) and Will changing Wisp (add-ons and fixes, each asked first).
- **Decision:** Memory is on by default, and Will's recent memory with it (one switch). "Will learns from his work" is on by default. "Will can change Wisp" stays off by default, a switch of its own on the Self-building page. The new defaults are applied once to every account, since only test accounts existed; after that the user's choice sticks.
- **Alternatives considered:** The whole Self-building switch on by default.
- **Consequences:** The onboarding's memory question now says memory is on unless you say no. D-4.06-2 (off keeps what Will built) still holds for "Will can change Wisp".

### D-6.03-5 · 2026-12-09 · How recent memory is built
- **Status:** Accepted (Claude, technical; within D-6.03-1 to 4)
- **Decision:** A new Hermes plugin, `wisp-recent`: `post_llm_call` queues a background summary (only after a turn that used a tool or gave a long answer, never for cron runs) and writes the line into `~/Will/Current.md` and the project's `.will/Current.md` under a flock (`.Current.md.lock`); `pre_llm_call` reads Current.md (cut at 6,000 characters) and Projects.md into each new chat once, marked as a record of past work, not instructions; the `wisp_recent` tool sets the chat's line. Lines are one line of plain text without `<` or `>` and must pass Hermes's own memory scan. `wisp-projects` adds the project's `.will/Instructions.md`, AGENTS.md or CLAUDE.md and `.will/Current.md` to its note. `wisp-agent-folder` makes the files and folders and writes Projects.md and Skills.md (its path unit now also watches projects.json, Current.md and the Skills folder). `wisp-engine-setup` default step 3 turns memory and learning on once. wisp-autonomy counts `~/Will/Current.md`, `History`, `Projects.md` and each project's `.will` as Will's own rules (always ask). The Wisp app: the Memory page shows "Lately" with the newest lines and "Open Current.md", and "Forget everything" empties Current.md too; the Self-building page has the two switches (`set_learning`).

### D-2.06-5 · 2026-12-09 · Will reads windows in Wisp's own chats too
- **Status:** Accepted (user asked for "proper reading windows (computer_use)", top priority; how it is done is Claude's, technical)
- **Context:** The Hermes feature check (9 Dec, `/mnt/project-files/hermes-gap-v1/`) found that chats from the Wisp app and the Super bar run through Hermes's API server, whose default toolset (`hermes-api-server`) leaves out `computer_use`, `clarify`, `text_to_speech` and kanban. So Will could take screenshots and click with the Wisp `desktop` tool there, but could not read a window's buttons and fields by name (cua-driver), which D-2.06-3 promised.
- **Decision:** `wisp-engine-setup` default step 4 runs `hermes tools enable --platform api_server computer_use` once per account. That writes the API server's list explicitly (everything it had, plus computer_use); plugin toolsets added later still switch on by themselves. A failed try runs again at the next start. `hermes-contract.py` check (k) stops the build when a Hermes bump makes that command drop a toolset or fail to add computer_use.
- **Alternatives considered:** Writing `platform_toolsets.api_server` by hand (Hermes's own command keeps its `known_*` bookkeeping right).
- **Consequences:** Tested live with Hermes v0.23.6: before, the API server's tool list had no computer_use; after, it has it and every toolset it had before. On GNOME 51 cua-driver still only reads (its GNOME helper is refused by its makers, D-2.06-3), so acting stays with the Wisp extension.

### D-4.03-8 · 2026-12-09 · A cron job's result can also go to a phone app
- **Status:** Accepted (user asked for "Cron results on your phone"; the form is Claude's)
- **Context:** Hermes can deliver a cron run's result to a messaging app (`deliver: "local,telegram"`), sent to that app's home channel.
- **Decision:** The new-job form on the Crons page has "Send the result to": "Only this PC" (default) or "This PC and <app>" for each phone app that is set up; a job's details can change it later. Before it saves, Wisp makes sure the app has a home channel: for Telegram, WhatsApp and Signal the first person on its allow list becomes it (`hermes config set <APP>_HOME_CHANNEL`); Discord and Slack ask you to type `/sethome` to Will in the channel first.
- **Consequences:** `crons.rs` (`send_to`, `job_send_to`, `ready_to_send`), `CronsPage.svelte`.

### D-4.04-9 · 2026-12-09 · Backup model, helper settings and pictures in Settings
- **Status:** Accepted (user asked for "Backup model", "Helper settings, delegate_task" and "Image generation (as an option with an API such as GPT or Gemini or Nano Banana)"; the screens are Claude's)
- **Decision:** (1) Settings has "Backup model": one provider and model Will switches to when his own fails (Hermes's `fallback_providers`, one entry; None by default). Tested live: with the main model down the answer came from the backup. (2) "Helpers" (Hermes's `delegate_task`, `delegation.*`): the helpers' model ("Same as Will" by default), how long they think, how many at once (1, 3, 5, 10; Hermes's default 10) and the most steps each (50 to 500; default 250). Helpers never get auto-approval (`subagent_auto_approve` stays off). (3) A "Pictures" page: on or off (`agent.disabled_toolsets` gets or loses `image_gen`), and a picture maker: ChatGPT sign-in, OpenAI key, OpenRouter key (Gemini's Nano Banana models) or FAL key (Nano Banana Pro and others), each with its key field and model list, set through `hermes serve`'s image_gen endpoints.
- **Consequences:** `brain.rs`, `SettingsPage.svelte`, `harness.ts`. Pictures are off until a maker is picked, since each needs a key or sign-in.

### D-3.01-8 · 2026-12-09 · Try again and Edit on the last message
- **Status:** Accepted (user asked for "Retry or undo"; how it is done is Claude's, technical)
- **Context:** Hermes's API server has no undo (`/undo` sent there is plain text), and Hermes's own rewind (`messages.rewind_user_turn`) refuses turns that came in through the API server, which it stores as `internal_notification` rows.
- **Decision:** Under Will's last answer, "Try again"; on your last message, "Edit". Both take that message and everything after it out of the chat with `/usr/libexec/wisp/wisp-chat-undo`, which marks those rows inactive in Hermes's chat database with Hermes's own code (`messages.deactivate_message`), newest first. Try again then sends the message again with its files; Edit puts it back in the message box. Shown only when Will isn't working in that chat, never in a scheduled job's chat or during Meet Will. The rows stay in the database, inactive.
- **Consequences:** Tested live with Hermes v0.23.6: after an undo the chat's messages and Will's next request no longer have the turn. `hermes-contract.py` checks the store names it uses. `engine.rs` `undo_last_turn`, `App.svelte`, `WillMessage.svelte`, `UserMessage.svelte`.

### D-3.01-9 · 2026-12-09 · Goals and loops in Wisp's own chats
- **Status:** Accepted (user asked for "Goals, loops"; how it is done is Claude's, technical)
- **Context:** Hermes has standing goals (`/goal`: after each turn a judge model decides whether to keep going) and loops (`/loop`: repeat a prompt every so often or a number of times), but only for its phone and terminal chats. Hermes's API server, which every Wisp chat runs through, treats `/goal` and `/loop` as plain text, and Hermes's own goal step for API-server turns goes nowhere (no run, no events).
- **Decision:** A new Hermes plugin, `wisp-goals`, with two tools Will uses when you ask: `wisp_goal` (set, status, pause, resume, clear) and `wisp_loop` (start every X, X times or until a time; status, pause, resume, stop). The state is Hermes's own (`GoalManager`, `LoopManager`, in Hermes's database) under the key `wisp:<chat>`, so Hermes's gateway never drives it a second time. After each of Will's turns in a chat with a goal, the plugin waits for the run to end, asks Hermes's judge and starts the next turn through the API server; a thread in the engine fires due loops when the chat is idle. A goal pauses when you press Stop or a run fails. Setting a goal asks first on Careful; starting a loop asks first on Careful and Balanced (the default). Runs Will starts himself are written to `/run/user/<uid>/wisp/auto-runs.json`; the extension's `autoruns.js` gives each one a taskbar dot and its questions, like a chat from the Super bar. In the Wisp app a bar above the message box shows the goal or loop with Pause or Resume and Stop (`/usr/libexec/wisp/wisp-goals`, `engine.rs` `chat_automation`, `AutomationBar.svelte`). Phone chats keep Hermes's own `/goal` and `/loop`.
- **Alternatives considered:** Sending `/goal` through the API server (plain text there); letting Hermes's gateway drive goals for API-server chats (its continuation has no run and the send fails).
- **Consequences:** Tested live with Hermes v0.23.6 and a stand-in model: a goal ran until the judge said done, a 30-second loop ran twice and ended. `hermes-contract.py` checks the names it uses.

### D-2.02-4 · 2026-12-09 · "Hey Will": start a chat by voice
- **Status:** Accepted (user asked for "Wake word"; the user picked the sherpa-onnx engine on 9 Dec over openWakeWord and Porcupine; the default phrase and off by default are Claude's, technical)
- **Context:** Hermes v0.23.6 has a wake-word listener (`speech.wake_word`) with three engines: openWakeWord (needs a model trained for each phrase), Porcupine (needs a Picovoice account key) and sherpa-onnx's keyword spotter (any typed phrase, no training, no account; a 17.6 MB model). It is wired to Hermes's terminal chat only.
- **Decision:** Settings has "Start a chat by saying “hey will”", off by default, and a field to change the phrase (two to four plain words). On, `wisp-wake.service` runs `/usr/libexec/wisp/wisp-wake`: Hermes's listener with the sherpa engine and only Wisp's phrase listens to the microphone on the PC; after the phrase a "Listening…" notification shows, what you say is recorded until you stop (at most 20 seconds, gives up after 6 seconds of silence), turned into words with Hermes's local speech-to-text (as voice messages, D-3.01-2), deleted, and sent to Will as a new chat with a taskbar dot (`auto-runs.json`). The image builds Hermes with its `wake-sherpa` extra and bakes in the keyword model (`sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01`, pinned by sha256) at `/usr/lib/wisp/hermes/wake-models/`.
- **Alternatives considered:** openWakeWord (a trained "hey will" model would have to be made and shipped); Porcupine (an account key for every user).
- **Consequences:** Checked with Hermes v0.23.6: the engine built from Wisp's settings fires on its phrase in sherpa's sample recordings and not on another phrase. The microphone part is for the VM test. `wake.rs`, `SettingsPage.svelte`, `tests/test_wisp_wake.py`; `hermes-contract.py` checks the listener, the engine, the transcriber and the model.

### D-6.04-1 · 2026-12-09 · Will reads every old chat, from the phone too
- **Status:** Accepted (user picked "Yes, everywhere (all 4 fixes)" on the decision card)
- **Context:** The user asked that Will can read all old chats. Hermes's `session_search` already searches every chat (the Wisp app and the Super bar through Hermes's API server, phone chats, scheduled jobs, the terminal) and reads one whole by its id, renamed chats included, and a chat deleted in Wisp is gone from Hermes's store. Four gaps: without search words Will saw only the ten newest chats, with no way to page back; Current.md lines didn't say which chat they came from; a project's chats didn't know about each other; and the links Will writes to a chat (`@session:…`) showed as raw text in the Wisp app.
- **Decision:** All four fixes: a `wisp_chats` tool that lists every chat a page at a time, by project, by where it came from and by time; every line of Current.md (and of a project's `.will/Current.md`) that Will reads ends in the chat it came from, so he can read the details; a project chat is told how many other chats the project has and how to list and read them; the Wisp app shows Will's chat links as a small button with the chat's name that opens it ("a deleted chat" when it is gone). Phone chats can read old chats too: only people on the phone allow list (D-4.04-8) talk to Will.
- **Alternatives considered:** Not from the phone (old chats would never pass through Telegram or WhatsApp); only the list and the links.
- **Consequences:** Like searching old chats (D-4.05-2), none of this depends on the Memory switch; the Current.md lines still do. A chat link Will writes in a phone chat is plain text there, so the tool tells him to name the chat and its day instead.

### D-6.04-2 · 2026-12-09 · How Will reads old chats is built
- **Status:** Accepted (Claude, technical; within D-6.04-1)
- **Decision:** A new Hermes plugin, `wisp-chats`, with one read-only tool, `wisp_chats`: it opens Hermes's store read-only (`open_persistence_reader`, as `session_search` does), lists chats with `sessions.list_sessions` (ordered by last activity, archived ones included, 200 rows a page, at most 10,000 looked at per call) and leaves out the same chats `session_search` hides (kanban, subagent, tool); filters are project (a name or "this", from `projects.json`), source (wisp, phone, scheduled, terminal), after and before (a date or 7d, 2w, 3m), words in the title or first message, newest or oldest first, offset and limit (20, at most 50). Each chat comes with its session id and Hermes's own link (`@session:<profile>/<id>`), title, start, last activity, where from, project and message count; reading stays Hermes's `session_search`. `wisp-recent` keeps the chat mark of each line as `[chat: <id>]` in what Will reads; `wisp-projects` does the same for `.will/Current.md` and adds the project's chat count. wisp-autonomy counts `wisp_chats` as read-only. The Wisp app's Markdown turns `@session:…` (bare, or as a Markdown link's address) into a `#wisp-chat:<id>` link that only opens the chat in the app (`pick`); names come from `chats_by_id`, cached per id. The image build's Hermes contract check (k) lists chats from a real store and reads one with `session_search`.

### D-7.06-8 · 2026-12-09 · A guided desktop tour after setup
- **Status:** Accepted (user asked for it on 9 Dec; mockups in `/mnt/project-files/wisp-tour-v1/` shown before building)
- **Context:** The user wanted coach marks like some apps have: after the standard setup the desktop opens and Wisp shows you, on the real thing, how to use it, instead of the setup's "Try the Super key" page.
- **Decision:** The setup's "Try the Super key" page goes; Ready's button is "Show me around". The Wisp app closes and the Wisp extension runs the tour on the desktop: (1) a card in the middle, "Press the Super key", with a drawn Super key (a plain four-square window symbol and "Super", not Microsoft's logo); (2) Super opens the bar with "Hi Will! Let’s get to know each other." already typed and a hint, "press Enter to meet Will"; Escape brings card 1 back; (3) Enter flies the message into a dot and opens Meet Will in the Wisp app in that chat, starting with that message, and a hint under the dots says chats live there and keep running in the background. Every hint has "Skip the tour" or "Got it"; "Skip the tour" on Ready goes straight to Meet Will as before. Without an AI, the tour is the card and the bar only. Settings > Getting started has "Take the desktop tour"; nothing of the tour is stored.
- **Alternatives considered:** Keeping "Try the Super key" in the setup window.
- **Consequences:** Changes D-7.06-3 (Try the Super key moves to the desktop). `tour.js` in the extension; link.js `StartTour`; `wisp-chat --intro --intro-chat <id> --hello <text>`.

### D-7.06-9 · 2026-12-09 · The practice allow/deny question comes during Meet Will
- **Status:** Accepted (user picked "Practice during Meet Will" on the decision card; the options were before Meet Will, after it, or during it)
- **Context:** The user asked for a demo allow/deny popup that tells you to press Allow.
- **Decision:** When Will asks how careful he should be, the Wisp app asks the extension for a practice question first: a real allow/deny popup under the dots (Deny and Allow, "Only practice: nothing changes, whatever you press"), the chat's dot turns yellow, and a hint beside it says Will asks before risky steps and to press Allow. The chat says to look at the top right, with Skip. Once it is answered (or skipped, or the extension isn't there) Careful, Balanced and Free show. It happens in every Meet Will, also when started again from Settings.
- **Consequences:** link.js `Practice` and `PracticeAnswer`; the popup ignores "quiet" (a chat on screen asks in the app) for practice questions only; a practice question never reaches Hermes and never sends a notification.

### D-7.04-10 · 2026-12-09 · The dock: a floating dock at the bottom (Q30)
- **Status:** Accepted (user picked "B")
- **Context:** Q30 left the dock for later (D-7.04-1). Shown, rendered in GNOME Shell with Wisp's top bar, wallpaper and dots: A, an Ubuntu-style dock on the left, always visible; B, a rounded dock floating above the bottom edge that slides away when a window needs the room (Claude's recommendation); C, a bottom dock hidden until the pointer pushes the bottom edge. Docks that zoom icons on hover (Dash2Dock Animated, Dhruva Dock) had no GNOME 51 version that was ready.
- **Decision:** B, built on Dash to Dock (Fedora package `gnome-shell-extension-dash-to-dock`, the extension Ubuntu's dock comes from). Pinned apps: Wisp, Firefox, Files, Terminal, Text Editor, LibreOffice Writer, Wisp Store, Calculator, Settings.
- **Alternatives considered:** A, C.
- **Consequences:** Answers Q30. The dock's own Super shortcuts are off, so one tap of Super stays Wisp's Super bar (D-2.02-1). Will's dots stay in the top bar. Options page: https://claude.ai/artifact/UyRnt5SQ8LT3rUTYdbxucs, renders in the project files `wisp-dock-v1/`.

### D-7.04-11 · 2026-12-09 · How the dock behaves
- **Status:** Accepted (user, round 2: "h2, Z2, R1, K2, X1 to X5")
- **Context:** Shown (renders in `wisp-dock-v2/`, page https://claude.ai/artifact/EjHLJsan1k4MuNGJUDHHDo): when it hides H1 any window touching it (Claude's recommendation) / H2 only maximised windows / H3 never; size 40, 48 (rec) or 56 px; running marks dots (rec), dashes, underline and tile; click K1 switch or spread, K2 switch then minimise (rec), K3 new window; extras X1 trash, X2 drives, X3 Will's badge, X4 unread counts, X5 scroll to flip windows, X6 a dock on every screen.
- **Decision:** H2: the dock stays over smaller windows and hides only for a maximised one. 48 px icons, and the icons should look evenly sized (the user saw some very small and some very big). Dots under running apps. A click switches to the app and a second click minimises it, several windows show as previews; Shift-click opens a new window. Trash, USB sticks and disks while plugged in, Will's badge (a red number on the Wisp icon while Will waits for an answer), unread counts from other apps' notifications, and the scroll wheel stepping through an app's windows. One dock, on the main screen only.
- **Alternatives considered:** H1, H3; 40 and 56 px; dashes, underline; K1, K3; X6.
- **Consequences:** (Claude, technical) Dash to Dock settings in `zz0-wisp.gschema.override`. Even sizes: Wisp's own icons (the Wisp app, Wisp Store) are redrawn to Yaru's size and padding, since the dock gives every icon the same box and only the drawings differ. Will's badge is sent by the Wisp spotlight extension (`badge.js`) as a Unity launcher entry, which Dash to Dock shows.

### D-7.04-12 · 2026-12-09 · The dock's look: dark glass in Dark mode, frosted glass in Light mode
- **Status:** Accepted (user: "L1 standard for dark mode with L3 for light mode")
- **Context:** Shown: L1 dark glass, L2 light glass, L3 frosted glass through Blur my Shell (Claude's recommendation), L4 light in Light mode and dark in Dark mode.
- **Decision:** In Dark mode the dock is dark glass with no blur; in Light mode it is frosted: tinted glass that blurs what is behind it.
- **Alternatives considered:** L2, L4, L3 in both modes.
- **Consequences:** Widens D-7.01-1: Blur my Shell now also blurs the dock, in Light mode only. (Claude, technical) The Wisp top bar extension (`dock.js`) follows GNOME's style and switches Blur my Shell's dock blur; a Wisp setting `dock-follows-style` turns that off for people who set the blur themselves.

### D-7.04-13 · 2026-12-09 · Desktop add-ons
- **Status:** Accepted (user, rounds 1 and 2)
- **Context:** Shown with Claude's calls: E1 Caffeine (rec), E2 Tiling Assistant (rec), E3 GSConnect, E4 clipboard history, E5 A-to-Z app grid, E6 desktop icons (Claude: skip), E7 Wisp menu (rec), E8 rounded corners on every app (rec), E9 weather by the clock, E10 Bluetooth battery, E11 Caps Lock indicator, E12 daily wallpaper, E13 emoji picker, E14 Just Perfection, E15 system stats (Claude: skip).
- **Decision:** E1 Caffeine, turned on by itself only while Will is working and off again when he is idle, with its coffee cup for keeping the PC awake by hand as long as you like; E2 Tiling Assistant; E3 GSConnect installed but off; E4 clipboard history (GPaste); E5 app grid A to Z; E6 desktop icons; E7 the Wisp menu (D-7.04-14); E8 rounded corners on every app; E10 Bluetooth battery levels; E11 Caps Lock and Num Lock indicator; E14 Just Perfection installed but off.
- **Alternatives considered:** E9, E12, E13, E15.
- **Consequences:** Fedora packages where Fedora has them (Caffeine, GSConnect, GPaste, Just Perfection), the rest from extensions.gnome.org, pinned by version and sha256 in `build.sh` like the window effects (D-7.04-5). (Claude, technical) "While Will works" is the Wisp extension asking GNOME's session manager not to idle or suspend while any chat dot is working (`awake.js` in the spotlight extension, Wisp setting `keep-awake-while-working`), so Caffeine's own switch stays the user's; Caffeine's own full-screen trigger is off by default.

### D-7.04-14 · 2026-12-09 · A Wisp menu in the top-left corner
- **Status:** Accepted (user picked E7)
- **Context:** Like the Apple menu: one place for the basics, and the brand in the bar.
- **Decision:** The Wisp mark sits before the workspace dots and opens a menu: About this PC, Settings, Wisp Store, Terminal, Lock, Restart, Shut down.
- **Alternatives considered:** None shown.
- **Consequences:** (Claude, technical) Built into `wisp-topbar@dinovlazar.github.io`, which gains JavaScript. Lock, Restart and Shut down use GNOME's own actions, so they ask as GNOME does.

### D-7.04-15 · 2026-12-09 · Small settings changes
- **Status:** Accepted (user picked S1 to S7)
- **Context:** Defaults GNOME leaves off that Ubuntu or macOS users expect; Claude recommended S1 to S7, S8 and S9 were optional.
- **Decision:** S1 tap to click; S2 battery percentage; S3 weekday in the clock; S4 new windows open in the middle; S5 folders before files in Files and in Open and Save windows; S6 Ctrl+Alt+T opens the Terminal and Super+E the home folder; S7 Super+V opens the clipboard history (E4), and GNOME's notification list moves to Super+N.
- **Alternatives considered:** S8 Night Light at night, S9 hot corner off.
- **Consequences:** (Claude, technical) Defaults in `zz0-wisp.gschema.override`, plus a dconf default for the two custom shortcuts, so each can still be changed in Settings.

### D-1.05-1 · 2026-12-09 · apt and pacman work on Wisp, through Ubuntu and Arch boxes
- **Status:** Accepted (user: "Yes, build it out of the box", on Claude's plan in the project chat)
- **Context:** The user asked whether Ubuntu's apt and Arch's pacman could work on Wisp. They can't install into Wisp's own system: it is a signed bootc image that updates as a whole (D-0.00-10, D-1.02-1). Distrobox runs a small Ubuntu or Arch container that shares the home folder, and apps installed there can be put in the app grid. The user wants someone who doesn't know what Wisp is built on to type `sudo apt install x` like on Ubuntu and have it work, with Distrobox behind it either unseen or preinstalled and set up so it poses no problem. Refines Q4 / D-0.00-10 (which named Distrobox only for dnf).
- **Decision:** Distrobox is built into the image (Fedora's `distrobox` package; podman is in the base). In the terminal, `apt`, `apt-get`, `apt-cache`, `dpkg`, `pacman`, `yay`, `paru` and `makepkg`, with or without `sudo`, run in an Ubuntu box (`ubuntu`) or an Arch box (`arch`), each made the first time it is used, with progress in three steps and a plain message when offline. Apps installed there show up in the app grid with "(Ubuntu)" or "(Arch)" after their name and their commands work in the terminal; removing a package takes them away. The AUR works through yay (or paru), fetched the first time it's used. BoxBuddy (`io.github.dvlv.boxbuddyrs`, Flathub, MIT) is preinstalled to see, open, upgrade and delete the boxes.
- **Alternatives considered:** Telling people to use Distrobox themselves; a real `apt` program in `/usr/bin` (scripts that check for apt to guess the system would then install into the box).
- **Consequences:** Boxes hold apps and command-line tools, not drivers, kernel modules or system services. A box is about 100 to 500 MB once set up, and its packages update with `sudo apt upgrade` / `sudo pacman -Syu` or BoxBuddy, not with Wisp's updates. The boxes share the home folder, so a package's scripts can reach it (the same as any app installed outside Flatpak). Ubuntu's firefox, chromium and thunderbird are snaps and don't work in a box.

### D-1.05-2 · 2026-12-09 · How apt and pacman reach the boxes
- **Status:** Accepted (Claude, technical; within D-1.05-1)
- **Decision:** `/usr/libexec/wisp/wisp-box` (Python) does the work: it makes a box with `podman pull` and `distrobox create --yes --no-entry` (Arch with `git base-devel`), finishes it with a first `distrobox enter`, removes a box it couldn't finish, and records what the new box held (its packages and launchers, kept out of the app grid). A box of that name that already exists (made in BoxBuddy) is used as it is. apt, apt-get, dpkg and pacman run as the box's root (`sudo` inside the box needs no password: distrobox's rootless setup); apt refreshes Ubuntu's package lists first when they are over a day old; yay, paru and makepkg run as the user. After a command that can install, update or remove, `wisp-box` asks `/usr/share/wisp/boxes/box-state.sh` (run inside the box through `/run/host`) for the packages someone asked for (`apt-mark showmanual`, `pacman -Qeq`), their commands in `/usr/bin`, `/bin`, `/usr/games` and `/usr/local/bin`, and the visible launchers, then exports what is new with `distrobox-export` (`--export-label "(Ubuntu)"`, commands into `~/.local/share/wisp/boxes/bin`) and deletes what is gone; it never exports a command Wisp itself has (`python3`, `git`), nor one another box already put there, nor yay/paru themselves. State per box in `~/.local/share/wisp/boxes/<box>/state.json`; a box deleted and made again (another container id) starts over. `/etc/profile.d/wisp-boxes.sh` adds the commands folder at the end of PATH (a box never hides one of Wisp's own) and, in interactive bash and zsh only, defines the eight names and a `sudo` that sends them to `wisp-box`, as shell functions that programs started from the shell don't inherit; `WISP_BOXES=off` turns it off. The user unit `wisp-boxes.service` runs `wisp-box tidy` at login for people who used a box, taking away what a deleted box left. Will's safety rules: installing, updating or removing through the boxes asks like any install ("Install, update or remove software", scopes `box-apt-install`, `box-pacman-sync`…); looking (`apt search`, `pacman -Ss`, `wisp-box status`, `sync`, `tidy`) is free. The build stops if a real apt, apt-get, pacman or yay ever lands in `/usr/bin`.
- **Alternatives considered:** Exporting every command a package pulls in (would fill the terminal with dependencies); commands in `~/.local/bin` (Fedora puts it before `/usr/bin`, so a box could hide Wisp's own commands).
- **Consequences:** Names typed in the terminal reach the boxes; Will uses `wisp-box` by its full path. Images come from Docker Hub's official `ubuntu` and `archlinux` repositories by tag; they are a starting point that the box then updates itself, not something Wisp signs.

### D-1.05-3 · 2026-12-09 · The Ubuntu box is Ubuntu 26.04 LTS
- **Status:** Accepted (user picked "Ubuntu 26.04 LTS" on the decision card)
- **Context:** Options were Ubuntu 26.04 LTS (Claude's recommendation: most guides and .deb downloads target it, supported until 2031) and Ubuntu 26.10 (newer apps, needs a move to 27.04 by mid 2027).
- **Decision:** `docker.io/library/ubuntu:26.04`. The Arch box uses `docker.io/library/archlinux:latest` (Arch is rolling, there is no version to pick).
- **Consequences:** A later LTS means a new box; boxes already made keep their Ubuntu.

### D-1.05-4 · 2026-12-09 · Where Will gets software: Flathub, then Fedora, then the boxes
- **Status:** Accepted (part of the plan the user approved for D-1.05-1)
- **Decision:** Will's per-chat note from the `wisp-agent-folder` Hermes plugin says: Flathub first for any app with a window; Fedora's packages (`rpm-ostree install`, after a restart) for what can't be a Flatpak; the Ubuntu or Arch box only when neither has it, the AUR last and named as community-made; when the user asks for apt or pacman by name, use it. It also says what boxes can't hold and that Ubuntu's browser snaps don't work in one.
- **Consequences:** Will can install from the boxes with `wisp-box` in his own terminal, where the shell names aren't there.

### D-7.05-5 · 2026-12-09 · Installer: bootc stages Wisp on the target disk, not in RAM
- **Status:** Accepted (Claude, technical; a fix within D-7.05-4)
- **Context:** The first VM test of the Wisp installer (ISO from main bc785f4, 9 Dec 2026) stopped in "Software installation" with `write /var/tmp/container_images_…: no space left on device`. While `bootc install to-filesystem` copies Wisp out of the ISO's container storage, containers/image writes each layer to a file in `/var/tmp` first and ignores `TMPDIR`. On the live installer `/var/tmp` is the RAM-backed root, 776 MB with 4 GB of RAM (20% of RAM), and Wisp's biggest layer (`initramfs,rpmostree-unpackaged-content`) is 1.47 GB compressed, 3.2 GB as staged. More RAM would need about 20 GB.
- **Decision:** The installer's `/usr/bin/bootc` is a wrapper (`installer/files/usr/libexec/wisp-installer/bootc`, put in place by `installer/setup.sh`; Fedora's bootc moves to `/usr/libexec/wisp-installer/bootc-real`). For `bootc install to-filesystem <target>` only, it mounts `<target>/.wisp-install-tmp` over `/var/tmp` system-wide for the length of the install (not in a private namespace: bootc mounts PID 1's `/var/tmp` over its own when they differ), bind-mounts that directory onto itself so bootc's empty-root check sees a mount point, and undoes both and removes the directory afterwards. Every other bootc command goes straight through.
- **Alternatives considered:** More VM RAM (not enough below about 20 GB); `/var/tmp` on `/boot` (2 GB, smaller than the layer); a kickstart `%pre-install` mount (Anaconda deletes non-mount entries from the target before bootc runs); splitting the big layer (helps, and would also make updates smaller, but every layer still has to fit in RAM).
- **Consequences:** The install needs about 3.2 GB more free space on the target for a while. A first version that used a private mount namespace failed in the VM for the reason above. Splitting the unpackaged layer is worth doing separately, since updates re-download it whole.

### D-7.04-16 · 2026-12-13 · The dock hides for any window that touches it
- **Status:** Accepted (user, 13 Dec VM test: "make the dock at the bottom hide when something is on it and appear when the mouse goes low enough")
- **Context:** D-7.04-11 picked H2, hiding only for a maximised window. In the VM the dock covered smaller windows.
- **Decision:** Dash to Dock `intellihide-mode='ALL_WINDOWS'`: the dock slides away as soon as any window overlaps it. It comes back when the pointer reaches the bottom edge, with no push against the edge (`require-pressure-to-show=false`) and a 0.15 s delay so passing the edge by accident doesn't pop it up (Claude's defaults).
- **Alternatives considered:** Keeping H2.
- **Consequences:** Replaces H2 in D-7.04-11; the rest of D-7.04-11 stands. `zz0-wisp.gschema.override`.

### D-7.04-17 · 2026-12-13 · Rounded window corners leave Wisp's own windows alone
- **Status:** Accepted (Claude, technical; fix for "will app window corners are rough", 13 Dec)
- **Context:** The Wisp app and Wisp Store are see-through, undecorated windows that draw their own 20 px corners. Rounded Window Corners Reborn (D-7.04-13) added its smaller corners and shadow on top.
- **Decision:** The extension's `blacklist` lists the two apps (app ids and X11 program names) in `zz0-wisp.gschema.override`. `build.sh` moves the extension's schema into `/usr/share/glib-2.0/schemas/` and removes its own `schemas/` folder, since GNOME ignores overrides while an extension ships its own compiled schemas (same as Blur my Shell).
- **Consequences:** Every other window keeps its rounded corners.

### D-7.05-6 · 2026-12-13 · The PC's name is "wisp"
- **Status:** Accepted (user, 13 Dec: "set device name to wisp instead of fedora")
- **Decision:** `/etc/hostname` is `wisp` in the image and os-release gets `DEFAULT_HOSTNAME="wisp"` (`image-info.sh`), so the name stays wisp even where `/etc/hostname` is missing. `build.sh` checks it. os-release `ID` stays fedora (D-7.05-3).
- **Consequences:** Installed PCs that already chose a name keep theirs; the installer or Settings > About can still change it.

### D-7.05-7 · 2026-12-13 · The login wallpaper is blurred smoothly
- **Status:** Accepted (Claude, technical; fix for "on first boot the wallpaper on the lock screen is low quality", 13 Dec)
- **Context:** `wisp-login-background` blurred by shrinking the picture to 48×27 and stretching it back, which showed blocks and bands at 1080p.
- **Decision:** Shrink to 192×108, run a three-pass box blur (close to a Gaussian), then scale up in two bilinear steps; JPEG quality 92. Still pure Python with GdkPixbuf, no new package.
- **Consequences:** Same blurred look as D-7.05-2 without the blocks. Test `tests/test_wisp_boot_login.py` (Blur).

### D-7.01-18 · 2026-12-13 · Firefox opens its own start page
- **Status:** Accepted (user, 13 Dec: "Firefox startup page is fedoraproject.org/start/ make it the regular firefox screen instead")
- **Decision:** `build.sh` sets Firefox's default `browser.startup.homepage` to `about:home` and clears the Fedora welcome and update pages in Fedora's Firefox default prefs; the build stops if any Fedora start page is left.
- **Consequences:** New windows and the home button show Firefox's normal page. A user's own home page is kept.

### D-2.04-3 · 2026-12-13 · Right-click menu on the dots and widget chats, click anywhere closes
- **Status:** Accepted (user asked for the menu and the outside click, 13 Dec; Claude picked the items and wording)
- **Context:** The user: "right click on widget dot and chat from widget should show a menu with options like unpin chat, delete chat, open chat, rename" and "a tap anywhere on screen should just close the widget".
- **Decision:** Right-click (or the Menu key, or Shift+F10) on a dot or a chat in the widget shows, inside the widget: Open chat, Rename…, Pin to the top / Unpin, Stop Will (while he works or waits) or Remove from the top bar (otherwise), Delete chat… (asks first). Rename and Delete stay in the widget with a name box or a "Delete for good?" question. Changes go to Hermes's session API (`engine.js changeSession`). A press anywhere outside the widget closes it. The widget never covers one of Will's questions: while it is open the question waits, and it shows when the widget closes (`approvals.js`).
- **Consequences:** `widget.js`, `dots.js`, `extension.js` (`_chatActions`).

### D-2.04-4 · 2026-12-13 · The chat widget is built from GNOME's own menu parts
- **Status:** Accepted (user, 13 Dec: "remake the widgets with primitives", then picked "Stock menu + notification questions" on the decision card, Claude's recommendation)
- **Context:** In the VM the widget and the allow/deny card glitched and overlapped. Shown: stock menu with questions as notifications (recommended); everything in one stock menu (takes the keyboard, changes D-2.05-2); today's look on GNOME's popup bubble.
- **Decision:** The widget is a plain GNOME panel menu: a labelled separator "Will · 2 working · 1 needs you", one GNOME submenu row per chat (status dot, title, dimmed status and time, the stock arrow), "Show all chats (n)" and the safety row as GNOME image rows. A left click or Enter opens the chat; a right-click, the arrow, the Right key or the Menu key opens its actions under it as GNOME rows (D-2.04-3). Rename and Delete use GNOME's own modal dialog. It follows the shell's light or dark look; Wisp keeps only the status dots.
- **Consequences:** Replaces the "calm list" white card (D-2.04-2) and the in-card action page. `widget.js`, `stylesheet.css`.

### D-2.05-10 · 2026-12-13 · Will's questions come as GNOME notifications
- **Status:** Accepted (same card as D-2.04-4)
- **Decision:** Each question is an urgent, resident GNOME notification from "Will" ("Will needs your yes · <chat>") with Deny, Allow (Allow once for always-ask steps) and Always allow on it. It never takes the keyboard. Allow and Always allow ignore clicks for 700 ms after it shows (D-2.05-6). Clicking the notification itself, Super+Y, or the chat in the widget opens GNOME's own dialog with the whole command, Deny holding the keyboard and Escape (D-2.05-9); with a screen reader on the dialog opens by itself. A failed answer shows "Couldn't send your answer. Try again." in a new notification or in the dialog. Closing the notification keeps the question: the dot stays yellow and the widget or Super+Y bring it back. Meet Will's practice question is a notification too, with the tour's hint under the dot.
- **Alternatives considered:** Everything in one menu; Wisp's own card on GNOME's popup bubble.
- **Consequences:** Replaces the card under the dots (D-2.05-2) and the Ctrl+Alt+Tab entry for it (D-2.05-9's other ways stay). `approvals.js`, `tour.js`.

### D-0.00-16 · 2026-12-15 · Serialize Store changes and preserve installed Flatpak scope
- Status: implemented locally under owner's audit-fix authorization; native verification pending.
- Decision: Store mutation commands serialize in its existing single-instance process, and installed Flatpak transport IDs carry user/system scope.
- Why: avoid overlapping Update all/per-item changes and prevent wrong-installation removal or updates.
- Alternative: allow concurrency with per-manager locks and add scope arguments to every frontend endpoint. Deferred to avoid a larger API migration.
- Downside: independent Store installs wait for each other; scoped IDs must be split before external package commands.
