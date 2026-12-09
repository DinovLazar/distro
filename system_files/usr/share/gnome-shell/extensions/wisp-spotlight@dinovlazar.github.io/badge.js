// Will's badge on the Wisp icon in the dock (D-7.04-11, "X3"): a red number
// while Will waits for an answer, one for each chat whose dot is yellow.
//
// The dock (Dash to Dock) shows counts that apps send as a Unity launcher
// entry: a D-Bus signal com.canonical.Unity.LauncherEntry.Update naming the
// app's .desktop file. GNOME Shell sends it here for the Wisp app, so it is
// right whether or not the Wisp app is open. It is sent again when the dock
// (re)starts, because the dock only knows what it heard.

import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const APP_URI = 'application://io.github.dinovlazar.Wisp.desktop';
const OBJECT_PATH = '/io/github/dinovlazar/Wisp/LauncherEntry';
const DOCK_UUID = 'dash-to-dock@micxgx.gmail.com';
const ENABLED = 1; // ExtensionState.ENABLED (ACTIVE in newer GNOME), same number

export class WillBadge {
    constructor() {
        this._count = 0;
        this._stateId = Main.extensionManager.connect('extension-state-changed', (_m, ext) => {
            if (ext?.uuid === DOCK_UUID && ext.state === ENABLED)
                this._send();
        });
    }

    set count(value) {
        if (this._count === value)
            return;
        this._count = value;
        this._send();
    }

    _send() {
        const props = {
            'count': new GLib.Variant('x', this._count),
            'count-visible': new GLib.Variant('b', this._count > 0),
        };
        try {
            Gio.DBus.session.emit_signal(null, OBJECT_PATH, 'com.canonical.Unity.LauncherEntry',
                'Update', new GLib.Variant('(sa{sv})', [APP_URI, props]));
        } catch (e) {
            console.debug(`Wisp: dock badge: ${e.message}`);
        }
    }

    destroy() {
        if (this._stateId)
            Main.extensionManager.disconnect(this._stateId);
        this._stateId = 0;
        this.count = 0;
    }
}
