# Wisp Store (`wisp-store`)

Phase 5.02: the app store made for use with the agent (product-spec.md,
Part 4; designed in Phase 5.01, D-5.01-1 to 8). Tauri 2 (Rust) with a
Svelte 5 + TypeScript window, the same look as the Wisp app (D-5.01-2).
Launcher: **Wisp Store** (`io.github.dinovlazar.WispStore.desktop`), command
`wisp-store`. In the Wisp image (D-5.02-4) and, since Phase 5.03, the default
store there, with GNOME Software still in the app grid (D-5.03-1). It also
runs on other distros, with less to offer
where there is no Will.

## What it does

- **Sidebar** (D-5.02-1): search, Home, Apps, Skills, Add-ons, Installed and
  Updates (with a count). Pages open on the right with a back button (Esc or
  Alt+Left); Ctrl+F or `/` jumps to search.
- **Home** (D-5.02-2): Flathub's Popular, Trending and New lists, then the ten
  Flathub categories. Nobody hand-picks apps.
- **Apps** from Flathub (its public API) and from the distro's own packages
  (its AppStream catalog), **open-source only** (D-5.01-3): Flathub by its
  `is_free_license` mark, distro apps by the AppStream `project_license`
  checked against a list of open-source SPDX licences. **Flathub first**
  (D-5.01-4): a distro app shows only when Flathub doesn't have it, marked
  with the distro's name.
- **Installing**: Flathub apps with the `flatpak` command (the system install
  if Flathub is set up there, else the user's), with a progress bar. Distro
  apps through PackageKit's D-Bus service; on image-based Fedora (Wisp,
  Silverblue) through rpm-ostree's D-Bus service as layered packages, ready
  after a restart (the page says so first, and Installed says "Restart to
  finish").
- **Send to agent** (D-5.01-5): on Wisp it calls the Shell extension's
  `Ask(prompt)` D-Bus method, which starts a new chat with Will in the
  background with its own taskbar dot. Elsewhere it copies the prompt
  ("install and download GIMP") to the clipboard. The shell answers `Ask`
  only from `/usr/bin/wisp-store` (EXT-V01): a development build is refused
  and copies the prompt instead, unless GNOME Shell has
  `WISP_LINK_CALLERS=<full path to its binary>` in its environment and is in
  unsafe mode (Looking Glass, `global.context.unsafe_mode = true`).
- **Skills** (D-5.01-7): from the Hermes skills index (official, trusted
  makers, community), with each skill's `SKILL.md` on its page. With Hermes
  installed, Download runs `hermes skills install`, which scans it first: a
  "caution" result asks ("Add anyway"), a "dangerous" one is refused. Without
  Hermes, Download saves the skill's folder where you pick, for official and
  trusted skills only (D-5.02-5).
- **Add-ons** (D-5.01-8): desktop add-ons from extensions.gnome.org for the
  running GNOME Shell version, installed through GNOME Shell's own
  `org.gnome.Shell.Extensions` service (GNOME shows its own prompt); Will's
  plugins from Hermes's plugin catalog (`hermes plugins search`), only on
  Wisp.
- **Icons** (D-5.02-7): each app shows the icon the desktop's icon theme draws
  for it (Yaru on Wisp, read from `org.gnome.desktop.interface icon-theme`),
  so it matches the app grid; apps the theme doesn't draw keep their own.
- **Installed and Updates** (D-5.02-3): apps from both sources, Will's skills,
  desktop add-ons and Will's plugins, with Remove, Update and Update all.
  Wisp's own image updates by itself; the page just says so. Desktop add-ons
  update when you log in, so they are listed apart.

- **Links and install files** (Phase 5.03, D-5.03-2): `wisp-store
  appstream://org.gimp.GIMP`, `wisp-store flatpak+https://…` and `wisp-store
  file.flatpakref` open the app's page (Flathub first, then the distro's).
  Anything the store doesn't offer (not open source, another Flatpak source,
  not found) gets a short page saying why, with "Open in GNOME Software" when
  that is installed. One window only: a second run hands its links to it.
- **Keyboard and screen readers** (A11Y-14, A11Y-15): installs, removals and
  updates are read out when they start, about halfway and when they end,
  never every percent; focus stays on the row or the progress bar while a
  button is busy. Error messages stay until you dismiss them; plain ones go
  after about 4 s. **Ctrl+plus** and **Ctrl+minus** zoom the window,
  **Ctrl+0** goes back to normal.

## Files

- `src/App.svelte` — the window, sidebar and page stack.
- `src/components/` — one file per page (`HomePage`, `AppsPage`,
  `CategoryPage`, `SkillsPage`, `AddonsPage`, `SearchPage`, `AppPage`,
  `SkillPage`, `AddonPage`, `InstalledPage`, `UpdatesPage`) and the parts they
  share (`CardTile`, `Section`, `Actions`, `DetailHeader`, `Info`, `Shots`,
  `Description`, `ItemIcon`, `Icon`).
- `src/lib/api.ts` — every Rust command and its types; `jobs.svelte.ts` —
  installs in progress and the toast; `motion.ts` — copied from the Wisp app.
- `src-tauri/src/` — `platform.rs` (what this computer has), `apps.rs`,
  `flathub.rs`, `flatpak.rs`, `appstream.rs`, `packagekit.rs`,
  `rpmostree.rs`, `skills.rs`, `addons.rs`, `library.rs` (Installed and
  Updates), `agent.rs` (Send to agent), `links.rs` (store links and `.flatpakref`
  files, Phase 5.03), `hermes.rs`, plus small helpers.
- `src-tauri/test-fixtures/` — saved Flathub, AppStream and skills data for
  the unit tests.

## Build and run

```sh
npm ci
npm run check            # svelte-check
npm run tauri dev        # a window against the real computer
npx tauri build --no-bundle   # what the image build runs
cd src-tauri && cargo test    # parsers and rules, no network needed
```

Fedora needs `webkit2gtk4.1-devel gtk3-devel libsoup3-devel librsvg2-devel`
(the Containerfile stage installs them).

For testing, these environment variables point the store elsewhere:
`WISP_STORE_FLATHUB_API`, `WISP_STORE_EGO` (extensions.gnome.org; debug
builds only, `cargo test` and `tauri dev`),
`WISP_STORE_SKILLS_INDEX`, `WISP_STORE_APPSTREAM_DIR`, and
`WISP_STORE_ON_WISP=1` (act as on Wisp where `/usr/share/wisp` is missing),
`WISP_STORE_ICON_THEME` and `WISP_STORE_ICON_DIR` (which icon theme to use).

## Open ends

- Not tried against the real Flathub, extensions.gnome.org or skills index
  yet: all three are blocked from the cloud where it was built. The parsers
  are tested on saved answers; the first real run is the VM test.
- PackageKit 2.0 (in development) renames its D-Bus interface; the store
  speaks 1.x. Matters for other distros later (Q31).
- How the store reaches other distros (Flathub package or .rpm/.deb) is Q31.
- The icon is a first draft (`design/icons/src/theme.js`).
