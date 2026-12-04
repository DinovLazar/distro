# product-spec.md — distro

What the distro does, as the user described it. This file records the user's design; it does not add to it. Anything not decided is marked **(open)** and listed in `open-questions.md`. Decisions are logged in `_project-state/decisions.md` (D-0.00-9).

Desktop: **KDE Plasma** (D-0.00-8).

## 1. The search bar (Super key)

Works like Apple Spotlight in **function**, not in look or design.

- Type an **app name**: it opens the app, if it is installed.
- Type a **file name**: it opens the file.
- Type a **sentence**: it is sent to the AI app as a chat.

Open: how the bar tells an app or file name apart from a sentence, and what it does when an app is not installed.

## 2. The AI app

One AI app with three ways to see it. **All chats are linked**: however a chat is started, every chat can be found in the full harness.

### 2a. Taskbar icon
Shows the progress of **all chats** as **yellow, green and gray dots**. (Open: what each colour means.)

### 2b. Small widget
Shows **chat names** and **how long each has been working**.

### 2c. Full harness (maximised)
An extended, fully functional harness, **similar to Nous Research's Hermes Agent**. (Open: which of its features matter most.)

### 2d. Clean chat
A simpler chat view. Both the clean chat and the full harness exist and share the same chats.

Settings that already belong to the AI app from the original concept: API keys or a subscription, MCPs. Memory and self-building exist but are **off by default** (D-0.00-6).

## 3. Skill recording

The user can **record a skill or job**: the system **screen-records** the user working on the PC, then sends the recording to the agent to **learn** from. Learned skills are **kept in a folder** (the agent folder, section 4).

Open: what "learn" produces (for example a written skill file), where recordings are stored, and how privacy is handled.

## 4. The agent folder

The desktop has a folder, **present from the first boot**, holding the **full documentation and "brain"** of the agent. It keeps:

- the agent's personality and what it knows about the user (from onboarding)
- how the user plans to use the OS
- memory
- crons (scheduled jobs)
- CLAUDE.md
- instructions
- skills (including recorded ones)
- MCPs

"and more" — the full list is **(open)**.

## 5. First-run onboarding

Runs the first time the distro is opened after install.

1. **General distro onboarding**, similar to Ubuntu's. This is where the user adds their **API key or subscription**.
2. **A chat with the agent** opens (the clean chat, section 2d). The agent introduces itself and asks the user, in the chat, to pick and answer a few things, such as:
   - the AI's personality
   - information about the user
   - how they plan to use the OS
   - and more **(open)**

   Everything from this chat is saved in the agent folder.
Two parts for now. The user expects to add and change onboarding steps during testing.

## 6. App store

A **separate, standalone app** that **works on all distros**, and is **preinstalled as the default app store** on this distro.

- Lists **open-source apps only**.
- Each app has two buttons:
  - a standard **Download** button
  - a **Send to agent** button, which sends a prompt to the agent **in a new chat in the background**: "install and download [app name]".

Open: whether it lives in its own repo, what it is built with, and where its app list comes from.

## Still from the original concept

- Themes
- File manager changes
- Browser changes
- Full custom branding: name, logo, wallpapers, icon pack, terminal and file manager themes, AI app themes
