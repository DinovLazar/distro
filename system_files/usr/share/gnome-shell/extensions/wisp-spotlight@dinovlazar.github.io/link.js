// Linked chats (Phase 3.02): the shell and the Wisp app share their chats.
//
// The extension puts a small D-Bus object on the session bus, next to GNOME
// Shell's own (bus name org.gnome.Shell). The Wisp app calls it:
//
//   Started(session, run, title)   the app started a run: give it a dot and
//                                  follow it like a chat from Super (D-3.02-2)
//   Viewing(view, pid, focused)    which chat a Wisp window shows ("list" for
//                                  the chat list, "" for a new chat) and
//                                  whether it has the keyboard
//   ActiveRun(session) -> run      the run Will is still working on in that
//                                  chat, or "" (so the app can follow it)
//   FocusChat(session) -> bool     bring the window that shows this chat to
//                                  the front, if one does
//   States() -> json               the state of every chat with a dot, for
//                                  the dots in the app's chat list
//
// The other way round, the shell opens chats in the app: a click on a chat in
// the widget brings its window forward or starts `wisp-chat --chat <id>`;
// "Show all chats" does the same with `wisp-chat --all` (D-3.02-1).

import GLib from 'gi://GLib';
import Gio from 'gi://Gio';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const OBJECT_PATH = '/io/github/dinovlazar/Wisp/Chats';
const IFACE = `
<node>
  <interface name="io.github.dinovlazar.Wisp.Chats">
    <method name="Started">
      <arg type="s" direction="in" name="session"/>
      <arg type="s" direction="in" name="run"/>
      <arg type="s" direction="in" name="title"/>
    </method>
    <method name="Viewing">
      <arg type="s" direction="in" name="view"/>
      <arg type="u" direction="in" name="pid"/>
      <arg type="b" direction="in" name="focused"/>
    </method>
    <method name="ActiveRun">
      <arg type="s" direction="in" name="session"/>
      <arg type="s" direction="out" name="run"/>
    </method>
    <method name="FocusChat">
      <arg type="s" direction="in" name="session"/>
      <arg type="b" direction="out" name="found"/>
    </method>
    <method name="States">
      <arg type="s" direction="out" name="json"/>
    </method>
  </interface>
</node>`;

const APP_ID = 'io.github.dinovlazar.Wisp.desktop';
const BINARY = 'wisp-chat';

export class ChatLink {
    /**
     * @param {object} host - the extension: onAppStarted(session, run, title),
     *   onViewingChanged(), activeRun(session), states()
     */
    constructor(host) {
        this._host = host;
        this._windows = new Map(); // pid -> {view, focused}
        this._dbus = Gio.DBusExportedObject.wrapJSObject(IFACE, this);
        this._dbus.export(Gio.DBus.session, OBJECT_PATH);
    }

    destroy() {
        this._dbus.unexport();
        this._dbus = null;
        this._windows.clear();
    }

    // --- D-Bus methods -----------------------------------------------------

    Started(session, run, title) {
        if (session && run)
            this._host.onAppStarted(session, run, title);
    }

    Viewing(view, pid, focused) {
        this._windows.set(pid, {view, focused});
        this._prune();
        this._host.onViewingChanged();
    }

    ActiveRun(session) {
        return this._host.activeRun(session) ?? '';
    }

    FocusChat(session) {
        return this._focus(session);
    }

    States() {
        return JSON.stringify(this._host.states());
    }

    // --- for the extension ---------------------------------------------------

    // Is this chat on screen in a Wisp window that has the keyboard?
    isViewing(session) {
        this._prune();
        for (const w of this._windows.values()) {
            if (w.focused && w.view === session)
                return true;
        }
        return false;
    }

    // Is the Wisp app there at all?
    get available() {
        return GLib.find_program_in_path(BINARY) !== null;
    }

    // Open a chat in the Wisp app: its window if one shows it, else a new one.
    openChat(session, run = null) {
        if (this._focus(session))
            return true;
        const args = ['--chat', session];
        if (run)
            args.push('--run', run);
        return this._launch(args);
    }

    // "Show all chats" (D-3.02-1): the chat list in the Wisp app.
    openList() {
        return this._focus('list') || this._launch(['--all']);
    }

    _focus(view) {
        this._prune();
        for (const [pid, w] of this._windows) {
            if (w.view !== view)
                continue;
            const win = this._window(pid);
            if (win) {
                Main.activateWindow(win);
                return true;
            }
        }
        return false;
    }

    _window(pid) {
        return global.get_window_actors()
            .map(a => a.meta_window)
            .find(w => w.get_pid() === pid) ?? null;
    }

    // Forget windows that have closed.
    _prune() {
        for (const pid of [...this._windows.keys()]) {
            if (!this._window(pid))
                this._windows.delete(pid);
        }
    }

    _launch(args) {
        const path = GLib.find_program_in_path(BINARY);
        if (!path)
            return false;
        try {
            const launcher = new Gio.SubprocessLauncher({flags: Gio.SubprocessFlags.NONE});
            // Hand the new window an activation token, so it comes up in
            // front like any app opened from the shell.
            const info = Gio.DesktopAppInfo.new(APP_ID);
            if (info) {
                const context = global.create_app_launch_context(0, -1);
                const token = context.get_startup_notify_id(info, []);
                if (token) {
                    launcher.setenv('XDG_ACTIVATION_TOKEN', token, true);
                    launcher.setenv('DESKTOP_STARTUP_ID', token, true);
                }
            }
            launcher.spawnv([path, ...args]);
            return true;
        } catch (e) {
            logError(e, 'Wisp: could not open the Wisp app');
            return false;
        }
    }
}
