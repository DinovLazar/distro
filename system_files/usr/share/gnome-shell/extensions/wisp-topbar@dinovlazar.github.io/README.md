# Wisp Top Bar

GNOME's top bar styled after Ubuntu's top bar (Phase 7, user request 5 Dec 2026). Top bar only; a left dock is a later step.

- Solid black and 32 px high everywhere, including the overview (stock GNOME turns it see-through there); Ubuntu's tighter button spacing.
- Inter in semibold, tabular digits so the clock does not jump. The text size is in pt, so it grows with Settings > Accessibility > Large Text like stock GNOME's bar.
- Round pill hover and pressed states. Keyboard focus is a ring round the pill in Wisp's accent-on-dark (#7D90FF), so a focused button looks different from a pressed one. On the clock the ring goes round the time, where GNOME draws the clock's pill.
- Tray icons come from Fedora's `gnome-shell-extension-appindicator` (the same extension Ubuntu ships), installed in `build_files/build.sh` and turned on in `zz0-wisp.gschema.override`.
- The right end of the bar is left free for Wisp's taskbar dots (Phase 2.03), which the spotlight extension places first in the bar's right box.

The whole look is in `stylesheet.css`. Turn it off in the Extensions app to get stock GNOME back.
