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
| Desktop environment | GNOME |
| Name | Not decided yet |
| Licence | Not decided yet (will be open source) |
| Preinstalled apps | Each one chosen individually, later |

## How it's built

Development happens on a Mac. Testing happens in a VM of the distro on an Ubuntu PC.

## Build

The OS image is defined by the `Containerfile` and built by GitHub Actions into `ghcr.io/dinovlazar/distro`. The build files are adapted from [ublue-os/image-template](https://github.com/ublue-os/image-template) (Apache-2.0, see `LICENSES/`).

## Updates and signatures

- Installed PCs follow the `:stable` tag, and they accept only images signed with Wisp's key (`cosign.pub`).
- The daily build pushes `:latest` and dated tags (such as `20261207-abc1234`). Those are for testing.
- `:stable` is promoted by hand, about once a week, after the VM test: Actions > "Promote a build to stable" > Run workflow (from `main`), with the dated tag or the `sha256:` digest that passed the VM test (`bootc status` in the VM shows the digest). It points `:stable` at that same digest, so the signature still matches. The run's summary names the previous stable digest; to undo, run it again with that one. Nothing promotes by itself.
- `:stable` doesn't exist until the first promotion. Until then an installed PC finds no update (its update check fails each time), and the disk image workflow makes no installer ISO. Promote a build before publishing an ISO; the ISO is built from `:stable`.
- Updates download in the background and start at the next restart. The PC never restarts on its own.
- A PC with packages added by `rpm-ostree install` gets no background updates: bootc doesn't update a system changed that way. Update it with `sudo rpm-ostree upgrade`, or remove the packages with `rpm-ostree reset`.
- A PC installed before signatures were checked moves over in two steps:
  1. Update it once, so it runs a build with Wisp's signature rules, and restart:

     ```
     sudo bootc upgrade
     ```

  2. Then switch it to `:stable` with signatures checked, and restart:

     ```
     sudo bootc switch --enforce-container-sigpolicy ghcr.io/dinovlazar/distro:stable
     ```

  Until step 2, the PC follows the daily `:latest` build and downloads each one by itself. After step 2, `sudo bootc status --format=yaml` shows `signature: containerPolicy` for the image.
- If signing breaks in the build, installed PCs stop updating until it is fixed.
- The monthly workflow "Watch Hermes and its bundled runtimes" fails when a newer Hermes is out or the runtimes it bundles are old. A red run is a reminder, not a broken image.
- Where the signing key's backup is kept and how to replace the key: see the stack log, `_project-state/00_stack-and-config.md`.

## Status

Very early. Nothing to install yet.
