// Automatic dark mode (Phase 7.06, D-7.06-4): with the setup's "Automatic"
// Look (`auto-dark` in org.gnome.shell.extensions.wisp-spotlight), GNOME's
// style is dark from sunset to sunrise, as GNOME's Night Light knows them,
// else in Night Light's own hours, else 20:00 to 6:00. Every Wisp part
// follows GNOME's style.
//
// It switches only when the hours turn, so a choice made in between stays
// until the next turn. Picking Light or Dark in GNOME's Settings turns
// automatic off, as the person has picked one for good.

import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

import {darkHours, schemeFor} from './darkhours.js';

const SCHEMA_ID = 'org.gnome.shell.extensions.wisp-spotlight';
const KEY = 'auto-dark';
const COLOR_SCHEMA = 'org.gnome.settings-daemon.plugins.color';

function lookup(id) {
    return Gio.SettingsSchemaSource.get_default()?.lookup(id, true) ?? null;
}

export class AutoDark {
    constructor() {
        const schema = lookup(SCHEMA_ID);
        if (!schema || !schema.has_key(KEY)) {
            console.warn(`Wisp: no ${KEY} in ${SCHEMA_ID}, so automatic dark mode is off`);
            return;
        }
        this._wisp = new Gio.Settings({settings_schema: schema});
        this._iface = new Gio.Settings({schema_id: 'org.gnome.desktop.interface'});
        const color = lookup(COLOR_SCHEMA);
        this._color = color ? new Gio.Settings({settings_schema: color}) : null;
        this._wanted = null;
        this._ids = [
            [this._wisp, this._wisp.connect(`changed::${KEY}`, () => this._start())],
            [this._iface, this._iface.connect('changed::color-scheme', () => this._onScheme())],
        ];
        if (this._color)
            this._ids.push([this._color, this._color.connect('changed', () => this._update())]);
        // The sun's times from GNOME's Night Light, when it has them.
        this._cancel = new Gio.Cancellable();
        Gio.DBusProxy.new_for_bus(Gio.BusType.SESSION, Gio.DBusProxyFlags.DO_NOT_AUTO_START, null,
            'org.gnome.SettingsDaemon.Color', '/org/gnome/SettingsDaemon/Color',
            'org.gnome.SettingsDaemon.Color', this._cancel, (_o, res) => {
                try {
                    this._sun = Gio.DBusProxy.new_for_bus_finish(res);
                    this._sunId = this._sun.connect('g-properties-changed', () => this._update());
                    this._update();
                } catch (e) {
                    if (!e.matches?.(Gio.IOErrorEnum, Gio.IOErrorEnum.CANCELLED))
                        console.debug(`Wisp: no Night Light times: ${e.message}`);
                }
            });
        // Once a minute is enough to catch the hour turning.
        this._timer = GLib.timeout_add_seconds(GLib.PRIORITY_LOW, 60, () => {
            this._update();
            return GLib.SOURCE_CONTINUE;
        });
        this._start();
    }

    get _on() {
        return this._wisp?.get_boolean(KEY) ?? false;
    }

    _hours() {
        const num = (proxy, name) => proxy?.get_cached_property(name)?.unpack() ?? NaN;
        return darkHours({
            automatic: this._color?.get_boolean('night-light-schedule-automatic') ?? true,
            sunset: num(this._sun, 'Sunset'),
            sunrise: num(this._sun, 'Sunrise'),
            from: this._color?.get_double('night-light-schedule-from') ?? NaN,
            to: this._color?.get_double('night-light-schedule-to') ?? NaN,
        });
    }

    _scheme() {
        const now = GLib.DateTime.new_now_local();
        return schemeFor(now.get_hour() + now.get_minute() / 60, this._hours());
    }

    // Turned on: set the style for now at once.
    _start() {
        this._wanted = null;
        this._update();
    }

    _update() {
        if (!this._on)
            return;
        const want = this._scheme();
        if (want === this._wanted)
            return;
        this._wanted = want;
        this._setting = true;
        try {
            if (this._iface.get_string('color-scheme') !== want)
                this._iface.set_string('color-scheme', want);
        } finally {
            this._setting = false;
        }
    }

    // Someone else changed GNOME's style (its Settings, the quick
    // settings' Dark Style button): automatic is off from now on.
    _onScheme() {
        if (this._setting || !this._on || this._wanted === null)
            return;
        if (this._iface.get_string('color-scheme') !== this._wanted)
            this._wisp.set_boolean(KEY, false);
    }

    destroy() {
        this._cancel?.cancel();
        this._cancel = null;
        if (this._timer)
            GLib.source_remove(this._timer);
        this._timer = 0;
        if (this._sunId)
            this._sun?.disconnect(this._sunId);
        this._sunId = 0;
        this._sun = null;
        for (const [obj, id] of this._ids ?? [])
            obj.disconnect(id);
        this._ids = [];
        this._wisp = this._iface = this._color = null;
    }
}
