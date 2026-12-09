// Stay awake while Will works (D-7.04-13). The user picked Caffeine, but
// "only while a session is actively running, and off when idle": so while
// any chat's dot is working, Wisp asks GNOME's session manager not to go
// idle (screen off, lock) or suspend, and lets go as soon as no chat is
// working. Caffeine's own coffee cup stays the user's switch for keeping
// the PC awake by hand, for as long as they like.
//
// The hold belongs to GNOME Shell's own bus connection, so it ends by itself
// if the shell stops. `keep-awake-while-working` in
// org.gnome.shell.extensions.wisp-spotlight turns this off.

import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

const SCHEMA_ID = 'org.gnome.shell.extensions.wisp-spotlight';
const KEY = 'keep-awake-while-working';
// GsmInhibitorFlag: 4 = suspend, 8 = idle (the session going idle)
const INHIBIT = 4 | 8;
const APP_ID = 'io.github.dinovlazar.Wisp';
const REASON = 'Will is working';

function sessionManager(method, args, replyType) {
    return Gio.DBus.session.call(
        'org.gnome.SessionManager', '/org/gnome/SessionManager', 'org.gnome.SessionManager',
        method, args, replyType ? new GLib.VariantType(replyType) : null,
        Gio.DBusCallFlags.NONE, 5000, null);
}

export class KeepAwake {
    constructor() {
        const schema = Gio.SettingsSchemaSource.get_default()?.lookup(SCHEMA_ID, true);
        if (schema?.has_key(KEY)) {
            this._settings = new Gio.Settings({settings_schema: schema});
            this._settingsId = this._settings.connect(`changed::${KEY}`, () => this._sync());
        }
        this._busy = false;
        this._cookie = 0;   // the session manager's id for our hold, 0 when none
        this._asking = false;
        this._destroyed = false;
    }

    // True while at least one of Will's chats is working.
    set busy(value) {
        if (this._busy === value)
            return;
        this._busy = value;
        this._sync();
    }

    get _wanted() {
        return this._busy && !this._destroyed && (this._settings?.get_boolean(KEY) ?? true);
    }

    _sync() {
        if (this._asking)
            return; // _hold() looks again when its answer comes
        if (this._wanted && !this._cookie)
            this._hold().catch(e => console.warn(`Wisp: can't keep the PC awake while Will works: ${e.message}`));
        else if (!this._wanted && this._cookie)
            this._release();
    }

    async _hold() {
        this._asking = true;
        try {
            const reply = await sessionManager('Inhibit',
                new GLib.Variant('(susu)', [APP_ID, 0, REASON, INHIBIT]), '(u)');
            this._cookie = reply.deepUnpack()[0];
        } finally {
            this._asking = false;
        }
        this._sync(); // Will may have finished, or this turned off, meanwhile
    }

    _release() {
        const cookie = this._cookie;
        this._cookie = 0;
        sessionManager('Uninhibit', new GLib.Variant('(u)', [cookie]), null)
            .catch(e => console.debug(`Wisp: letting the PC sleep again: ${e.message}`));
    }

    destroy() {
        this._destroyed = true;
        if (this._settingsId)
            this._settings.disconnect(this._settingsId);
        this._settingsId = 0;
        this._settings = null;
        if (this._cookie)
            this._release();
        // A hold still being asked for is let go by _hold() -> _sync().
    }
}
