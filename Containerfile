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

# Base image: Fedora Silverblue 45 (Fedora Atomic, GNOME), unchanged (D-1.01-2)
FROM quay.io/fedora/fedora-silverblue:45

# The chat app from the stage above
COPY --from=wisp-chat /out/ /

# All changes to the system go in build_files/build.sh
RUN --mount=type=bind,from=ctx,source=/,target=/ctx \
    --mount=type=cache,dst=/var/cache \
    --mount=type=cache,dst=/var/log \
    --mount=type=tmpfs,dst=/tmp \
    /ctx/build.sh

# Check the finished image
RUN bootc container lint
