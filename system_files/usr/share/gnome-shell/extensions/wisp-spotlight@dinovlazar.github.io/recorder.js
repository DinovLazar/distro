// Skill recording (Phase 4.07): show Will a job so he can learn it.
//
// While a recording runs, Wisp keeps (D-4.07-1):
//   - a screenshot at each click, after typing, and when a window opens,
//   - a list of what was clicked (where, in which app and window), what was
//     typed into which box, and which windows opened,
//   - what the user says out loud (the microphone, in short WAV pieces).
//
// One screen (D-4.07-6): a recording takes the screen the pointer is on when
// it starts. Clicks, opening windows and typing in apps on other screens are
// not steps, and the screenshots show that screen alone (GAP2-04). Every
// other screen shows a small "Use this screen instead" button that moves the
// recording there. When screens come and go, the recording keeps its screen,
// or moves to the one that now holds its middle, the pointer's, or the main.
//
// How, on Wayland: a click or key meant for an app window goes straight to
// the app, past any event filter the shell has. So clicks come from the
// pointer's button state, read 50 times a second while recording; typing
// comes from GNOME's input method, which every text box tells what it holds
// (its "surrounding text") and what kind of box it is. Keys that never
// reach a text box (Enter, shortcuts in an app) can't be seen; the
// screenshots show what they did, and the user can say them out loud. Keys
// typed into GNOME itself are seen; only the Wisp spotlight's and the
// overview's search text is written down (see the privacy rules).
// Nothing leaves the PC here. When the user stops, the Wisp app opens the
// recording so they can check every step before anything goes to Will
// (D-4.07-3); recordings stay on the PC afterwards.
//
// Each recording is a folder in ~/Will/Recordings/<id>/ (Will's agent folder,
// Phase 6.01; it was ~/.local/share/wisp/recordings, now a link to it):
//   recording.json   the steps (format: version 1, see _record())
//   shots/0001.png   one screenshot per step that has one
//   voice-1.wav ...  the microphone, one file per stretch between pauses
// Places are in GNOME's layout points. Each step keeps the recorded screen
// as `monitor` {x, y, width, height}, and a click's x/y count from that
// screen's top-left corner (GAP2-05); `screen` at the top is the recorded
// screen at the last save. Older recordings have neither: their x/y are
// on the whole desktop, and `screen` is the desktop's size.
//
// Privacy rules kept here:
//   - typing in a password or PIN box is never written down (GNOME's input
//     method knows the box's purpose), only "typed a password"; a box whose
//     purpose can't be read counts as one;
//   - in GNOME's own boxes only the spotlight and the overview search are
//     written down. Anything typed elsewhere in GNOME, such as the admin
//     (polkit), keyring and Wi-Fi password dialogs, is only "typed a
//     password", or "typed in" for a box that is not a password box (the
//     run dialog, a network name: `password: false` on the step) (EXT-01,
//     SEC-09), and no screenshot is taken while such a dialog is open;
//   - clicks, opening windows and typing in apps count only on the recorded
//     screen, and only that screen is in the pictures (D-4.07-6). Keys and
//     typing in GNOME itself (the Super bar, the overview) count on any
//     screen;
//   - clicks on the recording button itself are not steps;
//   - the recording pauses by itself when the screen locks, one still
//     counting down is dropped, and none starts on the lock screen;
//   - the red button in the top bar shows the whole time, on the main
//     screen like GNOME's top bar (D-2.05-8); it hides only on the lock
//     screen, where the recording is paused anyway;
//   - the folder is the user's alone (0700) and the files the shell writes
//     are 0600 (SEC-23).

import Atk from 'gi://Atk';
import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import Gio from 'gi://Gio';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as ModalDialog from 'resource:///org/gnome/shell/ui/modalDialog.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';

import {blinkAllowed} from './dots.js';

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

// GNOME's own dialogs: the admin (polkit), keyring, Wi-Fi password ones...
const SYSTEM_DIALOG = {app: 'GNOME', window: 'System dialog'};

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

function rectOf(m) {
    return {x: m.x, y: m.y, width: m.width, height: m.height};
}

// Throwing a recording away: `rm -rf` in its own process, so a folder full
// of screenshots never stalls the shell (PERF-17). Only a rec-* folder
// right inside ~/Will/Recordings is ever removed.
function removeRecording(dir) {
    const path = dir?.get_path();
    const home = Gio.File.new_for_path(recordingsDir()).get_path();
    if (!path || dir.get_parent()?.get_path() !== home || !dir.get_basename().startsWith('rec-')) {
        console.warn(`Wisp recorder: not removing ${path}`);
        return;
    }
    try {
        const proc = Gio.Subprocess.new(['rm', '-rf', '--', path], Gio.SubprocessFlags.NONE);
        proc.wait_check_async(null, (p, res) => {
            try {
                p.wait_check_finish(res);
            } catch (e) {
                console.warn(`Wisp recorder: could not remove ${path}: ${e.message}`);
            }
        });
    } catch (e) {
        console.warn(`Wisp recorder: could not remove ${path}: ${e.message}`);
    }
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
        // What the button shows, in words for screen readers (A11Y-16).
        const name = state === RecState.STARTING
            ? 'Skill recording, getting ready'
            : `Skill recording, ${clock(seconds)}${state === RecState.PAUSED ? ', paused' : ''}`;
        if (this.accessible_name !== name)
            this.accessible_name = name;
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
        this._stopping = false;
        this._monitor = null; // the recorded screen: {index, x, y, width, height}
        this._switches = []; // "Use this screen instead", one per other screen
        this._delayed = new Set(); // window pictures waiting for their moment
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
        // D-4.07-6: the screen with the pointer is the one recorded.
        const lm = Main.layoutManager;
        const monitor = lm.monitors[global.display.get_current_monitor()] ?? lm.primaryMonitor;
        if (!monitor) {
            console.warn('Wisp recorder: no screen to record');
            return '';
        }
        this._id = newId();
        this._dir = Gio.File.new_for_path(GLib.build_filenamev([recordingsDir(), this._id]));
        try {
            this._dir.get_child('shots').make_directory_with_parents(null);
        } catch (e) {
            logError(e, 'Wisp recorder: could not make the recording folder');
            this._id = '';
            return '';
        }
        // SEC-23: screenshots, typing and voice are the user's alone.
        try {
            this._dir.set_attribute_uint32('unix::mode', 0o700, Gio.FileQueryInfoFlags.NOFOLLOW_SYMLINKS, null);
        } catch (e) {
            console.warn(`Wisp recorder: could not make the recording folder private: ${e.message}`);
        }
        this._pid = pid;
        this._steps = [];
        this._voice = []; // {file, start, end, size once it has ended}
        this._shots = 0;
        this._lastShotAt = 0;
        this._typing = null;
        this._micOn = true;
        this._micFound = !!(GLib.find_program_in_path('pw-record') || GLib.find_program_in_path('arecord'));
        this._startedAt = null;
        this._started = GLib.DateTime.new_now_local();
        this._ended = null;
        this._seconds = null;
        this._pausedFor = 0;
        this._pausedAt = 0;
        this._dirty = false;
        this._warnedFull = false;
        this._stopping = false;
        this._pending = Promise.resolve(); // screenshots being written
        this._saving = Promise.resolve(); // saves of recording.json, one after another
        this._saveCancel = new Gio.Cancellable();
        this._lastRect = null;
        this._setMonitor(monitor);
        this._state = RecState.STARTING;

        // The Wisp window that asked steps aside, so the desktop shows.
        const win = pid ? this._host.windowForPid(pid) : null;
        if (win?.can_minimize())
            win.minimize();

        this._button = new RecordButton(this);
        Main.panel.addToStatusArea('wisp-recording', this._button, 0, 'right');
        this._watchMonitors();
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
            this._buildSwitches();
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
        // "Use this screen instead" sits in top chrome, above the lock
        // screen: it goes too, and comes back after unlock.
        this._dropSwitches();
        this._toastActor?.destroy();
        this._toastActor = null;
    }

    _countdown(n) {
        // GAP2-10: the count shows on the recorded screen, and says which
        // screen when there are several; the red button is on the main one.
        const lm = Main.layoutManager;
        const several = lm.monitors.length > 1;
        const onMain = !this._monitor || this._monitor.index === lm.primaryIndex;
        const stopLine = onMain
            ? 'Press the red button at the top to stop.'
            : 'Press the red button in the top bar of your main screen to stop.';
        const started = `Recording. Show Will the job, and talk if you like.\n${stopLine}`;
        this._toast(n > 0
            ? several ? `Recording this screen in ${n}` : `Recording starts in ${n}`
            : started,
        n > 0 ? 900 : 3200);
        if (n > 0) {
            // Read out once, not every second (A11Y-16).
            if (n === COUNTDOWN)
                this._announce(`Recording starts in ${n}`, true);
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
        this._announce(started.replace('\n', ' '), true);
        this._begin();
    }

    _begin() {
        this._state = RecState.RECORDING;
        this._startedAt = GLib.get_monotonic_time();
        // A text box that already has the keyboard: what it holds now is
        // the "before" of anything typed into it.
        this._onText();
        this._startPoll();
        this._filterId = Clutter.Event.add_filter(global.stage, event => this._onEvent(event));
        this._surroundId = Main.inputMethod.connect('surrounding-text-set', () => this._onText());
        this._windowId = global.display.connect('window-created', (_d, win) => this._onWindow(win));
        this._micStart();
        this._tickId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 500, () => this._tick());
        this._ticks = 0;
        this._sync();
    }

    togglePause() {
        if (this._stopping)
            return;
        if (this._state === RecState.RECORDING) {
            this._flushTyping();
            this._state = RecState.PAUSED;
            this._pausedAt = GLib.get_monotonic_time();
            this._stopPoll();
            this._micStop();
            this._save();
            this._announce('Recording paused');
        } else if (this._state === RecState.PAUSED) {
            if (Main.sessionMode.isLocked)
                return;
            this._pausedFor += GLib.get_monotonic_time() - this._pausedAt;
            this._pausedAt = 0;
            this._state = RecState.RECORDING;
            this._startPoll();
            this._micStart();
            this._announce('Recording again', true);
        }
        this._sync();
    }

    toggleMic() {
        // Stopping: the last voice piece is being closed, none may start.
        if (this._stopping)
            return;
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
        if (!this.active || this._stopping)
            return false;
        if (this._state === RecState.STARTING) {
            this.discard();
            return false;
        }
        // EXT-24: claimed at once, so a second Stop (the menu, the app, the
        // Super bar, the 30-minute limit) does nothing while this one waits.
        this._stopping = true;
        // From the top bar, which outlives the red button: the button goes
        // in _finish, and a screen reader may drop words from a gone actor
        // (A11Y-16).
        this._announce('Recording stopped', false, Main.panel);
        const id = this._id;
        const pid = this._pid;
        try {
            this._flushTyping();
            this._unhook();
            this._dropSwitches();
            if (this._pausedAt)
                this._pausedFor += GLib.get_monotonic_time() - this._pausedAt;
            this._pausedAt = 0;
            this._ended = GLib.DateTime.new_now_local();
            this._seconds = this._activeSeconds();
            await this._micStop();
            await this._pending;
            // The extension was turned off meanwhile: destroy() saved it.
            if (this._id !== id)
                return false;
            this._save();
            await this._saving;
        } catch (e) {
            // A failure must not leave it half stopped, with a red button
            // whose menu does nothing (EXT-24): it ends here, and what was
            // saved goes to the app as usual.
            logError(e, 'Wisp recorder: could not stop cleanly');
            this._unhook();
        }
        if (this._id !== id)
            return false;
        this._finish(RecState.STOPPED);
        if (id)
            this._host.onStopped(id, pid);
        return true;
    }

    /**
     * Throw the recording away: nothing is kept. `quiet`: no "thrown away"
     * message (the screen locked during the countdown, or log-out).
     */
    discard({quiet = false} = {}) {
        if (!this.active || this._stopping)
            return;
        this._unhook();
        const dir = this._dir;
        // The microphone, screenshots and saves still being written finish
        // first, so nothing lands in the folder after it is gone.
        this._saveCancel?.cancel();
        const busy = Promise.all([this._micStop(), this._pending, this._saving]);
        // From the top bar: _finish destroys the red button right after.
        if (!quiet)
            this._announce('Recording thrown away', false, Main.panel);
        this._finish(RecState.DISCARDED);
        busy.catch(logError).then(() => removeRecording(dir));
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
        this._dropDelayedShots();
        this._button?.destroy();
        this._button = null;
        if (this._lockId)
            Main.sessionMode.disconnect(this._lockId);
        this._lockId = 0;
        if (this._countId)
            GLib.source_remove(this._countId);
        this._countId = 0;
        this._unwatchMonitors();
        this._stopping = false;
        this._lastId = this._id;
        this._id = '';
        this._state = state;
    }

    _unhook() {
        this._stopPoll();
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
            if (!this._stopping) {
                this._ended = GLib.DateTime.new_now_local();
                this._seconds = this._activeSeconds();
            }
            this._micStop();
            // It can't wait for the voice pieces to close: read their sizes
            // now, once, and save in one go (PERF-17 keeps this the only
            // blocking save).
            for (const v of this._voice)
                v.size ??= this._wavSize(v.file);
            // A window picture not taken yet never will be: its step is
            // saved without one.
            this._dropDelayedShots();
            this._save(true);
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
        // A steady dot with Reduced Motion or animations off, the same rule
        // as the taskbar dots (A11Y-16, D-2.03-2). The tick is 500 ms, so a
        // change of setting shows within one tick.
        const steady = this._state !== RecState.RECORDING || !blinkAllowed();
        this._button?.blink(steady || this._ticks % 2 === 0);
        this._sync();
        if (this._state === RecState.RECORDING && this._activeSeconds() >= MAX_SECONDS) {
            // Stop first: a message that fails (no screen at all) must not
            // keep the recording going (GAP2-06).
            this.stop().catch(logError);
            try {
                this._toast('Recordings stop after 30 minutes', 2500);
            } catch (e) {
                logError(e, 'Wisp recorder');
            }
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

    // --- The recorded screen (D-4.07-6) -------------------------------------

    _setMonitor(m) {
        this._monitor = m ? {index: m.index, ...rectOf(m)} : null;
        if (m)
            this._lastRect = rectOf(m);
    }

    _onRecordedMonitor(win) {
        return !!this._monitor && win.get_monitor() === this._monitor.index;
    }

    _watchMonitors() {
        this._monitorsId = Main.layoutManager.connect('monitors-changed', () => this._onMonitorsChanged());
        this._workAreasId = global.display.connect('workareas-changed', () => this._syncSwitches());
        this._buildSwitches();
    }

    _unwatchMonitors() {
        if (this._monitorsId)
            Main.layoutManager.disconnect(this._monitorsId);
        this._monitorsId = 0;
        if (this._workAreasId)
            global.display.disconnect(this._workAreasId);
        this._workAreasId = 0;
        this._dropSwitches();
    }

    // A screen came or went: keep the same screen if it is still there,
    // else the one that now holds its middle, the pointer's, or the main
    // one. With no screen at all there are no screenshots and no clicks
    // until one comes back.
    _onMonitorsChanged() {
        const was = this._monitor ?? this._lastRect;
        const lm = Main.layoutManager;
        const ms = lm.monitors;
        let m = null;
        if (was) {
            const cx = was.x + was.width / 2;
            const cy = was.y + was.height / 2;
            m = ms.find(o => o.x === was.x && o.y === was.y && o.width === was.width && o.height === was.height) ??
                ms.find(o => cx >= o.x && cx < o.x + o.width && cy >= o.y && cy < o.y + o.height) ?? null;
        }
        m ??= ms[global.display.get_current_monitor()] ?? lm.primaryMonitor ?? null;
        const moved = !!m && !!was && (m.x !== was.x || m.y !== was.y || m.width !== was.width || m.height !== was.height);
        this._setMonitor(m);
        this._buildSwitches();
        if (moved && !this._stopping)
            this._toast('Recording this screen now', 1600);
    }

    // "Use this screen instead" at the top of every other screen. One per
    // screen; the recorded one's is hidden, so a click never destroys the
    // button it came from.
    _buildSwitches() {
        this._dropSwitches();
        const lm = Main.layoutManager;
        if (!this.active || this._stopping || lm.monitors.length < 2 || Main.sessionMode.isLocked)
            return;
        for (const m of lm.monitors) {
            const index = m.index;
            const button = new St.Button({
                style_class: 'wisp-rec-switch',
                label: 'Use this screen instead',
                reactive: true,
            });
            button.connect('clicked', () => this._useMonitor(index));
            lm.addTopChrome(button);
            this._switches.push({button, index});
        }
        this._syncSwitches();
    }

    _syncSwitches() {
        const scale = St.ThemeContext.get_for_stage(global.stage).scale_factor;
        for (const {button, index} of this._switches) {
            // A screen just unplugged: its button goes with the rebuild that
            // 'monitors-changed' brings next.
            button.visible = index !== this._monitor?.index && index < Main.layoutManager.monitors.length;
            if (!button.visible)
                continue;
            const area = Main.layoutManager.getWorkAreaForMonitor(index);
            const [, width] = button.get_preferred_width(-1);
            button.set_position(
                area.x + Math.round((area.width - width) / 2),
                area.y + Math.round(12 * scale));
        }
    }

    _dropSwitches() {
        for (const {button} of this._switches)
            button.destroy();
        this._switches = [];
    }

    _useMonitor(index) {
        const m = Main.layoutManager.monitors[index];
        if (Main.sessionMode.isLocked || !m || !this.active || this._stopping || index === this._monitor?.index)
            return;
        this._flushTyping();
        this._setMonitor(m);
        this._syncSwitches();
        this._toast('Recording this screen now', 1600);
    }

    // --- What happens on screen ---------------------------------------------

    // Clicks are read every POLL_MS at high priority, so a quick click is
    // not missed (D-4.07-4). While paused nothing is read (PERF-17).
    _startPoll() {
        if (this._pollId)
            return;
        this._buttons = global.get_pointer()[2];
        this._pollId = GLib.timeout_add(GLib.PRIORITY_HIGH, POLL_MS, () => this._poll());
    }

    _stopPoll() {
        if (this._pollId)
            GLib.source_remove(this._pollId);
        this._pollId = 0;
    }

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
            // An app's text box lost the keyboard: what was typed is one
            // step. (GNOME's own boxes, 'shell' and 'shell-secret', end at
            // the next click, key or window.)
            if (this._typing && typeof this._typing.focus !== 'string' &&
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
        if (this._state !== RecState.RECORDING || this._stopping)
            return;
        this._flushTyping();
        this._addStep({kind: 'keys', keys, app: 'GNOME', window: Main.overview.visible ? 'Activities overview' : 'Desktop'}, false);
    }

    _ownActor(actor) {
        for (let a = actor; a; a = a.get_parent()) {
            if (a === this._button?.container || a === this._button?.menu.actor ||
                this._switches.some(s => s.button === a))
                return true;
        }
        return false;
    }

    // A GNOME dialog (admin password, keyring, Wi-Fi password...) is open.
    _systemDialogUp() {
        return Main.modalActorFocusStack.some(r => r.actor instanceof ModalDialog.ModalDialog);
    }

    // EXT-01 / SEC-09: may what is typed into GNOME itself be written down?
    // 'ok' only for the Wisp spotlight and the overview search. A password
    // box is 'password'; any other box, or a focus we can't tell, is
    // 'secret' (fail closed): kept out the same, only not called a password.
    _shellEntryKind() {
        const focus = global.stage.get_key_focus();
        if (focus instanceof Clutter.Text) {
            const parent = focus.get_parent();
            if (focus.password_char || parent instanceof St.PasswordEntry)
                return 'password';
            if ((parent instanceof St.Entry && parent.has_style_class_name('wisp-entry')) ||
                focus === Main.overview.searchEntry?.clutter_text)
                return 'ok';
            return 'secret';
        }
        // The overview hands a first key to its search box.
        return Main.overview.visible && !this._systemDialogUp() ? 'ok' : 'secret';
    }

    // Where a point is: the app and window under it, or a part of GNOME.
    _placeAt(x, y, actor) {
        for (let a = actor; a; a = a.get_parent()) {
            if (a instanceof Meta.WindowActor)
                return this._windowPlace(a.meta_window, x, y);
            if (a === Main.panel)
                return {app: 'GNOME', window: 'Top bar'};
            if (a instanceof ModalDialog.ModalDialog)
                return {...SYSTEM_DIALOG};
        }
        if (Main.overview.visible)
            return {app: 'GNOME', window: 'Activities overview'};
        // GAP2-15: the top bar only where it really is, not the same strip
        // at the top of another screen.
        const [px, py] = Main.panel.get_transformed_position();
        const [pw, ph] = Main.panel.get_transformed_size();
        if (x >= px && x < px + pw && y >= py && y < py + ph)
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
        // D-4.07-6: clicks on other screens (or with no screen) are not steps.
        const m = this._monitor;
        if (!m || x < m.x || y < m.y || x >= m.x + m.width || y >= m.y + m.height)
            return;
        const actor = global.stage.get_actor_at_pos(Clutter.PickMode.REACTIVE, x, y);
        if (this._ownActor(actor))
            return;
        // Kept from the recorded screen's top-left corner (GAP2-04).
        const rx = Math.round(x - m.x);
        const ry = Math.round(y - m.y);
        const now = GLib.get_monotonic_time() / 1000;
        const last = this._steps[this._steps.length - 1];
        // The second click of a double click joins the first.
        if (last?.kind === 'click' && !last.double && last.button === button &&
            now - this._lastClickAt < DOUBLE_CLICK_MS && Math.hypot(last.x - rx, last.y - ry) < 8) {
            last.double = true;
            this._lastClickAt = 0;
            this._dirty = true;
            return;
        }
        this._lastClickAt = now;
        this._flushTyping();
        this._addStep({kind: 'click', button, x: rx, y: ry, ...this._placeAt(x, y, actor)}, true);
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
        const place = this._systemDialogUp()
            ? {...SYSTEM_DIALOG}
            : {app: 'GNOME', window: Main.overview.visible ? 'Activities overview' : 'GNOME'};

        if (!ctrl && !alt && !named && char && char >= ' ') {
            const kind = this._shellEntryKind();
            if (kind !== 'ok') {
                // EXT-01 / SEC-09: a GNOME password box (admin, keyring,
                // Wi-Fi) or a box we can't vouch for. Only that something
                // was typed is kept; the key itself never is.
                const password = kind === 'password';
                if (this._typing && (this._typing.focus !== 'shell-secret' || this._typing.password !== password))
                    this._flushTyping();
                this._typing ??= {
                    focus: 'shell-secret', hidden: true, password, before: '', text: '', changed: true, t: this._t(), place,
                };
                return;
            }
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
        if (sym === Clutter.KEY_BackSpace && this._typing?.focus === 'shell-secret')
            return;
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
        if (this._state !== RecState.RECORDING || this._stopping || inputMethodFieldsMissing().length > 0)
            return;
        const im = Main.inputMethod;
        const focus = im._currentFocus;
        // Only app windows' boxes; GNOME's own are seen key by key.
        if (!focus || GObject.type_name_from_instance(focus) !== 'MetaWaylandTextInputFocus')
            return;
        // Fail closed (EXT-01): if GNOME's private purpose field ever goes
        // away or changes, every box counts as a password box.
        const purpose = im._purpose;
        const secret = typeof purpose !== 'number' || SECRET_PURPOSES.has(purpose);
        const text = secret ? '' : (im._surroundingText ?? '').slice(0, MAX_TEXT);
        if (this._typing && (this._typing.focus !== focus || this._typing.hidden !== secret))
            this._flushTyping();
        if (!this._typing) {
            const win = global.display.focus_window;
            // D-4.07-6: only boxes in windows on the recorded screen.
            if (!win || !this._onRecordedMonitor(win))
                return;
            const place = this._windowPlace(win);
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
        // GNOME's own boxes ('shell', 'shell-secret') are seen key by key.
        const shell = typeof typing.focus === 'string';
        if (!shell && !typing.changed)
            return;
        if (shell && !typing.hidden && !typing.text)
            return;
        const step = {kind: 'type', ...typing.place};
        if (typing.hidden) {
            step.hidden = true; // never its text
            // A GNOME box that is not a password box says so; without the
            // field a hidden step reads as a password, as before.
            if (shell && !typing.password)
                step.password = false;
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
            // D-4.07-6: windows on other screens are not steps.
            if (this._state !== RecState.RECORDING || this._stopping || !this._onRecordedMonitor(win))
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
        // The recorded screen at this step (GAP2-05): a click's x/y count
        // from its top-left corner.
        if (this._monitor)
            step.monitor = rectOf(this._monitor);
        this._steps.push(step);
        this._dirty = true;
        const now = GLib.get_monotonic_time() / 1000;
        // No picture without a screen, nor of a GNOME password dialog (EXT-01).
        if (withShot && this._monitor && !this._systemDialogUp() && this._shots < MAX_SHOTS &&
            (delayMs || now - this._lastShotAt >= SHOT_GAP_MS)) {
            // The start message must not cover the first screenshot.
            this._toastActor?.destroy();
            this._toastActor = null;
            this._lastShotAt = now + delayMs;
            this._shots++;
            const dir = this._dir;
            const id = this._id;
            const name = `shots/${String(step.n).padStart(4, '0')}.png`;
            step.shot = name;
            const noShot = () => {
                delete step.shot;
                this._dirty = true;
            };
            const shoot = () => {
                // Looked at again when it is taken: a window's picture comes
                // a moment later, and a dialog may have opened meanwhile.
                // Never after the recording ended or was thrown away.
                const m = this._monitor;
                if (!m || this._systemDialogUp() || this._dir !== dir || this._id !== id) {
                    noShot();
                    return Promise.resolve();
                }
                step.monitor = rectOf(m);
                return this._screenshot(dir, name, m).catch(e => {
                    noShot();
                    console.warn(`Wisp recorder: screenshot failed: ${e.message}`);
                });
            };
            const shot = delayMs
                ? new Promise(resolve => {
                    // Kept, so that ending the recording calls it off
                    // (_dropDelayedShots) and nothing runs after it.
                    const timer = {
                        source: GLib.timeout_add(GLib.PRIORITY_DEFAULT, delayMs, () => {
                            this._delayed.delete(timer);
                            shoot().then(resolve);
                            return GLib.SOURCE_REMOVE;
                        }),
                        drop: () => {
                            noShot();
                            resolve();
                        },
                    };
                    this._delayed.add(timer);
                })
                : shoot();
            this._pending = Promise.all([this._pending, shot]);
        }
        this._sync();
    }

    // When a recording ends (thrown away, or the extension going), window
    // pictures still waiting are called off: their steps keep no picture,
    // nothing is written after the end, and discard() doesn't wait for them
    // (PERF-17). stop() waits for them first, so it keeps them.
    _dropDelayedShots() {
        for (const timer of this._delayed) {
            GLib.source_remove(timer.source);
            timer.drop();
        }
        this._delayed.clear();
    }

    // Only the recorded screen m, at its own resolution (GAP2-04). The PNG
    // is made in memory and written off the shell's thread (PERF-17), only
    // readable by the user (SEC-23).
    _screenshot(dir, name, m) {
        const file = dir.resolve_relative_path(name);
        return new Promise((resolve, reject) => {
            const stream = Gio.MemoryOutputStream.new_resizable();
            const shooter = new Shell.Screenshot();
            shooter.screenshot_area(m.x, m.y, m.width, m.height, stream, (obj, res) => {
                try {
                    obj.screenshot_area_finish(res);
                    stream.close(null);
                    file.replace_contents_bytes_async(stream.steal_as_bytes(), null, false,
                        Gio.FileCreateFlags.PRIVATE, null, (f, written) => {
                            try {
                                f.replace_contents_finish(written);
                                resolve();
                            } catch (e) {
                                reject(e);
                            }
                        });
                } catch (e) {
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
            const dir = this._dir;
            const mic = {proc, piece, dir};
            this._mic = mic;
            // A recorder that quits by itself found no microphone.
            proc.wait_async(null, () => {
                if (this._mic !== mic)
                    return;
                this._mic = null;
                piece.end = this._t();
                piece.size ??= this._wavSize(piece.file, dir);
                this._micFound = piece.size > 44;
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
            // The piece is done: its size is read once, here, not at every
            // save (PERF-17).
            const ended = () => {
                mic.piece.size ??= this._wavSize(mic.piece.file, mic.dir);
                resolve();
            };
            // SIGINT lets pw-record and arecord finish the WAV header.
            mic.proc.send_signal(2);
            let timeout = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 3000, () => {
                timeout = 0;
                mic.proc.force_exit();
                ended();
                return GLib.SOURCE_REMOVE;
            });
            mic.proc.wait_async(null, () => {
                if (timeout)
                    GLib.source_remove(timeout);
                timeout = 0;
                ended();
            });
        });
    }

    // --- The record ---------------------------------------------------------------

    _record() {
        const screen = this._monitor ?? this._lastRect;
        return {
            version: VERSION,
            id: this._id,
            name: '',
            started: this._started.format_iso8601(),
            ended: this._ended?.format_iso8601() ?? null,
            seconds: Math.round(this._seconds ?? this._activeSeconds()),
            // The recorded screen (D-4.07-6); each step has its own as `monitor`.
            screen: screen
                ? rectOf(screen)
                : {x: 0, y: 0, width: global.stage.width, height: global.stage.height},
            mic: this._micFound,
            // Only pieces the microphone really wrote (a missing device
            // leaves nothing, or a bare 44-byte WAV header). A piece still
            // being written, or just stopped, counts until its size is known.
            voice: this._voice
                .filter(v => v.size === undefined || v.size > 44)
                .map(({file, start, end}) => ({file, start, end})),
            steps: this._steps,
        };
    }

    // PERF-17: the record is taken here (a snapshot) and written off the
    // shell's thread, one save after the other; stop() waits for them.
    // destroy() can't wait, so it writes at once (now = true).
    _save(now = false) {
        if (!this._dir)
            return;
        const dir = this._dir;
        const file = dir.get_child('recording.json');
        const data = new TextEncoder().encode(JSON.stringify(this._record(), null, 1));
        // SEC-23: only the user can read it.
        const flags = Gio.FileCreateFlags.PRIVATE | Gio.FileCreateFlags.REPLACE_DESTINATION;
        this._dirty = false;
        if (now) {
            // Older saves still on their way must not land on top of this one.
            this._saveCancel?.cancel();
            try {
                file.replace_contents(data, null, false, flags, null);
            } catch (e) {
                logError(e, 'Wisp recorder: could not save the recording');
            }
            return;
        }
        const bytes = new GLib.Bytes(data);
        const cancel = this._saveCancel;
        // Each save settles, even one that throws: a broken link would stop
        // every later save and make stop() fail (EXT-24).
        this._saving = (this._saving ?? Promise.resolve()).then(() => new Promise(resolve => {
            file.replace_contents_bytes_async(bytes, null, false, flags, cancel, (f, res) => {
                try {
                    f.replace_contents_finish(res);
                } catch (e) {
                    if (!e.matches(Gio.IOErrorEnum, Gio.IOErrorEnum.CANCELLED)) {
                        logError(e, 'Wisp recorder: could not save the recording');
                        if (this._dir === dir)
                            this._dirty = true; // try again at the next save
                    }
                }
                resolve();
            });
        })).catch(e => {
            logError(e, 'Wisp recorder: could not save the recording');
            if (this._dir === dir)
                this._dirty = true;
        });
    }

    _wavSize(name, dir = this._dir) {
        try {
            return dir.get_child(name).query_info('standard::size', Gio.FileQueryInfoFlags.NONE, null).get_size();
        } catch {
            return 0;
        }
    }

    // --- A message in the middle of the screen -----------------------------------

    // Screen readers hear that the screen and microphone recording begins,
    // pauses, goes on and ends (A11Y-16). The red button says it: it is
    // there for the whole recording; the end is said from the top bar
    // (`from`), which stays. Assertive for the start, which is about to
    // record.
    _announce(text, assertive = false, from = this._button) {
        from?.get_accessible()?.emit('notification', text,
            assertive ? Atk.Live.ASSERTIVE : Atk.Live.POLITE);
    }

    _toast(text, ms) {
        // Nothing of Wisp's shows over the lock screen (EXT-02).
        if (Main.sessionMode.isLocked)
            return;
        this._toastActor?.destroy();
        this._toastActor = null;
        // On the recorded screen (GAP2-10); with no screen at all, nothing
        // shows (GAP2-06).
        const lm = Main.layoutManager;
        const monitor = (this._monitor && lm.monitors[this._monitor.index]) || lm.primaryMonitor;
        if (!monitor)
            return;
        const label = new St.Label({style_class: 'wisp-rec-toast', text});
        label.clutter_text.line_wrap = true;
        Main.uiGroup.add_child(label);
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
