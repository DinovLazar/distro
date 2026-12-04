# The distro's image recipe.
# Adapted from github.com/ublue-os/image-template (Apache-2.0, see LICENSES/).

# Build scripts and files, available during the build but not copied into the image
FROM scratch AS ctx
COPY build_files /
COPY system_files /system_files

# Base image: Fedora Silverblue 45 (Fedora Atomic, GNOME), unchanged (D-1.01-2)
FROM quay.io/fedora/fedora-silverblue:45

# All changes to the system go in build_files/build.sh
RUN --mount=type=bind,from=ctx,source=/,target=/ctx \
    --mount=type=cache,dst=/var/cache \
    --mount=type=cache,dst=/var/log \
    --mount=type=tmpfs,dst=/tmp \
    /ctx/build.sh

# Check the finished image
RUN bootc container lint
