// The Wisp menu (D-7.04-14): the Wisp mark in the top-left corner, before
// the workspace dots, opens one place for the basics, like the Apple menu.
// Lock, Restart and Shut Down are GNOME's own actions, so they ask and
// behave exactly as GNOME's do (Restart and Shut Down show GNOME's
// countdown dialog).

import Gio from 'gi://Gio';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import * as SystemActions from 'resource:///org/gnome/shell/misc/systemActions.js';

const ROLE = 'wisp-menu';

// Opens an app by its .desktop id; false when it isn't installed.
function openApp(id) {
    const app = Shell.AppSystem.get_default().lookup_app(id);
    if (!app)
        return false;
    app.activate();
    return true;
}

function spawn(argv) {
    try {
        Gio.Subprocess.new(argv, Gio.SubprocessFlags.NONE);
    } catch (e) {
        console.warn(`Wisp menu: couldn't run ${argv[0]}: ${e.message}`);
    }
}

export class WispMenu {
    constructor(markFile) {
        this.button = new PanelMenu.Button(0.0, 'Wisp menu', false);
        this.button.add_style_class_name('wisp-menu-button');
        this.button.add_child(new St.Icon({
            gicon: new Gio.FileIcon({file: markFile}),
            style_class: 'wisp-menu-mark',
        }));

        const menu = this.button.menu;
        const item = (label, action) => {
            const it = new PopupMenu.PopupMenuItem(label);
            it.connect('activate', () => {
                Main.overview.hide();
                action();
            });
            menu.addMenuItem(it);
            return it;
        };
        const system = SystemActions.getDefault();

        // GNOME 46+ keeps About inside Settings > System.
        item('About This PC', () => {
            spawn(['gnome-control-center', 'system', 'about']);
        });
        item('Settings', () => openApp('org.gnome.Settings.desktop') ||
            spawn(['gnome-control-center']));
        item('Wisp Store', () => openApp('io.github.dinovlazar.WispStore.desktop'));
        item('Terminal', () => openApp('org.gnome.Ptyxis.desktop'));
        menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        this._lock = item('Lock', () => system.activateLockScreen());
        item('Restart…', () => system.activateRestart());
        item('Shut Down…', () => system.activatePowerOff());

        // Lock follows GNOME's own rule (it is hidden when locking is off).
        this._lockId = system.connect('notify::can-lock-screen', () => this._syncLock(system));
        this._syncLock(system);
        this._system = system;

        // First in the left box, before the workspace dots (Activities).
        Main.panel.addToStatusArea(ROLE, this.button, 0, 'left');
    }

    _syncLock(system) {
        this._lock.visible = system.can_lock_screen;
    }

    destroy() {
        if (this._lockId)
            this._system?.disconnect(this._lockId);
        this._lockId = 0;
        this.button?.destroy();
        this.button = null;
    }
}
