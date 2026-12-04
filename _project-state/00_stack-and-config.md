# 00_stack-and-config.md — distro (append-only)

The only home for the stack: base system, build tooling, components and their exact versions. Record exact versions when something is added or upgraded. Past entries are never rewritten; a change is a new dated entry.

## 2026-12-04 — Starting point

| Layer | Choice | Decision |
|---|---|---|
| Base | Fedora (release and variant not chosen) | D-0.00-1 |
| Architecture | x86_64 only | D-0.00-2 |
| Desktop environment | **Not chosen** | open-questions.md |
| Package manager | **Ask the user** (Fedora's default is dnf) | D-0.00-5 |
| Init system | **Ask the user** (Fedora's default is systemd) | D-0.00-5 |
| Image build tooling | **Not chosen** | open-questions.md |
| AI chat bar / agent | **Not chosen** (language, toolkit, model providers all open) | open-questions.md |
| Preinstalled apps | **Each one chosen by the user** | D-0.00-5 |
| Licence | **Not chosen** | D-0.00-4 |

## Machines and tools

| What | Value |
|---|---|
| Development machine | Mac (Apple Silicon), repo at `~/Projects/distro` |
| Test machine | Ubuntu PC (user-OptiPlex-3000), runs the distro in a VM; hypervisor not chosen |
| Repo | github.com/DinovLazar/distro, public, branch `main` |
| Main development tool | Claude Code |

## 2026-12-04 — Desktop chosen

| Layer | Choice | Decision |
|---|---|---|
| Desktop environment | KDE Plasma (version follows the Fedora release, not chosen yet) | D-0.00-8 |
