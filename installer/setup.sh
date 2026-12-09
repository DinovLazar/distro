#!/bin/bash
# Turns the Fedora bootc container into Wisp's installer system (D-7.05-4).
# Runs once, in installer/Containerfile. What Fedora's lorax does for its own
# installer media, following osbuild's Anaconda WebUI example, plus Wisp's
# name, look and boot screen. Every step checks its result, so a Fedora change
# that breaks one stops the build instead of making a broken ISO.

set -euo pipefail
shopt -s nullglob

# --- What image-builder needs to make the ISO bootable --------------------
# The signed shim and GRUB for UEFI, where image-builder looks for them.
# Fedora's packages keep them under /usr/lib/efi/<package>/<version>/EFI.
mkdir -p /boot/efi
for efi_dir in /usr/lib/efi/*/*/EFI; do
    cp -ra "$efi_dir" /boot/efi/
done
for efi in shimx64.efi mmx64.efi gcdx64.efi; do
    found=(/boot/efi/EFI/*/"$efi")
    if [ "${#found[@]}" -eq 0 ]; then
        echo "installer: $efi is missing from /boot/efi/EFI" >&2
        exit 1
    fi
done
test -d /usr/lib/grub/i386-pc
test -f /usr/share/grub2/unicode.pf2 || test -f /usr/share/grub/unicode.pf2
for tool in podman mksquashfs xorriso implantisomd5 grub2-mkimage python3; do
    command -v "$tool" >/dev/null
done
test -f /usr/lib/image-builder/bootc/iso.yaml
mkdir -p /var/mnt

# --- Anaconda as the system's only job ------------------------------------
# The "install" user starts the installer, root has no password (as on
# Fedora's media), VT2 is an installer shell, and the system boots straight
# into anaconda.target.
grep -q '^install:' /etc/passwd || {
    echo 'install:x:0:0:root:/root:/usr/libexec/anaconda/run-anaconda' >> /etc/passwd
    echo 'install::14438:0:99999:7:::' >> /etc/shadow
}
passwd -d root 2>/dev/null || sed -i 's/^root:[^:]*:/root::/' /etc/shadow
grep -q '^root::' /etc/shadow
mv /usr/share/anaconda/list-harddrives-stub /usr/bin/list-harddrives
mv /etc/yum.repos.d /etc/anaconda.repos.d
ln -sf /usr/lib/systemd/system/anaconda.target /etc/systemd/system/default.target
rm -f /usr/lib/systemd/system-generators/systemd-gpt-auto-generator
ln -sf /usr/lib/systemd/system/anaconda-shell@.service /usr/lib/systemd/system/autovt@.service
# bootc's own boot-loader updater has nothing to do on install media.
systemctl mask bootloader-update.service
test -f /etc/anaconda/profile.d/wisp.conf

# --- Wisp's name (D-7.05-3) -----------------------------------------------
# The installer's title is "<PRETTY_NAME> installation": "Wisp 45
# installation". ID and VERSION_ID stay Fedora's (Anaconda and image-builder
# read them); VARIANT_ID=wisp picks Anaconda's Wisp profile and the
# fedora-wisp branding folder for the screens.
python3 -I - <<'PY'
import re

PATH = "/usr/lib/os-release"
with open(PATH, encoding="utf-8") as f:
    lines = f.read().splitlines()
values = {}
for line in lines:
    m = re.fullmatch(r'([A-Z_]+)=(.*)', line)
    if m:
        values[m.group(1)] = m.group(2).strip('"')
if values.get("ID") != "fedora" or not values.get("VERSION_ID"):
    raise SystemExit(f"installer: unexpected os-release ID/VERSION_ID: {values.get('ID')!r} {values.get('VERSION_ID')!r}")
version = values["VERSION_ID"]
wisp = {
    "NAME": "Wisp",
    "PRETTY_NAME": f"Wisp {version}",
    "VARIANT": "Installer",
    "VARIANT_ID": "wisp",
    "HOME_URL": "https://github.com/DinovLazar/distro",
    "SUPPORT_URL": "https://github.com/DinovLazar/distro/issues",
    "BUG_REPORT_URL": "https://github.com/DinovLazar/distro/issues",
}
out = [line for line in lines if line.split("=", 1)[0] not in wisp]
out += [f'{key}="{value}"' for key, value in wisp.items()]
with open(PATH, "w", encoding="utf-8") as f:
    f.write("\n".join(out) + "\n")
print(f"installer: os-release says Wisp {version}")
PY
grep -qx 'PRETTY_NAME="Wisp [0-9][0-9]*"' /usr/lib/os-release
grep -qx 'VARIANT_ID="wisp"' /usr/lib/os-release

# Anaconda reads the product name, and whether this is a test release (which
# adds a "Pre-release" badge), from /.buildstamp, which lorax writes on
# Fedora's media.
version="$(. /usr/lib/os-release && echo "$VERSION_ID")"
cat > /.buildstamp <<EOF
[Main]
Product=Wisp
Version=${version}
BugURL=https://github.com/DinovLazar/distro/issues
IsFinal=True
UUID=$(date -u +%Y%m%d%H%M).x86_64
Variant=
EOF

# --- The screens' look ----------------------------------------------------
branding=/usr/share/cockpit/branding/fedora-wisp
for f in branding.css logo.png logo-dark.png; do
    test -s "$branding/$f"
done
test -d /usr/share/cockpit/anaconda-webui
# (A file, not a pipe into grep -q: pipefail and SIGPIPE.)
fc-list : family > /tmp/fonts
grep -q '^Inter' /tmp/fonts
rm -f /tmp/fonts

# --- Wisp's boot screen (D-7.05-1), as in build_files/build.sh -------------
plymouth_theme=/usr/share/plymouth/themes/wisp
test -f "$plymouth_theme/wisp.plymouth"
test -f "$plymouth_theme/throbber-0001.png"
for img in lock entry bullet capslock keyboard keymap-render; do
    if [ -f "/usr/share/plymouth/themes/spinner/$img.png" ]; then
        cp -f "/usr/share/plymouth/themes/spinner/$img.png" "$plymouth_theme/"
    fi
done
plymouth-set-default-theme wisp
grep -qx 'Theme=wisp' /etc/plymouth/plymouthd.conf

# --- What gets installed ---------------------------------------------------
ks=/usr/share/anaconda/interactive-defaults.ks
grep -q '^bootc --source-imgref containers-storage:ghcr.io/dinovlazar/distro:stable ' "$ks"
grep -q 'enforce-container-sigpolicy' "$ks"

# --- bootc gets its /var/tmp on the target disk (D-7.05-5) -----------------
# containers/image stages each layer of Wisp in /var/tmp while bootc copies
# it out of the ISO, and on the live installer /var/tmp is in RAM (776 MB
# with 4 GB). The wrapper gives `bootc install to-filesystem` a directory on
# the disk Wisp goes to instead; every other bootc command passes straight
# through.
mkdir -p /usr/libexec/wisp-installer
test -x /usr/libexec/wisp-installer/bootc
if [ ! -e /usr/libexec/wisp-installer/bootc-real ]; then
    mv /usr/bin/bootc /usr/libexec/wisp-installer/bootc-real
fi
install -m 0755 /usr/libexec/wisp-installer/bootc /usr/bin/bootc
rm -f /usr/libexec/wisp-installer/bootc
/usr/libexec/wisp-installer/bootc-real --version
bootc --version
grep -q 'wisp-install-tmp' /usr/bin/bootc
for tool in unshare mountpoint mount; do
    command -v "$tool" >/dev/null
done

# --- The installer's initramfs ---------------------------------------------
# With Anaconda's dracut module and dmsquash-live, which boots the ISO's
# squashfs. dracut needs /root to exist (on bootc it points into /var).
mkdir -p "$(realpath /root)"
kernels=(/usr/lib/modules/*/vmlinuz)
if [ "${#kernels[@]}" -ne 1 ]; then
    echo "installer: expected one kernel, found ${#kernels[@]}" >&2
    exit 1
fi
kver="$(basename "$(dirname "${kernels[0]}")")"
DRACUT_NO_XATTR=1 dracut --force --zstd --reproducible --no-hostonly \
    --add "anaconda dmsquash-live plymouth" --tmpdir /tmp \
    "/usr/lib/modules/$kver/initramfs.img" "$kver"
lsinitrd "/usr/lib/modules/$kver/initramfs.img" > /tmp/initramfs-files
for want in usr/share/plymouth/themes/wisp/wisp.plymouth \
            usr/share/plymouth/themes/wisp/throbber-0001.png \
            dmsquash-live-root; do
    if ! grep -q "$want" /tmp/initramfs-files; then
        echo "installer: $want is not in the initramfs" >&2
        exit 1
    fi
done
rm -f /tmp/initramfs-files
echo "installer: ready (kernel $kver)"
