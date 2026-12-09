# Wisp Top Bar

GNOME's top bar styled after Ubuntu's top bar (Phase 7, user request 5 Dec 2026), the Wisp menu, and the dock's look (9 Dec 2026).

- Solid black and 32 px high everywhere, including the overview (stock GNOME turns it see-through there); Ubuntu's tighter button spacing.
- Inter in semibold, tabular digits so the clock does not jump. The text size is in pt, so it grows with Settings > Accessibility > Large Text like stock GNOME's bar.
- Round pill hover and pressed states. Keyboard focus is a ring round the pill in Wisp's accent-on-dark (#7D90FF), so a focused button looks different from a pressed one. On the clock the ring goes round the time, where GNOME draws the clock's pill.
- Tray icons come from Fedora's `gnome-shell-extension-appindicator` (the same extension Ubuntu ships), installed in `build_files/build.sh` and turned on in `zz0-wisp.gschema.override`.
- The right end of the bar is left free for Wisp's taskbar dots (Phase 2.03), which the spotlight extension places first in the bar's right box.

- The Wisp menu (D-7.04-14, `menu.js`): the Wisp mark first in the bar opens About This PC, Settings, Wisp Store, Terminal, Lock, Restart and Shut Down. Lock, Restart and Shut Down are GNOME's own actions, with GNOME's own dialogs.
- The dock's look (D-7.04-12, `dock.js`): the dock itself is Dash to Dock, floating at the bottom (D-7.04-10, D-7.04-11, settings in `zz0-wisp.gschema.override`). This extension gives it round ends and a gap under it; in Light style a frosted tint over Blur my Shell's blur, in Dark style Wisp's darker glass with no blur. `dock.js` turns Blur my Shell's dock blur on and off with the style while `dock-follows-style` (org.gnome.shell.extensions.wisp-spotlight) is on; turn that off to set the blur by hand.

The look is in `stylesheet.css`. Turn it off in the Extensions app to get stock GNOME's bar and Dash to Dock's own look back.
