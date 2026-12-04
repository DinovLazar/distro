# distro (working name)

An AI-powered Linux distribution based on Fedora, built step by step, mostly with Claude Code.

## The idea

- **Super key opens a search bar**, like Spotlight in function. Type an app or file to open it; type a sentence and it goes to the AI agent, which can act on the whole computer.
- **The AI app** has a clean chat, a small widget, a taskbar icon showing every chat's progress, and a full harness when maximised, with API keys and MCP servers. All chats are linked.
- **Skill recording**: screen-record yourself doing a job and the agent learns it.
- **An agent folder** on the desktop from first boot holds the agent's whole brain: personality, memory, skills, instructions, MCPs.
- **Two-part onboarding**: distro setup, then a chat where the agent introduces itself and gets to know you.
- **Memory and self-building** exist but are switched off by default.
- **App store**: a standalone, open-source-only store for any distro, with a Download button and a Send to agent button.
- **Later:** themes, and changes to the file manager and browser.

The full design is in [product-spec.md](product-spec.md).
- **Full custom branding is planned:** logo, wallpapers, icon packs, terminal and file manager themes, AI app themes and an easy onboarding flow.

## Who it's for

AI builders, Jarvis fans, and people with little PC experience.

## Decided so far

| Topic | Decision |
| --- | --- |
| Base | Fedora Silverblue 45 (image-based, GNOME) |
| Architecture | x86_64 only (no ARM) |
| Desktop environment | GNOME (stock for now) |
| Name | Not decided yet |
| Licence | Not decided yet (will be open source) |
| Preinstalled apps | Each one chosen individually, later |

## How it's built

Development happens on a Mac. Testing happens in a VM of the distro on an Ubuntu PC.

## Build

The OS image is defined by the `Containerfile` and built by GitHub Actions into `ghcr.io/dinovlazar/distro`. The build files are adapted from [ublue-os/image-template](https://github.com/ublue-os/image-template) (Apache-2.0, see `LICENSES/`).

## Status

Very early. Nothing to install yet.
