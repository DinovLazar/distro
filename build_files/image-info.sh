#!/bin/bash
# Which Wisp build this is (D-1.02-4, GAP1-P3). Runs in its own step of the
# Containerfile, after build.sh. Writes:
#  - /usr/lib/wisp/image-info.json, read by the Wisp app's Updates area and
#    the update helpers. Keys: version (1), build_date, commit, base_image,
#    base_digest, hermes_version, hermes_revision, hermes_config_version,
#    gnome_version, extensions ({uuid: version}; for an extension from a
#    Fedora package with no version of its own, the package's version),
#    blur_my_shell_version.
#    Others read version, build_date, commit and hermes_version; a key is
#    only ever added, never renamed or removed.
#  - IMAGE_ID=wisp and IMAGE_VERSION=<build date>.<first 12 of the commit> in
#    /usr/lib/os-release, and Wisp's name (D-7.05-3): NAME="Wisp",
#    PRETTY_NAME="Wisp <Fedora's VERSION_ID>" ("Wisp 45"), LOGO=wisp-logo-icon
#    and Wisp's own web addresses. ID, VERSION_ID, VERSION and the rest stay
#    Fedora's: dnf, toolbox, flatpak and bootc read those.
# The build arguments come from `just build`; a build without them gets
# "unknown" for the commit and the base image, and today's date.

set -euo pipefail

export WISP_COMMIT="${WISP_COMMIT:-unknown}"
export WISP_BASE_IMAGE="${WISP_BASE_IMAGE:-unknown}"
export WISP_BASE_DIGEST="${WISP_BASE_DIGEST:-unknown}"
WISP_BUILD_DATE="${WISP_BUILD_DATE:-unknown}"
if [ "$WISP_BUILD_DATE" = unknown ]; then
    WISP_BUILD_DATE="$(date -u +%Y-%m-%d)"
fi
export WISP_BUILD_DATE
GNOME_VERSION="$(rpm -q --qf '%{VERSION}' gnome-shell)"
export GNOME_VERSION

python3 -I - <<'PY'
import configparser
import json
import os
import re
import subprocess
import sys

INFO = "/usr/lib/wisp/image-info.json"
OS_RELEASE = "/usr/lib/os-release"
PROVENANCE = "/etc/hermes/image-provenance.json"
CONFIG_VERSION = "/usr/lib/wisp/hermes-config-version"
OVERRIDE = "/usr/share/glib-2.0/schemas/zz0-wisp.gschema.override"
EXTENSIONS = "/usr/share/gnome-shell/extensions"
BLUR = "blur-my-shell@aunetx"


def stop(message):
    sys.exit(f"image-info: {message}")


def check(name, value, pattern, unknown_ok=False):
    value = (value or "").strip()
    if unknown_ok and value == "unknown":
        return value
    if not re.fullmatch(pattern, value):
        stop(f"{name} is {value!r}, which is not a valid value")
    return value


def extension_version(uuid):
    folder = f"{EXTENSIONS}/{uuid}"
    with open(f"{folder}/metadata.json", encoding="utf-8") as f:
        meta = json.load(f)
    version = meta.get("version-name") or meta.get("version")
    if version in (None, ""):
        # An extension from a Fedora package (AppIndicator) often has no
        # version of its own: the package's version stands in for it.
        rpm = subprocess.run(["rpm", "-qf", "--qf", "%{VERSION}\n", folder],
                             capture_output=True, text=True)
        lines = rpm.stdout.split() if rpm.returncode == 0 else []
        version = lines[0] if lines else ""
    if version in (None, ""):
        stop(f"extension {uuid} has no version in its metadata.json and no package owns it")
    return str(version)


env = os.environ
build_date = check("WISP_BUILD_DATE", env.get("WISP_BUILD_DATE"), r"\d{4}-\d{2}-\d{2}")
commit = check("WISP_COMMIT", env.get("WISP_COMMIT"), r"[0-9a-f]{40}(-dirty)?", unknown_ok=True)
base_image = check("WISP_BASE_IMAGE", env.get("WISP_BASE_IMAGE"), r"[A-Za-z0-9][A-Za-z0-9._/:@-]*")
base_digest = check("WISP_BASE_DIGEST", env.get("WISP_BASE_DIGEST"), r"sha256:[0-9a-f]{64}", unknown_ok=True)
gnome_version = check("gnome-shell's version", env.get("GNOME_VERSION"), r"\d+(\.[0-9A-Za-z~^]+)*")

with open(PROVENANCE, encoding="utf-8") as f:
    provenance = json.load(f)
hermes_version = check("Hermes's version", provenance.get("version"), r"\S+")
hermes_revision = check("Hermes's commit", provenance.get("revision"), r"[0-9a-f]{40}")
with open(CONFIG_VERSION, encoding="utf-8") as f:
    hermes_config_version = int(check("Hermes's settings version", f.read(), r"[1-9][0-9]*"))

override = configparser.ConfigParser(interpolation=None, delimiters=("=",))
override.optionxform = str
with open(OVERRIDE, encoding="utf-8") as f:
    override.read_file(f)
enabled = re.findall(r"'([^']+)'", override.get("org.gnome.shell", "enabled-extensions", fallback="[]"))
if not enabled:
    stop("zz0-wisp.gschema.override turns on no extensions")
extensions = {uuid: extension_version(uuid) for uuid in enabled}

info = {
    "version": 1,
    "build_date": build_date,
    "commit": commit,
    "base_image": base_image,
    "base_digest": base_digest,
    "hermes_version": hermes_version,
    "hermes_revision": hermes_revision,
    "hermes_config_version": hermes_config_version,
    "gnome_version": gnome_version,
    "extensions": extensions,
    "blur_my_shell_version": extension_version(BLUR),
}

os.makedirs(os.path.dirname(INFO), exist_ok=True)
tmp = INFO + ".tmp"
with open(tmp, "w", encoding="utf-8") as f:
    json.dump(info, f, indent=2, sort_keys=True)
    f.write("\n")
os.chmod(tmp, 0o644)
os.replace(tmp, INFO)
with open(INFO, encoding="utf-8") as f:
    written = json.load(f)
for key, value in written.items():
    if value in (None, "", {}):
        stop(f"{key} is empty in {INFO}")

# os-release: IMAGE_ID, IMAGE_VERSION and Wisp's name (D-7.05-3) are Wisp's.
# The boot menu's entries ("Wisp 45 (ostree:0)") and Settings > About take
# PRETTY_NAME. /usr/lib/os-release is often a link into os.release.d; the
# file it points to is changed, the link stays.
image_version = f"{build_date}.{commit[:12]}"
check("IMAGE_VERSION", image_version, r"[0-9a-z._-]+")
target = os.path.realpath(OS_RELEASE)
with open(target, encoding="utf-8") as f:
    original = f.read().splitlines()
version_id = ""
for line in original:
    if line.startswith("VERSION_ID="):
        version_id = line.split("=", 1)[1].strip().strip('"')
check("VERSION_ID", version_id, r"[0-9]+")
wisp_lines = {
    "NAME": '"Wisp"',
    "PRETTY_NAME": f'"Wisp {version_id}"',
    "LOGO": "wisp-logo-icon",
    "HOME_URL": '"https://github.com/DinovLazar/distro"',
    "SUPPORT_URL": '"https://github.com/DinovLazar/distro/issues"',
    "BUG_REPORT_URL": '"https://github.com/DinovLazar/distro/issues"',
    "IMAGE_ID": "wisp",
    # The device name systemd falls back to (the user, 13 Dec: "wisp", not
    # "fedora"); /etc/hostname sets it too.
    "DEFAULT_HOSTNAME": "wisp",
    "IMAGE_VERSION": image_version,
}
lines = [line for line in original if line.split("=", 1)[0] not in wisp_lines]
lines += [f"{key}={value}" for key, value in wisp_lines.items()]
tmp = target + ".wisp-tmp"
with open(tmp, "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
os.chmod(tmp, 0o644)
os.replace(tmp, target)

print(json.dumps(info, indent=2, sort_keys=True))
print(f"os-release: PRETTY_NAME=Wisp {version_id} IMAGE_ID=wisp IMAGE_VERSION={image_version}")
PY
