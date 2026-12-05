// Wisp Top Bar: the Ubuntu-style look of GNOME's top bar.
// All of the look is in stylesheet.css, which GNOME loads while the extension
// is on and drops when it is turned off. Nothing to do here in code.
// The right end of the bar is kept free for Wisp's taskbar dots (Phase 2.03),
// which the spotlight extension puts first in the bar's right box.
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

export default class WispTopBar extends Extension {
    enable() {}
    disable() {}
}
