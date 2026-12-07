// Will's hands on the desktop (Phase 2.06, D-2.06-3).
//
// GNOME on Wayland lets no ordinary program look at the screen or move the
// mouse. The shell can, so this part of the Wisp extension does it for Will:
// the `wisp-desktop` Hermes plugin calls this D-Bus object on the session
// bus (next to org.gnome.Shell) for every screenshot, click and key.
//
//   Screenshot(path) -> json    the whole screen as a PNG at `path`, plus the
//                               screen's size in the coordinates the other
//                               methods take (GNOME's logical pixels)
//   Windows() -> json           the open windows: id, app, title, where they
//                               are, which one has the keyboard
//   Activate(id) -> bool        bring a window to the front
//   Click(x, y, button, count)  move the pointer there and click (button 1
//                               left, 2 middle, 3 right; count 2 = double)
//   Move(x, y)                  move the pointer
//   Drag(x1, y1, x2, y2)        press at one point, glide, let go at another
//   Scroll(x, y, dx, dy)        wheel clicks at a point (dy > 0 = down)
//   Type(text)                  type text into whatever has the keyboard
//   Key(keys)                   press keys, such as "ctrl+s" or "Return"
//   Focused() -> json           the window and text box with the keyboard
//
// The actions answer with a small JSON {ok, error?}. Will's clicks and keys
// go through a virtual mouse and keyboard, like gnome-remote-desktop's: the
// real pointer moves, so you can see what he does. While he acts, a soft
// glow runs round the screen with a "Will is using your computer" pill and a
// Stop button (D-2.06-3); Stop ends what Will is doing in every chat and
// refuses his clicks for a few seconds.
//
// Who may call: these methods could do anything you can do at the keyboard,
// so only Will's engine may use them. A call is answered only when the
// calling program, or one of the programs that started it, runs from Will's
// engine (/usr/lib/wisp/hermes); anything else gets an AccessDenied error.
// Text never goes into a password box: Type refuses while one has the
// keyboard, and Will asks you to type it yourself. The extension stays on
// while the screen is locked (EXT-02), but Will never looks at or acts on
// the lock screen: every call is refused while it is up, and an action under
// way stops before its next key, click or wheel step (a key or button that
// is already down is still let go). While one of Will's questions waits for
// your answer, his clicks and keys are refused, so he can never answer his
// own question by clicking Allow (D-2.05-5).
//
// What is in the windows (buttons, text fields by name) is read by cua-driver
// through accessibility, in Hermes's own computer_use tool; this object only
// gives Will eyes and hands (D-2.06-3).

import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import Gio from 'gi://Gio';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const OBJECT_PATH = '/io/github/dinovlazar/Wisp/Desktop';
const IFACE = `
<node>
  <interface name="io.github.dinovlazar.Wisp.Desktop">
    <method name="Screenshot">
      <arg type="s" direction="in" name="path"/>
      <arg type="s" direction="out" name="json"/>
    </method>
    <method name="Windows">
      <arg type="s" direction="out" name="json"/>
    </method>
    <method name="Activate">
      <arg type="u" direction="in" name="id"/>
      <arg type="b" direction="out" name="done"/>
    </method>
    <method name="Click">
      <arg type="i" direction="in" name="x"/>
      <arg type="i" direction="in" name="y"/>
      <arg type="u" direction="in" name="button"/>
      <arg type="u" direction="in" name="count"/>
      <arg type="s" direction="out" name="json"/>
    </method>
    <method name="Move">
      <arg type="i" direction="in" name="x"/>
      <arg type="i" direction="in" name="y"/>
      <arg type="s" direction="out" name="json"/>
    </method>
    <method name="Drag">
      <arg type="i" direction="in" name="x1"/>
      <arg type="i" direction="in" name="y1"/>
      <arg type="i" direction="in" name="x2"/>
      <arg type="i" direction="in" name="y2"/>
      <arg type="s" direction="out" name="json"/>
    </method>
    <method name="Scroll">
      <arg type="i" direction="in" name="x"/>
      <arg type="i" direction="in" name="y"/>
      <arg type="i" direction="in" name="dx"/>
      <arg type="i" direction="in" name="dy"/>
      <arg type="s" direction="out" name="json"/>
    </method>
    <method name="Type">
      <arg type="s" direction="in" name="text"/>
      <arg type="s" direction="out" name="json"/>
    </method>
    <method name="Key">
      <arg type="s" direction="in" name="keys"/>
      <arg type="s" direction="out" name="json"/>
    </method>
    <method name="Focused">
      <arg type="s" direction="out" name="json"/>
    </method>
  </interface>
</node>`;

// Will's engine lives here (D-7.01-13). A test session can add more places
// with WISP_DESKTOP_CALLERS (colon-separated) in gnome-shell's environment.
const ENGINE_PREFIXES = ['/usr/lib/wisp/hermes/'];
const MAX_ANCESTORS = 6; // the plugin runs gdbus; its parents are Hermes
const GLOW_HOLD_MS = 4000; // the glow stays this long after Will's last step
const GLOW_FADE_MS = 400;
const STOP_PAUSE_MS = 5000; // after Stop, Will's clicks are refused this long
const MAX_TEXT = 5000;
const STEP_MS = 12; // between the events of one action, so apps see each
const SETTLE_MS = 120; // between whole text and a key in a text box
const DRAG_STEPS = 12;
// IBus purposes GNOME's input method reports (as in recorder.js)
const SECRET_PURPOSES = new Set([8, 9]);
const LOCKED = 'The screen is locked. Wait until the user unlocks it, and never try to unlock it.';
const QUESTION_WAITING = 'One of your questions is waiting for the user’s answer. ' +
    'Don’t use the mouse or keyboard until they have answered it.';

// Key names Will may use in Key(): what people write -> Clutter's names
const KEY_ALIASES = {
    ctrl: 'Control_L', control: 'Control_L', shift: 'Shift_L', alt: 'Alt_L',
    super: 'Super_L', meta: 'Super_L', win: 'Super_L', cmd: 'Super_L', command: 'Super_L',
    enter: 'Return', return: 'Return', esc: 'Escape', escape: 'Escape', tab: 'Tab',
    backspace: 'BackSpace', delete: 'Delete', del: 'Delete', insert: 'Insert',
    space: 'space', up: 'Up', down: 'Down', left: 'Left', right: 'Right',
    home: 'Home', end: 'End', pageup: 'Page_Up', page_up: 'Page_Up',
    pagedown: 'Page_Down', page_down: 'Page_Down', menu: 'Menu', print: 'Print',
    plus: 'plus', minus: 'minus', comma: 'comma', period: 'period', slash: 'slash',
};

const BUTTONS = {
    1: Clutter.BUTTON_PRIMARY,
    2: Clutter.BUTTON_MIDDLE,
    3: Clutter.BUTTON_SECONDARY,
};

const sleep = ms => new Promise(resolve => {
    GLib.timeout_add(GLib.PRIORITY_DEFAULT, ms, () => {
        resolve();
        return GLib.SOURCE_REMOVE;
    });
});

const now = () => GLib.get_monotonic_time();

function keyvalFor(name) {
    const alias = KEY_ALIASES[name.toLowerCase()] ?? name;
    if (alias.length === 1)
        return Clutter.unicode_to_keysym(alias.codePointAt(0));
    if (/^f([1-9]|1[0-9]|2[0-4])$/i.test(alias))
        return Clutter[`KEY_F${alias.slice(1)}`];
    return Clutter[`KEY_${alias}`] ?? 0;
}

/** The program a process runs, or '' if it can't be read. */
function exeOf(pid) {
    try {
        return GLib.file_read_link(`/proc/${pid}/exe`);
    } catch {
        return '';
    }
}

function parentOf(pid) {
    try {
        const [ok, bytes] = GLib.file_get_contents(`/proc/${pid}/stat`);
        if (!ok)
            return 0;
        const text = new TextDecoder().decode(bytes);
        // "pid (name) state ppid ...": the name may hold spaces and brackets
        const rest = text.slice(text.lastIndexOf(')') + 2).split(' ');
        return Number(rest[1]) || 0;
    } catch {
        return 0;
    }
}

export class DesktopControl {
    /**
     * @param {object} host - the extension: stopWill() ends every run Will
     *   is working on
     */
    constructor(host) {
        this._host = host;
        this._prefixes = [...ENGINE_PREFIXES,
            ...(GLib.getenv('WISP_DESKTOP_CALLERS') ?? '').split(':').filter(p => p.startsWith('/'))];
        const seat = Clutter.get_default_backend().get_default_seat();
        this._pointer = seat.create_virtual_device(Clutter.InputDeviceType.POINTER_DEVICE);
        this._keyboard = seat.create_virtual_device(Clutter.InputDeviceType.KEYBOARD_DEVICE);
        this._pausedUntil = 0;
        this._busy = Promise.resolve();
        this._dbus = Gio.DBusExportedObject.wrapJSObject(IFACE, this);
        this._dbus.export(Gio.DBus.session, OBJECT_PATH);
    }

    destroy() {
        this._dbus?.unexport();
        this._dbus = null;
        if (this._glowTimeout)
            GLib.source_remove(this._glowTimeout);
        this._glowTimeout = 0;
        this._glow?.destroy();
        if (this._pill) {
            Main.layoutManager.removeChrome(this._pill);
            this._pill.destroy();
        }
        this._glow = this._pill = null;
        this._pointer = this._keyboard = null;
    }

    // --- Who is calling ---------------------------------------------------------

    async _callerAllowed(invocation) {
        const reply = await Gio.DBus.session.call(
            'org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus',
            'GetConnectionUnixProcessID', new GLib.Variant('(s)', [invocation.get_sender()]),
            new GLib.VariantType('(u)'), Gio.DBusCallFlags.NONE, 2000, null);
        let [pid] = reply.deepUnpack();
        for (let i = 0; pid > 1 && i < MAX_ANCESTORS; i++, pid = parentOf(pid)) {
            const exe = exeOf(pid);
            if (exe && this._prefixes.some(p => exe.startsWith(p)))
                return true;
        }
        return false;
    }

    // Every method goes through here: check the caller, run one action at a
    // time, and answer.
    _serve(invocation, signature, work, {acts = false} = {}) {
        const run = async () => {
            if (!await this._callerAllowed(invocation)) {
                invocation.return_dbus_error('org.freedesktop.DBus.Error.AccessDenied',
                    'Only Will’s engine may use the desktop.');
                return;
            }
            if (Main.sessionMode.isLocked) {
                invocation.return_value(new GLib.Variant(signature,
                    [signature === '(b)' ? false : JSON.stringify({ok: false, error: LOCKED})]));
                return;
            }
            if (acts && now() < this._pausedUntil) {
                invocation.return_value(new GLib.Variant(signature, [JSON.stringify(
                    {ok: false, error: 'The user pressed Stop. Don’t use the mouse or keyboard again until they ask.'})]));
                return;
            }
            if (acts && this._host.questionWaiting?.()) {
                invocation.return_value(new GLib.Variant(signature,
                    [signature === '(b)' ? false : JSON.stringify({ok: false, error: QUESTION_WAITING})]));
                return;
            }
            if (acts)
                this._showGlow();
            invocation.return_value(new GLib.Variant(signature, [await work()]));
        };
        this._busy = this._busy.then(run).catch(e => {
            logError(e, 'Wisp desktop');
            try {
                invocation.return_dbus_error('org.freedesktop.DBus.Error.Failed', e.message);
            } catch {}
        });
    }

    // --- D-Bus methods ------------------------------------------------------------

    ScreenshotAsync([path], invocation) {
        this._serve(invocation, '(s)', async () => JSON.stringify(await this._screenshot(path)));
    }

    WindowsAsync(_params, invocation) {
        this._serve(invocation, '(s)', async () => JSON.stringify(this._windows()));
    }

    ActivateAsync([id], invocation) {
        this._serve(invocation, '(b)', async () => this._activate(id), {acts: true});
    }

    ClickAsync([x, y, button, count], invocation) {
        this._serve(invocation, '(s)', async () => JSON.stringify(await this._click(x, y, button, count)), {acts: true});
    }

    MoveAsync([x, y], invocation) {
        this._serve(invocation, '(s)', async () => {
            this._moveTo(x, y);
            await sleep(STEP_MS);
            return JSON.stringify({ok: true});
        }, {acts: true});
    }

    DragAsync([x1, y1, x2, y2], invocation) {
        this._serve(invocation, '(s)', async () => JSON.stringify(await this._drag(x1, y1, x2, y2)), {acts: true});
    }

    ScrollAsync([x, y, dx, dy], invocation) {
        this._serve(invocation, '(s)', async () => JSON.stringify(await this._scroll(x, y, dx, dy)), {acts: true});
    }

    TypeAsync([text], invocation) {
        this._serve(invocation, '(s)', async () => JSON.stringify(await this._type(text)), {acts: true});
    }

    KeyAsync([keys], invocation) {
        this._serve(invocation, '(s)', async () => JSON.stringify(await this._key(keys)), {acts: true});
    }

    FocusedAsync(_params, invocation) {
        this._serve(invocation, '(s)', async () => JSON.stringify(this._focused()));
    }

    // --- Looking ------------------------------------------------------------------

    async _screenshot(path) {
        if (!path || !GLib.path_is_absolute(path))
            return {ok: false, error: 'An absolute path is needed.'};
        // Wisp's glow and pill are not part of what Will should see.
        const hidden = [this._glow, this._pill].filter(a => a?.visible);
        hidden.forEach(a => a.hide());
        try {
            const file = Gio.File.new_for_path(path);
            const stream = file.replace(null, false, Gio.FileCreateFlags.PRIVATE, null);
            await new Promise((resolve, reject) => {
                new Shell.Screenshot().screenshot(false, stream, (obj, res) => {
                    try {
                        obj.screenshot_finish(res);
                        resolve();
                    } catch (e) {
                        reject(e);
                    }
                });
            });
            stream.close(null);
        } finally {
            hidden.forEach(a => a.show());
        }
        const [px, py] = global.get_pointer();
        return {
            ok: true,
            path,
            width: global.stage.width,
            height: global.stage.height,
            pointer: [px, py],
            focused: this._focused(),
        };
    }

    _windowInfo(w) {
        const app = Shell.WindowTracker.get_default().get_window_app(w);
        const r = w.get_frame_rect();
        return {
            id: w.get_id(),
            app: app?.get_name() ?? w.get_wm_class() ?? '',
            title: w.get_title() ?? '',
            x: r.x, y: r.y, width: r.width, height: r.height,
            focused: w.has_focus(),
            minimized: w.minimized,
            // GNOME 49 replaced get_maximized() with is_maximized()
            maximized: Boolean(w.is_maximized?.() ?? (w.get_maximized?.() === 3)),
            workspace: w.get_workspace()?.index() ?? -1,
        };
    }

    _windows() {
        const types = new Set([Meta.WindowType.NORMAL, Meta.WindowType.DIALOG, Meta.WindowType.MODAL_DIALOG]);
        const current = global.workspace_manager.get_active_workspace_index();
        const list = global.display.get_tab_list(Meta.TabList.NORMAL_ALL, null)
            .filter(w => types.has(w.get_window_type()) && !w.is_skip_taskbar())
            .map(w => this._windowInfo(w));
        return {ok: true, workspace: current, windows: list};
    }

    _focused() {
        const w = global.display.focus_window;
        const im = Main.inputMethod;
        const textBox = !!im?._currentFocus;
        return {
            window: w ? this._windowInfo(w) : null,
            text_box: textBox,
            password_box: textBox && SECRET_PURPOSES.has(im._purpose),
        };
    }

    _activate(id) {
        const w = global.display.get_tab_list(Meta.TabList.NORMAL_ALL, null)
            .find(win => win.get_id() === id);
        if (!w)
            return false;
        if (Main.overview.visible)
            Main.overview.hide();
        Main.activateWindow(w);
        return true;
    }

    // --- Doing ----------------------------------------------------------------------

    _moveTo(x, y) {
        this._pointer.notify_absolute_motion(now(), x, y);
    }

    _inScreen(x, y) {
        return Number.isFinite(x) && Number.isFinite(y) &&
            x >= 0 && y >= 0 && x < global.stage.width && y < global.stage.height;
    }

    async _click(x, y, button, count) {
        if (!this._inScreen(x, y))
            return {ok: false, error: `(${x}, ${y}) is off the screen (${global.stage.width}×${global.stage.height}).`};
        const b = BUTTONS[button || 1];
        if (!b)
            return {ok: false, error: 'button is 1 (left), 2 (middle) or 3 (right).'};
        this._moveTo(x, y);
        await sleep(STEP_MS * 3);
        for (let i = 0; i < Math.min(Math.max(count || 1, 1), 3); i++) {
            if (Main.sessionMode.isLocked)
                return {ok: false, error: LOCKED};
            this._pointer.notify_button(now(), b, Clutter.ButtonState.PRESSED);
            await sleep(STEP_MS);
            this._pointer.notify_button(now(), b, Clutter.ButtonState.RELEASED);
            await sleep(STEP_MS * 3);
        }
        this._pulse(x, y);
        return {ok: true};
    }

    async _drag(x1, y1, x2, y2) {
        if (!this._inScreen(x1, y1) || !this._inScreen(x2, y2))
            return {ok: false, error: 'Both points must be on the screen.'};
        this._moveTo(x1, y1);
        await sleep(STEP_MS * 3);
        this._pointer.notify_button(now(), Clutter.BUTTON_PRIMARY, Clutter.ButtonState.PRESSED);
        await sleep(STEP_MS * 4);
        for (let i = 1; i <= DRAG_STEPS; i++) {
            this._moveTo(x1 + (x2 - x1) * i / DRAG_STEPS, y1 + (y2 - y1) * i / DRAG_STEPS);
            await sleep(STEP_MS * 2);
        }
        await sleep(STEP_MS * 4);
        this._pointer.notify_button(now(), Clutter.BUTTON_PRIMARY, Clutter.ButtonState.RELEASED);
        await sleep(STEP_MS);
        return {ok: true};
    }

    async _scroll(x, y, dx, dy) {
        if (!this._inScreen(x, y))
            return {ok: false, error: 'The point must be on the screen.'};
        this._moveTo(x, y);
        await sleep(STEP_MS * 3);
        const steps = [
            [Math.abs(dy), dy > 0 ? Clutter.ScrollDirection.DOWN : Clutter.ScrollDirection.UP],
            [Math.abs(dx), dx > 0 ? Clutter.ScrollDirection.RIGHT : Clutter.ScrollDirection.LEFT],
        ];
        for (const [n, direction] of steps) {
            for (let i = 0; i < Math.min(n, 50); i++) {
                if (Main.sessionMode.isLocked)
                    return {ok: false, error: LOCKED};
                this._pointer.notify_discrete_scroll(now(), direction, Clutter.ScrollSource.WHEEL);
                await sleep(STEP_MS * 2);
            }
        }
        return {ok: true};
    }

    async _press(keyval, state) {
        this._keyboard.notify_keyval(now(), keyval, state);
        await sleep(STEP_MS);
    }

    async _key(keys) {
        const names = String(keys ?? '').split('+').map(k => k.trim()).filter(Boolean);
        if (!names.length)
            return {ok: false, error: 'No keys given.'};
        const keyvals = names.map(keyvalFor);
        const unknown = names.filter((_n, i) => !keyvals[i]);
        if (unknown.length)
            return {ok: false, error: `Unknown key: ${unknown.join(', ')}.`};
        for (const k of keyvals)
            await this._press(k, Clutter.KeyState.PRESSED);
        for (const k of [...keyvals].reverse())
            await this._press(k, Clutter.KeyState.RELEASED);
        return {ok: true};
    }

    async _type(text) {
        text = String(text ?? '');
        if (!text)
            return {ok: false, error: 'No text given.'};
        if (text.length > MAX_TEXT)
            return {ok: false, error: `Type at most ${MAX_TEXT} characters at a time.`};
        const im = Main.inputMethod;
        if (im?._currentFocus && SECRET_PURPOSES.has(im._purpose)) {
            return {ok: false, error: 'A password box has the keyboard. Never type passwords: ask the user to type it themselves.'};
        }
        // An app's text box speaks GNOME's input method protocol: hand it the
        // text whole, which takes any letter, accent or emoji whatever the
        // keyboard layout. Line breaks and tabs are keys.
        const viaInputMethod = !!im?._currentFocus &&
            GObject.type_name_from_instance(im._currentFocus) === 'MetaWaylandTextInputFocus';
        const parts = text.split(/([\n\t])/);
        for (const part of parts) {
            if (Main.sessionMode.isLocked)
                return {ok: false, error: LOCKED};
            if (part === '\n' || part === '\t') {
                const k = part === '\n' ? Clutter.KEY_Return : Clutter.KEY_Tab;
                // The app has to catch up with the text box between text
                // handed over whole and a key, or one of them gets lost.
                await sleep(viaInputMethod ? SETTLE_MS : 0);
                await this._press(k, Clutter.KeyState.PRESSED);
                await this._press(k, Clutter.KeyState.RELEASED);
                await sleep(viaInputMethod ? SETTLE_MS : 0);
            } else if (part && viaInputMethod) {
                im.commit(part);
                await sleep(STEP_MS * 2);
            } else {
                for (const ch of part) {
                    if (Main.sessionMode.isLocked)
                        return {ok: false, error: LOCKED};
                    const k = Clutter.unicode_to_keysym(ch.codePointAt(0));
                    await this._press(k, Clutter.KeyState.PRESSED);
                    await this._press(k, Clutter.KeyState.RELEASED);
                }
            }
        }
        if (viaInputMethod)
            await sleep(SETTLE_MS);
        return {ok: true, via: viaInputMethod ? 'text box' : 'keys'};
    }

    // --- The glow while Will acts ----------------------------------------------------

    _showGlow() {
        if (!this._glow) {
            const monitor = Main.layoutManager.primaryMonitor;
            this._glow = new St.Widget({style_class: 'wisp-desktop-glow', reactive: false, opacity: 0});
            this._glow.set_position(monitor.x, monitor.y);
            this._glow.set_size(monitor.width, monitor.height);
            Main.layoutManager.uiGroup.add_child(this._glow);

            this._pill = new St.BoxLayout({style_class: 'wisp-desktop-pill', reactive: true, opacity: 0});
            this._pill.add_child(new St.Label({
                text: 'Will is using your computer',
                style_class: 'wisp-desktop-pill-label',
                y_align: Clutter.ActorAlign.CENTER,
            }));
            const stop = new St.Button({label: 'Stop', style_class: 'wisp-desktop-pill-stop', can_focus: true});
            stop.connect('clicked', () => this._stop());
            this._pill.add_child(stop);
            Main.layoutManager.addTopChrome(this._pill, {affectsInputRegion: true});
            const place = () => {
                const [, natW] = this._pill.get_preferred_width(-1);
                this._pill.set_position(
                    Math.round(monitor.x + (monitor.width - natW) / 2),
                    monitor.y + Main.panel.height + 8);
            };
            place();
            this._pillPlace = place;
        }
        Main.layoutManager.uiGroup.set_child_above_sibling(this._glow, null);
        for (const actor of [this._glow, this._pill]) {
            actor.show();
            actor.remove_all_transitions();
            actor.ease({opacity: 255, duration: GLOW_FADE_MS, mode: Clutter.AnimationMode.EASE_OUT_QUAD});
        }
        this._pillPlace?.();
        if (this._glowTimeout)
            GLib.source_remove(this._glowTimeout);
        this._glowTimeout = GLib.timeout_add(GLib.PRIORITY_DEFAULT, GLOW_HOLD_MS, () => {
            this._glowTimeout = 0;
            this._hideGlow();
            return GLib.SOURCE_REMOVE;
        });
    }

    _hideGlow() {
        for (const actor of [this._glow, this._pill]) {
            actor?.ease({
                opacity: 0, duration: GLOW_FADE_MS, mode: Clutter.AnimationMode.EASE_IN_QUAD,
                onComplete: () => actor.hide(),
            });
        }
    }

    /** The screen locked: take the glow and the Stop pill off at once. */
    hideNow() {
        if (this._glowTimeout)
            GLib.source_remove(this._glowTimeout);
        this._glowTimeout = 0;
        this._glow?.hide();
        this._pill?.hide();
    }

    // A small ring where Will clicked, so you can follow him.
    _pulse(x, y) {
        const ring = new St.Widget({style_class: 'wisp-desktop-click', reactive: false, opacity: 255});
        const size = 28;
        ring.set_size(size, size);
        ring.set_position(x - size / 2, y - size / 2);
        ring.set_pivot_point(0.5, 0.5);
        Main.layoutManager.uiGroup.add_child(ring);
        ring.ease({
            opacity: 0, scale_x: 1.8, scale_y: 1.8, duration: 450,
            mode: Clutter.AnimationMode.EASE_OUT_QUAD,
            onComplete: () => ring.destroy(),
        });
    }

    _stop() {
        this._pausedUntil = now() + STOP_PAUSE_MS * 1000;
        if (this._glowTimeout)
            GLib.source_remove(this._glowTimeout);
        this._glowTimeout = 0;
        this._hideGlow();
        try {
            this._host.stopWill();
        } catch (e) {
            logError(e, 'Wisp desktop: stop');
        }
        Main.notify('Will stopped', 'He won’t use the mouse or keyboard until you ask him again.');
    }
}
