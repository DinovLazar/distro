#!/bin/bash
# Changes to the system image. Runs inside the Containerfile build.
# Fedora Silverblue 45 (GNOME). Every package and app is chosen by the user
# (D-0.00-5); each one added here names the decision that picked it.
# Wisp's own pieces come from system_files/ (Phase 2.02: the spotlight extension).

set -ouex pipefail

# Tray icons in the top bar, like Ubuntu (D-7.04-2)
dnf5 install -y gnome-shell-extension-appindicator

# Blur my Shell: blur in the overview and on the lock screen (D-7.01-1).
# Fedora's package (78 in Fedora 45) supports GNOME 46 to 51.
dnf5 install -y gnome-shell-extension-blur-my-shell

# Chat-view (Phase 3.01, D-3.01-3) runs on WebKitGTK, which the GNOME base
# image does not carry. The app itself is compiled in the Containerfile.
dnf5 install -y webkit2gtk4.1

# Copy the repo's system_files/ into the image root
cp -avf "/ctx/system_files"/. /

# Apply Wisp's GNOME default settings (system_files/usr/share/glib-2.0/schemas/)
glib-compile-schemas /usr/share/glib-2.0/schemas/

# Quick check that the spotlight extension landed where GNOME looks for it
test -f /usr/share/gnome-shell/extensions/wisp-spotlight@dinovlazar.github.io/metadata.json

# ...and the Ubuntu-style top bar extension
test -f /usr/share/gnome-shell/extensions/wisp-topbar@dinovlazar.github.io/metadata.json

# ...and Blur my Shell, with its settings schema where Wisp's defaults in
# zz0-wisp.gschema.override can reach it. If a future package also ships its
# own compiled schema inside the extension folder, GNOME would read that one
# and skip Wisp's defaults (the top bar and menus would be blurred), so remove it.
test -f /usr/share/gnome-shell/extensions/blur-my-shell@aunetx/metadata.json
test -f /usr/share/glib-2.0/schemas/org.gnome.shell.extensions.blur-my-shell.gschema.xml
rm -rf /usr/share/gnome-shell/extensions/blur-my-shell@aunetx/schemas

# ...and the chat app with its launcher (Phase 3.01)
test -x /usr/bin/wisp-chat
test -f /usr/share/applications/io.github.dinovlazar.Wisp.desktop
