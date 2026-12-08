# Wisp icons

Wisp's own two icon themes (D-7.03-4, D-7.03-5). Both ship in the image as **options**; the default icon theme is **Yaru**, Ubuntu's icon theme, from Fedora's `yaru-icon-theme` package (D-7.03-6).

- **Wisp Flat** (`Wisp-Flat`). Flat colours with no gradients. Each icon takes the shape of its object (a folder, a page, a gear), and small details sit in a round badge. Inspired by a flat, colourful icon pack the user shared.
- **Wisp Facet** (`Wisp-Facet`). The same icons cut into low-poly facets lit from the top left, drawn the way Will is (`../character/`).

The themes themselves live in `system_files/usr/share/icons/Wisp-Flat/` and `Wisp-Facet/` and ship in the image. GNOME uses Yaru by default (`system_files/usr/share/glib-2.0/schemas/zz0-wisp.gschema.override`). The Wisp app's icon, Will's head, is also copied to `system_files/usr/share/icons/hicolor/scalable/apps/`, so it shows in Yaru too (D-7.03-7).

## What is drawn

86 icons per theme, plus about 160 alternative names (symlinks) so that RPM, Flatpak and older names all find them. Everything else falls back to Adwaita and hicolor (`Inherits=Adwaita,hicolor`), including all symbolic (one-colour) icons.

- **GNOME apps:** Files, Terminal (Ptyxis, Console), Firefox, Web, Settings, Text Editor (and gedit), Software, Calculator, Calendar, Clocks, Weather, Maps, Contacts, Camera, Image Viewer, Document Viewer, Disks, System Monitor, Logs, Characters, Fonts, Connections, Help, Extensions, Disk Usage, Document Scanner, Videos, Music, Boxes, Archive Manager, Tour.
- **Wisp:** the harness app, `io.github.dinovlazar.Wisp` (Will's head, the "Mask" icon from `../character/icon/will-icon.svg`, D-7.02-10).
- **Popular apps:** Chromium, Chrome, Vim / Neovim, GIMP, VLC, LibreOffice (Writer, Calc, Impress, Start Center), Thunderbird (also Geary and Evolution), Inkscape, Blender, OBS Studio, Steam, Discord, Spotify, Telegram, VS Code (also VSCodium), Claude, ChatGPT, Krita, Audacity, Kdenlive, Transmission (also qBittorrent), Signal.
- **Places:** folder, Documents, Downloads, Music, Pictures, Videos, Templates, Public, remote folder, Home, Desktop, trash (empty and full).
- **Devices:** hard disk, USB stick, computer.
- **File types:** text, script, HTML, program, image, audio, video, archive, PDF, document, spreadsheet, presentation, font.

The icons for other projects' apps are Wisp's own drawings in each app's colours, as icon themes usually do; they do not copy the projects' logos, which stay their owners' trademarks.

`wisp-flat-sheet.png` and `wisp-facet-sheet.png` show every icon. `flat/preview.png` and `facet/preview.png` are the first five-icon previews, and `options-v1-overview.png` shows the three styles the user was offered (B Glossy tile was not chosen).

## Switching

GNOME's own Settings app has no icon-theme picker, so the switch between Yaru, Flat and Facet is planned for Wisp's settings (Part 4). Until then:

```
gsettings set org.gnome.desktop.interface icon-theme 'Wisp-Flat'   # or 'Wisp-Facet', or 'Yaru' (the default)
```

## Changing or adding icons

All icons are generated. `src/icons.js` holds the five hand-drawn preview icons (and style B), `src/theme.js` everything else: each icon is drawn once with a painter, and the Flat and Facet painters turn the same shapes into flat or faceted fills. `theme.js` also lists the folders (contexts) and the alternative names. After a change, run from the repo root:

```
node design/icons/src/build-theme.js system_files/usr/share/icons design/icons
```

This rewrites both themes and the two sheets (the sheets need Node with Playwright and the Inter font). `src/render.js` draws the original three-style previews.
