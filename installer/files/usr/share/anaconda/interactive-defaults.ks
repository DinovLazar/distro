# Wisp's installer (Phase 7.05, D-7.05-4): what it installs and what it does
# after. Anaconda reads this file before its screens open; the screens still
# ask for the disk (and GNOME's first-boot setup makes the user, as on Fedora
# Workstation).
#
# Wisp itself travels inside the ISO (image-builder's
# --bootc-installer-payload-ref), so the install needs no internet. The PC
# then follows ghcr.io/dinovlazar/distro:stable for its updates (D-1.02-2).
bootc --source-imgref containers-storage:ghcr.io/dinovlazar/distro:stable --target-imgref ghcr.io/dinovlazar/distro:stable

# The kickstart's bootc command can't ask for signed images, so this turns it
# on: the installed PC accepts only updates signed with Wisp's key (D-1.02-1).
# Same lines as disk_config/iso.toml; tests/test_wisp_installer.py checks they
# stay the same.
%post
bootc switch --mutate-in-place --enforce-container-sigpolicy --transport registry ghcr.io/dinovlazar/distro:stable
%end

# Wisp's preinstalled apps, downloaded from Flathub while Wisp installs, so they
# are there at first boot (D-7.01-15). Needs internet during the install; if it
# fails, the install still finishes and wisp-flatpak-apps.service gets the apps
# after the first boot. Log: /var/log/wisp-install-apps.log on the new system.
%post --log=/var/log/wisp-install-apps.log
if /usr/libexec/wisp/wisp-flatpak-apps; then
    echo "Wisp apps installed."
else
    echo "Could not install Wisp's apps now; wisp-flatpak-apps.service will after first boot."
fi
# Give the new app files the right SELinux labels
if command -v restorecon >/dev/null; then
    restorecon -RF /var/lib/flatpak || true
fi
%end
