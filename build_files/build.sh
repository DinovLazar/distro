#!/bin/bash
# Changes to the system image. Runs inside the Containerfile build.
# Fedora Silverblue 45 (GNOME). Every package and app is chosen by the user
# (D-0.00-5); each one added here names the decision that picked it.
# Wisp's own pieces come from system_files/ (Phase 2.02: the spotlight extension).

set -ouex pipefail

# Tray icons in the top bar, like Ubuntu (D-7.04-2)
dnf5 install -y gnome-shell-extension-appindicator

# Yaru icons (Ubuntu's icon theme), the default icon theme (D-7.03-6)
dnf5 install -y yaru-icon-theme

# Chat-view (Phase 3.01, D-3.01-3) runs on WebKitGTK, which the GNOME base
# image does not carry. The app itself is compiled in the Containerfile.
dnf5 install -y webkit2gtk4.1

# Copy the repo's system_files/ into the image root
cp -avf "/ctx/system_files"/. /

# Icon themes: Yaru is the default (D-7.03-6); Wisp-Flat and Wisp-Facet are the
# options (D-7.03-4, D-7.03-5) and fall back to Adwaita and hicolor for anything
# they do not draw. hicolor holds the Wisp app's own icon (Phase 3.01), so its cache is rebuilt too.
test -f /usr/share/icons/Yaru/index.theme
for theme in Wisp-Flat Wisp-Facet hicolor; do
    test -f "/usr/share/icons/$theme/index.theme"
    if command -v gtk4-update-icon-cache >/dev/null; then
        gtk4-update-icon-cache -f -t "/usr/share/icons/$theme"
    elif command -v gtk-update-icon-cache >/dev/null; then
        gtk-update-icon-cache -f -t "/usr/share/icons/$theme"
    fi
done

# Apply Wisp's GNOME default settings (system_files/usr/share/glib-2.0/schemas/)
glib-compile-schemas /usr/share/glib-2.0/schemas/

# Quick check that the spotlight extension landed where GNOME looks for it
test -f /usr/share/gnome-shell/extensions/wisp-spotlight@dinovlazar.github.io/metadata.json

# ...and the Ubuntu-style top bar extension
test -f /usr/share/gnome-shell/extensions/wisp-topbar@dinovlazar.github.io/metadata.json

# ...and the chat app with its launcher (Phase 3.01)
test -x /usr/bin/wisp-chat
test -f /usr/share/applications/io.github.dinovlazar.Wisp.desktop
