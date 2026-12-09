// Wisp Top Bar: the Ubuntu-style look of GNOME's top bar (D-7.04-1), the
// Wisp menu in its top-left corner (D-7.04-14) and the dock's look
// (dock.js, D-7.04-12).
// The look is in stylesheet.css, which GNOME loads while the extension is
// on and drops when it is turned off. The right end of the bar is kept free
// for Wisp's taskbar dots (Phase 2.03), which the spotlight extension puts
// first in the bar's right box.
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

import {DockLook} from './dock.js';
import {WispMenu} from './menu.js';

export default class WispTopBar extends Extension {
    // GNOME never calls disable() for an enable() that threw, so anything
    // built before the throw is taken down here (as in wisp-spotlight).
    enable() {
        try {
            this._menu = new WispMenu(this.dir.get_child('wisp-mark-on-dark.svg'));
            this._dock = new DockLook();
        } catch (e) {
            this.disable();
            throw e;
        }
    }

    disable() {
        this._dock?.destroy();
        this._dock = null;
        this._menu?.destroy();
        this._menu = null;
    }
}
