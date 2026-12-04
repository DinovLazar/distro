#!/bin/bash
# Changes to the system image. Runs inside the Containerfile build.
# Fedora Silverblue 45 (GNOME). No packages are added or removed: every package
# and app is chosen by the user (D-0.00-5).
# Wisp's own pieces come from system_files/ (Phase 2.02: the spotlight extension).

set -ouex pipefail

# Copy the repo's system_files/ into the image root
cp -avf "/ctx/system_files"/. /

# Apply Wisp's GNOME default settings (system_files/usr/share/glib-2.0/schemas/)
glib-compile-schemas /usr/share/glib-2.0/schemas/

# Quick check that the spotlight extension landed where GNOME looks for it
test -f /usr/share/gnome-shell/extensions/wisp-spotlight@dinovlazar.github.io/metadata.json
