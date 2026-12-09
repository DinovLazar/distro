// The dock's look (D-7.04-12): in Dark style the dock is Wisp's dark
// glass (a solid, slightly see-through dark panel, the "standard" look);
// in Light style it is frosted, blurred by Blur my Shell. Both shapes are
// in stylesheet.css; this file adds the `wisp-dock-dark` class in Dark
// style and turns Blur my Shell's dock blur on in Light, off in Dark.
//
// The blur switching follows `dock-follows-style` in
// org.gnome.shell.extensions.wisp-spotlight (on by default). Someone who
// sets Blur my Shell's dock blur by hand turns it off so their choice stays.

import Gio from 'gi://Gio';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const WISP_SCHEMA = 'org.gnome.shell.extensions.wisp-spotlight';
const FOLLOW_KEY = 'dock-follows-style';
const BMS_DOCK_SCHEMA = 'org.gnome.shell.extensions.blur-my-shell.dash-to-dock';
const DARK_CLASS = 'wisp-dock-dark';

function settingsFor(id, key) {
    const schema = Gio.SettingsSchemaSource.get_default()?.lookup(id, true);
    if (!schema || (key && !schema.has_key(key)))
        return null;
    return new Gio.Settings({settings_schema: schema});
}

export class DockLook {
    constructor() {
        this._iface = new Gio.Settings({schema_id: 'org.gnome.desktop.interface'});
        this._wisp = settingsFor(WISP_SCHEMA, FOLLOW_KEY);
        this._bms = settingsFor(BMS_DOCK_SCHEMA, 'blur');
        this._ids = [[this._iface, this._iface.connect('changed::color-scheme', () => this._sync())]];
        if (this._wisp)
            this._ids.push([this._wisp, this._wisp.connect(`changed::${FOLLOW_KEY}`, () => this._sync())]);
        this._sync();
    }

    get _dark() {
        return this._iface.get_string('color-scheme') === 'prefer-dark';
    }

    _sync() {
        const group = Main.layoutManager.uiGroup;
        if (this._dark)
            group.add_style_class_name(DARK_CLASS);
        else
            group.remove_style_class_name(DARK_CLASS);

        if (!this._bms || !(this._wisp?.get_boolean(FOLLOW_KEY) ?? false))
            return;
        // Light: Wisp's default (blur on), so the user's own value is
        // dropped rather than written. Dark: blur off.
        if (this._dark) {
            if (this._bms.get_boolean('blur'))
                this._bms.set_boolean('blur', false);
        } else {
            this._bms.reset('blur');
        }
    }

    destroy() {
        for (const [obj, id] of this._ids ?? [])
            obj.disconnect(id);
        this._ids = [];
        Main.layoutManager.uiGroup.remove_style_class_name(DARK_CLASS);
    }
}
