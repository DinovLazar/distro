# Part 1 · Phase 04 — Completion Report

**Date:** 2026-12-04
**Commit range:** d467436..cff7a9d (build setup d467436, btrfs fix, runner pin, artifact names 92805ba, GNOME switch cff7a9d)
**Outcome (one line):** The distro image builds on GitHub, and the GNOME (Silverblue 45) build boots in the test VM.

## 1. What shipped (plain language)
GitHub now builds the distro as a signed system image (`ghcr.io/dinovlazar/distro:latest`) on every push and every day, and on request it makes an installer ISO and a ready-made VM disk. The image is plain Fedora Silverblue 45 with stock GNOME, nothing customised yet. It installs and boots in the VirtualBox test VM on the Ubuntu PC.

## 2. Definition of done
- ✅ Build recipe in the repo (Containerfile, build_files, system_files, disk_config, workflows) — evidence: commit d467436.
- ✅ Signed image built and published — evidence: image build runs succeed; `ghcr.io/dinovlazar/distro:latest` pulls anonymously (HTTP 200); cosign key in repo secret `SIGNING_SECRET`.
- ✅ Installer ISO and VM disk built — evidence: run 47425141854 (GNOME): `distro-anaconda-iso` 3.96 GB, `distro-qcow2` 3.18 GB. Earlier KDE run 47358449784.
- ✅ Boots in the VM — evidence (reported by the VM thread, 2026-12-04): Fedora Linux 45.20261204.0, kernel 7.3.6, boots in VirtualBox 7.2.22 VM "distro-gnome" to GNOME Initial Setup with no display freeze. The Kinoite (KDE) build also booted earlier, in VM "distro-kde".

## 3. Decisions made during this phase
- D-1.04-1 — btrfs root filesystem (Silverblue's own default), because the disk builder refuses to build without one.
- D-1.04-2 — disk images build on ubuntu-24.04 runners, because bootc-image-builder cannot mount on ubuntu-26.04.
- D-1.01-2 — the user's own: GNOME replaces KDE Plasma after trying KDE in the VM; base image is Fedora Silverblue 45.

## 4. Deviations
- The first image was KDE (Kinoite). The user tried it in the VM and switched to stock GNOME, so the phase closes on the Silverblue build.
- The template's default package additions (tmux, podman socket) were left out: every package is the user's choice (D-0.00-5).

## 5. Changed files
Containerfile, Justfile, image-template.env, build_files/build.sh, system_files/usr/lib/bootc/install/20-distro.toml, disk_config/iso.toml, disk_config/disk.toml, .github/workflows/build.yml, .github/workflows/build-disk.yml, cosign.pub, .gitignore, LICENSES/ublue-os-image-template-Apache-2.0.txt, plus the docs.

## 6. State files updated
current-state.md, roadmap.md, decisions.md, 00_stack-and-config.md and file-map.md match the repo as of this report.

## 7. Tested in the VM
VirtualBox 7.2.22 on the Ubuntu PC, VM "distro-gnome": UEFI, 4 GB RAM, 4 CPUs, VMSVGA graphics with 3D acceleration off, the qcow2 converted to VDI. Boots to GNOME Initial Setup with no display freeze. Also kept: VM "distro-kde" for comparison.

Known issues, not fixed in this phase:
- `bootloader-update.service` fails on every boot.
- The kernel logs a vmwgfx "unsupported hypervisor" warning.
- No default locale: the language starts at "Unspecified" in setup.

## 8. Risks and notes for the next phase
- The three known issues above need a look before onboarding work (Part 7), especially the locale.
- 3D acceleration is off in the VM; GNOME Shell extension work (spotlight, dots, widget) should be tested with that in mind.
- Move disk builds back to ubuntu-26.04 once bootc-image-builder works there.
- By the time this report was filed, Phases 2.01 to 2.04 had moved on in other threads; see current-state.md for NEXT.
