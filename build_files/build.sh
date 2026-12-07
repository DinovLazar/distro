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
# itself). Flathub's remote file is kept in the repo and checked below.

# Copy the repo's system_files/ into the image root
cp -avf "/ctx/system_files"/. /

# Flathub's remote file carries the key every preinstalled app is checked
# against (BLD-42). It lives in the repo
# (system_files/usr/share/wisp/flatpak/flathub.flatpakrepo) instead of being
# downloaded here, and must match this sha256. If Flathub ever changes its
# key, update the file and FLATHUB_REPO_SHA256 together, in one commit.
FLATHUB_REPO_SHA256=3371dd250e61d9e1633630073fefda153cd4426f72f4afa0c3373ae2e8fea03a
test -f /usr/share/wisp/flatpak/flathub.flatpakrepo
echo "$FLATHUB_REPO_SHA256  /usr/share/wisp/flatpak/flathub.flatpakrepo" | sha256sum -c -
grep -q '^GPGKey=' /usr/share/wisp/flatpak/flathub.flatpakrepo

# Installed PCs accept only images signed with Wisp's key (D-1.02-1, BLD-06).
# The key comes from the Containerfile (cosign.pub -> /etc/pki/containers/wisp.pub)
# and registries.d/wisp.yaml (from system_files) says where the signatures
# are. signing-policy.py writes /etc/containers/policy.json from the base
# image's policy (Fedora 45 keeps it in /usr/share/containers): every entry
# in it stays, ghcr.io/dinovlazar/distro must be signed with that key, and
# the default becomes reject with a catch-all that accepts every other image
# as before, because bootc won't update a PC that checks signatures while
# the default accepts anything. It stops the build if the result is wrong.
python3 /ctx/signing-policy.py /

# Default language and keyboard (D-1.04-3): en_US.UTF-8 with US keys, from
# system_files/etc. No language pack is added for it, so the build stops if
# the base image doesn't carry that locale. (No pipe into grep -q: with
# pipefail, an early grep exit can fail the build through SIGPIPE.)
grep -qx 'LANG=en_US.UTF-8' /etc/locale.conf
grep -qx 'KEYMAP=us' /etc/vconsole.conf
# The list itself stays out of the build log (set -x would print all of it).
{ set +x; } 2>/dev/null
locales="$(locale -a)"
set -x
if ! grep -qiE '^en_us\.utf-?8$' <<<"$locales"; then
    echo 'en_US.UTF-8 is missing from the image (D-1.04-3)' >&2
    exit 1
fi

# Window effects, picked by the user (D-7.04-3, D-7.04-4): Burn My Windows
# (windows glide in and out as they open and close) and Compiz alike magic lamp
# effect (a window pours into the bottom of the screen as it minimises).
# Neither is a Fedora package, so each comes from its author's release, pinned
# by version and checked by sha256. Raising a pin is how they get updated.
BMW_VERSION=49
BMW_URL="https://github.com/Schneegans/Burn-My-Windows/releases/download/v${BMW_VERSION}/burn-my-windows%40schneegans.github.com.zip"
BMW_SHA256=e3f72cf1ab726b2affde5737f3b7fbc78a767f0c266d7d8de545e609bb24000c
LAMP_VERSION=25   # extensions.gnome.org version 25 = version_tag 76122
LAMP_URL="https://extensions.gnome.org/download-extension/compiz-alike-magic-lamp-effect@hermes83.github.com.shell-extension.zip?version_tag=76122"
LAMP_SHA256=a3a445a0f0329b581fec6edd2c33f143eec9b267cbb9b028bb6d7bff990cc420
install_extension() { # uuid url sha256
    local uuid="$1" url="$2" sum="$3" dir="/usr/share/gnome-shell/extensions/$1"
    curl -fsSL --retry 5 --retry-all-errors -o /tmp/extension.zip "$url"
    echo "$sum  /tmp/extension.zip" | sha256sum -c -
    rm -rf "$dir" && mkdir -p "$dir"
    python3 -m zipfile -e /tmp/extension.zip "$dir"
    rm /tmp/extension.zip
    # GNOME reads an extension's settings from its own schemas/ folder; the
    # magic lamp's download leaves the compiled file out.
    if [ -d "$dir/schemas" ]; then
        glib-compile-schemas "$dir/schemas"
    fi
    chmod -R u=rwX,go=rX "$dir"
}
install_extension burn-my-windows@schneegans.github.com "$BMW_URL" "$BMW_SHA256"
install_extension compiz-alike-magic-lamp-effect@hermes83.github.com "$LAMP_URL" "$LAMP_SHA256"
check_version() { # uuid version
    python3 -c 'import json,sys; v=json.load(open(sys.argv[1]))["version"]; sys.exit(int(v) != int(sys.argv[2]))' \
        "/usr/share/gnome-shell/extensions/$1/metadata.json" "$2"
}
check_version burn-my-windows@schneegans.github.com "$BMW_VERSION"
check_version compiz-alike-magic-lamp-effect@hermes83.github.com "$LAMP_VERSION"
# Burn My Windows keeps its effect choice in profile files in each user's
# ~/.config, not in GNOME's settings; wisp-window-effects.service writes Wisp's
# Glide profile there once (D-7.04-4).
test -f /usr/share/wisp/window-effects/wisp-glide.conf
systemctl --global enable wisp-window-effects.service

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

# glib-compile-schemas only warns about a default whose key is gone, and
# GNOME turns off an extension that doesn't list its version. Both would
# arrive quietly with a new Fedora package or a rebase, so the build stops
# instead (GAP1-08, GAP1-03):
#  - every key in zz0-wisp.gschema.override must exist in the installed
#    schemas (Blur my Shell's keys change with Fedora's package);
#  - every extension Wisp turns on must list this GNOME's major version in
#    its metadata.json shell-version.
python3 - <<'PY'
import configparser
import json
import re
import subprocess
import sys

SCHEMAS = "/usr/share/glib-2.0/schemas"
OVERRIDE = f"{SCHEMAS}/zz0-wisp.gschema.override"
EXTENSIONS = "/usr/share/gnome-shell/extensions"

override = configparser.ConfigParser(interpolation=None, delimiters=("=",), strict=True)
override.optionxform = str
with open(OVERRIDE, encoding="utf-8") as f:
    override.read_file(f)

problems = []
for group in override.sections():
    schema = group.split(":", 1)[0]  # "[schema:Desktop]" sets it for one desktop only
    found = subprocess.run(["gsettings", "--schemadir", SCHEMAS, "list-keys", schema],
                           capture_output=True, text=True)
    if found.returncode != 0:
        problems.append(f"zz0-wisp.gschema.override: schema {schema} is not installed")
        continue
    keys = set(found.stdout.split())
    for key in override[group]:
        if key not in keys:
            problems.append(f"zz0-wisp.gschema.override: {schema} has no key {key}")

version = subprocess.run(["rpm", "-q", "--qf", "%{VERSION}", "gnome-shell"],
                         capture_output=True, text=True, check=True).stdout.strip()
major = version.split(".")[0]
if not major.isdigit():
    sys.exit(f"could not read GNOME's version from rpm: {version!r}")
enabled = override.get("org.gnome.shell", "enabled-extensions", fallback="[]")
for uuid in re.findall(r"'([^']+)'", enabled):
    try:
        with open(f"{EXTENSIONS}/{uuid}/metadata.json", encoding="utf-8") as f:
            listed = [str(v) for v in json.load(f).get("shell-version", [])]
    except (OSError, ValueError) as error:
        problems.append(f"extension {uuid} has no readable metadata.json ({error})")
        continue
    if not any(v == major or v.startswith(major + ".") for v in listed):
        problems.append(f"extension {uuid} does not list GNOME {major} (it lists {', '.join(listed) or 'nothing'})")

for problem in problems:
    print(problem, file=sys.stderr)
if problems:
    sys.exit(1)
print(f"GNOME {version}: every Wisp default key exists and every default extension lists GNOME {major}")
PY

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

# ...and the Wisp Store with its launcher, next to GNOME Software (Phase 5.02)
test -x /usr/bin/wisp-store
test -f /usr/share/applications/io.github.dinovlazar.WispStore.desktop
# The default for store links and .flatpakref files, with GNOME Software still
# in the app grid (Phase 5.03, D-5.03-1, D-5.03-2). Both launchers must be
# there, and the desktop's list of which app opens what is rebuilt so it
# knows the store's new types.
test -f /usr/share/applications/org.gnome.Software.desktop
grep -q '^x-scheme-handler/appstream=io.github.dinovlazar.WispStore.desktop' /etc/xdg/gnome-mimeapps.list
grep -q '^MimeType=.*application/vnd.flatpak.ref' /usr/share/applications/io.github.dinovlazar.WispStore.desktop
if command -v update-desktop-database >/dev/null; then
    update-desktop-database /usr/share/applications
fi

# ...and the preinstalled apps: flatpak must know `preinstall` (1.17 or newer),
# the list must be in place, and the service must start at boot
flatpak preinstall --help >/dev/null
test -f /usr/share/flatpak/preinstall.d/wisp.preinstall
test -x /usr/libexec/wisp/wisp-flatpak-apps
systemctl enable wisp-flatpak-apps.service

# Updates (D-1.02-3, BLD-40): the PC downloads and stages a new Wisp in the
# background, and it starts at the next restart. The PC never restarts on its
# own. bootc's timer runs `bootc upgrade --apply`, which would restart it;
# Wisp's drop-in (system_files, 50-wisp-stage-only.conf) leaves out --apply.
# rpm-ostreed's own automatic updates and GNOME Software stay as Fedora sets
# them; the build log shows what that is.
test -f /usr/lib/systemd/system/bootc-fetch-apply-updates.service
test -f /usr/lib/systemd/system/bootc-fetch-apply-updates.timer
test -x /usr/bin/bootc
grep -qx 'ExecStart=/usr/bin/bootc upgrade --quiet' \
    /usr/lib/systemd/system/bootc-fetch-apply-updates.service.d/50-wisp-stage-only.conf
systemctl is-enabled bootc-fetch-apply-updates.timer rpm-ostreed-automatic.timer || true
grep AutomaticUpdatePolicy /etc/rpm-ostreed.conf || true
systemctl enable bootc-fetch-apply-updates.timer

# ...and Will's engine (D-7.01-13): Hermes in /usr/lib/wisp/hermes (from the
# Containerfile's hermes stage), the `hermes` command, and the user service
# that starts it at login for every user
test -x /usr/lib/wisp/hermes/libexec/hermes
test -f /etc/hermes/image-provenance.json
ln -sf /usr/lib/wisp/hermes/libexec/hermes /usr/bin/hermes
test -x /usr/libexec/wisp/wisp-engine-setup
# The health check that shows whether Will's safety rules loaded (D-4.03-7),
# and the plugin part that checks Wisp's approval key (D-2.05-5)
test -x /usr/libexec/wisp/wisp-engine-check
test -f /usr/share/wisp/hermes-plugins/wisp-autonomy/guard.py
# Self-building (D-4.06-3): Will's workshop tool and its Hermes plugin
test -x /usr/libexec/wisp/wisp-workshop
test -f /usr/share/wisp/hermes-plugins/wisp-self-building/plugin.yaml
# Skill recording (Phase 4.07): the helper that makes the pictures and
# writes down what was said
test -x /usr/libexec/wisp/wisp-recording
# Will's agent folder, ~/Will (Phase 6.01): made by wisp-engine-setup before
# the engine starts; its Hermes plugin passes Instructions.md and How I use
# Wisp.md on to Will; the path unit keeps Crons.md and MCP apps.md up to date.
test -x /usr/libexec/wisp/wisp-agent-folder
test -f /usr/share/wisp/hermes-plugins/wisp-agent-folder/plugin.yaml
systemctl --global enable wisp-agent-folder.path
# The projects folder, ~/Projects (Phase 6.02): made and pinned by
# wisp-engine-setup; the wisp-projects Hermes plugin lets Will make projects.
test -x /usr/libexec/wisp/wisp-projects-folder
test -f /usr/share/wisp/hermes-plugins/wisp-projects/plugin.yaml
# Will's hands (Phase 2.06): his Chromium (D-2.06-2) must find every library
# it needs in this image, cua-driver (D-2.06-3) must be in Hermes's tree, and
# the wisp-desktop Hermes plugin drives the screen through the Wisp extension.
chromium_bin="$(cat /etc/hermes/chromium-executable-path)"
test -x "$chromium_bin"
if ldd "$chromium_bin" | grep 'not found'; then
    echo "Will's Chromium is missing the libraries above" >&2
    exit 1
fi
cua_bin="$(find /usr/lib/wisp/hermes/tools -name cua-driver -type f -perm -u+x | head -n1)"
test -n "$cua_bin"
if ldd "$cua_bin" | grep 'not found'; then
    echo "cua-driver is missing the libraries above" >&2
    exit 1
fi
test -f /usr/share/wisp/hermes-plugins/wisp-desktop/plugin.yaml

# The settings format of this Hermes (DEFAULT_CONFIG's _config_version):
# wisp-engine-setup stamps a new account's first config.yaml with it
# (GAP1-V02); Hermes's own migration, run by wisp-engine-migrate after a
# change of engine, brings older configs up to it (GAP1-02).
hermes_tmp="$(mktemp -d)"
hermes_config_version="$(env -i HOME="$hermes_tmp" PATH=/usr/bin:/bin HERMES_HOME="$hermes_tmp/.hermes" LANG=C.UTF-8 \
    /usr/lib/wisp/hermes/.venv/bin/python -I -B -c '
try:
    from hermes_cli.config_defaults import DEFAULT_CONFIG
except ImportError:
    from hermes_cli.config import DEFAULT_CONFIG
print(DEFAULT_CONFIG["_config_version"])
')"
rm -rf "$hermes_tmp"
if ! [[ "$hermes_config_version" =~ ^[1-9][0-9]*$ ]]; then
    echo "Hermes's settings version is not a positive whole number: '$hermes_config_version'" >&2
    exit 1
fi
printf '%s\n' "$hermes_config_version" > /usr/lib/wisp/hermes-config-version

# What Wisp needs from this Hermes (GAP1-V01, BLD-05, GAP1-16, GAP1-02):
# the tool arguments and plugin hooks Will's safety rules read, that every
# Wisp plugin loads and that 'approve' still stops a risky step, the Hermes
# parts the Wisp app and helpers use, and that a Wisp config survives
# Hermes's settings migration. The list is in build_files/hermes-contract.py;
# a Hermes bump that breaks any of it stops the build here. It runs in an
# empty home with no keys, so nothing reaches the network.
contract_home="$(mktemp -d)"
timeout 900 env -i HOME="$contract_home" PATH=/usr/bin:/bin HERMES_HOME="$contract_home/.hermes" \
    XDG_RUNTIME_DIR="$contract_home/run" LANG=C.UTF-8 \
    /usr/lib/wisp/hermes/.venv/bin/python -I -B /ctx/hermes-contract.py --plugins /usr/share/wisp/hermes-plugins
rm -rf "$contract_home"

# Updates and going back (D-1.02-4) and Hermes changes (GAP1-01, GAP1-02):
# wisp-engine-migrate snapshots ~/.hermes and runs Hermes's settings
# migration when the engine changed; wisp-update-check runs after a new Wisp
# starts and says if Will's engine or safety rules don't work; wisp-go-back
# (through polkit) is "Go back to the previous Wisp" in the Wisp app;
# wisp-extensions-setup turns on extensions Wisp adds later for users who
# changed their list (BLD-33).
test -x /usr/libexec/wisp/wisp-engine-migrate
test -x /usr/libexec/wisp/wisp-update-check
test -x /usr/libexec/wisp/wisp-go-back
test -x /usr/libexec/wisp/wisp-extensions-setup
test -f /usr/share/polkit-1/actions/io.github.dinovlazar.wisp.go-back.policy
systemctl --global enable wisp-update-ready.timer wisp-after-update.service wisp-extensions.service

# Names users' settings and data point to (GAP1-09, GAP1-14): every entry in
# build_files/shipped-paths.txt must be in the image. Never delete a line
# there; see its header.
{ set +x; } 2>/dev/null
shipped_missing=0
while read -r kind value; do
    case "$kind" in ''|'#'*) continue ;; esac
    case "$kind" in
        path) test -e "$value" ;;
        extension) test -f "/usr/share/gnome-shell/extensions/$value/metadata.json" ;;
        icon-theme) test -f "/usr/share/icons/$value/index.theme" ;;
        user-unit) test -f "/usr/lib/systemd/user/$value" ;;
        system-unit) test -f "/usr/lib/systemd/system/$value" ;;
        flatpak) grep -qxF "[Flatpak Preinstall $value]" /usr/share/flatpak/preinstall.d/wisp.preinstall ;;
        *) false ;;
    esac || {
        echo "Shipped name gone from the image: $kind $value (build_files/shipped-paths.txt)" >&2
        shipped_missing=1
    }
done < /ctx/shipped-paths.txt
set -x
[ "$shipped_missing" = 0 ]

systemctl --global enable wisp-engine.service
