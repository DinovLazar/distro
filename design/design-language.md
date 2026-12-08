# Wisp design language

Version 0.1, 4 December 2026; contrast rules and dot shapes added 7 December 2026 (D-7.02-9, D-2.03-2); themes, terminal and Files added 8 December 2026 (D-7.04-7 to 9). The user chose this direction in two rounds of visual options. Anything marked **(open)** has not been decided yet and is also listed in `open-questions.md`.

## 1. In one sentence

Wisp should look **light, soft and friendly**: rounded shapes that float above the desktop on gentle shadows, a calm neutral palette, and one blue accent taken from the logo's cursor. It should feel easy for a beginner and still look polished to an AI builder.

## 2. Name

- **Wisp**: a small floating light that helps you find the way. It ties in with the glowing chat dots in the taskbar.
- The wordmark is set in lowercase: `wisp`. In ordinary sentences, write it as "Wisp".
- The AI agent is called **Will**, a fox made of light (D-7.02-8). "Will-o'-the-wisp" holds both names. See section 9.
- A web search on 4 Dec 2026 found no current OS or AI product using the name. The only earlier use was WISP-Dist, a router firmware from the early 2000s. No trademark search has been done.

## 3. Logo

The mark is the **Prompt**: a terminal chevron followed by a round cursor. It means "just type", which is how you use the Super bar. It is free-form, with no box or tile behind it.

| File | Use |
|---|---|
| `logo/wisp-mark.svg` | Master vector, for light backgrounds |
| `logo/wisp-mark-on-dark.svg` | Master vector, for dark backgrounds |
| `logo/wisp-mark-1024.png`, `-on-dark-1024.png` | Transparent PNGs |
| `logo/wisp-mark-512.png` … `-16.png` | Smaller sizes, for app icons and favicons |
| `logo/wisp-lockup-light.png`, `-on-dark.png` | Mark and wordmark together (PNG only for now) |
| `logo/variants/` | Four variants as SVG and 1024 px PNG: `wisp-mark-mono-black` (one colour, for print and stamps), `wisp-mark-mono-white` (one colour, for photos and dark backgrounds), `wisp-mark-blue` (all accent blue), `wisp-app-icon` (the mark on a dark rounded tile, for launchers and app grids), plus `wisp-logo-variants-preview.png` |
| `logo/animation/` | "Wink": a 3-second loop where the chevron closes to a dash and reopens. Files: `wisp-wink-light.gif`, `wisp-wink-dark.gif`, `wisp-wink-light.mp4`, `wisp-wink-dark.mp4`, `wisp-wink-transparent.webm` (512 px, 30 fps) and `wisp-wink.svg` (animated vector) |
| `ascii/` | Three ASCII versions, plus a preview PNG |

Rules:
- The chevron uses `ink` (`#15171E`) on light backgrounds and `#F1F2F6` on dark ones. The cursor is always `accent` (`#4F6BFF`).
- Keep clear space around the mark at least the size of the cursor dot.
- Don't put the mark in a box, rotate it, recolour the cursor or add effects. Inside an app-icon grid it can sit on a plain tile, but the mark itself never includes one.
- ASCII versions are in `design/ascii/`: `wisp-blocks` (block characters, closest to the logo), `wisp-braille` (Braille dots, the smoothest) and `wisp-classic` (plain keyboard characters, works in any terminal). Each comes as plain `.txt` and as `.fastfetch.txt`, which marks the chevron as colour 1 and the cursor as colour 2. `wisp-ascii-preview.png` shows all three. The round 2 ASCII drafts are not used.
- **(open)** The lockup's wordmark is still live text. An outlined SVG lockup is still to do.

## 4. Typography

UI font: **Inter**. Code and terminal font: **JetBrains Mono**. Both use the SIL Open Font License 1.1, so they can ship inside the image.

| Role | Size / weight | Example |
|---|---|---|
| Display | 34 px, 700, tracking −0.025em | "Good evening, Lazar." |
| Title | 18 px, 600 | Chat titles, card titles |
| Body | 15 px, 400, line height 1.55 | Chat text |
| Small | 13 px, 400 | Secondary lines, button labels |
| Caption | 12 px, uppercase, tracking +0.04em | Labels, timestamps |
| Code | JetBrains Mono 13–14 px | Terminal, code blocks, commands |

- The sizes are for GNOME's normal text size; Wisp's own parts grow with Settings > Accessibility > Large Text. The shell's parts (Super bar, dots, widget, allow/deny popup) set their sizes in pt, which follows the text size; px there would not. The Wisp apps follow GNOME's text size through WebKitGTK, and Ctrl+plus and Ctrl+minus zoom them (Ctrl+0 goes back to normal).

## 5. Colour (light theme)

| Token | Hex | Use |
|---|---|---|
| `ink` | `#15171E` | Logo, strongest text |
| `text` | `#111214` | Body text, primary buttons |
| `text-secondary` | `#5C5E66` | Secondary text, icons |
| `text-tertiary` | `#6B6E76` | The faintest text: times, captions, hints, placeholders, small headings (D-7.02-9) |
| `surface` | `#FFFFFF` | Windows, cards, the Super bar |
| `surface-sunken` | `#F2F1ED` | Composer field, secondary buttons |
| `canvas` | `#FAFAF8` | App backgrounds |
| `border` | `#E4E3DE` | Hairlines and dividers (decoration only, not the edge of a control) |
| `control-edge` | `#8B8D94` | The visible edge of a control: an off switch's track, a field, a radio ring (D-7.02-9) |
| `accent` | `#4F6BFF` | The logo cursor, highlights, icons, large text |
| `accent-strong` | `#3D55E6` | Blue fills with white text (Allow, blue buttons, badges), small blue text, focus rings, bars (D-7.02-9) |
| `accent-strong-hover` / `accent-strong-pressed` | `#3347C7` / `#2B3CB0` | The same blue fills under the pointer and while pressed |
| `success-text` | `#1B7A48` | Green status words (ready, installed) |
| `warning-text` | `#946000` | Amber status words (a restart is needed) |
| `danger-text` | `#A8361F` | Red words: error notes, problem tags. Red fills (a Delete button) keep `#C2412D` |
| `dot-white` / `dot-yellow` / `dot-green` / `dot-gray` / `dot-red` | `#FFFFFF` / `#F5B83D` / `#3CCB7F` / `#B9BAC0` / `#E5484D` | Taskbar chat dots |

- Primary buttons are near-black (`text`) with white text. Blue is kept for the brand and for focus, so it stays special.
- Contrast (D-7.02-9): small text and white text on a colour need 4.5:1, control and UI edges 3:1. `tests/test_wisp_contrast.py` checks the tokens.
  - `accent` is 4.3:1 against white, just under the 4.5:1 that small text needs. White text on a blue fill uses `accent-strong` (5.8:1), never `accent`.
  - Small text uses `text-secondary` or `text-tertiary` (5.1:1 on white, 4.5:1 on `surface-sunken`), never a lighter gray.
  - Green, amber and red words use the `-text` tokens. The dot colours are for dots, not for words.
  - Control and UI edges need 3:1: `control-edge` (3.3:1 on white). `border` is only for hairlines between areas.
  - Focus rings are 2 px `accent-strong`. In the apps it is an outline 2 px outside the control; in the shell, which has no outline, an inset ring.
  - In the apps, full-width list and menu rows (a chat menu's items) get the inset ring too, where an outside ring would be cut off by the list's edge.
  - On a dark surface (the black top bar, a dark toast) the ring is lighter: accent-on-dark `#7D90FF` on the top bar (7.3:1 on black), white on the apps' dark toasts.
- What each dot shows (D-2.03-2, which keeps the colours of D-2.03-1 and adds shapes):
  - **working** = a hollow white ring.
  - **ready** = a filled green dot.
  - **seen** = a hollow gray ring.
  - **needs you** = yellow. It blinks for about 5 s, then stays steady with a soft halo so it still stands out. The halo is decoration only (under 3:1): the state itself is the yellow fill and the dot's name in words. It does not blink at all with Reduced Motion on or GNOME's animations off.
  - **failed** = red, until seen.
  - The chat widget and the Wisp app's chat list keep plain dots (D-2.04-2) in the same colours, red included, with a thin darker ring so they show on white, and say the state in words to screen readers.
- Dark theme: Wisp Night, see 5a.

## 5a. Themes (D-7.04-7)

Wisp's own parts (the Wisp app, Wisp Store, the Super bar, the chat widget and Will's questions) come in four themes. Every colour key exists in each, and each passes the same contrast rules as Paper. The values are in `tokens/tokens.json`; never hand-edit the generated files (`tokens/build_tokens.py` writes them).

| Theme | Look | Canvas | Surface | Text | Accent |
|---|---|---|---|---|---|
| Wisp Paper | light, the look above | `#FAFAF8` | `#FFFFFF` | `#111214` | `#4F6BFF` |
| Wisp Night | dark, cool gray | `#0F1115` | `#171A21` | `#ECEEF3` | `#7D90FF` |
| Forest | light green | `#F3F5EF` | `#FFFFFF` | `#111214` | `#2F7D4F` |
| Dusk | dark plum, amber accent | `#17131E` | `#211B2B` | `#F2EDF7` | `#F0A070` |

- Picked in the Wisp app, Settings > Appearance. **Same as GNOME** is the default: Paper in GNOME's Light, Night in Dark.
- The taskbar dots keep their colours and shapes in every theme: they mean the same thing everywhere.
- With High Contrast on, the shell's parts use their high-contrast look and no theme.
- Dark themes use deeper shadows (the same depth reads weaker on dark) and keep the user's bubble as the strongest fill.

## 6. Shape and depth: "soft + depth"

| Element | Radius |
|---|---|
| Windows, chat-view | 20 px |
| Cards, widgets | 18 px |
| Text fields, the Super bar, the composer | 16 px |
| Small controls (icon buttons) | 10 px |
| Buttons, chips | Pill (fully round) |

- **Raised** shadow (cards, the Super bar): `0 1px 2px rgba(17,18,20,.06), 0 12px 32px rgba(17,18,20,.10)`.
- **Window** shadow: `0 24px 60px rgba(17,18,20,.22)`.
- No borders on raised surfaces; the shadow separates them. Hairline borders (`border`) only divide areas inside one surface.
- Spacing steps: 4, 8, 12, 16, 20, 24, 32, 48 px.

## 7. App style: "light and soft"

This is chat-view, option A from round 2:
- A white window with 20 px corners and the window shadow. A 52 px header holds the harness button top-left, a soft 32 px square with 10 px corners, and the chat title in the centre.
- The user's messages are dark bubbles (`text` background, white text) with corners of 18 / 18 / 6 / 18 px. The agent's replies are plain text with no bubble.
- Action buttons are pills: the primary one is dark, the secondary one is `surface-sunken`.
- The composer is a `surface-sunken` field with 16 px corners, an attach "+" on the left and a microphone on the right.
- The same look carries over to the Super bar, the dots widget, extended-view, the app store and onboarding.

## 7a. Motion

Wisp moves softly and quickly, like GNOME and Ubuntu: things ease out of the way rather than pop (D-7.04-6).

| What | Time | Curve |
|---|---|---|
| Menus, popovers, the toast | 140 ms | ease-out (cubic) |
| Pages inside a panel, a list row opening, the next allow/deny question | 180 ms | ease-out (cubic) |
| Spotlight bar opening / closing | 180 ms / 120 ms | ease-out / ease-in |
| Extended-view: panels slide in and the window grows | 220 ms | ease-out (cubic) |
| A new message rising into the chat | 240 ms | ease-out (cubic) |
| A taskbar dot changing colour / leaving | 300 ms / 200 ms | crossfade / ease-in |
| The needs-you dot blinking (D-2.03-2) | about 5 s, then steady with a ring | a short fade and a long hold, one timer for every dot |
| Windows opening and closing (Burn My Windows, Glide) | 250 ms | the effect's own (D-7.04-4) |
| A window minimising (magic lamp) | 400 ms | the effect's own (D-7.04-3) |

Rules:
- Things arrive a little slower than they leave.
- Move a short way (6 to 24 px) and fade; scale only from 0.96 up. Nothing bounces except a new taskbar dot landing.
- When GNOME's animations are off (no graphics acceleration, or `enable-animations` off), Wisp's parts appear at once. The needs-you dot's blink runs on its own timer and stops after about 5 s; with Reduced Motion on (GNOME 51's switch in Settings > Accessibility > Seeing, the "Reduce Animation" of D-2.03-2) or animations off it does not blink at all, and the red recording dot stays steady too (D-2.03-2).
- The app follows `prefers-reduced-motion` everywhere: a global rule in `apps/wisp-chat/src/app.css` stops CSS animations and transitions, and `apps/wisp-chat/src/lib/motion.ts` makes Svelte's transitions appear at once.

## 8. Wallpapers

The first four Wisp wallpapers (4 Dec, D-7.03-1) are in `wallpapers/`: Silk, Low-poly fox, Night valley and Fox and moon. All are 3840 x 2160, dark, in the Wisp blues, and each carries the cursor dot as a glowing "wisp". A second set followed the same day (D-7.03-2): a natural green set (Green valley, Hills in six colourways like Fedora's, Ferns, Floating isle) and two logo wallpapers in light and dark (Ripple, Glass). Ripple and Glass show the Prompt mark in 3D and as frosted glass: a deliberate, approved exception to the "no effects" rule, for wallpapers only. Two hand-drawn storybook scenes (Stream, Waterfall) close the set (D-7.03-3). All of them ship in the image and show in Settings > Appearance; the default from boot is **Glass**, light or dark with the system style (D-7.03-8). The round 2 drafts (Orbit night, Ember dusk and the rest) are not part of the brand.

## 8a. Icons

The default icon theme is **Yaru**, Ubuntu's icon theme (D-7.03-6). Wisp's own two themes ship as options (D-7.03-4, D-7.03-5); files, the full icon list and how to regenerate them are in `icons/README.md`:
- **Wisp Flat**: flat colours, no gradients, each icon shaped like its object (folder, page, gear), with small details in a round badge.
- **Wisp Facet**: the same icons in low-poly facets, lit from the top left like Will.
- Wisp colours throughout: Wisp blue for files and folders, the accent blue (`#4F6BFF`) as the terminal's underscore and the settings gear's centre. The Wisp app's icon is Will's head, the flat "Mask" drawing (`character/icon/will-icon.svg`), in every theme (D-7.03-7, D-7.02-10).
- Anything the Wisp themes do not draw, including every symbolic icon, falls back to Adwaita. Switching themes in Settings waits for Wisp's settings app.

## 9. Character: Will

Will is the Wisp fox, and Will is the AI agent (D-7.02-7, D-7.02-8). The blue cursor dot is Will's light, and each taskbar dot is a spark from Will's tail. Will is drawn low-poly in Wisp blues with a pale muzzle and chest and a glowing tail tip that breaks into triangles of light, and has three animated moods: idle, working and sleeping. The story, personality, voice, look rules, files and the proposals for where Will appears are in `character/README.md`.

## 9a. Onboarding

Mockups v1 (D-7.06-1) are in `onboarding/`, with a README listing each screen. Part 1 uses a full-screen canvas with a step bar; Part 2 is chat-view on the desktop with Will.

## 9b. Boot and login

- **Boot screen** (D-7.05-1): black, the Wisp mark in the middle at 128 px, its blue dot fading between full and 18% every 1.6 s. No text and no PC maker's logo. Frames: `design/boot/src/plymouth-frames.py`, preview `design/boot/preview.png`.
- **Login screen** (D-7.05-2): the wallpaper of whoever logged in last, blurred and darkened until white text keeps at least 4.6:1, with the `wisp` lockup (on dark) at the bottom. High Contrast keeps GNOME's plain background.
- **Name** (D-7.05-3): the PC calls itself "Wisp 45", the number being Fedora's release.
- **Installer** (D-7.05-4): Fedora's installer screens with the Wisp mark (128 px, the on-dark one in dark mode) beside "Wisp 45 installation", buttons and links in `accent-strong` (`accent-on-dark` in dark mode), Inter, the Wisp boot screen while it starts, and "Install Wisp 45" in the boot menu. Files: `installer/files/usr/share/cockpit/branding/fedora-wisp/`.

## 9c. Terminal and Files

- **Terminal** (D-7.04-8): Ptyxis with the Wisp palette (Paper's colours in Light, Night's in Dark, the cursor in Wisp blue) and JetBrains Mono 11. A second profile, **Wisp Night glass**, is Night at 85% opacity. The prompt is the folder in gray, the git branch, then a bold `›` that turns red after a failed command: the Prompt mark in text.
- **Files and GNOME's apps** (D-7.04-9): Paper's colours in Light and Night's in Dark, the accent Wisp blue. Soft shapes: rows 10 px, entries 10 px, popovers 16 px. In Files the window is the sidebar's colour and the file view sits on it as a raised card with 18 px corners, the path bar is a pill, grid tiles 14 px. File: `system_files/usr/share/wisp/gtk-4.0/wisp.css` (generated).

## 10. Not decided yet

An outlined wordmark, where Will appears in the UI, and the dock (Q30).

## 11. Where this came from

- Round 1 options: https://claude.ai/artifact/L9qfJcTFemP97bTacXDgHt
- Round 2 options: https://claude.ai/artifact/6ttwXGUEFdKhps6TSSEJyr
- Character options (Will): https://claude.ai/artifact/NNQfbh5UmemauGwyVRFzdq
- User's picks (4 Dec 2026): name Wisp, logo Prompt, ASCII skipped at first, then three ASCII versions drawn by Claude and approved by the user, font pair A (Inter + JetBrains Mono), style A (soft + depth), wallpapers postponed, app style A (light and soft).
