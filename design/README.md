# design/

Brand assets and the design language for Wisp.

- `design-language.md`: the rules. Read it before building any UI, theme or artwork.
- `logo/`: the Prompt mark (SVG masters, PNGs from 1024 px down to 16 px) and the lockup of mark and wordmark.
- `ascii/`: three ASCII versions of the mark (blocks, braille, classic), fastfetch-ready copies, and a preview PNG.
- `character/`: Will, the Wisp fox and AI agent: story, rules, PNGs, animated loops and the generator.
- `onboarding/`: v1 mockups of the two-part first-run onboarding (12 PNGs, README, and the HTML source).
- `wallpapers/`: the Wisp wallpapers (3840 x 2160 PNG) and the code that renders them. These PNGs go into the OS image (D-7.03-8).
- `tokens/tokens.json` and `tokens/tokens.css`: colours, fonts, radii, shadows and spacing, all in one place.

Apart from the wallpapers, nothing in this folder goes into the OS image directly; the image uses copies (icons, Will's icon) or rebuilds pieces from it.
