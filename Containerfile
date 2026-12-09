# The distro's image recipe.
# Adapted from github.com/ublue-os/image-template (Apache-2.0, see LICENSES/).

# Build scripts and files, available during the build but not copied into the image
FROM scratch AS ctx
COPY build_files /
COPY system_files /system_files

# Wisp chat-view (Phase 3.01), compiled inside the image build (D-3.01-3).
# A throwaway Fedora 45 stage with Rust, Node and the WebKitGTK headers; only
# the finished program is copied into the image below.
FROM quay.io/fedora/fedora:45 AS wisp-chat
RUN dnf5 install -y --setopt=install_weak_deps=False \
        rust cargo nodejs npm \
        webkit2gtk4.1-devel gtk3-devel libsoup3-devel librsvg2-devel \
    && dnf5 clean all
COPY design /src/design
COPY apps/wisp-chat /src/apps/wisp-chat
WORKDIR /src/apps/wisp-chat
RUN --mount=type=cache,dst=/root/.npm \
    --mount=type=cache,dst=/root/.cargo/registry \
    npm ci --no-audit --no-fund \
    && npx tauri build --no-bundle -- --locked \
    && install -Dm755 src-tauri/target/release/wisp-chat /out/usr/bin/wisp-chat

# Wisp Store (Phase 5.02), built the same way as the chat app and added next to
# GNOME Software (D-5.02-4).
FROM quay.io/fedora/fedora:45 AS wisp-store
RUN dnf5 install -y --setopt=install_weak_deps=False \
        rust cargo nodejs npm \
        webkit2gtk4.1-devel gtk3-devel libsoup3-devel librsvg2-devel \
    && dnf5 clean all
COPY design /src/design
COPY apps/wisp-store /src/apps/wisp-store
WORKDIR /src/apps/wisp-store
RUN --mount=type=cache,dst=/root/.npm \
    --mount=type=cache,dst=/root/.cargo/registry \
    npm ci --no-audit --no-fund \
    && npx tauri build --no-bundle -- --locked \
    && install -Dm755 src-tauri/target/release/wisp-store /out/usr/bin/wisp-store

# Will's engine, Hermes Agent (D-7.01-13), built in a throwaway Fedora 45 stage
# by build_files/hermes-build.sh. Pinned to a Hermes release; raising the pin is
# how Hermes gets updated. Only /usr/lib/wisp/hermes and one /etc marker are
# copied into the image below.
FROM quay.io/fedora/fedora:45 AS hermes
# The release tag and the commit it must point to. A bump changes both
# together; the build stops if the tag no longer points to that commit
# (BLD-22, SEC-18). See build_files/README.md.
ARG HERMES_TAG=v0.23.6
ARG HERMES_COMMIT=a6d60eda2aa6d0bf59189a79647ca8e35600a141
# The X11, Wayland and keyboard libraries are only for this stage: Hermes's
# package manager checks cua-driver (D-2.06-3) by running `cua-driver
# --version`, which needs the libraries it links (the runtime side of what its
# own release build installs: libX11, libXi, libXtst, libXext, libwayland,
# libxkbcommon). The image below already has them, and build.sh checks it.
RUN dnf5 install -y --setopt=install_weak_deps=False git ca-certificates curl tar bzip2 \
        libX11 libXi libXtst libXext libwayland-client libxkbcommon \
    && (dnf5 install -y --setopt=install_weak_deps=False python3.14 || dnf5 install -y python3) \
    && dnf5 clean all
COPY build_files/hermes-build.sh /hermes-build.sh
RUN --mount=type=cache,dst=/tmp/hermes-uv-cache \
    bash /hermes-build.sh "$HERMES_TAG" /usr/lib/wisp/hermes "$HERMES_COMMIT"

# The login screen's look (D-7.05-2): GNOME Shell's own theme with Wisp's
# login background rule added, made from the same Silverblue base as the image
# below plus glib2-devel (glib-compile-resources), which stays out of the
# image. build.sh checks that the image's theme is still the one this started
# from, then puts it in place.
FROM quay.io/fedora/fedora-silverblue:45 AS login-theme
RUN dnf5 install -y --setopt=install_weak_deps=False glib2-devel \
    && dnf5 clean all
COPY build_files/login-theme.py /login-theme.py
COPY system_files/usr/share/wisp/login/login-screen.css /login-screen.css
RUN python3 -I /login-theme.py /usr/share/gnome-shell/gnome-shell-theme.gresource \
        /login-screen.css /out

# Base image: Fedora Silverblue 45 (Fedora Atomic, GNOME), unchanged (D-1.01-2)
FROM quay.io/fedora/fedora-silverblue:45

# The chat app, the store and Will's engine from the stages above
COPY --from=wisp-chat /out/ /
COPY --from=wisp-store /out/ /
COPY --from=hermes /usr/lib/wisp/hermes /usr/lib/wisp/hermes
COPY --from=hermes /out-etc/hermes /etc/hermes

# Wisp's login theme from the login-theme stage; build.sh puts it in place
COPY --from=login-theme /out/ /usr/share/wisp/login/theme/

# Wisp's public signing key: installed PCs accept only images signed with it
# (D-1.02-1). build.sh adds the rule that uses it to /etc/containers/policy.json.
COPY cosign.pub /etc/pki/containers/wisp.pub

# Wisp wallpapers (D-7.03-1 to 3), listed in Settings > Appearance by
# system_files/usr/share/gnome-background-properties/wisp.xml (D-7.03-8).
# Only the PNGs; the generator code in design/wallpapers/src stays out.
COPY design/wallpapers/*.png /usr/share/backgrounds/wisp/

# All changes to the system go in build_files/build.sh
RUN --mount=type=bind,from=ctx,source=/,target=/ctx \
    --mount=type=cache,dst=/var/cache \
    --mount=type=cache,dst=/var/log \
    --mount=type=tmpfs,dst=/tmp \
    /ctx/build.sh

# Which build this is (D-1.02-4): /usr/lib/wisp/image-info.json and the
# IMAGE_ID and IMAGE_VERSION lines of os-release. `just build` passes these;
# they are declared here, after build.sh, so a new date or commit does not
# rebuild the layers above. A build without `just` gets "unknown" for the
# commit and the base image.
ARG WISP_COMMIT=unknown
ARG WISP_BUILD_DATE=unknown
ARG WISP_BASE_IMAGE=unknown
ARG WISP_BASE_DIGEST=unknown
RUN --mount=type=bind,from=ctx,source=/,target=/ctx \
    --mount=type=tmpfs,dst=/tmp \
    bash /ctx/image-info.sh

# Check the finished image
RUN bootc container lint
