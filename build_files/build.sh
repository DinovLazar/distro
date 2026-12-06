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

# Yaru icons (Ubuntu's icon theme), the default icon theme (D-7.03-6)
dnf5 install -y yaru-icon-theme

# Chat-view (Phase 3.01, D-3.01-3) runs on WebKitGTK, which the GNOME base
# image does not carry. The app itself is compiled in the Containerfile.
dnf5 install -y webkit2gtk4.1

# Terminal tools and GNOME Tweaks, asked for by the user (D-7.01-11). These go
# into the image itself: terminal programs and Tweaks can't run as Flatpaks.
# (Some may already be in the Silverblue base; dnf then leaves them as they are.)
dnf5 install -y vim-enhanced nano git gnome-tweaks

# fastfetch, btop and the GitHub CLI, picked from Claude's suggestions (D-7.01-12)
dnf5 install -y fastfetch btop gh

# Sysprof, one of Ubuntu's stock apps picked by the user (D-7.01-16). A Fedora
# package, not a Flatpak: it needs its system service (sysprofd) to profile.
dnf5 install -y sysprof

# Preinstalled apps (D-7.01-2 to D-7.01-12, D-7.01-14): Firefox stays in the base image
# (D-7.01-4); every other app comes from Flathub. The list is
# system_files/usr/share/flatpak/preinstall.d/wisp.preinstall and
# the installer installs it (D-7.01-15), wisp-flatpak-apps.service catches up at boot (an image can't carry Flatpaks
# itself). Flathub's remote file is fetched here so first boot doesn't need to.
mkdir -p /usr/share/wisp/flatpak
curl -fsSL --retry 5 --retry-all-errors -o /usr/share/wisp/flatpak/flathub.flatpakrepo \
    https://dl.flathub.org/repo/flathub.flatpakrepo
grep -q '^GPGKey=' /usr/share/wisp/flatpak/flathub.flatpakrepo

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

# Wallpapers (D-7.03-8): every file the Settings list and the default point to
# must be in the image (the PNGs come from design/wallpapers/ via the Containerfile)
test -f /usr/share/gnome-background-properties/wisp.xml
for wp in $(grep -o '/usr/share/backgrounds/wisp/[^<]*' /usr/share/gnome-background-properties/wisp.xml) \
          $(grep -o "file:///usr/share/backgrounds/wisp/[^']*" /usr/share/glib-2.0/schemas/zz0-wisp.gschema.override | sed 's|^file://||'); do
    test -f "$wp"
done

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

# ...and the preinstalled apps: flatpak must know `preinstall` (1.17 or newer),
# the list must be in place, and the service must start at boot
flatpak preinstall --help >/dev/null
test -f /usr/share/flatpak/preinstall.d/wisp.preinstall
test -x /usr/libexec/wisp/wisp-flatpak-apps
systemctl enable wisp-flatpak-apps.service

# ...and Will's engine (D-7.01-13): Hermes in /usr/lib/wisp/hermes (from the
# Containerfile's hermes stage), the `hermes` command, and the user service
# that starts it at login for every user
test -x /usr/lib/wisp/hermes/libexec/hermes
test -f /etc/hermes/image-provenance.json
ln -sf /usr/lib/wisp/hermes/libexec/hermes /usr/bin/hermes
test -x /usr/libexec/wisp/wisp-engine-setup
systemctl --global enable wisp-engine.service
