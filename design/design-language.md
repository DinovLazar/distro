# Wisp design language

Version 0.1, 4 December 2026. The user chose this direction in two rounds of visual options. Anything marked **(open)** has not been decided yet and is also listed in `open-questions.md`.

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

## 5. Colour (light theme)

| Token | Hex | Use |
|---|---|---|
| `ink` | `#15171E` | Logo, strongest text |
| `text` | `#111214` | Body text, primary buttons |
| `text-secondary` | `#5C5E66` | Secondary text, icons |
| `surface` | `#FFFFFF` | Windows, cards, the Super bar |
| `surface-sunken` | `#F2F1ED` | Composer field, secondary buttons |
| `canvas` | `#FAFAF8` | App backgrounds |
| `border` | `#E4E3DE` | Hairlines and dividers |
| `accent` | `#4F6BFF` | The logo cursor, focus rings, highlights |
| `dot-white` / `dot-yellow` / `dot-green` / `dot-gray` | `#FFFFFF` / `#F5B83D` / `#3CCB7F` / `#B9BAC0` | Taskbar chat dots |

- Primary buttons are near-black (`text`) with white text. Blue is kept for the brand and for focus, so it stays special.
- `accent` is about 4.4:1 against white, just under the 4.5:1 that small text needs. Use it for icons, rings and large text. For small blue text, darken it (for example to `#3D55E6`).
- What each dot colour means (D-2.03-1): **white** = Will is working, **yellow, blinking** = Will needs you, **green** = an answer is ready, **gray** = seen.
- **(open)** Dark theme. Only the light, soft look has been chosen so far.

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
| Windows opening and closing (Burn My Windows, Glide) | 250 ms | the effect's own (D-7.04-4) |
| A window minimising (magic lamp) | 400 ms | the effect's own (D-7.04-3) |

Rules:
- Things arrive a little slower than they leave.
- Move a short way (6 to 24 px) and fade; scale only from 0.96 up. Nothing bounces except a new taskbar dot landing.
- When GNOME's animations are off ("Reduce animation", or a computer without graphics acceleration), Wisp's parts appear at once. The app follows `prefers-reduced-motion` through `apps/wisp-chat/src/lib/motion.ts`.

## 8. Wallpapers

The first four Wisp wallpapers (4 Dec, D-7.03-1) are in `wallpapers/`: Silk, Low-poly fox, Night valley and Fox and moon. All are 3840 x 2160, dark, in the Wisp blues, and each carries the cursor dot as a glowing "wisp". A second set followed the same day (D-7.03-2): a natural green set (Green valley, Hills in six colourways like Fedora's, Ferns, Floating isle) and two logo wallpapers in light and dark (Ripple, Glass). Ripple and Glass show the Prompt mark in 3D and as frosted glass: a deliberate, approved exception to the "no effects" rule, for wallpapers only. Two hand-drawn storybook scenes (Stream, Waterfall) close the set (D-7.03-3). All of them ship in the image and show in Settings > Appearance; the default from boot is **Glass**, light or dark with the system style (D-7.03-8). The round 2 drafts (Orbit night, Ember dusk and the rest) are not part of the brand.

## 8a. Icons

The default icon theme is **Yaru**, Ubuntu's icon theme (D-7.03-6). Wisp's own two themes ship as options (D-7.03-4, D-7.03-5); files, the full icon list and how to regenerate them are in `icons/README.md`:
- **Wisp Flat**: flat colours, no gradients, each icon shaped like its object (folder, page, gear), with small details in a round badge.
- **Wisp Facet**: the same icons in low-poly facets, lit from the top left like Will.
- Wisp colours throughout: Wisp blue for files and folders, the accent blue (`#4F6BFF`) as the terminal's underscore and the settings gear's centre. The Wisp app's icon is Will's head with the blue dot, in every theme (D-7.03-7).
- Anything the Wisp themes do not draw, including every symbolic icon, falls back to Adwaita. Switching themes in Settings waits for Wisp's settings app.

## 9. Character: Will

Will is the Wisp fox, and Will is the AI agent (D-7.02-7, D-7.02-8). The blue cursor dot is Will's light, and each taskbar dot is a spark from Will's tail. Will is drawn low-poly in Wisp blues with a pale muzzle and chest and a glowing tail tip that breaks into triangles of light, and has three animated moods: idle, working and sleeping. The story, personality, voice, look rules, files and the proposals for where Will appears are in `character/README.md`.

## 9a. Onboarding

Mockups v1 (D-7.06-1) are in `onboarding/`, with a README listing each screen. Part 1 uses a full-screen canvas with a step bar; Part 2 is chat-view on the desktop with Will.

## 10. Not decided yet

Dark theme, the meaning of each dot colour, terminal and file manager themes, boot splash and installer look, an outlined wordmark, and where Will appears in the UI.

## 11. Where this came from

- Round 1 options: https://claude.ai/artifact/L9qfJcTFemP97bTacXDgHt
- Round 2 options: https://claude.ai/artifact/6ttwXGUEFdKhps6TSSEJyr
- Character options (Will): https://claude.ai/artifact/NNQfbh5UmemauGwyVRFzdq
- User's picks (4 Dec 2026): name Wisp, logo Prompt, ASCII skipped at first, then three ASCII versions drawn by Claude and approved by the user, font pair A (Inter + JetBrains Mono), style A (soft + depth), wallpapers postponed, app style A (light and soft).
