// Wisp spotlight (Phase 2.02).
//
// One tap of Super opens the spotlight; a quick double tap opens GNOME's
// overview instead (D-2.02-1), within the system double-click time and not
// with Slow Keys or Bounce Keys on (D-2.02-3). The apps view stays on Super+A.
// Type to find apps and files, or send a sentence to Will.
//
// A prompt flies to the right of the top bar and becomes a taskbar dot
// (dots.js, Phase 2.03); the dots open the chat widget (widget.js, Phase
// 2.04). When Will needs a yes, a GNOME notification asks (approvals.js,
// Phase 2.05). Chats are linked with the Wisp app
// (link.js, Phase 3.02): a click on a chat opens it there, and chats started
// in the app get dots too. Skill recording (recorder.js, Phase 4.07) starts
// from the Wisp app's Skills page or from here ("Record a skill").

import Atk from 'gi://Atk';
import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import Gio from 'gi://Gio';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';

import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import {ensureActorVisibleInScrollView} from 'resource:///org/gnome/shell/misc/animationUtils.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as MessageTray from 'resource:///org/gnome/shell/ui/messageTray.js';

import {ApprovalPopups} from './approvals.js';
import {AutoDark} from './autodark.js';
import {AutoRunWatch} from './autoruns.js';
import {KeepAwake} from './awake.js';
import {WillBadge} from './badge.js';
import {CronWatch} from './crons.js';
import {DesktopControl} from './desktop.js';
import {Chat, ChatState, Dots} from './dots.js';
import {Engine, runtimePath} from './engine.js';
import {ChatLink} from './link.js';
import {Recorder, inputMethodFieldsMissing} from './recorder.js';
import {Searcher} from './search.js';
import {HELLO, Tour} from './tour.js';

// Wisp's themes other than the default choice, "follow" (D-7.04-7).
const WISP_THEMES = ['paper', 'night', 'forest', 'dusk'];
const FILE_SEARCH_DELAY_MS = 120;
const ENTER_WAIT_MS = 400; // the longest Enter waits for file results (EXT-15)
const SENTENCE_WORDS = 3; // this many words or more reads as a prompt for Will
const FLY_MS = 480;
// The bar opens a little slower than it closes, like GNOME's menus.
const OPEN_MS = 180;
const CLOSE_MS = 120;
// Will's safety rules (D-4.03-7): read again on every change to the status
// file, or this often when the file can't be watched.
const SAFETY_POLL_S = 60;
const SAFETY_EVENTS = [
    Gio.FileMonitorEvent.CHANGED,
    Gio.FileMonitorEvent.CHANGES_DONE_HINT, // the end of a write in place
    Gio.FileMonitorEvent.CREATED, // also a new file renamed into place
    Gio.FileMonitorEvent.DELETED,
];

Gio._promisify(Gio.File.prototype, 'load_contents_async');
// Sizes in CSS px, multiplied by the display scale where they are used.
const BAR_WIDTH = 680;
const EDGE = 16; // the bar keeps this far from the top and bottom of the screen
const ROW_HEIGHT = 52; // one result row and the gap under it, about
const MAX_ROWS = 11; // "Record a skill", 5 apps, 4 files (search.js) and "Ask Will"
// Screen readers (A11Y-02): the entry's name, and how long the picked row
// waits before it is read out, so arrowing or typing fast says it once.
const SEARCH_NAME = 'Search apps and files, or ask Will';
const ANNOUNCE_MS = 150;
// The footer names the Activities button too (D-2.02-3); without the double
// tap (Slow Keys or Bounce Keys on) it is the way to the overview, with
// Super+A (D-2.02-1) as the way that needs no pointer.
const FOOTER = 'Tab for the next suggestion  ·  Ctrl+Enter to ask Will  ·  Double-tap Super or click Activities for the overview';
const FOOTER_ONE_TAP = 'Tab for the next suggestion  ·  Ctrl+Enter to ask Will  ·  Click Activities or press Super+A for the overview';

// What Enter does with a row, as the gray autofill says it. Every kind of
// row says something; one missing here gives '' rather than "undefined"
// (EXT-16).
function enterAction(result) {
    return {
        app: 'Open app', file: 'Open file', will: 'Ask Will', install: 'Ask Will to install',
        record: result.title === 'Stop recording' ? 'Stop recording' : 'Start recording',
    }[result.kind] ?? '';
}

// A row's name for screen readers: its title, then its subtitle.
function rowName(result) {
    return result.subtitle ? `${result.title}, ${result.subtitle}` : result.title;
}

// A new chat id, in the same form the Wisp app makes them (wisp-<time>-<rand>).
function newSessionId() {
    const rand = GLib.random_int_range(0, 0x1000000).toString(16).padStart(6, '0');
    return `wisp-${Math.floor(Date.now() / 1000)}-${rand}`;
}

// The extension reads a few of GNOME's private fields. Say so once if a new
// GNOME renamed one, so the journal explains what stopped working; the
// parts that use them cope without (EXT-27).
function warnIfInternalsChanged() {
    const missing = Main.panel?._rightBox ? [] : ['Main.panel._rightBox'];
    missing.push(...inputMethodFieldsMissing().map(f => `Main.inputMethod.${f}`));
    if (missing.length > 0)
        console.warn(`Wisp: GNOME internals changed (${missing.join(', ')})`);
}

// Stage pixels per CSS px. St scales the stylesheet by it, so sizes set from
// JS must be scaled too, or HiDPI screens get a half-size bar (EXT-13). Read
// it when used: it changes with the display settings.
function scaleFactor() {
    return St.ThemeContext.get_for_stage(global.stage).scale_factor;
}

// Clutter's settings (the double-click time). GNOME 51 dropped
// Clutter.Settings.get_default(), which threw on every Super tap: they now
// come from the stage's Clutter context. The old call stays for the GNOME 46
// shell the headless tests run.
function clutterSettings() {
    return global.stage.get_context?.()?.get_settings() ??
        Clutter.Settings.get_default();
}

// ---------------------------------------------------------------------------
// Super key: take over GNOME's overlay-key handler, give it back on disable.

class SuperKey {
    constructor(onTap) {
        this._onTap = onTap;
        this._signalId = GObject.signal_lookup('overlay-key', Meta.Display.$gtype);
        // The 7-argument form calls GLib directly, so it can match GNOME's own
        // handler by signal alone (the short JS form needs the callback).
        this._blocked = GObject.signal_handlers_block_matched(global.display,
            GObject.SignalMatchType.ID, this._signalId, 0, null, null, null);
        // Nothing held back: GNOME's overview would act on every tap too (EXT-22).
        if (this._blocked === 0)
            console.warn('Wisp: GNOME’s own Super key handler was not found');
        this._handlerId = global.display.connect('overlay-key', () => this._onTap());
    }

    destroy() {
        global.display.disconnect(this._handlerId);
        if (this._blocked > 0) {
            GObject.signal_handlers_unblock_matched(global.display,
                GObject.SignalMatchType.ID, this._signalId, 0, null, null, null);
        }
    }
}

// ---------------------------------------------------------------------------
// One row in the results list. The keyboard stays in the entry, so Tab and
// the gray autofill keep working (D-2.02-2): a row never takes focus, and
// screen readers learn the pick from its SELECTED state and the entry
// (A11Y-02, EXT-19).

const ResultRow = GObject.registerClass(
class ResultRow extends St.Button {
    _init(result) {
        super._init({
            style_class: `wisp-row wisp-row-${result.kind}`,
            x_expand: true,
            can_focus: false,
            accessible_role: Atk.Role.LIST_ITEM,
            accessible_name: rowName(result),
        });
        this.result = result;

        const box = new St.BoxLayout({style_class: 'wisp-row-box', x_expand: true});
        this.set_child(box);

        const iconBin = new St.Bin({style_class: 'wisp-row-icon', y_align: Clutter.ActorAlign.CENTER});
        const icon = result.createIcon?.();
        if (icon)
            iconBin.set_child(icon);
        box.add_child(iconBin);

        // St.BoxLayout's `vertical` is gone in GNOME 51 (EXT-11).
        const text = new St.BoxLayout({
            orientation: Clutter.Orientation.VERTICAL,
            x_expand: true,
            y_align: Clutter.ActorAlign.CENTER,
        });
        const title = new St.Label({style_class: 'wisp-row-title', text: result.title});
        title.clutter_text.ellipsize = 3; // Pango.EllipsizeMode.END
        text.add_child(title);
        if (result.subtitle) {
            const sub = new St.Label({style_class: 'wisp-row-subtitle', text: result.subtitle});
            sub.clutter_text.ellipsize = 3;
            text.add_child(sub);
        }
        box.add_child(text);

        if (result.hint) {
            box.add_child(new St.Label({
                style_class: 'wisp-row-hint',
                text: result.hint,
                y_align: Clutter.ActorAlign.CENTER,
            }));
        }
    }

    setSelected(selected) {
        if (selected) {
            this.add_style_pseudo_class('selected');
            this.add_accessible_state(Atk.StateType.SELECTED);
        } else {
            this.remove_style_pseudo_class('selected');
            this.remove_accessible_state(Atk.StateType.SELECTED);
        }
    }
});

// ---------------------------------------------------------------------------
// The spotlight itself.

class Spotlight {
    constructor(ext) {
        this._ext = ext;
        this._searcher = new Searcher();
        this._grab = null;
        this._picked = null;
        this._results = [];
        this._rows = [];
        this._builtAt = [0, 0]; // the pointer when the rows were last built
        this._selected = 0;
        this._fileCancellable = null;
        this._fileTimeoutId = 0;
        this._fileResults = [];
        this._filesPending = false; // a file search for the current text is on its way
        this._enterWaitId = 0; // Enter waits for it (see _onKeyPress)
        this._announceId = 0; // the pick is read out once the keys pause
        this._announcedKey = ''; // which pick was last read out

        // Full-screen catcher: a click or tap outside the bar closes it.
        // Presses in the bar's padding, footer or the gaps between rows
        // bubble up here too, so only one aimed at the backdrop counts (EXT-14).
        this._backdrop = new St.Widget({
            style_class: 'wisp-spotlight-backdrop',
            reactive: true,
            visible: false,
        });
        this._backdrop.connect('button-press-event', (_a, event) => {
            if (global.stage.get_event_actor(event) !== this._backdrop)
                return Clutter.EVENT_PROPAGATE;
            this.close();
            return Clutter.EVENT_STOP;
        });
        this._backdrop.connect('touch-event', (_a, event) => {
            if (event.type() === Clutter.EventType.TOUCH_BEGIN &&
                global.stage.get_event_actor(event) === this._backdrop)
                this.close();
            return Clutter.EVENT_PROPAGATE;
        });

        this._bar = new St.BoxLayout({
            style_class: 'wisp-spotlight',
            orientation: Clutter.Orientation.VERTICAL,
            reactive: true,
        });
        // A press on the bar's own background stops here. Only that one: on
        // GNOME 51 an actor that stops a press cancels the click gestures
        // under it, so a blanket stop would break clicks on the rows.
        this._bar.connect('button-press-event', (_a, event) =>
            global.stage.get_event_actor(event) === this._bar
                ? Clutter.EVENT_STOP : Clutter.EVENT_PROPAGATE);
        this._backdrop.add_child(this._bar);

        const inputRow = new St.BoxLayout({style_class: 'wisp-input-row'});
        // The Wisp mark: its dark chevron on a light bar, a light one on a
        // dark bar (Night, Dusk, High Contrast), so it never blends in. It
        // follows the bar's own text colour, whichever theme set it.
        this._markFiles = {
            dark: new Gio.FileIcon({file: ext.dir.get_child('wisp-mark.svg')}),
            light: new Gio.FileIcon({file: ext.dir.get_child('wisp-mark-light.svg')}),
        };
        this._mark = new St.Icon({
            gicon: this._markFiles.dark,
            style_class: 'wisp-mark',
            y_align: Clutter.ActorAlign.CENTER,
        });
        inputRow.add_child(this._mark);
        this._bar.connect('style-changed', () => this._syncMark());
        // The entry and, on top of it, the gray autofill ("fire|fox — Open app").
        // The ghost repeats the typed text invisibly so the gray part lines up.
        const field = new St.Widget({layout_manager: new Clutter.BinLayout(), x_expand: true});
        this._entry = new St.Entry({
            style_class: 'wisp-entry',
            hint_text: SEARCH_NAME,
            can_focus: true,
            x_expand: true,
            accessible_name: SEARCH_NAME,
        });
        // The text inside is what has the keyboard, so it needs the name too.
        this._entry.clutter_text.get_accessible()?.set_name(SEARCH_NAME);
        this._ghost = new St.Label({
            style_class: 'wisp-ghost',
            x_expand: true,
            y_align: Clutter.ActorAlign.CENTER,
        });
        this._ghost.clutter_text.ellipsize = 3;
        field.add_child(this._entry);
        field.add_child(this._ghost);
        inputRow.add_child(field);
        this._bar.add_child(inputRow);

        this._list = new St.BoxLayout({
            style_class: 'wisp-results',
            orientation: Clutter.Orientation.VERTICAL,
            accessible_role: Atk.Role.LIST,
            accessible_name: 'Suggestions',
        });
        // On a short screen the rows scroll, so the bar never runs off the
        // bottom and "Ask Will" stays reachable (GAP2-08). open() caps it.
        this._scroll = new St.ScrollView({
            hscrollbar_policy: St.PolicyType.NEVER,
            vscrollbar_policy: St.PolicyType.AUTOMATIC,
            overlay_scrollbars: true,
            child: this._list,
        });
        this._bar.add_child(this._scroll);

        this._footer = new St.Label({style_class: 'wisp-footer', text: FOOTER});
        // Wraps rather than cut off with Large Text (A11Y-05).
        this._footer.clutter_text.line_wrap = true;
        this._bar.add_child(this._footer);

        this._entry.clutter_text.connect('text-changed', () => this._onTextChanged());
        // Keys are caught on the way down to the text, before it acts on
        // them. GNOME 51's text field handles Enter, the arrows and End
        // itself (its own key controller turns Enter into "activate") and
        // stops them there, so a key-press-event on the text never saw
        // Enter: only a click picked a row. The capture phase runs first on
        // GNOME 46 and 51 alike.
        this._entry.connect('captured-event', (_a, event) =>
            event.type() === Clutter.EventType.KEY_PRESS
                ? this._onKeyPress(event) : Clutter.EVENT_PROPAGATE);
        // And should Enter still reach the text, its "activate" does the same.
        this._entry.clutter_text.connect('activate', () => {
            const [, , mods] = global.get_pointer();
            this._onEnter((mods & Clutter.ModifierType.CONTROL_MASK) !== 0);
        });

        this._overviewId = Main.overview.connect('showing', () => this.close(false));
        // Onto the stage last, and off again if that fails: disable() never
        // gets a half-built spotlight to tidy away (EXT-27).
        try {
            Main.uiGroup.add_child(this._backdrop);
        } catch (e) {
            Main.overview.disconnect(this._overviewId);
            this._backdrop.destroy();
            throw e;
        }
        // A screen plugged in, unplugged or rescaled while the bar is open:
        // close it, so it never sits off screen holding the keyboard (GAP2-02).
        this._monitorsId = Main.layoutManager.connect('monitors-changed', () => this.close(false));
    }

    get isOpen() {
        return this._backdrop.visible && !this._closing;
    }

    open() {
        // Never over the lock screen (EXT-02).
        if (this.isOpen || Main.sessionMode.isLocked)
            return;
        // No screen at all (the only monitor is off or unplugged) (GAP2-06).
        const layout = Main.layoutManager;
        const monitor = layout.primaryMonitor;
        if (!monitor)
            return;
        const s = scaleFactor();
        const area = layout.getWorkAreaForMonitor(layout.primaryIndex);
        this._backdrop.set_position(monitor.x, monitor.y);
        this._backdrop.set_size(monitor.width, monitor.height);
        const width = Math.min(BAR_WIDTH * s, area.width - 64 * s);
        this._bar.set_width(width);
        this._footer.text = this._ext.superDoubleTap ? FOOTER : FOOTER_ONE_TAP;

        this._entry.text = '';
        this._render();
        this._syncMark();

        // Placed in the work area, under the top bar. On a short screen the
        // bar moves up so that it fits with every row, and the rows scroll if
        // even that is not enough (GAP2-08). The height without the rows is
        // measured now, so the input row never jumps while typing.
        const [, chrome] = this._bar.get_preferred_height(width);
        const edge = EDGE * s;
        const top = Math.round(Math.max(edge, Math.min(area.height * 0.2,
            area.height - (chrome + MAX_ROWS * ROW_HEIGHT * s) - edge)));
        this._bar.set_position(
            area.x - monitor.x + Math.round((area.width - width) / 2),
            area.y - monitor.y + top);
        const rowsHeight = Math.max(ROW_HEIGHT * s, area.height - top - chrome - edge);
        this._scroll.style = `max-height: ${Math.floor(rowsHeight / s)}px;`;
        this._scroll.vadjustment.value = 0;

        Main.uiGroup.set_child_above_sibling(this._backdrop, null);
        this._backdrop.show();

        this._grab = Main.pushModal(this._backdrop, {actionMode: Shell.ActionMode.NORMAL});
        // A bar that didn't get the keyboard and pointer would show while
        // keys go to the app below (EXT-14), so give up, like GNOME's own
        // dialogs did. GNOME 51's Clutter has no seat state any more: there
        // a stage grab always holds, and this check does nothing. Its
        // is_revoked() is no stand-in: a fresh grab is never revoked, only
        // one a newer grab covers.
        if (typeof this._grab.get_seat_state === 'function' &&
            this._grab.get_seat_state() !== Clutter.GrabState.ALL) {
            Main.popModal(this._grab);
            this._grab = null;
            this._backdrop.hide();
            return;
        }
        this._entry.grab_key_focus();

        // The desktop tour after setup (tour.js): its hint, and the first
        // message for Will already typed in.
        const hello = this._ext.tour?.barOpened(this._bar);
        if (hello) {
            this._entry.text = hello;
            this._entry.clutter_text.set_cursor_position(-1);
        }

        // The dimmed backdrop fades in while the bar drops a little into
        // place and grows to full size, like GNOME's own popovers.
        this._closing = false;
        this._backdrop.remove_all_transitions();
        this._bar.remove_all_transitions();
        this._backdrop.opacity = 0;
        this._backdrop.ease({
            opacity: 255,
            duration: OPEN_MS,
            mode: Clutter.AnimationMode.EASE_OUT_QUAD,
        });
        this._bar.opacity = 0;
        this._bar.translation_y = -10 * s;
        this._bar.scale_x = this._bar.scale_y = 0.96;
        this._bar.set_pivot_point(0.5, 0);
        this._bar.ease({
            opacity: 255, translation_y: 0, scale_x: 1, scale_y: 1,
            duration: OPEN_MS,
            mode: Clutter.AnimationMode.EASE_OUT_CUBIC,
        });
    }

    close(animate = true) {
        if (!this.isOpen)
            return;
        this._ext.tour?.barClosed();
        this._cancelEnterWait();
        this._cancelFileSearch();
        this._cancelAnnounce();
        if (this._grab) {
            Main.popModal(this._grab);
            this._grab = null;
        }
        this._backdrop.remove_all_transitions();
        this._bar.remove_all_transitions();
        if (!animate) {
            this._backdrop.hide();
            return;
        }
        this._closing = true;
        this._backdrop.ease({
            opacity: 0,
            duration: CLOSE_MS,
            mode: Clutter.AnimationMode.EASE_IN_QUAD,
        });
        this._bar.ease({
            opacity: 0, translation_y: -6 * scaleFactor(), scale_x: 0.98, scale_y: 0.98,
            duration: CLOSE_MS,
            mode: Clutter.AnimationMode.EASE_IN_QUAD,
            onStopped: () => {
                // Not when open() stopped this fade to show the bar again.
                if (this._closing)
                    this._backdrop.hide();
                this._closing = false;
            },
        });
    }

    toggle() {
        if (this.isOpen)
            this.close();
        else
            this.open();
    }

    // -- searching ----------------------------------------------------------

    _onTextChanged() {
        this._picked = null;
        this._fileResults = [];
        this._cancelEnterWait();
        this._render();
        this._cancelFileSearch();
        const query = this._entry.text;
        if (query.trim().length < 2)
            return;
        this._filesPending = true;
        this._fileTimeoutId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, FILE_SEARCH_DELAY_MS, () => {
            this._fileTimeoutId = 0;
            const cancellable = new Gio.Cancellable();
            this._fileCancellable = cancellable;
            const current = () => !cancellable.is_cancelled() && this._entry.text === query;
            this._searcher.searchFiles(query, cancellable).then(files => {
                if (!current())
                    return;
                this._filesPending = false;
                this._fileResults = files;
                this._render();
                this._finishEnterWait();
            }).catch(e => {
                if (!current())
                    return;
                console.warn(`Wisp spotlight: file search failed: ${e.message}`);
                this._filesPending = false;
                this._finishEnterWait();
            });
            return GLib.SOURCE_REMOVE;
        });
    }

    _cancelFileSearch() {
        if (this._fileTimeoutId) {
            GLib.source_remove(this._fileTimeoutId);
            this._fileTimeoutId = 0;
        }
        this._fileCancellable?.cancel();
        this._fileCancellable = null;
        this._filesPending = false;
    }

    // Enter pressed before the file results for the text came back: wait a
    // moment for them (EXT-15), so a name that is really a file isn't sent
    // to Will. They arrive, or ENTER_WAIT_MS passes, and Enter goes ahead.
    _waitForFilesThenEnter() {
        if (this._enterWaitId)
            return;
        this._enterWaitId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, ENTER_WAIT_MS, () => {
            this._enterWaitId = 0;
            this._activate(this._selected);
            return GLib.SOURCE_REMOVE;
        });
    }

    _finishEnterWait() {
        if (!this._enterWaitId)
            return;
        this._cancelEnterWait();
        this._activate(this._selected);
    }

    _cancelEnterWait() {
        if (this._enterWaitId)
            GLib.source_remove(this._enterWaitId);
        this._enterWaitId = 0;
    }

    _willRow(query) {
        return {
            kind: 'will',
            title: query,
            subtitle: 'Ask Will',
            hint: 'Ctrl+Enter',
            createIcon: () => new St.Icon({
                gicon: new Gio.FileIcon({file: this._ext.dir.get_child('will-icon.svg')}),
                style_class: 'wisp-will-icon',
            }),
            activate: () => this._ext.sendToWill(query, this._entry),
        };
    }

    // "Record a skill" (Phase 4.07) only for the whole word "record" or
    // "teach", or the whole command: "record a skill", "teach will", and
    // "stop recording" while recording. "rec" or "tea" (Sound Recorder, a
    // tea timer) never offers it (D-4.07-6, UX-06). `exact` is true when the
    // text is the whole command.
    _recordRow(query) {
        const q = query.trim().toLowerCase().replace(/\s+/g, ' ');
        const active = this._ext.recorder?.active ?? false;
        const phrases = active ? ['stop recording'] : ['record a skill', 'teach will'];
        const exact = phrases.includes(q);
        if (!exact && q !== 'record' && q !== 'teach')
            return null;
        if (active) {
            return {
                kind: 'record',
                exact,
                title: 'Stop recording',
                subtitle: 'Check the steps, then teach Will',
                createIcon: () => new St.Icon({icon_name: 'media-playback-stop-symbolic', icon_size: 20}),
                activate: () => this._ext.recorder.stop().catch(logError),
            };
        }
        return {
            kind: 'record',
            exact,
            title: 'Record a skill',
            subtitle: 'Records your screen and voice until you stop',
            createIcon: () => new St.Icon({icon_name: 'media-record-symbolic', icon_size: 20, style_class: 'wisp-rec-icon'}),
            activate: () => this._ext.recorder?.start(0),
        };
    }

    _installRow(query) {
        return {
            kind: 'install',
            title: `Ask Will to install “${query}”`,
            subtitle: 'Not installed',
            createIcon: () => new St.Icon({icon_name: 'system-software-install-symbolic', icon_size: 20}),
            activate: () => this._ext.sendToWill(`Install the app “${query}”.`, this._entry),
        };
    }

    // D-2.02-2 (Q17, answered): short text that matches opens the match, a
    // sentence or no match goes to Will, Ctrl+Enter always goes to Will.
    _render() {
        const query = this._entry.text.trim();
        this._list.destroy_all_children();
        this._rows = [];
        this._results = [];
        this._selected = 0;

        if (query.length === 0) {
            this._scroll.hide();
            this._updateGhost();
            this._describePick();
            return;
        }

        const apps = this._searcher.searchApps(query);
        const record = this._recordRow(query);
        // Recording comes after the apps (D-4.07-6), so an app such as
        // Sound Recorder stays on top.
        const matches = [...apps, ...(record ? [record] : []), ...this._fileResults];
        const lower = query.toLowerCase();
        // Without the record row: it must not win the default this way.
        const prefixMatch = [...apps, ...this._fileResults].some(r => r.title.toLowerCase().startsWith(lower));
        const isSentence = query.split(/\s+/).length >= SENTENCE_WORDS;
        const will = this._willRow(query);

        // "Ask Will" is always the last row, under every suggestion (user,
        // 5 Dec). Which row starts selected (D-2.02-2): a match that starts
        // with the whole text ("visual studio code"), else Will for a
        // sentence, else the best match. With no match at all it is Will
        // too, never the install row above it: "hi" and Enter asks Will
        // instead of starting an install (UX-01).
        this._results = [...matches];
        if (apps.length === 0 && !record && !isSentence && query.length >= 2)
            this._results.push(this._installRow(query));
        this._results.push(will);
        this._defaultIndex = (isSentence && !prefixMatch) || matches.length === 0
            ? this._results.length - 1 : 0;
        // Enter starts a recording only when the text is the whole command
        // ("record a skill"); otherwise the next row starts selected, down to
        // "Ask Will" (D-4.07-6, UX-06).
        if (record) {
            const at = this._results.indexOf(record);
            if (record.exact)
                this._defaultIndex = at;
            else if (this._defaultIndex === at)
                this._defaultIndex = at + 1;
        }

        this._builtAt = global.get_pointer();
        for (const [i, result] of this._results.entries()) {
            const row = new ResultRow(result);
            row.connect('clicked', () => this._activate(i));
            // Only a pointer that really moves picks a row. A row that
            // appears, or scrolls, under a resting pointer gets hover from the
            // crossing events Mutter sends after a relayout, and must not
            // steal the selection from what was typed; on the record row,
            // Enter would then start a recording the text did not ask for
            // (EXT-05, UX-06, D-4.07-6).
            row.connect('motion-event', () => {
                if (this._selected !== i && this._pointerMoved())
                    this._pick(i, false);
                return Clutter.EVENT_PROPAGATE;
            });
            this._list.add_child(row);
            this._rows.push(row);
        }
        this._scroll.show();
        const keep = this._picked
            ? this._results.findIndex(r => r.kind === this._picked.kind && r.title === this._picked.title)
            : -1;
        this._select(keep >= 0 ? keep : this._defaultIndex);
    }

    // Has the pointer moved since the rows were built? A motion event for a
    // pointer still where it was is not a move.
    _pointerMoved() {
        const [x, y] = global.get_pointer();
        return x !== this._builtAt[0] || y !== this._builtAt[1];
    }

    // A pick made with Tab, the arrows or the mouse survives late file results.
    _pick(index, reveal = true) {
        this._select(index, reveal);
        this._picked = this._results[this._selected] ?? null;
    }

    _select(index, reveal = true) {
        if (this._rows.length === 0)
            return;
        this._selected = (index + this._rows.length) % this._rows.length;
        this._rows.forEach((row, i) => row.setSelected(i === this._selected));
        // When the rows scroll, keep the selected one in view (GAP2-08). Not
        // for the mouse: scrolling under the pointer would pick the next row.
        if (reveal && this._backdrop.visible) {
            const row = this._rows[this._selected];
            // Lays out rows that were just added first, so the scroll range
            // ensureActorVisibleInScrollView reads is the new one.
            row.get_allocation_box();
            ensureActorVisibleInScrollView(this._scroll, row);
        }
        this._updateGhost();
        this._describePick();
    }

    // Screen readers (A11Y-02, EXT-19): the pick and what Enter does with
    // it are the entry's description, and a new pick is read out politely
    // once the keys pause. Only when the row picked changes: Will's row and
    // the install row are named after the typed text, so typing on with one
    // of them picked doesn't read it out again for every letter.
    _describePick() {
        const result = this._results[this._selected];
        const action = result ? enterAction(result) : '';
        const text = result ? `${rowName(result)}${action ? `. Enter: ${action}` : ''}` : '';
        // On the entry, not the text inside it that has the keyboard: a
        // screen reader may read every change of the focused one at once.
        this._entry.get_accessible()?.set_description(text);
        const typed = result?.kind === 'will' || result?.kind === 'install';
        const key = result ? `${result.kind}:${typed ? '' : result.title}` : '';
        const changed = key !== this._announcedKey;
        this._announcedKey = key;
        // A pick still waiting to be read out waits a little longer, and
        // is read with its newest text.
        if (!changed && !this._announceId)
            return;
        this._cancelAnnounce();
        if (!text)
            return;
        this._announceId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, ANNOUNCE_MS, () => {
            this._announceId = 0;
            this._entry.get_accessible()?.emit('notification', text, Atk.Live.POLITE);
            return GLib.SOURCE_REMOVE;
        });
    }

    _cancelAnnounce() {
        if (this._announceId)
            GLib.source_remove(this._announceId);
        this._announceId = 0;
    }

    // Gray autofill after the cursor, like Apple's Spotlight:
    // "fir" + "efox — Open app" when the pick starts with the text,
    // otherwise "tax pdf" + " — Tax 2025.pdf".
    _updateGhost() {
        const typed = this._entry.text;
        const result = this._results[this._selected];
        if (!typed || !result || !this._cursorAtEnd()) {
            this._ghost.clutter_text.set_markup('');
            return;
        }
        const action = enterAction(result);
        const says = action ? ` — ${action}` : '';
        let rest;
        if (result.kind !== 'will' && result.kind !== 'install' &&
            result.title.toLowerCase().startsWith(typed.toLowerCase()))
            rest = `${result.title.slice(typed.length)}${says}`;
        else if (result.kind === 'app' || result.kind === 'file')
            rest = ` — ${result.title}`;
        else
            rest = says;
        const esc = GLib.markup_escape_text;
        // #6B6E76, Wisp's tertiary text: 5.1:1 on white (D-7.02-9, A11Y-08).
        this._ghost.clutter_text.set_markup(
            `<span fgalpha="1">${esc(typed, -1)}</span>` +
            `<span foreground="#6B6E76">${esc(rest, -1)}</span>`);
    }

    _cursorAtEnd() {
        const pos = this._entry.clutter_text.get_cursor_position();
        return pos === -1 || pos >= [...this._entry.text].length;
    }

    // Right arrow or End at the end of the text takes the autofill.
    _acceptGhost() {
        const result = this._results[this._selected];
        const typed = this._entry.text;
        if (!result || (result.kind !== 'app' && result.kind !== 'file'))
            return false;
        if (!result.title.toLowerCase().startsWith(typed.toLowerCase()) || result.title === typed)
            return false;
        this._entry.text = result.title;
        this._entry.clutter_text.set_cursor_position(-1);
        return true;
    }

    _activate(index) {
        const result = this._results[index];
        if (!result)
            return;
        if (result.kind === 'will' || result.kind === 'install') {
            result.activate(); // closes the bar itself, with the fly animation
            return;
        }
        this.close(false);
        result.activate();
    }

    _onKeyPress(event) {
        const key = event.get_key_symbol();
        const ctrl = (event.get_state() & Clutter.ModifierType.CONTROL_MASK) !== 0;

        switch (key) {
        case Clutter.KEY_Escape:
            this.close();
            return Clutter.EVENT_STOP;
        case Clutter.KEY_Up:
            this._pick(this._selected - 1);
            return Clutter.EVENT_STOP;
        case Clutter.KEY_Down:
        case Clutter.KEY_Tab:
            this._pick(this._selected + 1);
            return Clutter.EVENT_STOP;
        case Clutter.KEY_ISO_Left_Tab:
            this._pick(this._selected - 1);
            return Clutter.EVENT_STOP;
        case Clutter.KEY_Right:
        case Clutter.KEY_End:
            if (this._cursorAtEnd() && this._acceptGhost())
                return Clutter.EVENT_STOP;
            return Clutter.EVENT_PROPAGATE;
        case Clutter.KEY_Return:
        case Clutter.KEY_KP_Enter:
        case Clutter.KEY_ISO_Enter:
            this._onEnter(ctrl);
            return Clutter.EVENT_STOP;
        }
        return Clutter.EVENT_PROPAGATE;
    }

    // Enter opens the picked row; Ctrl+Enter sends the text to Will.
    _onEnter(ctrl) {
        if (!this.isOpen)
            return;
        const query = this._entry.text.trim();
        if (!query)
            return;
        // The tour's "press Enter to meet Will": whatever row is picked.
        if (this._ext.tour?.takeEnter(query, this._entry))
            return;
        if (ctrl)
            this._ext.sendToWill(query, this._entry);
        else if (this._filesPending && !this._picked && !this._hasInstantMatch())
            this._waitForFilesThenEnter(); // EXT-15
        else
            this._activate(this._selected);
    }

    // The mark's chevron in the colour of the bar's text: light on a dark
    // bar, dark on a light one (the user, 13 Dec: it blended in on Dark).
    _syncMark() {
        const node = this._bar.peek_theme_node?.() ?? this._bar.get_theme_node();
        if (!node)
            return;
        const c = node.get_foreground_color();
        const light = 0.2126 * c.red + 0.7152 * c.green + 0.0722 * c.blue > 140;
        const want = light ? this._markFiles.light : this._markFiles.dark;
        if (this._mark.gicon !== want)
            this._mark.gicon = want;
    }

    // An app, or the exact record command, already matches the text: Enter
    // never waits for file results then, so opening apps stays instant. A
    // record row for a partial word ("teach") is never picked by Enter
    // (D-4.07-6), so it doesn't count.
    _hasInstantMatch() {
        return this._results.some(r => r.kind === 'app' || (r.kind === 'record' && r.exact));
    }

    destroy() {
        this.close(false);
        this._cancelEnterWait();
        this._cancelFileSearch();
        this._cancelAnnounce();
        Main.overview.disconnect(this._overviewId);
        Main.layoutManager.disconnect(this._monitorsId);
        this._closing = false; // a fade still running must not touch it
        this._backdrop.destroy();
    }
}

// ---------------------------------------------------------------------------

export default class WispSpotlightExtension extends Extension {
    // GNOME never calls disable() for an enable() that threw, so anything
    // built before the throw would stay in the top bar until log-out:
    // take it down here (EXT-27).
    enable() {
        this._gen = (this._gen ?? 0) + 1;
        this._enabled = true;
        try {
            this._build();
        } catch (e) {
            this.disable();
            throw e;
        }
    }

    _build() {
        warnIfInternalsChanged();
        this._engine = new Engine();
        this._dots = new Dots(this.dir);
        this._dots.onChatClicked = chat => this._showChat(chat);
        this._dots.onShowAll = () => this._openHarness();
        // Will's badge on the Wisp icon in the dock, and the PC staying awake
        // while Will works (D-7.04-11, D-7.04-13).
        this._badge = new WillBadge();
        this._keepAwake = new KeepAwake();
        this._dots.onChange = () => this._syncWork();
        this._syncWork();
        // The widget's "safety rules are off" row opens the Wisp app,
        // which shows how to turn them back on (D-4.03-7).
        this._dots.widget.onSafety = () => this._openHarness();
        // A chat's right-click actions in the widget (the user, 13 Dec).
        this._dots.widget.actions = this._chatActions();
        this._approvals = new ApprovalPopups(this._dots.button,
            this.dir.get_child('will-icon.svg'),
            (request, choice) => this._answerApproval(request, choice));
        this._approvals.onExpired = chat => this._afterApproval(chat);
        // Its "Will needs your yes" notices come from the same "Will" as
        // the cron ones, so GNOME's list shows one group (A11Y-01).
        this._approvals.noticeSource = () => this._noticeSource();
        this._link = new ChatLink(this);
        this.recorder = new Recorder({
            windowForPid: pid => this._link?.windowForPid(pid) ?? null,
            onStopped: (id, pid) => {
                if (!this._enabled)
                    return;
                if (!this._link?.openRecording(id, pid))
                    Main.notify('Recording saved', 'Open the Wisp app’s Skills page to check it and teach Will.');
            },
        });
        // A chat open in front of the user asks inside the Wisp app instead,
        // except Meet Will's practice question, which is about the popup.
        this._approvals.quiet = chat => !chat.practicing && (this._link?.isViewing(chat.sessionId) ?? false);
        this.tour = new Tour(this);
        this._spotlight = new Spotlight(this);
        // Runs of scheduled jobs get dots and a notification (D-4.03-2).
        this._crons = new CronWatch(this._engine, {
            onStarted: row => this._onCronStarted(row),
            onFinished: (row, outcome) => this._onCronFinished(row, outcome).catch(logError),
        });
        // The next step of a goal or a loop's run, started by Will himself
        // (D-3.01-9), gets a dot like a run from the Wisp app.
        this._autoRuns = new AutoRunWatch((session, run, title) => this.onAppStarted(session, run, title));
        this._lastTap = 0;
        // Sticky, Slow and Bounce Keys change what a Super tap does (D-2.02-3).
        this._a11yKeyboard = new Gio.Settings({schema_id: 'org.gnome.desktop.a11y.keyboard'});
        this._superKey = new SuperKey(() => this._onSuper());
        // Will's eyes and hands on the desktop (Phase 2.06, D-2.06-3)
        this._desktop = new DesktopControl(this);
        // The extension stays on while the screen is locked (session-modes
        // in metadata.json, EXT-02), so chats, questions and finished cron
        // runs survive a lock. Nothing of Wisp's shows or answers there:
        // dots.js, approvals.js and recorder.js hide themselves, Super and
        // D-Bus Ask do nothing, desktop.js refuses Will's clicks and keys, and
        // the spotlight and the desktop glow close here.
        this._sessionId = Main.sessionMode.connect('updated', () => {
            if (Main.sessionMode.isLocked) {
                this._spotlight?.close(false);
                this._desktop?.hideNow();
            }
        });
        this._watchSafety();
        this._watchHighContrast();
        this._watchTheme();
        // The setup's "Automatic" Look: dark from sunset to sunrise (D-7.06-4).
        this._autoDark = new AutoDark();
    }

    // Whether work begun in cycle `gen` may still act. GNOME can turn the
    // extension off and on again in a moment (its rebase), and _enabled
    // alone can't tell the new cycle from the old one: an await begun
    // before must not touch the new dots (EXT-23).
    _live(gen) {
        return this._enabled && gen === this._gen;
    }

    _syncWork() {
        const chats = this._dots?.chats ?? [];
        if (this._badge)
            this._badge.count = chats.filter(c => c.state === ChatState.NEEDS_YOU).length;
        if (this._keepAwake)
            this._keepAwake.busy = chats.some(c => c.state === ChatState.WORKING);
    }

    // Also tidies up after an enable() that failed half way (EXT-27).
    disable() {
        this._keepAwake?.destroy();
        this._keepAwake = null;
        this._badge?.destroy();
        this._badge = null;
        this._autoDark?.destroy();
        this._autoDark = null;
        this._desktop?.destroy();
        this._desktop = null;
        this._gen = (this._gen ?? 0) + 1;
        this._enabled = false;
        if (this._sessionId)
            Main.sessionMode.disconnect(this._sessionId);
        this._sessionId = 0;
        this._unwatchTheme();
        this._unwatchHighContrast();
        this._unwatchSafety();
        this.recorder?.destroy();
        this.recorder = null;
        this._crons?.destroy();
        this._crons = null;
        this._autoRuns?.destroy();
        this._autoRuns = null;
        this._notices?.destroy();
        this._notices = null;
        this._superKey?.destroy();
        this._superKey = null;
        this._a11yKeyboard = null;
        this._spotlight?.destroy();
        this._spotlight = null;
        this.tour?.destroy();
        this.tour = null;
        this._practice = null;
        this._approvals?.destroy();
        this._approvals = null;
        this._link?.destroy();
        this._link = null;
        this._dots?.destroy();
        this._dots = null;
        this._engine?.destroy();
        this._engine = null;
    }

    // Slow Keys or Bounce Keys make a quick second tap impossible, or an
    // accident: the double tap is off then, and one tap opens the spotlight.
    // The overview is the Activities button or Super+A (D-2.02-3, A11Y-22).
    get superDoubleTap() {
        const a11y = this._a11yKeyboard;
        return !(a11y?.get_boolean('slowkeys-enable') || a11y?.get_boolean('bouncekeys-enable'));
    }

    _onSuper() {
        // Nothing opens over the lock screen (EXT-02), and the key isn't a
        // recording step there either.
        if (Main.sessionMode.isLocked)
            return;
        // With Sticky Keys a lone Super tap latches the key for the next
        // one: nothing opens, as in GNOME's own handler (D-2.02-3, EXT-22).
        if (this._a11yKeyboard?.get_boolean('stickykeys-enable'))
            return;
        this.recorder?.noteKey('Super');
        if (!this.superDoubleTap) {
            this._lastTap = 0;
            if (Main.overview.visible)
                Main.overview.hide();
            else
                this._spotlight.toggle();
            return;
        }
        // The system double-click time, read each time: the user can
        // change it in Settings (D-2.02-3).
        const now = GLib.get_monotonic_time() / 1000;
        const doubleTap = now - this._lastTap < clutterSettings().double_click_time;
        this._lastTap = doubleTap ? 0 : now;

        if (doubleTap) {
            // Second tap: swap the spotlight for GNOME's overview.
            this._spotlight.close(false);
            Main.overview.toggle();
            return;
        }
        if (Main.overview.visible) {
            Main.overview.hide();
            return;
        }
        this._spotlight.toggle();
    }

    // The prompt flies from the bar into its dot's slot in the top bar's
    // right corner, and the dot lights up where it lands.
    async sendToWill(prompt, fromActor) {
        // The tour waits for this message: it opens Meet Will instead.
        if (this.tour?.takeEnter(prompt, fromActor))
            return;
        const [sx, sy] = fromActor.get_transformed_position();
        const [sw, sh] = fromActor.get_transformed_size();
        this._spotlight.close(false);

        const chat = this._dots.add(new Chat(prompt, newSessionId()));
        this._startChat(chat).catch(logError);

        const spark = new St.Label({style_class: 'wisp-flying-prompt', text: prompt});
        spark.clutter_text.ellipsize = 3;
        Main.uiGroup.add_child(spark);
        spark.set_position(sx, sy);
        spark.set_size(sw, sh);

        const gen = this._gen;
        const target = await this._dots.target(chat);
        if (!this._live(gen) || !target) {
            spark.destroy();
            return;
        }
        const [tx, ty] = target;
        const s = scaleFactor();

        // Text fades out early so it reads as shrinking into a light.
        spark.clutter_text.ease({opacity: 0, duration: FLY_MS / 2});
        spark.ease({
            x: tx - 4 * s, y: ty - 4 * s, width: 8 * s, height: 8 * s,
            duration: FLY_MS,
            mode: Clutter.AnimationMode.EASE_IN_OUT_CUBIC,
            onComplete: () => {
                spark.destroy();
                this._dots?.reveal(chat);
            },
        });
    }

    // The tour's Enter (tour.js, D-7.06-8): the message flies into a dot
    // like any prompt, but no run starts here. Meet Will opens in the Wisp
    // app in the same chat, with the message as its first line; Will's own
    // runs there then move the dot (onAppStarted). `onLanded` runs once the
    // dot shows.
    async meetWill(prompt, fromActor, onLanded) {
        const [sx, sy] = fromActor.get_transformed_position();
        const [sw, sh] = fromActor.get_transformed_size();
        this._spotlight.close(false);

        const chat = this._dots.add(new Chat(prompt || HELLO, newSessionId()));
        chat.title = 'Meet Will';
        chat.waitingForApp = true; // white until the app shows it, then seen
        if (!this._link?.openIntro(chat.sessionId, prompt || HELLO)) {
            chat.waitingForApp = false;
            chat.error = 'The Wisp app is not installed.';
            this._setState(chat, ChatState.FAILED);
        }

        const spark = new St.Label({style_class: 'wisp-flying-prompt', text: prompt});
        spark.clutter_text.ellipsize = 3;
        Main.uiGroup.add_child(spark);
        spark.set_position(sx, sy);
        spark.set_size(sw, sh);
        const gen = this._gen;
        const target = await this._dots.target(chat);
        if (!this._live(gen) || !target) {
            spark.destroy();
            if (this._live(gen))
                onLanded?.();
            return;
        }
        const [tx, ty] = target;
        const s = scaleFactor();
        spark.clutter_text.ease({opacity: 0, duration: FLY_MS / 2});
        spark.ease({
            x: tx - 4 * s, y: ty - 4 * s, width: 8 * s, height: 8 * s,
            duration: FLY_MS,
            mode: Clutter.AnimationMode.EASE_IN_OUT_CUBIC,
            onComplete: () => {
                spark.destroy();
                this._dots?.reveal(chat);
                onLanded?.();
            },
        });
    }

    get dotsButton() {
        return this._dots?.button ?? null;
    }

    // Meet Will's practice question (D-7.06-9), asked for by the Wisp app
    // when Will asks how careful he should be: a real popup under the dots,
    // in that chat, with the tour's hint beside it. Its answer goes nowhere:
    // the app reads it back with practiceAnswer() and then shows Will's
    // Careful, Balanced and Free.
    startPractice(session) {
        if (!this._enabled || !this._dots || !this._approvals || Main.sessionMode.isLocked)
            return false;
        if (this._practice?.answer === 'waiting' && this._practice.chat.sessionId === session)
            return true;
        this._endPractice('gone');
        let chat = this._dots.chats.find(c => c.sessionId === session);
        if (!chat) {
            chat = this._dots.add(new Chat('Meet Will', session));
            this._setState(chat, ChatState.SEEN);
            this._dots.reveal(chat);
        }
        chat.practicing = true;
        const id = `wisp-practice-${GLib.get_monotonic_time()}`;
        const request = this._approvals.add(chat, {
            practice: true,
            request_id: id,
            choices: ['once', 'deny'],
            description: 'Show you how I ask\n[wisp-ask]',
        });
        if (!request) {
            chat.practicing = false;
            return false;
        }
        this._practice = {chat, request, before: chat.state, answer: 'waiting'};
        this._setState(chat, ChatState.NEEDS_YOU);
        this.tour?.practiceShown();
        return true;
    }

    practiceAnswer(session) {
        const p = this._practice;
        return p && p.chat.sessionId === session ? p.answer : 'gone';
    }

    // The practice question is over: answered ('allow' or 'deny'), or gone
    // (a new run in its chat, or it timed out). The dot goes back to what it
    // was.
    _endPractice(answer) {
        const p = this._practice;
        if (!p || p.answer !== 'waiting')
            return;
        p.answer = answer;
        p.chat.practicing = false;
        this._approvals?.resolve(p.chat, p.request.requestId);
        if (p.chat.state === ChatState.NEEDS_YOU && !this._approvals?.pending(p.chat))
            this._setState(p.chat, p.before === ChatState.NEEDS_YOU ? ChatState.WORKING : p.before);
        if (answer === 'gone')
            this.tour?.practiceGone();
        else
            this.tour?.practiceAnswered(answer);
    }

    // The Wisp Store's Send to agent (Phase 5.02, D-5.01-5): a new chat in
    // the background, like a prompt from the bar but with nothing flying,
    // since the store's window is in front. Its dot lights up at once.
    // Refused while the screen is locked (EXT-02).
    askInBackground(prompt) {
        if (!this._enabled || !this._dots || Main.sessionMode.isLocked)
            return false;
        const chat = this._dots.add(new Chat(prompt, newSessionId()));
        this._dots.reveal(chat);
        this._startChat(chat).catch(logError);
        return true;
    }

    // desktop.js asks this before each of Will's clicks and keys: while one
    // of his questions waits for an answer (in the popup or the Wisp app), he
    // may not use the mouse or keyboard, so he can't click Allow on his own
    // question (D-2.05-5).
    questionWaiting() {
        return (this._approvals?.pending() ?? 0) > 0;
    }

    // The Stop button on "Will is using your computer" (desktop.js): end
    // every run Will is still working on.
    stopWill() {
        for (const chat of this._dots?.chats ?? []) {
            const busy = chat.state === ChatState.WORKING || chat.state === ChatState.NEEDS_YOU;
            if (busy && typeof chat.runId === 'string')
                this._engine?.stop(chat.runId).catch(logError);
        }
    }

    _setState(chat, state) {
        chat.state = state;
        if (state !== ChatState.WORKING && state !== ChatState.NEEDS_YOU)
            chat.finishedAt ||= GLib.get_monotonic_time();
        this._dots?.update(chat);
    }

    // What the shell does with one run's events, whoever started it.
    _handlers(chat) {
        // A chat can have several runs (follow-ups sent from the Wisp app);
        // only the newest one moves its dot, and never one from before the
        // extension was last turned off (EXT-23).
        const run = chat.runs = (chat.runs ?? 0) + 1;
        const gen = this._gen;
        const current = () => chat.runs === run && this._live(gen);
        return {
            // The engine opened the run's event stream again after it broke
            // (EXT-04) and Hermes replays the text from the start: begin the
            // reply afresh. The engine replays only the text; questions
            // already seen are skipped. Normally the stream just carries on
            // from the last event, and this isn't called.
            onRestart: () => {
                if (current())
                    chat.reply = '';
            },
            onDelta: text => {
                if (current())
                    chat.reply += text;
            },
            onApproval: event => {
                if (!current())
                    return;
                // A popup that cannot be drawn must not end the event stream
                // and mark the chat failed: the dot still blinks (GAP2-06).
                try {
                    this._approvals?.add(chat, event);
                } catch (e) {
                    logError(e, 'Wisp: could not show Will’s question');
                }
                this._setState(chat, ChatState.NEEDS_YOU);
            },
            onApprovalResolved: requestId => {
                this._approvals?.resolve(chat, requestId);
                if (current())
                    this._afterApproval(chat);
            },
            onTool: () => current() && this._afterApproval(chat),
            onDone: output => {
                if (!current())
                    return;
                this._approvals?.removeChat(chat);
                chat.reply = (output || chat.reply).trim();
                // Already on screen in the Wisp app: seen at once (D-3.02-2).
                this._setState(chat, this._link?.isViewing(chat.sessionId)
                    ? ChatState.SEEN : ChatState.READY);
            },
            onError: e => {
                if (!current())
                    return;
                this._approvals?.removeChat(chat);
                chat.error = e.message;
                // A failed dot stays until seen (D-2.03-2): one already on
                // screen in the Wisp app is seen at once, like an answer.
                const viewing = this._link?.isViewing(chat.sessionId);
                this._setState(chat, viewing ? ChatState.SEEN : ChatState.FAILED);
                if (!viewing)
                    Main.notify('Will hit a problem', e.message);
            },
        };
    }

    async _startChat(chat) {
        const gen = this._gen;
        const fail = (title, body) => {
            chat.error = body;
            this._setState(chat, ChatState.FAILED);
            Main.notify(title, body);
        };
        try {
            chat.runId = await this._engine.startChat(chat.prompt, chat.sessionId,
                this._handlers(chat));
        } catch (e) {
            // Turned off (log out) while it started: nothing to tell (EXT-23).
            if (!this._live(gen) || e.matches?.(Gio.IOErrorEnum, Gio.IOErrorEnum.CANCELLED))
                return;
            if (e.kind === 'not-set-up')
                fail('Will is not set up yet', 'Connect an AI first. Until setup exists, see the Wisp spotlight README.');
            else
                fail('Will could not start', e.message);
        }
    }

    // The user pressed Deny, Allow or Always allow on the popup.
    // If the answer didn't reach the engine this throws on, and the popup
    // keeps the question and says so: Will is still waiting, so the chat
    // stays yellow and the user can answer again (EXT-08, UX-05).
    async _answerApproval(request, choice) {
        if (request.practice) {
            this._endPractice(choice === 'deny' ? 'deny' : 'allow');
            return;
        }
        const chat = request.chat;
        const gen = this._gen;
        // true: taken; false: the question had already gone (timed out, or
        // answered elsewhere). Either way it is over here too: the engine's
        // echo may come later, or not at all.
        await this._engine.answer(request, choice);
        if (!this._live(gen))
            return;
        this._approvals?.resolve(chat, request.requestId);
        this._afterApproval(chat);
    }

    // Back to white once nothing is waiting for the user.
    _afterApproval(chat) {
        if (this._practice?.chat === chat && this._practice.answer === 'waiting' &&
            !this._approvals?.pending(chat))
            this._endPractice('gone'); // it timed out
        if (chat.state === ChatState.NEEDS_YOU && !this._approvals?.pending(chat))
            this._setState(chat, ChatState.WORKING);
    }

    // --- A chat's actions, from a right-click in the widget ----------------

    // What the widget's right-click actions do (widget.js). Renaming,
    // pinning and deleting go to Will's engine, like the Wisp app's chat
    // menu; a problem shows as a notification.
    _chatActions() {
        const problem = (what, e) => {
            if (this._enabled)
                Main.notify(`Couldn’t ${what}`, e?.message ?? String(e));
        };
        const known = chat => typeof chat.sessionId === 'string' && chat.sessionId !== '';
        return {
            open: chat => this._showChat(chat),
            rename: (chat, title) => {
                if (!known(chat))
                    return;
                this._engine.changeSession(chat.sessionId, 'PATCH', {title}).then(() => {
                    if (!this._enabled || !this._dots?.chats.includes(chat))
                        return;
                    chat.title = title.length > 48 ? `${title.slice(0, 47)}…` : title;
                    this._dots.update(chat);
                }).catch(e => problem('rename the chat', e));
            },
            isPinned: async chat => {
                if (!known(chat))
                    return false;
                const session = await this._engine.session(chat.sessionId);
                return !!session?.pinned;
            },
            pin: (chat, pinned) => {
                if (!known(chat))
                    return;
                this._engine.changeSession(chat.sessionId, 'PATCH', {pinned})
                    .catch(e => problem(pinned ? 'pin the chat' : 'unpin the chat', e));
            },
            stop: chat => {
                if (typeof chat.runId !== 'string')
                    return;
                this._engine.stop(chat.runId).catch(e => problem('stop Will', e));
            },
            // The dot goes; the chat stays in the Wisp app's list.
            dismiss: chat => this._forgetDot(chat),
            delete: chat => {
                const busy = chat.state === ChatState.WORKING || chat.state === ChatState.NEEDS_YOU;
                const stopFirst = busy && typeof chat.runId === 'string'
                    ? this._engine.stop(chat.runId).then(ok => {
                        if (!ok) throw new Error('Will could not be stopped. Try again before deleting.');
                        return this._engine.waitStopped(chat.runId);
                    }) : Promise.resolve();
                stopFirst.then(() => known(chat)
                    ? this._engine.changeSession(chat.sessionId, 'DELETE') : null)
                    .then(() => {
                        if (known(chat)) {
                            const cleanup = Gio.Subprocess.new(['/usr/libexec/wisp/wisp-projects-folder', 'forget-chat', chat.sessionId], Gio.SubprocessFlags.NONE);
                            cleanup.wait_check_async(null, (p, result) => {
                                try { p.wait_check_finish(result); } catch (e) { problem('remove the chat from its project', e); }
                            });
                        }
                        if (this._enabled)
                            this._forgetDot(chat);
                    })
                    .catch(e => problem('delete the chat', e));
            },
        };
    }

    // Take a chat's dot away, and any question of its still waiting.
    _forgetDot(chat) {
        if (!this._dots?.chats.includes(chat))
            return;
        if (this._practice?.chat === chat)
            this._endPractice('gone');
        this._approvals?.removeChat(chat);
        this._dots.remove(chat);
        this._syncWork();
    }

    // --- Linked chats (Phase 3.02), called by link.js ---------------------

    // The Wisp app started a run: it gets a dot like a chat from Super
    // (D-3.02-2). A follow-up in a chat that still has a dot reuses it.
    onAppStarted(sessionId, runId, title) {
        if (!this._dots)
            return;
        let chat = this._dots.chats.find(c => c.sessionId === sessionId);
        if (chat?.runId === runId)
            return;
        if (chat) {
            if (this._practice?.chat === chat)
                this._endPractice('gone');
            chat.waitingForApp = false;
            this._approvals?.removeChat(chat);
            chat.startedAt = GLib.get_monotonic_time();
            chat.finishedAt = 0;
            chat.reply = '';
            chat.error = '';
        } else {
            chat = this._dots.add(new Chat(title || 'New chat', sessionId));
            this._dots.reveal(chat);
        }
        chat.runId = runId;
        this._setState(chat, ChatState.WORKING);
        this._engine.follow(runId, this._handlers(chat));
    }

    // A Wisp window opened, switched or focused a chat: an answer or a
    // problem it shows is seen (D-2.03-2), and its questions ask inside the
    // app, not in a popup.
    onViewingChanged() {
        for (const chat of this._dots?.chats ?? []) {
            const done = chat.state === ChatState.READY || chat.state === ChatState.FAILED;
            if (done && this._link.isViewing(chat.sessionId))
                this._setState(chat, ChatState.SEEN);
            // The tour's Meet Will chat is on screen: its white dot goes gray.
            if (chat.waitingForApp && this._link.isViewing(chat.sessionId)) {
                chat.waitingForApp = false;
                this._setState(chat, ChatState.SEEN);
            }
        }
        this._approvals?.recheck();
    }

    // The run Will is still on in this chat, so the app can follow it.
    activeRun(sessionId) {
        const chat = this._dots?.chats.find(c => c.sessionId === sessionId);
        const busy = chat && (chat.state === ChatState.WORKING || chat.state === ChatState.NEEDS_YOU);
        return busy && typeof chat.runId === 'string' ? chat.runId : '';
    }

    // Every chat with a dot, for the dots in the app's chat list.
    states() {
        return (this._dots?.chats ?? [])
            .filter(c => c.sessionId)
            .map(c => ({session: c.sessionId, state: c.state}));
    }

    // "Show all chats" (D-2.04-1) opens the chat list in the Wisp app until
    // the harness app exists (D-3.02-1).
    _openHarness() {
        if (!this._link.openList())
            Main.notify('All chats', 'The Wisp app is not installed.');
    }

    // --- Will's safety rules (D-4.03-7, SEC-24) ---------------------------

    // wisp-engine-check writes engine-status.json after the engine starts.
    // "safety": "off" means the wisp-autonomy plugin is not running or
    // approvals are not manual, so Will would act without asking. The
    // widget then shows a row that opens the Wisp app. A missing or
    // unreadable file means not off; the dots do not change.
    _watchSafety() {
        this._safetyCancellable = new Gio.Cancellable();
        this._safetySerial = 0;
        try {
            this._safetyFile = Gio.File.new_for_path(runtimePath('engine-status.json'));
        } catch (e) {
            console.warn(`Wisp: can't find the engine status file: ${e.message}`);
            return;
        }
        try {
            this._safetyMonitor = this._safetyFile.monitor_file(Gio.FileMonitorFlags.NONE, null);
            this._safetyMonitorId = this._safetyMonitor.connect('changed', (_m, _f, _o, event) => {
                if (SAFETY_EVENTS.includes(event))
                    this._readSafety().catch(logError);
            });
        } catch (e) {
            console.warn(`Wisp: can't watch the engine status, checking every minute: ${e.message}`);
            this._safetyMonitor = null;
            this._safetyPollId = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, SAFETY_POLL_S, () => {
                this._readSafety().catch(logError);
                return GLib.SOURCE_CONTINUE;
            });
        }
        this._readSafety().catch(logError);
    }

    async _readSafety() {
        // Reads can finish out of order: only the newest one counts.
        const serial = ++this._safetySerial;
        let off = false;
        try {
            const [bytes] = await this._safetyFile.load_contents_async(this._safetyCancellable);
            off = JSON.parse(new TextDecoder().decode(bytes))?.safety === 'off';
        } catch (e) {
            if (e.matches?.(Gio.IOErrorEnum, Gio.IOErrorEnum.CANCELLED))
                return;
            // No file yet, or caught half-written: not off. The next
            // change reads it again.
        }
        if (serial !== this._safetySerial || !this._dots)
            return;
        this._dots.widget.setSafetyOff(off);
    }

    _unwatchSafety() {
        this._safetyCancellable?.cancel();
        this._safetyCancellable = null;
        if (this._safetyMonitor) {
            this._safetyMonitor.disconnect(this._safetyMonitorId);
            this._safetyMonitor.cancel();
            this._safetyMonitor = null;
        }
        this._safetyMonitorId = 0;
        if (this._safetyPollId) {
            GLib.source_remove(this._safetyPollId);
            this._safetyPollId = 0;
        }
        this._safetyFile = null;
    }

    // --- GNOME's High Contrast (A11Y-24) -----------------------------------

    // stylesheet-high-contrast.css goes on top of stylesheet.css while
    // High Contrast is on. GNOME's own handler (main.js) runs first and
    // builds a new theme that copies the sheets loaded so far, this one
    // included, so this acts on the theme that is current by then and
    // keeps track of whether it loaded the sheet. GNOME's extension loader
    // never loads the file by itself: its name is not stylesheet-<variant>.css.
    _watchHighContrast() {
        this._hcFile = this.dir.get_child('stylesheet-high-contrast.css');
        this._hcLoaded = false;
        this._hcId = St.Settings.get().connect('notify::high-contrast',
            () => this._syncHighContrast());
        this._syncHighContrast();
    }

    _syncHighContrast() {
        const want = St.Settings.get().high_contrast;
        if (want === this._hcLoaded || !this._hcFile)
            return;
        const theme = St.ThemeContext.get_for_stage(global.stage).get_theme();
        if (!want) {
            theme.unload_stylesheet(this._hcFile);
            this._hcLoaded = false;
            return;
        }
        try {
            theme.load_stylesheet(this._hcFile);
            this._hcLoaded = true;
        } catch (e) {
            console.warn(`Wisp: can't load the High Contrast styles: ${e.message}`);
        }
        // High Contrast is light only: the Wisp theme steps aside for it.
        this._syncTheme();
    }

    _unwatchHighContrast() {
        if (this._hcId)
            St.Settings.get().disconnect(this._hcId);
        this._hcId = 0;
        if (this._hcLoaded)
            St.ThemeContext.get_for_stage(global.stage).get_theme().unload_stylesheet(this._hcFile);
        this._hcLoaded = false;
        this._hcFile = null;
    }

    // --- Wisp's themes (D-7.04-7) -------------------------------------------

    // The Wisp app's Settings > Appearance writes ~/.config/wisp/appearance.json:
    // "follow" (the default: Wisp Paper while GNOME is Light, Wisp Night while
    // it is Dark) or one theme. stylesheet.css is Wisp Paper; any other theme
    // loads stylesheet-theme-<name>.css on top, written from the design tokens
    // by design/tokens/build_tokens.py. The taskbar dots never change. With
    // High Contrast on, no theme sheet is loaded: its sheet is light only.
    _watchTheme() {
        const config = GLib.get_user_config_dir();
        this._themeConfig = Gio.File.new_for_path(GLib.build_filenamev([config, 'wisp', 'appearance.json']));
        this._themeLoaded = null; // the Gio.File of the sheet loaded, if any
        try {
            this._themeMonitor = this._themeConfig.monitor_file(Gio.FileMonitorFlags.WATCH_MOVES, null);
            this._themeMonitorId = this._themeMonitor.connect('changed', () => this._syncTheme());
        } catch (e) {
            console.warn(`Wisp: can't watch the theme setting: ${e.message}`);
        }
        this._interface = new Gio.Settings({schema_id: 'org.gnome.desktop.interface'});
        this._schemeId = this._interface.connect('changed::color-scheme', () => this._syncTheme());
        this._syncTheme();
    }

    // "follow" or a theme from the file; anything else is "follow".
    _themeSetting() {
        try {
            const [, bytes] = this._themeConfig.load_contents(null);
            const theme = JSON.parse(new TextDecoder().decode(bytes))?.theme;
            if (['follow', ...WISP_THEMES].includes(theme))
                return theme;
        } catch {
            // no file yet, or half written: the default
        }
        return 'follow';
    }

    _syncTheme() {
        if (!this._themeConfig || !this._interface)
            return;
        const setting = this._themeSetting();
        const dark = this._interface.get_string('color-scheme') === 'prefer-dark';
        const name = WISP_THEMES.includes(setting) ? setting : (dark ? 'night' : 'paper');
        const wantName = St.Settings.get().high_contrast || name === 'paper' ? null : name;
        const want = wantName ? this.dir.get_child(`stylesheet-theme-${wantName}.css`) : null;
        const same = want && this._themeLoaded ? want.equal(this._themeLoaded) : want === this._themeLoaded;
        if (same)
            return;
        const theme = St.ThemeContext.get_for_stage(global.stage).get_theme();
        if (this._themeLoaded) {
            theme.unload_stylesheet(this._themeLoaded);
            this._themeLoaded = null;
        }
        if (!want)
            return;
        try {
            theme.load_stylesheet(want);
            this._themeLoaded = want;
        } catch (e) {
            console.warn(`Wisp: can't load the ${wantName} theme: ${e.message}`);
        }
    }

    _unwatchTheme() {
        if (this._themeMonitor) {
            if (this._themeMonitorId)
                this._themeMonitor.disconnect(this._themeMonitorId);
            this._themeMonitor.cancel();
        }
        this._themeMonitor = null;
        this._themeMonitorId = 0;
        if (this._interface && this._schemeId)
            this._interface.disconnect(this._schemeId);
        this._interface = null;
        this._schemeId = 0;
        if (this._themeLoaded)
            St.ThemeContext.get_for_stage(global.stage).get_theme().unload_stylesheet(this._themeLoaded);
        this._themeLoaded = null;
        this._themeConfig = null;
    }

    // --- Scheduled jobs (Phase 4.03), called by crons.js -------------------

    _cronChat(row) {
        let chat = this._dots?.chats.find(c => c.sessionId === row.id);
        if (!chat && this._dots) {
            chat = this._dots.add(new Chat(row.title || 'Scheduled job', row.id));
            chat.scheduled = true;
            this._dots.reveal(chat);
        }
        return chat;
    }

    // Will started a run of a scheduled job: a white dot, like any chat.
    _onCronStarted(row) {
        const chat = this._cronChat(row);
        if (chat)
            this._setState(chat, ChatState.WORKING);
    }

    // A run finished: green dot and a notification that opens its chat
    // (D-4.03-2). A run with nothing to tell (its check saw no change)
    // just drops its dot.
    async _onCronFinished(row, outcome) {
        const gen = this._gen;
        if (!this._enabled)
            return;
        if (outcome === 'quiet') {
            const chat = this._dots?.chats.find(c => c.sessionId === row.id);
            if (chat)
                this._dots.remove(chat);
            return;
        }
        const chat = this._cronChat(row);
        if (!chat)
            return;
        if (row.title)
            chat.title = row.title.length > 48 ? `${row.title.slice(0, 47)}…` : row.title;
        const viewing = this._link?.isViewing(chat.sessionId);
        if (outcome === 'failed') {
            chat.error = 'The scheduled job ended without an answer.';
            this._setState(chat, viewing ? ChatState.SEEN : ChatState.FAILED);
        } else {
            this._setState(chat, viewing ? ChatState.SEEN : ChatState.READY);
        }
        if (viewing)
            return;
        let answer = '';
        try {
            answer = (await this._engine.lastAnswer(row.id)).trim();
        } catch {
            // The notification still says the job is done.
        }
        // Turned off meanwhile, or off and on again: no notification from a
        // gone extension, nor about a chat of the old dots (EXT-23).
        if (!this._live(gen))
            return;
        chat.reply = answer;
        this._notify(chat, outcome === 'failed'
            ? `Scheduled job had a problem: ${row.title || 'job'}`
            : `Scheduled job done: ${row.title || 'job'}`,
        outcome === 'failed' ? chat.error : (answer.replace(/\s+/g, ' ').slice(0, 300) || 'Will finished. Open it to see what it did.'));
    }

    // Will's notification source, made when first needed; null once
    // turned off: never a new source from a gone extension (EXT-23).
    _noticeSource() {
        if (!this._enabled)
            return null;
        if (!this._notices) {
            this._notices = new MessageTray.Source({
                title: 'Will',
                icon: new Gio.FileIcon({file: this.dir.get_child('will-icon.svg')}),
            });
            this._notices.connect('destroy', () => (this._notices = null));
            Main.messageTray.add(this._notices);
        }
        return this._notices;
    }

    // A notification from Will that opens the chat when clicked.
    _notify(chat, title, body) {
        const source = this._noticeSource();
        if (!source)
            return;
        const notice = new MessageTray.Notification({source, title, body});
        notice.connect('activated', () => this._showChat(chat));
        source.addNotification(notice);
    }

    // A click on a chat in the widget opens it in the Wisp app (chat-view).
    _showChat(chat) {
        if (!this._enabled)
            return; // a notification clicked after the extension went away
        const busy = chat.state === ChatState.WORKING || chat.state === ChatState.NEEDS_YOU;
        // A chat that never reached the engine has nothing to show. A
        // scheduled run is always there, and is never followed live: its
        // run lives in Hermes's scheduler, not the run API.
        const started = typeof chat.runId === 'string' || chat.scheduled;
        const follow = busy && !chat.scheduled ? chat.runId : null;
        if (started && this._link.openChat(chat.sessionId, follow)) {
            if (chat.state === ChatState.READY || chat.state === ChatState.FAILED)
                this._setState(chat, ChatState.SEEN);
            return;
        }
        // Without the app: the Phase 2.04 stand-in.
        switch (chat.state) {
        case ChatState.WORKING:
            Main.notify('Will is working', chat.title);
            break;
        case ChatState.NEEDS_YOU:
            // Bring its question back up (the popup, Phase 2.05).
            this._dots.button.menu.close();
            if (!this._approvals.showFor(chat))
                Main.notify('Will needs your yes', chat.title);
            break;
        case ChatState.FAILED:
            Main.notify('Will hit a problem', chat.error);
            this._setState(chat, ChatState.SEEN);
            break;
        default:
            Main.notify('Will', chat.reply.slice(0, 400) || '(no answer)');
            this._setState(chat, ChatState.SEEN);
        }
    }
}
