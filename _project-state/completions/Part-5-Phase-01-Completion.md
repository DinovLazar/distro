# Part 5 · Phase 01 — Completion Report

**Date:** 2026-12-06
**Commit range:** see the PR for branch `claude/project-thread-ryl3ty` (one commit on top of 07c61e5)
**Outcome (one line):** The app store has a design: where its code lives, what it is built with, where its apps, skills and add-ons come from, and what its two buttons do on Wisp and on other distros.

## 1. What shipped (plain language)
Eight decisions, six picked by the user on decision cards on 2026-12-06 and two worked out within them, written into the project documents. No code: this was a planning phase, like 2.01.

## 2. Definition of done
- ✅ Own repo or not (Q22): D-5.01-1, in this repo under `apps/wisp-store/` until the Flathub release.
- ✅ What it is built with (Q22): D-5.01-2, Tauri + Svelte like the Wisp app.
- ✅ Where the app list comes from (Q22): D-5.01-3 (Flathub and each distro's packages, open-source only) and D-5.01-4 (Flathub first).
- ✅ What Send to agent does where there is no Will: D-5.01-5 (copies the prompt).
- ✅ How it talks to each source: D-5.01-6.
- ✅ Skills and Add-ons sections, asked for by the user during the phase: D-5.01-7 and D-5.01-8.
- ✅ Docs updated: decisions.md, 00_stack-and-config.md, open-questions.md (Q22 answered, Q31 added), product-spec.md, roadmap.md, current-state.md, file-map.md, CLAUDE.md.

## 3. Decisions made during this phase
- D-5.01-6 (Claude, technical): Flathub's web API and Flatpak; AppStream and PackageKit for distro packages; rpm-ostree's D-Bus API on image-based Fedora, where PackageKit can't install. Rejected: running each distro's commands directly.
- D-5.01-7 (sources by Claude): the Skills section uses the same hubs and safety scan as the Skills page (D-4.03-3), and on other distros Download saves the skill folder.
- D-5.01-8 (Claude, within the user's pick): the desktop add-ons row shows only on GNOME, and the Will's plugins row only on Wisp.

## 4. Deviations
- The user picked Flathub plus each distro's packages over Claude's recommendation (Flathub only), and "Copy the prompt" over Claude's recommendation (send to Hermes when installed). A follow-up card asked which source wins when an app is in both (D-5.01-4).
- Skills and Add-ons sections were added to the phase at the user's request.

## 5. Changed files
New: `_project-state/completions/Part-5-Phase-01-Completion.md`. Edited: `CLAUDE.md`, `product-spec.md`, `roadmap.md`, `open-questions.md`, `_project-state/decisions.md`, `_project-state/00_stack-and-config.md`, `_project-state/current-state.md`, `_project-state/file-map.md`.

## 6. State files updated
current-state.md (NEXT still the VM test, then Phase 5.02), file-map.md, 00_stack-and-config.md, decisions.md and open-questions.md match the decisions above.

## 7. Tested in the VM
Not applicable (documentation phase).

## 8. Risks and notes for the next phase
- Q31 is open: how the store reaches other distros. A Flatpak build of the store needs permission to talk to Flatpak, PackageKit and GNOME Shell outside its sandbox, which Flathub reviews closely; .rpm and .deb packages avoid that but must be built per distro family.
- Phase 5.03 has to ask whether the store replaces GNOME Software on Wisp.
- flathub.org is blocked from the cloud build environment's proxy: test Flathub calls on the Mac or in the VM, or with recorded answers.
- On Wisp a distro package is layered into the system image and needs a restart; the store must say so before Download.
- Distro packages without AppStream data (most terminal tools) won't show as apps.
