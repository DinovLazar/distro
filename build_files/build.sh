#!/bin/bash
# Changes to the system image. Runs inside the Containerfile build.
# Plain Fedora Silverblue 45 (GNOME), unchanged (D-1.01-2). No packages are added or removed:
# every package and app is chosen by the user (D-0.00-5).

set -ouex pipefail

# Copy the repo's system_files/ into the image root
cp -avf "/ctx/system_files"/. /
