# product-spec.md — distro

What the distro does, as the user described it. This file records the user's design; it does not add to it. Anything not decided is marked **(open)** and listed in `open-questions.md`. Decisions are logged in `_project-state/decisions.md` (D-0.00-9, D-0.00-11).

Desktop: **GNOME**, stock for now (D-1.01-2, replacing KDE Plasma). Build: image-based from **Fedora Silverblue 45** (D-0.00-10, D-1.01-2). Polish target: **macOS / Ubuntu level**.

How it is built (Phase 2.01): Will's engine is built on Hermes Agent (D-2.01-2); the spotlight, dots, widget and allow/deny popups are a GNOME Shell extension, and chat-view and extended-view are one Tauri app (D-2.01-3). Providers in D-2.01-1, autonomy levels in D-2.01-4.

**The distro has six separate parts** (the user's structure, 2026-12-04):

1. The built-in AI: Super-key spotlight, taskbar dots and the small widget
2. Chat-view
3. Extended-view (harness mode)
4. The app store
5. File management: the agent folder and the projects folder
6. The distro look: wallpapers, icons, chosen apps, themes

The user expects to add and change a lot during testing.

---

## Part 1 — The built-in AI (Super key, dots, widget)

### The spotlight
- Pressing **Super** opens a **spotlight**, like Apple Spotlight in **function**, not in look or design.
- Type an **app name**: it opens the app, if it is installed.
- Type a **file name**: it opens the file.
- Type a **prompt** and press **Enter**: the prompt goes, **with an animation**, into the **taskbar at the right corner** as a **dot**, next to the other dots.

### The dots
- One dot per **active chat**, however many there are.
- The dots sit in **two rows**.
- Dot colours show the progress of the chats (D-2.03-1, the user, 2026-12-05): **white** = Will is working, **yellow, blinking** = Will needs you, **green** = an answer is ready, **gray** = seen.
- The dots also differ by **shape**, so colour is never the only cue: working is a hollow white ring, ready a filled green dot, seen a hollow gray ring. The yellow blink stops after about 5 seconds and the dot stays yellow with a ring; with Reduced Motion on it never blinks. A chat that didn't finish gets a **red** dot until it is opened. Screen readers hear each dot's chat and state in words (the user, 2026-12-07; D-2.03-2).
- The dots sit just left of the tray icons and the volume, network and power icons, which stay at the far right (the user, 2026-12-05). The newest chat is on the right of the dots; the two rows fill column by column. Past 12 chats the oldest hide behind a "+N". A seen dot leaves 10 minutes later.

### The small widget
- **Hovering over** or **clicking** the dots opens a **small widget on top of them**.
- It lists the **5 newest chats**, with **chat names**, what each is doing and **how long each has been working**. A **"Show all chats"** button under them opens the harness app (extended-view), whose left panel lists every chat (the user, 2026-12-05; D-2.04-1, D-3.03-1).
- **Clicking a chat** opens it in **chat-view** (Part 2), live if Will is still working on it (Phase 3.02).
- The **All chats** list holds every saved chat, however it was started, newest first, with a search (the user, 2026-12-05; D-3.02-1). Since Phase 3.03 it is extended-view's left panel (D-3.03-1).
- Chats started in the Wisp app get **dots too**. A chat on screen in the app turns gray as soon as Will finishes, and its yes/no question asks in the chat instead of over the dots (the user, 2026-12-05; D-3.02-2).

### Allow/deny popups
- When the agent needs a yes, the **allow/deny popup appears above the dots**, in the same place as the widget (the user, 2026-12-05; D-2.01-3).
- How often it asks depends on the level the user picks: **Careful, Balanced (default) or Free**. Deleting files, admin or system changes, and anything with money or passwords **always ask** (D-2.01-4).
- It **drops down by itself** but **does not take the keyboard**, so a stray Enter in another app can't answer it (the user, 2026-12-05; D-2.05-2).
- The keyboard comes to it only on purpose, with **Super+Y**, Ctrl+Alt+Tab or the **Answer** button of the notification that comes with each question, or by itself while a **screen reader** is on; it always lands on **Deny**, never Allow (the user, 2026-12-07; D-2.05-9).
- Buttons: **Deny**, **Allow**, **Always allow** (the user, 2026-12-05; D-2.05-1). Steps on the always-ask list get only **Deny** and **Allow once**. No answer in an hour counts as a no.

How it decides (D-2.02-1, D-2.02-2, the user, 2026-12-05):
- **One tap** of Super opens the spotlight; a **double tap** opens GNOME's overview; **Super+A** opens the apps view.
- The double tap follows the system's **double-click time**. With Slow Keys or Bounce Keys on there is no double tap (the overview is the Activities button or Super+A), and with Sticky Keys on a Super tap does nothing, as in stock GNOME (the user, 2026-12-07; D-2.02-3).
- Like Apple's Spotlight: **suggestions appear under the bar**, and the picked one **autofills in gray** after the typed text ("fire" + "fox — Open app"). **Tab** or the **mouse** picks another suggestion; you can also just keep typing.
- The **last suggestion is always "Ask Will"**. A sentence with no matching name goes to Will; **Ctrl+Enter** always does.
- An app that is not installed gets an **"Ask Will to install"** suggestion.

## Part 2 — Chat-view

- A **single, clean chat**. **No options outside the chat**, only inside it.
- Inside the chat you can still **add a folder, add a file, add an image, send a voice message**, and so on.
- **No side panels** on the left or right.
- A **small button in the top-left corner** switches to **extended-view** ("harness mode"); the **two side panels pop up**. The window **grows out on both sides** so the chat stays where it is, and shrinks back when you switch back (the user, 2026-12-05; D-3.03-2). **Ctrl+B** does the same.
- How 3.01 works (D-3.01-1 to 4, 2026-12-05): files and folders are added with "+" or by dropping them; pictures are sent so Will can see them; a **voice message** is turned into text **on the PC** (never an online service) and lands in the message box to check before sending. When Will needs a yes during the chat, the question shows **inside the chat** with the same buttons as the popups over the dots. A **model and effort picker** in the message box chooses which AI model Will uses and how hard it thinks (D-3.01-5).

## Part 3 — Extended-view (harness mode)

- **Everything you need from a harness, and more**: **crons, projects, plugins, old chats, settings**, and more **(open: full list)**.
- Similar to **Nous Research's Hermes Agent**. (Open: which of its features matter most.)
- **All chats are linked**: however a chat is started, it can be found in extended-view.
- The two side panels (Phase 4.01, the user, 2026-12-05; D-4.01-1 to 3): the **left panel** has New chat, then **Projects**, then every **chat** (search). The **right panel** lists the harness parts: **Crons, Activity, Usage, Skills, Plugins, Memory, Self-building, Settings** and **Phone chat** (talk to Will from Telegram, WhatsApp and the like). A part opens as a page **inside the right panel**, with a back arrow, while the chat stays in the middle.
- Projects and old chats (Phase 4.02, the user, 2026-12-05; D-4.02-1, D-4.02-2): a **project is a folder with its chats**. Each project gets its own folder (in `~/Projects` for now), Will keeps the project's documents and code there and reads the project's notes in every chat of it. A project has its **own New chat**, and any chat can be **moved in or out** from its menu. Old chats can be renamed, pinned and deleted from the same menu.
- Crons, skills and plugins (Phase 4.03, the user, 2026-12-05; D-4.03-1 to 4): a **scheduled job** is made from a short form in the Crons page (what and when, in plain words) or by asking Will in a chat. Each run is a chat marked Scheduled; when it finishes its taskbar dot goes **green** and a **notification** opens it. **Skills** can be switched on and off, added from the official skills and the community hubs (each safety-scanned; risky ones only with the user's OK), and **Will can make his own skills** when asked. **Plugins** (add-ons for Will) can be switched on and off and added from Hermes's reviewed catalog, or from a GitHub link with a clear "nobody reviewed this" warning.
- Settings include API keys or a subscription, and MCPs (from the original concept). Allowed: API keys for Claude, OpenAI, Gemini and OpenRouter; Sign in with ChatGPT; local models; Claude Pro/Max through the official Claude Code program (D-2.01-1).
- Memory and Will learning from his work are **on by default** (D-6.03-4, which changed D-0.00-6); Will changing Wisp is **off by default**.
- Self-building (Phase 4.06, the user, 2026-12-06; D-4.06-1, D-4.06-2; two switches since D-6.03-4): **Will learns from his work**, on by default (below), and **Will can change Wisp**, off by default. With that on, Will can **build things into Wisp** when you ask (an app, a command, a desktop add-on, a background job, a setting, or a tool for himself), and he **asks before each change**; the page lists every change with **Undo**. With learning on, he **learns on his own**: he saves what he works out as skills after long jobs and keeps them up to date. Switching "Will can change Wisp" off stops his building, but what Will already built keeps working and can still be undone. Will never changes Wisp's own parts; he builds alongside them, in your home folder.
- Memory (Phase 4.05, the user, 2026-12-06; D-4.05-1 to 4): one switch on the **Memory** page. With it on, Will keeps short notes on his own as you chat, in two small notebooks on this PC: **About you** and **Will's notes** (the computer, how things are set up, what he learned). The page shows every line and how full each notebook is; you can change, forget or add a line, or forget everything. No online memory services. Will can always search old chats, with memory on or off.
- Old chats (Phase 6.04, the user, 2026-12-09; D-6.04-1): Will can **read every old chat**: from the Wisp app and the Super bar, from the phone, scheduled jobs and the terminal, any time back. He can list them by project, by where they came from and by time, search them by what was said, and read one whole. Each line of his recent memory says which chat it came from, so he can look up the details, and a chat in a project knows about the project's other chats. When he points you to an old chat, the Wisp app shows it as a button with the chat's name. He can do this from phone chats too.
- Recent memory (Phase 6.03, the user, 2026-12-09; D-6.03-1 to 3): `~/Will/Current.md` says what you and Will did lately: one line per chat with work in it, saying what, where (the project and its folder) and whether it is finished. Wisp writes it by itself after Will's replies, and every new chat reads it, so "what have we done this week?" and "add a tab to my website" work without explaining. Older weeks go to `~/Will/History/`. It follows the Memory switch. `~/Will` also lists your projects (`Projects.md`) and Will's skills (`Skills.md`). Each project's folder has a hidden `.will` folder with the project's instructions for Will (the notes on its page) and its own recent work; Will also reads the project's AGENTS.md or CLAUDE.md.

## Part 4 — The app store

- Made **specifically for use with the agent**.
- A **separate, standalone app** that **works on all distros**, and is **preinstalled as the default app store** on this distro.
- Lists **open-source apps only**.
- Each app (and each skill and add-on, below) has two buttons:
  - a standard **Download** button
  - a **Send to agent** button, which sends a prompt to the agent **in a new chat in the background**: "install and download [app name]".

How it is made (Phase 5.01, the user, 2026-12-06; D-5.01-1 to 6):
- **Code:** in this repo for now (`apps/wisp-store/`), next to the Wisp app; it moves to its **own repo when it goes on Flathub** for other distros.
- **Built with:** **Tauri + Svelte**, like the Wisp app, with the same look (white window, pill buttons, Will).
- **App list:** **Flathub plus each distro's own packages** (dnf on Fedora, apt on Debian and Ubuntu, and so on), **open-source only** from both.
- **Same app in both:** **Download installs the Flathub version**; the distro's package is used only when Flathub doesn't have the app. On Wisp a distro package is added to the system image and needs a restart.
- **Send to agent:** on Wisp it starts a new chat with Will in the background (it gets a taskbar dot). On other distros, where there is no Will, the button **copies the prompt** "install and download [app name]" to paste into any AI chat.

- **Skills:** a Skills section with skills from the same official and community hubs as the Skills page, safety-scanned. On Wisp, Download adds the skill to Will; on other distros it saves the skill folder for any agent (D-5.01-7).
- **Add-ons:** an Add-ons section with two rows: desktop add-ons (GNOME Shell extensions from extensions.gnome.org, on any GNOME desktop) and Will's plugins (Hermes's plugin catalog, on Wisp) (D-5.01-8).

How it looks and what it has (Phase 5.02, the user, 2026-12-06; D-5.02-1 to 6):
- **Name:** Wisp Store.
- **Layout:** a **sidebar on the left** with search, then Home, Apps, Skills, Add-ons, Installed and Updates.
- **Home:** Flathub's **Popular, Trending and New** open-source apps, then the categories. Nobody hand-picks apps.
- **Installed and Updates pages:** everything the store can add (apps, skills, add-ons) can be removed and updated there, with Update all.
- **On Wisp:** built into the image. Since Phase 5.03 it is the **default store**: install links on websites and the files Flathub's Install button downloads open in Wisp Store. **GNOME Software stays** in the app grid too and keeps checking for updates; anything Wisp Store doesn't offer (apps that aren't open source, other Flatpak sources) has a button to open it there (D-5.03-1, D-5.03-2).
- **Icons:** apps show the same Yaru icons as the app grid (D-5.02-7).
- **Skills without Will:** Download saves the skill's folder, only for official and trusted skills, since nothing scans community ones there.

Still open: how the store reaches other distros (Q31).

### apt and pacman (Phase 1.05, the user, 2026-12-09; D-1.05-1 to 4)

Someone who doesn't know what Wisp is built on types what they know from Ubuntu or Arch, and it works:
- **In the terminal:** `sudo apt install vlc`, `apt remove`, `apt upgrade`, `pacman -S btop`, `pacman -Syu`, and `yay` for the AUR, with or without `sudo`.
- **Behind it:** an **Ubuntu 26.04 LTS** box and an **Arch** box (Distrobox containers sharing the home folder), each made the first time it's used, with a short progress message (a few minutes, needs the internet once). Wisp's own system never changes.
- **Apps** installed this way appear in the app grid with **"(Ubuntu)"** or **"(Arch)"** after their name; their **commands** work in the terminal (never replacing Wisp's own). Removing the package takes both away.
- **BoxBuddy** is preinstalled to see, open, upgrade and delete the boxes.
- **Will** installs from Flathub first, then Fedora's packages, and only then from the boxes; when you ask him for apt or pacman by name, he uses them.
- **Limits:** boxes hold apps and command-line tools, not drivers or system services; Ubuntu's Firefox, Chromium and Thunderbird are snaps that don't run in a box (use Flathub's).

## Part 5 — File management

From the **first boot**, there are two folders:

### The agent folder
The **full documentation and "brain"** of the agent. It keeps:
- the agent's personality and what it knows about the user (from onboarding)
- how the user plans to use the OS
- memory
- crons
- CLAUDE.md
- instructions
- skills (including recorded skills, see below)
- MCPs
- "and more" **(open: full list)**

Decided in Phase 6.01 (D-6.01-1 to 4): the agent folder is **`~/Will`**, pinned in the Files sidebar, with Will's head as its icon. It holds `Personality.md`, `Instructions.md` (Will's CLAUDE.md), `How I use Wisp.md`, `Memory/` (the two notebooks, "About you" and "Will's notes"), `Skills/`, `Recordings/`, and two lists Wisp keeps up to date, `Crons.md` and `MCP apps.md`. API keys, logs and chats stay hidden in Will's engine folder. The files are live: what the user changes there, Will follows in his next chat; Will asks before changing his personality, instructions or notebooks himself.

### The projects folder
- **Empty** at first.
- **Whenever the user starts a new project with the agent**, the project's **documentation and code live in a new folder inside the projects folder**, even if the user does not ask for it.
- The user **can choose not to** have a project there.

Decided in Phase 6.02 (D-6.02-1 to 4): the projects folder is **`~/Projects`**, empty at first and pinned in the Files sidebar next to Will's folder. When a chat turns into new work with files of its own (a website, an app, a set of documents), **Will makes a project for it on his own**: a new folder in `~/Projects`, the chat moved into the project, and one line telling the user, who can say no and have it taken back. To opt out, a project can use **another folder** (New project's "Other folder…", or naming one to Will), and a **switch in Settings**, "Will makes a project for new work", stops Will making projects unless asked.

## Part 6 — The distro look

The distro edited to be how the user likes it:
- new **wallpapers**
- **icons**
- **specifically chosen apps** (the user picks every preinstalled app, D-0.00-5)
- a **specific look** and **themes**
- "and more"

Also from earlier: full custom branding (name, logo, icon pack, terminal and file manager themes, AI app themes), and later changes to the file manager and browser. Details in `brand.md`.

---

## Also in the design (described earlier)

### Skill recording
The user can **record a skill or job**: the system **screen-records** the user working, then sends the recording to the agent to **learn** from. Learned skills are **kept in the agent folder**.

Decided in Phase 4.07 (D-4.07-1 to 4): a recording keeps the steps (clicks, typing, windows), a screenshot at each step and what the user says out loud; password boxes are never written down. When it stops, the user checks every step on the Skills page and can leave any out; nothing goes to Will before "Teach Will". Will then saves the job as a skill at once. Recordings stay on the PC until deleted, in `~/Will/Recordings` (D-6.01-2).

### First-run onboarding
Runs the first time the distro is opened after install. Two parts for now; more may be added during testing.

1. **General distro onboarding**, similar to Ubuntu's. The user adds their **API key or subscription** here.
2. **A chat with the agent** opens in **chat-view**. The agent introduces itself and asks the user, in the chat, to pick and answer a few things, such as the AI's personality, information about the user, how they plan to use the OS, and more. Everything is saved in the agent folder.

Decided in Phase 7.06 (D-7.06-2 to 7): Part 1 is Wisp's own full-screen setup at the first login (the installer already set language, disk and account): Welcome, Wi‑Fi and Time zone only when needed, Look (light, dark or automatic; Wisp's colours; larger text), Connect AI (Sign in with ChatGPT, an API key for Claude, OpenAI, Gemini or OpenRouter, or a local model; Claude plans can't be used by other apps), Try the Super key, Ready. Part 2, "Meet Will", is a live chat: Wisp shows a card for each question (how Will talks, your name and about you, what you use Wisp for, how careful he is, whether he remembers things), Will answers in his own words, and it ends with what was saved in `~/Will` and up to three first jobs. Both can be run again from Settings > Getting started.
