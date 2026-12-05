# Wisp Top Bar

GNOME's top bar styled after Ubuntu's top bar (Phase 7, user request 5 Dec 2026). Top bar only; a left dock is a later step.

- Solid black and 32 px high everywhere, including the overview (stock GNOME turns it see-through there); Ubuntu's tighter button spacing.
- Inter in semibold, tabular digits so the clock does not jump.
- Round pill hover and pressed states; keyboard focus ring in Wisp blue (#4F6BFF).
- Tray icons come from Fedora's `gnome-shell-extension-appindicator` (the same extension Ubuntu ships), installed in `build_files/build.sh` and turned on in `zz0-wisp.gschema.override`.
- The right end of the bar is left free for Wisp's taskbar dots (Phase 2.03), which the spotlight extension places first in the bar's right box.

The whole look is in `stylesheet.css`. Turn it off in the Extensions app to get stock GNOME back.
