// Skill recording (Phase 4.07): show Will a job so he can learn it.
//
// While a recording runs, Wisp keeps (D-4.07-1):
//   - a screenshot at each click, after typing, and when a window opens,
//   - a list of what was clicked (where, in which app and window), what was
//     typed into which box, and which windows opened,
//   - what the user says out loud (the microphone, in short WAV pieces).
//
// How, on Wayland: a click or key meant for an app window goes straight to
// the app, past any event filter the shell has. So clicks come from the
// pointer's button state, read 50 times a second while recording; typing
// comes from GNOME's input method, which every text box tells what it holds
// (its "surrounding text") and what kind of box it is. Keys that never
// reach a text box (Enter, shortcuts in an app) can't be seen; the
// screenshots show what they did, and the user can say them out loud. Keys
// typed into GNOME itself (the overview, the Wisp spotlight) are seen.
// Nothing leaves the PC here. When the user stops, the Wisp app opens the
// recording so they can check every step before anything goes to Will
// (D-4.07-3); recordings stay on the PC afterwards.
//
// Each recording is a folder in ~/Will/Recordings/<id>/ (Will's agent folder,
// Phase 6.01; it was ~/.local/share/wisp/recordings, now a link to it):
//   recording.json   the steps (format: version 1, see _save())
//   shots/0001.png   one screenshot per step that has one
//   voice-1.wav ...  the microphone, one file per stretch between pauses
//
// Privacy rules kept here:
//   - typing in a password or PIN box is never written down (GNOME's input
//     method knows the box's purpose), only "typed a password";
//   - clicks on the recording button itself are not steps;
//   - the recording pauses by itself when the screen locks, one still
//     counting down is dropped, and none starts on the lock screen;
//   - the red button in the top bar shows the whole time (it hides only on
//     the lock screen, where the recording is paused anyway).

import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import Gio from 'gi://Gio';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';

const VERSION = 1;
const COUNTDOWN = 3; // seconds before the first step counts
const MAX_SECONDS = 30 * 60; // a recording stops itself after 30 minutes
const MAX_STEPS = 400;
const MAX_SHOTS = 150;
const SHOT_GAP_MS = 350; // no second screenshot closer than this
const DOUBLE_CLICK_MS = 400;
const POLL_MS = 20;
const SAVE_EVERY_S = 10;
const MAX_TEXT = 600; // the longest text kept for one typing step
const BUTTONS = [
    [Clutter.ModifierType.BUTTON1_MASK, 'left'],
    [Clutter.ModifierType.BUTTON2_MASK, 'middle'],
    [Clutter.ModifierType.BUTTON3_MASK, 'right'],
];

// IBus purposes GNOME's input method reports for the focused text box
// (misc/inputMethod.js keeps it in _purpose): PASSWORD = 8, PIN = 9.
const SECRET_PURPOSES = new Set([8, 9]);

// The input method's private fields typing is read from. If a new GNOME
// renamed one, no typed text is recorded at all, since a missing _purpose
// could let a password through (EXT-27). extension.js warns about it.
const IM_FIELDS = ['_currentFocus', '_purpose', '_surroundingText'];

export function inputMethodFieldsMissing() {
    const im = Main.inputMethod;
    return IM_FIELDS.filter(f => !im || !(f in im));
}

const KEY_NAMES = new Map([
    [Clutter.KEY_Return, 'Enter'], [Clutter.KEY_KP_Enter, 'Enter'], [Clutter.KEY_ISO_Enter, 'Enter'],
    [Clutter.KEY_Escape, 'Esc'], [Clutter.KEY_Tab, 'Tab'], [Clutter.KEY_ISO_Left_Tab, 'Tab'],
    [Clutter.KEY_BackSpace, 'Backspace'], [Clutter.KEY_Delete, 'Delete'],
    [Clutter.KEY_Up, 'Up'], [Clutter.KEY_Down, 'Down'], [Clutter.KEY_Left, 'Left'], [Clutter.KEY_Right, 'Right'],
    [Clutter.KEY_Page_Up, 'Page Up'], [Clutter.KEY_Page_Down, 'Page Down'],
    [Clutter.KEY_Home, 'Home'], [Clutter.KEY_End, 'End'],
    [Clutter.KEY_F1, 'F1'], [Clutter.KEY_F2, 'F2'], [Clutter.KEY_F3, 'F3'], [Clutter.KEY_F4, 'F4'],
    [Clutter.KEY_F5, 'F5'], [Clutter.KEY_F6, 'F6'], [Clutter.KEY_F7, 'F7'], [Clutter.KEY_F8, 'F8'],
    [Clutter.KEY_F9, 'F9'], [Clutter.KEY_F10, 'F10'], [Clutter.KEY_F11, 'F11'], [Clutter.KEY_F12, 'F12'],
    [Clutter.KEY_Super_L, 'Super'], [Clutter.KEY_Super_R, 'Super'],
]);
const MODIFIER_KEYS = new Set([
    Clutter.KEY_Shift_L, Clutter.KEY_Shift_R, Clutter.KEY_Control_L, Clutter.KEY_Control_R,
    Clutter.KEY_Alt_L, Clutter.KEY_Alt_R, Clutter.KEY_Meta_L, Clutter.KEY_Meta_R,
    Clutter.KEY_ISO_Level3_Shift, Clutter.KEY_Caps_Lock, Clutter.KEY_Num_Lock,
]);
// Keys worth a screenshot: they usually make something happen.
const SHOT_KEYS = new Set(['Enter', 'Esc', 'F2', 'F5', 'Delete']);

export const RecState = {
    IDLE: 'idle',
    STARTING: 'starting',
    RECORDING: 'recording',
    PAUSED: 'paused',
    STOPPED: 'stopped',
    DISCARDED: 'discarded',
};

export function recordingsDir() {
    return GLib.build_filenamev([GLib.get_home_dir(), 'Will', 'Recordings']);
}

function newId() {
    const now = GLib.DateTime.new_now_local();
    const rand = GLib.random_int_range(0, 0x10000).toString(16).padStart(4, '0');
    return `rec-${now.format('%Y%m%d-%H%M%S')}-${rand}`;
}

function clock(seconds) {
    const s = Math.max(0, Math.floor(seconds));
    return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
}

function deleteTree(file) {
    try {
        const children = file.enumerate_children('standard::name,standard::type',
            Gio.FileQueryInfoFlags.NOFOLLOW_SYMLINKS, null);
        let info;
        while ((info = children.next_file(null))) {
            const child = file.get_child(info.get_name());
            if (info.get_file_type() === Gio.FileType.DIRECTORY)
                deleteTree(child);
            else
                child.delete(null);
        }
        children.close(null);
    } catch (e) {
        if (!e.matches(Gio.IOErrorEnum, Gio.IOErrorEnum.NOT_DIRECTORY))
            console.warn(`Wisp recorder: ${e.message}`);
    }
    try {
        file.delete(null);
    } catch {}
}

// ---------------------------------------------------------------------------
// The red button in the top bar while a recording runs.

const RecordButton = GObject.registerClass(
class RecordButton extends PanelMenu.Button {
    _init(recorder) {
        super._init(0.5, 'Skill recording', false);
        this._recorder = recorder;
        this.add_style_class_name('wisp-rec-button');

        const box = new St.BoxLayout({style_class: 'wisp-rec-box', y_align: Clutter.ActorAlign.CENTER});
        this._dot = new St.Widget({style_class: 'wisp-rec-dot', y_align: Clutter.ActorAlign.CENTER});
        this._time = new St.Label({style_class: 'wisp-rec-time', text: '0:00', y_align: Clutter.ActorAlign.CENTER});
        this._mic = new St.Icon({
            icon_name: 'audio-input-microphone-symbolic',
            style_class: 'wisp-rec-mic',
            y_align: Clutter.ActorAlign.CENTER,
        });
        box.add_child(this._dot);
        box.add_child(this._time);
        box.add_child(this._mic);
        this.add_child(box);

        const stop = new PopupMenu.PopupMenuItem('Stop and check');
        stop.add_style_class_name('wisp-rec-stop');
        stop.connect('activate', () => this._recorder.stop());
        this.menu.addMenuItem(stop);
        this._pause = new PopupMenu.PopupMenuItem('Pause');
        this._pause.connect('activate', () => this._recorder.togglePause());
        this.menu.addMenuItem(this._pause);
        this._mute = new PopupMenu.PopupMenuItem('Turn the microphone off');
        this._mute.connect('activate', () => this._recorder.toggleMic());
        this.menu.addMenuItem(this._mute);
        this.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        const away = new PopupMenu.PopupMenuItem('Throw this recording away');
        away.connect('activate', () => this._recorder.discard());
        this.menu.addMenuItem(away);
        this._steps = new PopupMenu.PopupMenuItem('', {reactive: false});
        this._steps.add_style_class_name('wisp-rec-count');
        this.menu.addMenuItem(this._steps);
    }

    sync({state, seconds, steps, micOn, micFound}) {
        this._time.text = state === RecState.STARTING ? 'Get ready' : clock(seconds);
        if (state === RecState.PAUSED)
            this.add_style_pseudo_class('paused');
        else
            this.remove_style_pseudo_class('paused');
        this._pause.label.text = state === RecState.PAUSED ? 'Go on recording' : 'Pause';
        this._mic.visible = micFound && micOn;
        this._mute.visible = micFound;
        this._mute.label.text = micOn ? 'Turn the microphone off' : 'Turn the microphone on';
        this._steps.label.text = steps === 1 ? '1 step so far' : `${steps} steps so far`;
    }

    blink(on) {
        this._dot.opacity = on ? 255 : 90;
    }
});

// ---------------------------------------------------------------------------

export class Recorder {
    /**
     * @param {object} host - onStopped(id, pid): open the recording in the
     *   Wisp app (pid: the Wisp window that started it, or 0);
     *   windowForPid(pid): that window, if it is still open.
     */
    constructor(host) {
        this._host = host;
        this._state = RecState.IDLE;
        this._id = '';
        this._lastId = '';
    }

    get active() {
        return [RecState.STARTING, RecState.RECORDING, RecState.PAUSED].includes(this._state);
    }

    /** What the Wisp app asks while it waits (RecordingState on D-Bus). */
    status() {
        return {
            state: this._state,
            id: this._id || this._lastId,
            seconds: Math.floor(this._activeSeconds()),
            steps: this._steps?.length ?? 0,
        };
    }

    // --- Start, pause, stop ------------------------------------------------

    /**
     * Start a new recording; returns its id ('' if one already runs, or the
     * screen is locked: StartRecording is refused there, EXT-02).
     */
    start(pid = 0) {
        if (this.active || Main.sessionMode.isLocked)
            return '';
        this._id = newId();
        this._dir = Gio.File.new_for_path(GLib.build_filenamev([recordingsDir(), this._id]));
        try {
            this._dir.get_child('shots').make_directory_with_parents(null);
        } catch (e) {
            logError(e, 'Wisp recorder: could not make the recording folder');
            this._id = '';
            return '';
        }
        this._pid = pid;
        this._steps = [];
        this._voice = []; // {file, start, end}
        this._shots = 0;
        this._lastShotAt = 0;
        this._typing = null;
        this._micOn = true;
        this._micFound = !!(GLib.find_program_in_path('pw-record') || GLib.find_program_in_path('arecord'));
        this._startedAt = null;
        this._started = GLib.DateTime.new_now_local();
        this._pausedFor = 0;
        this._pausedAt = 0;
        this._dirty = false;
        this._state = RecState.STARTING;

        // The Wisp window that asked steps aside, so the desktop shows.
        const win = pid ? this._host.windowForPid(pid) : null;
        if (win?.can_minimize())
            win.minimize();

        this._button = new RecordButton(this);
        Main.panel.addToStatusArea('wisp-recording', this._button, 0, 'right');
        this._sync();
        this._countdown(COUNTDOWN);

        this._lockId = Main.sessionMode.connect('updated', () => this._onSessionUpdated());
        return this._id;
    }

    // The extension stays on while the screen is locked (EXT-02, D-4.07-4).
    // On lock a recording pauses, one still counting down is dropped, and
    // the red button hides. On unlock the button comes back and the
    // recording stays paused until the user goes on from it.
    _onSessionUpdated() {
        if (!Main.sessionMode.isLocked) {
            this._button?.show();
            return;
        }
        if (this._state === RecState.STARTING) {
            this.discard({quiet: true});
            return;
        }
        if (this._state === RecState.RECORDING)
            this.togglePause();
        this._button?.menu.close();
        this._button?.hide();
        this._toastActor?.destroy();
        this._toastActor = null;
    }

    _countdown(n) {
        this._toast(n > 0 ? `Recording starts in ${n}` : 'Recording. Show Will the job, and talk if you like.\nPress the red button at the top to stop.',
            n > 0 ? 900 : 3200);
        if (n > 0) {
            this._countId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 1000, () => {
                this._countId = 0;
                if (this._state === RecState.STARTING)
                    this._countdown(n - 1);
                return GLib.SOURCE_REMOVE;
            });
            return;
        }
        // Never begins on the lock screen (EXT-02).
        if (Main.sessionMode.isLocked) {
            this.discard({quiet: true});
            return;
        }
        this._begin();
    }

    _begin() {
        this._state = RecState.RECORDING;
        this._startedAt = GLib.get_monotonic_time();
        this._buttons = global.get_pointer()[2];
        // A text box that already has the keyboard: what it holds now is
        // the "before" of anything typed into it.
        this._onText();
        this._pollId = GLib.timeout_add(GLib.PRIORITY_HIGH, POLL_MS, () => this._poll());
        this._filterId = Clutter.Event.add_filter(global.stage, event => this._onEvent(event));
        this._surroundId = Main.inputMethod.connect('surrounding-text-set', () => this._onText());
        this._windowId = global.display.connect('window-created', (_d, win) => this._onWindow(win));
        this._micStart();
        this._tickId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 500, () => this._tick());
        this._ticks = 0;
        this._sync();
    }

    togglePause() {
        if (this._state === RecState.RECORDING) {
            this._flushTyping();
            this._state = RecState.PAUSED;
            this._pausedAt = GLib.get_monotonic_time();
            this._micStop();
            this._save();
        } else if (this._state === RecState.PAUSED) {
            if (Main.sessionMode.isLocked)
                return;
            this._pausedFor += GLib.get_monotonic_time() - this._pausedAt;
            this._pausedAt = 0;
            this._state = RecState.RECORDING;
            this._micStart();
        }
        this._sync();
    }

    toggleMic() {
        this._micOn = !this._micOn;
        if (this._state === RecState.RECORDING) {
            if (this._micOn)
                this._micStart();
            else
                this._micStop();
        }
        this._sync();
    }

    /** Stop and hand the recording to the Wisp app to check. */
    async stop() {
        if (!this.active)
            return false;
        if (this._state === RecState.STARTING) {
            this.discard();
            return false;
        }
        this._flushTyping();
        this._unhook();
        if (this._pausedAt)
            this._pausedFor += GLib.get_monotonic_time() - this._pausedAt;
        this._pausedAt = 0;
        this._ended = GLib.DateTime.new_now_local();
        this._seconds = this._activeSeconds();
        await this._micStop();
        await this._pending;
        // Thrown away, stopped twice, or the extension turned off meanwhile:
        // that one already finished it (EXT-23).
        if (this._state !== RecState.RECORDING && this._state !== RecState.PAUSED)
            return false;
        this._save();
        const id = this._id;
        const pid = this._pid;
        this._finish(RecState.STOPPED);
        this._host.onStopped(id, pid);
        return true;
    }

    /**
     * Throw the recording away: nothing is kept. `quiet`: no "thrown away"
     * message (the screen locked during the countdown, or log-out).
     */
    discard({quiet = false} = {}) {
        if (!this.active)
            return;
        this._unhook();
        this._micStop();
        const dir = this._dir;
        this._finish(RecState.DISCARDED);
        // Screenshots still being written finish first.
        (this._pending ?? Promise.resolve()).finally(() => deleteTree(dir));
        if (!quiet)
            this._toast('Recording thrown away', 1600);
        this._bringBackWindow();
    }

    // The Wisp window that stepped aside when the recording started.
    _bringBackWindow() {
        const win = this._pid ? this._host.windowForPid(this._pid) : null;
        if (!win)
            return;
        win.unminimize();
        // Behind the lock screen it waits; it is there after unlock.
        if (!Main.sessionMode.isLocked)
            Main.activateWindow(win);
    }

    _finish(state) {
        this._button?.destroy();
        this._button = null;
        if (this._lockId)
            Main.sessionMode.disconnect(this._lockId);
        this._lockId = 0;
        if (this._countId)
            GLib.source_remove(this._countId);
        this._countId = 0;
        this._lastId = this._id;
        this._id = '';
        this._state = state;
    }

    _unhook() {
        if (this._pollId)
            GLib.source_remove(this._pollId);
        this._pollId = 0;
        if (this._surroundId)
            Main.inputMethod.disconnect(this._surroundId);
        this._surroundId = 0;
        if (this._filterId)
            Clutter.Event.remove_filter(this._filterId);
        this._filterId = 0;
        if (this._windowId)
            global.display.disconnect(this._windowId);
        this._windowId = 0;
        if (this._tickId)
            GLib.source_remove(this._tickId);
        this._tickId = 0;
    }

    destroy() {
        // The extension going away (log out, or turned off; a screen lock
        // no longer does this, EXT-02): keep what was recorded so far
        // rather than lose it, and give back the window that stepped aside.
        if (this.active && this._state !== RecState.STARTING) {
            this._flushTyping();
            this._unhook();
            this._ended = GLib.DateTime.new_now_local();
            this._seconds = this._activeSeconds();
            this._micStop();
            this._save();
            this._finish(RecState.STOPPED);
            this._bringBackWindow();
        } else if (this.active) {
            this.discard({quiet: true});
        }
        this._toastActor?.destroy();
        this._toastActor = null;
    }

    _activeSeconds() {
        if (!this._startedAt)
            return 0;
        const now = this._pausedAt || GLib.get_monotonic_time();
        return (now - this._startedAt - this._pausedFor) / 1e6;
    }

    // Seconds on the recording's own clock (pauses included), shared by
    // the steps and the voice pieces so they line up.
    _t() {
        return this._startedAt ? Math.round((GLib.get_monotonic_time() - this._startedAt) / 1e4) / 100 : 0;
    }

    _tick() {
        this._ticks++;
        this._button?.blink(this._state !== RecState.RECORDING || this._ticks % 2 === 0);
        this._sync();
        if (this._state === RecState.RECORDING && this._activeSeconds() >= MAX_SECONDS) {
            this._toast('Recordings stop after 30 minutes', 2500);
            this.stop().catch(logError);
            return GLib.SOURCE_REMOVE;
        }
        if (this._dirty && this._ticks % (SAVE_EVERY_S * 2) === 0)
            this._save();
        return GLib.SOURCE_CONTINUE;
    }

    _sync() {
        this._button?.sync({
            state: this._state,
            seconds: this._activeSeconds(),
            steps: this._steps?.length ?? 0,
            micOn: this._micOn,
            micFound: this._micFound,
        });
    }

    // --- What happens on screen ---------------------------------------------

    // Clicks: the pointer's buttons, read every POLL_MS.
    _poll() {
        if (this._state !== RecState.RECORDING)
            return GLib.SOURCE_CONTINUE;
        try {
            const [x, y, mods] = global.get_pointer();
            for (const [mask, button] of BUTTONS) {
                if ((mods & mask) && !(this._buttons & mask))
                    this._onClick(x, y, button);
            }
            this._buttons = mods;
            // The text box lost the keyboard: what was typed is one step.
            if (this._typing && this._typing.focus !== 'shell' &&
                Main.inputMethod._currentFocus !== this._typing.focus)
                this._flushTyping(true);
        } catch (e) {
            logError(e, 'Wisp recorder');
        }
        return GLib.SOURCE_CONTINUE;
    }

    // Keys typed into GNOME itself (overview search, the spotlight).
    _onEvent(event) {
        // A key the input method hands back comes round a second time.
        if (this._state === RecState.RECORDING && event.type() === Clutter.EventType.KEY_PRESS &&
            !(event.get_flags() & Clutter.EventFlags.FLAG_INPUT_METHOD)) {
            try {
                this._onShellKey(event);
            } catch (e) {
                logError(e, 'Wisp recorder');
            }
        }
        // Only watching: every event goes on as usual.
        return Clutter.EVENT_PROPAGATE;
    }

    /** A key the extension handles itself, such as Super (extension.js). */
    noteKey(keys) {
        if (this._state !== RecState.RECORDING)
            return;
        this._flushTyping();
        this._addStep({kind: 'keys', keys, app: 'GNOME', window: Main.overview.visible ? 'Activities overview' : 'Desktop'}, false);
    }

    _ownActor(actor) {
        for (let a = actor; a; a = a.get_parent()) {
            if (a === this._button?.container || a === this._button?.menu.actor)
                return true;
        }
        return false;
    }

    // Where a point is: the app and window under it, or a part of GNOME.
    _placeAt(x, y, actor) {
        for (let a = actor; a; a = a.get_parent()) {
            if (a instanceof Meta.WindowActor)
                return this._windowPlace(a.meta_window, x, y);
        }
        if (Main.overview.visible)
            return {app: 'GNOME', window: 'Activities overview'};
        const [, py] = Main.panel.get_transformed_position();
        if (y >= py && y < py + Main.panel.height)
            return {app: 'GNOME', window: 'Top bar'};
        return {app: 'GNOME', window: 'Desktop'};
    }

    _windowPlace(win, x = null, y = null) {
        const app = Shell.WindowTracker.get_default().get_window_app(win);
        const place = {app: app?.get_name() ?? win.get_wm_class() ?? 'An app', window: win.get_title() ?? ''};
        if (x !== null) {
            const rect = win.get_frame_rect();
            place.in_window = [Math.round(x - rect.x), Math.round(y - rect.y)];
            place.window_size = [rect.width, rect.height];
        }
        return place;
    }

    _onClick(x, y, button) {
        const actor = global.stage.get_actor_at_pos(Clutter.PickMode.REACTIVE, x, y);
        if (this._ownActor(actor))
            return;
        const now = GLib.get_monotonic_time() / 1000;
        const last = this._steps[this._steps.length - 1];
        // The second click of a double click joins the first.
        if (last?.kind === 'click' && !last.double && last.button === button &&
            now - this._lastClickAt < DOUBLE_CLICK_MS && Math.hypot(last.x - x, last.y - y) < 8) {
            last.double = true;
            this._lastClickAt = 0;
            this._dirty = true;
            return;
        }
        this._lastClickAt = now;
        this._flushTyping();
        this._addStep({kind: 'click', button, x: Math.round(x), y: Math.round(y), ...this._placeAt(x, y, actor)}, true);
    }

    _onShellKey(event) {
        const sym = event.get_key_symbol();
        if (MODIFIER_KEYS.has(sym))
            return;
        const mods = event.get_state();
        const ctrl = (mods & Clutter.ModifierType.CONTROL_MASK) !== 0;
        const alt = (mods & Clutter.ModifierType.MOD1_MASK) !== 0;
        const shift = (mods & Clutter.ModifierType.SHIFT_MASK) !== 0;
        const named = KEY_NAMES.get(sym);
        const char = event.get_key_unicode();
        const place = {app: 'GNOME', window: Main.overview.visible ? 'Activities overview' : 'GNOME'};

        if (!ctrl && !alt && !named && char && char >= ' ') {
            if (this._typing && this._typing.focus !== 'shell')
                this._flushTyping();
            this._typing ??= {focus: 'shell', hidden: false, before: '', text: '', t: this._t(), place};
            this._typing.text = (this._typing.text + char).slice(-MAX_TEXT);
            return;
        }
        if (sym === Clutter.KEY_BackSpace && this._typing?.focus === 'shell') {
            this._typing.text = this._typing.text.slice(0, -1);
            return;
        }
        const name = named ?? (char && char > ' ' ? char.toUpperCase() : Clutter.keyval_name(sym) ?? '');
        if (!name)
            return;
        const keys = [ctrl && 'Ctrl', alt && 'Alt', shift && (ctrl || alt || named) && 'Shift', name]
            .filter(Boolean).join('+');
        this._flushTyping();
        const last = this._steps[this._steps.length - 1];
        // Arrow presses in a row become one step ("Down ×3").
        if (last?.kind === 'keys' && last.keys === keys && !SHOT_KEYS.has(name)) {
            last.times = (last.times ?? 1) + 1;
            this._dirty = true;
            return;
        }
        this._addStep({kind: 'keys', keys, ...place}, SHOT_KEYS.has(name));
    }

    // Typing in an app: the box's text, each time it changes.
    _onText() {
        if (this._state !== RecState.RECORDING || inputMethodFieldsMissing().length > 0)
            return;
        const im = Main.inputMethod;
        const focus = im._currentFocus;
        // Only app windows' boxes; GNOME's own are seen key by key.
        if (!focus || GObject.type_name_from_instance(focus) !== 'MetaWaylandTextInputFocus')
            return;
        const secret = SECRET_PURPOSES.has(im._purpose);
        const text = secret ? '' : (im._surroundingText ?? '').slice(0, MAX_TEXT);
        if (this._typing && (this._typing.focus !== focus || this._typing.hidden !== secret))
            this._flushTyping();
        if (!this._typing) {
            const win = global.display.focus_window;
            const place = win ? this._windowPlace(win) : {app: 'An app', window: ''};
            // The first text a box reports is what it held before typing.
            this._typing = {focus, hidden: secret, before: text, text, t: this._t(), place, changed: false};
            return;
        }
        if ((text !== this._typing.text || secret) && !this._typing.changed) {
            this._typing.changed = true;
            this._typing.t = this._t(); // the step is when typing began
        }
        this._typing.text = text;
    }

    _flushTyping(withShot = false) {
        const typing = this._typing;
        this._typing = null;
        if (!typing)
            return;
        const shell = typing.focus === 'shell';
        if (!shell && !typing.changed)
            return;
        if (shell && !typing.text)
            return;
        const step = {kind: 'type', ...typing.place};
        if (typing.hidden) {
            step.hidden = true;
        } else if (shell || (typing.text.startsWith(typing.before) && typing.text.length > typing.before.length)) {
            step.text = shell ? typing.text : typing.text.slice(typing.before.length);
        } else {
            step.box_now = typing.text; // what the box reads after the change
        }
        this._addStep(step, withShot, typing.t);
    }

    _onWindow(win) {
        if (this._state !== RecState.RECORDING)
            return;
        const type = win.get_window_type();
        if (type !== Meta.WindowType.NORMAL && type !== Meta.WindowType.DIALOG && type !== Meta.WindowType.MODAL_DIALOG)
            return;
        // Its title and app are only known once it shows.
        const id = win.connect('shown', () => {
            win.disconnect(id);
            if (this._state !== RecState.RECORDING)
                return;
            this._flushTyping();
            // Its picture a moment later, once it has drawn itself.
            this._addStep({kind: 'window', ...this._windowPlace(win)}, true, null, 400);
        });
    }

    // --- Steps and screenshots ----------------------------------------------

    _addStep(step, withShot, t = null, delayMs = 0) {
        if (this._steps.length >= MAX_STEPS) {
            if (!this._warnedFull)
                this._toast('This recording is full. Stop it and start a new one for the rest.', 3000);
            this._warnedFull = true;
            return;
        }
        step = {n: this._steps.length + 1, t: t ?? this._t(), ...step};
        this._steps.push(step);
        this._dirty = true;
        const now = GLib.get_monotonic_time() / 1000;
        if (withShot && this._shots < MAX_SHOTS && (delayMs || now - this._lastShotAt >= SHOT_GAP_MS)) {
            // The start message must not cover the first screenshot.
            this._toastActor?.destroy();
            this._toastActor = null;
            this._lastShotAt = now + delayMs;
            this._shots++;
            const name = `shots/${String(step.n).padStart(4, '0')}.png`;
            step.shot = name;
            const shoot = () => this._screenshot(name).catch(e => {
                delete step.shot;
                console.warn(`Wisp recorder: screenshot failed: ${e.message}`);
            });
            const shot = delayMs
                ? new Promise(resolve => {
                    GLib.timeout_add(GLib.PRIORITY_DEFAULT, delayMs, () => {
                        shoot().then(resolve);
                        return GLib.SOURCE_REMOVE;
                    });
                })
                : shoot();
            this._pending = Promise.all([this._pending, shot]);
        }
        this._sync();
    }

    _screenshot(name) {
        return new Promise((resolve, reject) => {
            const file = this._dir.resolve_relative_path(name);
            const stream = file.replace(null, false, Gio.FileCreateFlags.NONE, null);
            const shooter = new Shell.Screenshot();
            shooter.screenshot(false, stream, (obj, res) => {
                try {
                    obj.screenshot_finish(res);
                    stream.close(null);
                    resolve();
                } catch (e) {
                    try {
                        stream.close(null);
                    } catch {}
                    reject(e);
                }
            });
        });
    }

    // --- The microphone -------------------------------------------------------

    _micStart() {
        if (!this._micOn || !this._micFound || this._mic)
            return;
        const n = this._voice.length + 1;
        const path = this._dir.get_child(`voice-${n}.wav`).get_path();
        const argv = GLib.find_program_in_path('pw-record')
            ? ['pw-record', '--rate', '16000', '--channels', '1', '--format', 's16', path]
            : ['arecord', '-q', '-f', 'S16_LE', '-r', '16000', '-c', '1', path];
        try {
            const proc = Gio.Subprocess.new(argv, Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_SILENCE);
            const piece = {file: `voice-${n}.wav`, start: this._t(), end: null};
            this._voice.push(piece);
            const mic = {proc, piece};
            this._mic = mic;
            // A recorder that quits by itself found no microphone.
            proc.wait_async(null, () => {
                if (this._mic !== mic)
                    return;
                this._mic = null;
                piece.end = this._t();
                this._micFound = this._wavSize(piece.file) > 44;
                if (!this._micFound)
                    this._toast('No microphone found. The steps and screenshots are still recorded.', 2600);
                this._sync();
            });
        } catch (e) {
            console.warn(`Wisp recorder: no microphone recording: ${e.message}`);
            this._micFound = false;
        }
    }

    _micStop() {
        const mic = this._mic;
        this._mic = null;
        if (!mic)
            return Promise.resolve();
        mic.piece.end = this._t();
        return new Promise(resolve => {
            // SIGINT lets pw-record and arecord finish the WAV header.
            mic.proc.send_signal(2);
            const timeout = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 3000, () => {
                mic.proc.force_exit();
                resolve();
                return GLib.SOURCE_REMOVE;
            });
            mic.proc.wait_async(null, () => {
                GLib.source_remove(timeout);
                resolve();
            });
        });
    }

    // --- The record ---------------------------------------------------------------

    _save() {
        if (!this._dir)
            return;
        const monitor = Main.layoutManager.primaryMonitor;
        const data = {
            version: VERSION,
            id: this._id,
            name: '',
            started: this._started.format_iso8601(),
            ended: this._ended?.format_iso8601() ?? null,
            seconds: Math.round(this._seconds ?? this._activeSeconds()),
            screen: {width: global.stage.width, height: global.stage.height,
                scale: monitor?.geometry_scale ?? 1},
            mic: this._micFound,
            // Only pieces the microphone really wrote (a missing device
            // leaves nothing, or a bare 44-byte WAV header).
            voice: this._voice.filter(v => this._mic?.piece === v || this._wavSize(v.file) > 44),
            steps: this._steps,
        };
        try {
            const bytes = new TextEncoder().encode(JSON.stringify(data, null, 1));
            this._dir.get_child('recording.json').replace_contents(bytes, null, false,
                Gio.FileCreateFlags.REPLACE_DESTINATION, null);
            this._dirty = false;
        } catch (e) {
            logError(e, 'Wisp recorder: could not save the recording');
        }
    }

    _wavSize(name) {
        try {
            return this._dir.get_child(name).query_info('standard::size', Gio.FileQueryInfoFlags.NONE, null).get_size();
        } catch {
            return 0;
        }
    }

    // --- A message in the middle of the screen -----------------------------------

    _toast(text, ms) {
        // Nothing of Wisp's shows over the lock screen (EXT-02).
        if (Main.sessionMode.isLocked)
            return;
        this._toastActor?.destroy();
        const label = new St.Label({style_class: 'wisp-rec-toast', text});
        label.clutter_text.line_wrap = true;
        Main.uiGroup.add_child(label);
        const monitor = Main.layoutManager.primaryMonitor;
        label.set_position(
            monitor.x + Math.round((monitor.width - label.width) / 2),
            monitor.y + Math.round(monitor.height * 0.4));
        label.opacity = 0;
        label.ease({opacity: 255, duration: 160, mode: Clutter.AnimationMode.EASE_OUT_QUAD});
        this._toastActor = label;
        let id = GLib.timeout_add(GLib.PRIORITY_DEFAULT, ms, () => {
            id = 0;
            if (this._toastActor === label) {
                label.ease({
                    opacity: 0, duration: 200, mode: Clutter.AnimationMode.EASE_IN_QUAD,
                    onComplete: () => {
                        label.destroy();
                        if (this._toastActor === label)
                            this._toastActor = null;
                    },
                });
            }
            return GLib.SOURCE_REMOVE;
        });
        label.connect('destroy', () => {
            if (id)
                GLib.source_remove(id);
        });
    }
}
