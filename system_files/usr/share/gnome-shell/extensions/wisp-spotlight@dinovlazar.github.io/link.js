// Linked chats (Phase 3.02): the shell and the Wisp app share their chats.
//
// The extension puts a small D-Bus object on the session bus, next to GNOME
// Shell's own (bus name org.gnome.Shell). The Wisp app calls it:
//
//   Started(session, run, title)   the app started a run: give it a dot and
//                                  follow it like a chat from Super (D-3.02-2)
//   Viewing(view, pid, focused)    which chat a Wisp window shows ("" for a
//                                  new chat) and whether it has the keyboard
//   ActiveRun(session) -> run      the run Will is still working on in that
//                                  chat, or "" (so the app can follow it)
//   FocusChat(session) -> bool     bring the window that shows this chat to
//                                  the front, if one does
//   States() -> json               the state of every chat with a dot, for
//                                  the dots in the app's chat list
//   Extend(pid, on, side, width)   the switch button (Phase 3.03): grow the
//     -> bool                      window by `side` CSS px on both sides for
//                                  extended-view's panels, or give the room
//                                  back; false if the window isn't found.
//                                  `width` is the app's own width in CSS px
//                                  (0 if unknown), so the shell can turn CSS
//                                  px into screen px at any scale (GAP2-07)
//   StartRecording(pid) -> id      skill recording (Phase 4.07): the Skills
//                                  page's "Record a skill"; the window steps
//                                  aside and comes back when it stops
//   RecordingState() -> json       {state, id, seconds, steps}, polled by
//                                  the app while a recording it started runs
//   StopRecording() -> bool        stop it from the app
//   Ask(prompt) -> bool            the Wisp Store's Send to agent (Phase
//                                  5.02, D-5.01-5): a new chat with Will in
//                                  the background, with its own dot, the
//                                  same as a prompt from the Super bar
//
// The other way round, the shell opens chats in the app: a click on a chat in
// the widget brings its window forward or starts `wisp-chat --chat <id>`;
// "Show all chats" brings forward a window in extended-view, whose left
// panel lists every chat, or starts `wisp-chat --all` (D-3.03-1). A stopped
// recording opens in the window that started it, or `wisp-chat --recording
// <id>` (Phase 4.07).

import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import Gio from 'gi://Gio';

import Meta from 'gi://Meta';
import St from 'gi://St';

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
    <method name="Extend">
      <arg type="u" direction="in" name="pid"/>
      <arg type="b" direction="in" name="on"/>
      <arg type="i" direction="in" name="side"/>
      <arg type="i" direction="in" name="width"/>
      <arg type="b" direction="out" name="done"/>
    </method>
    <method name="StartRecording">
      <arg type="u" direction="in" name="pid"/>
      <arg type="s" direction="out" name="id"/>
    </method>
    <method name="RecordingState">
      <arg type="s" direction="out" name="json"/>
    </method>
    <method name="StopRecording">
      <arg type="b" direction="out" name="stopped"/>
    </method>
    <method name="Ask">
      <arg type="s" direction="in" name="prompt"/>
      <arg type="b" direction="out" name="started"/>
    </method>
  </interface>
</node>`;

const APP_ID = 'io.github.dinovlazar.Wisp.desktop';
const BINARY = 'wisp-chat';
const MIN_WIDTH = 420; // the app's own smallest width, CSS px (tauri.conf.json)
// How long the window takes to grow or shrink for extended-view. Matches the
// side panels sliding in inside the app (App.svelte, 220 ms).
const RESIZE_MS = 220;

export class ChatLink {
    /**
     * @param {object} host - the extension: onAppStarted(session, run, title),
     *   onViewingChanged(), activeRun(session), states(), recorder,
     *   askInBackground(prompt)
     */
    constructor(host) {
        this._host = host;
        this._windows = new Map(); // pid -> {view, focused}
        this._extended = new Map(); // pid -> how its window grew (Extend)
        this._resizing = new Map(); // pid -> the timeline gliding its window
        this._dbus = Gio.DBusExportedObject.wrapJSObject(IFACE, this);
        this._dbus.export(Gio.DBus.session, OBJECT_PATH);
    }

    destroy() {
        this._dbus.unexport();
        this._dbus = null;
        for (const pid of [...this._resizing.keys()])
            this._stopResize(pid, true);
        this._windows.clear();
        this._extended.clear();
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

    StartRecording(pid) {
        return this._host.recorder?.start(pid) ?? '';
    }

    RecordingState() {
        return JSON.stringify(this._host.recorder?.status() ?? {state: 'idle', id: ''});
    }

    StopRecording() {
        if (!this._host.recorder?.active)
            return false;
        this._host.recorder.stop().catch(logError);
        return true;
    }

    States() {
        return JSON.stringify(this._host.states());
    }

    Ask(prompt) {
        const text = (prompt ?? '').trim();
        if (!text || text.length > 4000)
            return false;
        return this._host.askInBackground(text);
    }

    // The switch button (Phase 3.03, D-3.03-2): extended-view's two panels
    // pop out on both sides, so the window grows by the same width left and
    // right and the chat stays where it was on screen. Wayland apps cannot
    // move their own windows, so the shell does it.
    Extend(pid, on, side, cssWidth) {
        const win = this._window(pid);
        if (!win)
            return false;
        // `side` is in the app's CSS px, the frame in stage px: the same in
        // mutter's logical layout mode, but device px in physical mode, so a
        // 200% screen would grow by half a panel (GAP2-07).
        const ratio = stagePxPerCssPx(win, cssWidth);
        if (on)
            this._grow(pid, win, Math.round(side * ratio));
        else
            this._shrink(pid, win, Math.round(side * ratio), Math.round(MIN_WIDTH * ratio));
        return true;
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

    // A stopped recording (Phase 4.07): back to the Wisp window that started
    // it, which is waiting for it, or a new window on its check page.
    openRecording(id, pid) {
        const win = pid ? this._window(pid) : null;
        if (win) {
            win.unminimize();
            Main.activateWindow(win);
            return true;
        }
        return this._launch(['--recording', id]);
    }

    windowForPid(pid) {
        return this._window(pid);
    }

    // "Show all chats" (D-2.04-1, D-3.03-1): the Wisp app in extended-view,
    // whose left panel lists every chat.
    openList() {
        this._prune();
        for (const pid of this._extended.keys()) {
            const win = this._window(pid);
            if (win) {
                Main.activateWindow(win);
                return true;
            }
        }
        return this._launch(['--all']);
    }

    _grow(pid, win, side) {
        if (isMaximized(win)) {
            // already full size: the panels fit inside
            this._extended.set(pid, {how: 'kept'});
            return;
        }
        // Pressed again while still gliding: work from where it was going.
        const r = this._heading(pid) ?? win.get_frame_rect();
        // The work area of the screen most of the window is on.
        const area = win.get_work_area_current_monitor();
        const width = r.width + 2 * side;
        if (width > area.width) {
            // no room on this screen: fill it, and give it back later
            this._extended.set(pid, {how: 'maximized'});
            this._stopResize(pid, false);
            maximize(win);
            return;
        }
        // Grow on both sides. An edge that only crosses onto a neighbouring
        // screen stays there, so the chat keeps its place (GAP2-13); only an
        // edge that went past every screen slides the window back onto the
        // one most of it is on.
        let x = r.x - side;
        let y = r.y;
        let height = r.height;
        if (!onSomeScreen(x, y, width, height)) {
            x = Math.max(area.x, Math.min(x, area.x + area.width - width));
            y = Math.max(area.y, Math.min(r.y, area.y + area.height - r.height));
            height = Math.min(r.height, area.height);
        }
        this._moveResize(pid, win, x, y, width, height);
        this._extended.set(pid, {
            how: 'grown',
            before: {x: r.x, y: r.y, width: r.width, height: r.height},
            after: {x, y, width, height},
        });
    }

    _shrink(pid, win, side, minWidth) {
        // Pressed again while still growing: it counts as untouched, and
        // glides back from wherever it got to.
        const heading = this._heading(pid);
        const stillGrowing = heading !== null;
        const was = this._extended.get(pid);
        this._extended.delete(pid);
        if (isMaximized(win)) {
            // Maximised to make room: back to the old size. Maximised by
            // the user: leave it.
            if (was?.how === 'maximized') {
                this._stopResize(pid, false);
                unmaximize(win);
            }
            return;
        }
        const r = heading ?? win.get_frame_rect();
        if (was?.how === 'grown' && (stillGrowing || sameRect(r, was.after))) {
            // untouched since it grew: exactly where it was
            const b = was.before;
            this._moveResize(pid, win, b.x, b.y, b.width, b.height);
            return;
        }
        if (was?.how === 'kept' || was?.how === 'maximized')
            return; // it was full size: the panels just close
        // Moved or resized meanwhile: take the panels' room off both sides.
        const width = Math.max(minWidth, r.width - 2 * side);
        this._moveResize(pid, win, r.x + Math.round((r.width - width) / 2), r.y, width, r.height);
    }

    // Glide the window's frame to its new place and size over a few frames
    // instead of jumping, so it grows out like the panels slide in (the user,
    // 5 Dec: "smooth like Ubuntu"). With GNOME's animations off (slow
    // graphics, or switched off in Settings) it jumps, as before.
    _moveResize(pid, win, x, y, width, height) {
        this._stopResize(pid, false);
        const actor = win.get_compositor_private();
        const settings = St.Settings.get();
        if (!actor || !settings.enable_animations) {
            win.move_resize_frame(true, x, y, width, height);
            return;
        }
        const from = win.get_frame_rect();
        const timeline = new Clutter.Timeline({
            actor,
            duration: Math.round(RESIZE_MS * settings.slow_down_factor),
            progress_mode: Clutter.AnimationMode.EASE_OUT_CUBIC,
        });
        const at = (a, b, p) => Math.round(a + (b - a) * p);
        timeline.connect('new-frame', () => {
            if (!win.get_compositor_private()) {
                this._stopResize(pid, false); // closed meanwhile
                return;
            }
            const p = timeline.get_progress();
            win.move_resize_frame(true, at(from.x, x, p), at(from.y, y, p),
                at(from.width, width, p), at(from.height, height, p));
        });
        timeline.connect('stopped', (_t, finished) => {
            if (this._resizing.get(pid) === timeline)
                this._resizing.delete(pid);
            if (finished && win.get_compositor_private())
                win.move_resize_frame(true, x, y, width, height);
        });
        timeline._wisp = {win, rect: [x, y, width, height]};
        this._resizing.set(pid, timeline);
        timeline.start();
    }

    // Where a glide that is still running is taking the window, or null.
    _heading(pid) {
        const rect = this._resizing.get(pid)?._wisp.rect;
        return rect ? {x: rect[0], y: rect[1], width: rect[2], height: rect[3]} : null;
    }

    // Stop a glide that is still running; with `finish`, put the window where
    // the glide was going. Returns whether one was running.
    _stopResize(pid, finish) {
        const timeline = this._resizing.get(pid);
        if (!timeline)
            return false;
        this._resizing.delete(pid);
        timeline.stop();
        const {win, rect} = timeline._wisp;
        if (finish && win.get_compositor_private())
            win.move_resize_frame(true, ...rect);
        return true;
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
        for (const map of [this._windows, this._extended]) {
            for (const pid of [...map.keys()]) {
                if (!this._window(pid))
                    map.delete(pid);
            }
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

// GNOME 49 dropped the flags from maximize() and unmaximize() and replaced
// get_maximized() with is_maximized(); older shells (the headless tests run
// GNOME Shell 46) still need them.
function isMaximized(win) {
    if (typeof win.is_maximized === 'function')
        return win.is_maximized();
    return win.get_maximized() === Meta.MaximizeFlags.BOTH;
}

function maximize(win) {
    if (typeof win.set_maximize_flags === 'function')
        win.maximize();
    else
        win.maximize(Meta.MaximizeFlags.BOTH);
}

function unmaximize(win) {
    if (typeof win.set_unmaximize_flags === 'function')
        win.unmaximize();
    else
        win.unmaximize(Meta.MaximizeFlags.BOTH);
}

// How many stage px one of the app's CSS px is (GAP2-07): 1 in mutter's
// logical layout mode, the screen's whole-number scale in physical mode.
// `cssWidth` is the app's window.innerWidth, 0 when the app didn't say. The
// two widths are read at different moments, so a window still gliding gives
// a ratio a little off (0.93, 1.9): it snaps to the nearest whole number. A
// ratio far from any (a window caught mid-change) counts as 1, as before.
function stagePxPerCssPx(win, cssWidth) {
    if (!(cssWidth > 0))
        return 1;
    const ratio = win.get_frame_rect().width / cssWidth;
    const whole = Math.round(ratio);
    return Number.isFinite(ratio) && whole >= 1 && whole <= 4 && Math.abs(ratio - whole) <= 0.25 ? whole : 1;
}

// Does every corner of this rect lie in the work area of some screen (not
// necessarily the same one)? Then the window needs no sliding back.
function onSomeScreen(x, y, width, height) {
    const layout = Main.layoutManager;
    const areas = layout.monitors.map((_m, i) => layout.getWorkAreaForMonitor(i));
    const inside = (px, py) => areas.some(a =>
        px >= a.x && px < a.x + a.width && py >= a.y && py < a.y + a.height);
    const right = x + width - 1;
    const bottom = y + height - 1;
    return inside(x, y) && inside(right, y) && inside(x, bottom) && inside(right, bottom);
}

function sameRect(a, b) {
    return Math.abs(a.x - b.x) <= 2 && Math.abs(a.y - b.y) <= 2 &&
        Math.abs(a.width - b.width) <= 2 && Math.abs(a.height - b.height) <= 2;
}
