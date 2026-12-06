// Wisp spotlight (Phase 2.02).
//
// One tap of Super opens the spotlight; a quick double tap opens GNOME's
// overview instead (D-2.02-1). The apps view stays on Super+A.
// Type to find apps and files, or send a sentence to Will.
//
// A prompt flies to the right of the top bar and becomes a taskbar dot
// (dots.js, Phase 2.03); the dots open the chat widget (widget.js, Phase
// 2.04). When Will needs a yes, the allow/deny popup (approvals.js, Phase
// 2.05) drops down under the dots. Chats are linked with the Wisp app
// (link.js, Phase 3.02): a click on a chat opens it there, and chats started
// in the app get dots too. Skill recording (recorder.js, Phase 4.07) starts
// from the Wisp app's Skills page or from here ("Record a skill").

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
import {CronWatch} from './crons.js';
import {DesktopControl} from './desktop.js';
import {Chat, ChatState, Dots} from './dots.js';
import {Engine} from './engine.js';
import {ChatLink} from './link.js';
import {Recorder} from './recorder.js';
import {Searcher} from './search.js';

const DOUBLE_TAP_MS = 350;
const FILE_SEARCH_DELAY_MS = 120;
const SENTENCE_WORDS = 3; // this many words or more reads as a prompt for Will
const FLY_MS = 480;
// The bar opens a little slower than it closes, like GNOME's menus.
const OPEN_MS = 180;
const CLOSE_MS = 120;
// Sizes in CSS px, multiplied by the display scale where they are used.
const BAR_WIDTH = 680;
const EDGE = 16; // the bar keeps this far from the top and bottom of the screen
const ROW_HEIGHT = 52; // one result row and the gap under it, about
const MAX_ROWS = 11; // "Record a skill", 5 apps, 4 files (search.js) and "Ask Will"

// A new chat id, in the same form the Wisp app makes them (wisp-<time>-<rand>).
function newSessionId() {
    const rand = GLib.random_int_range(0, 0x1000000).toString(16).padStart(6, '0');
    return `wisp-${Math.floor(Date.now() / 1000)}-${rand}`;
}

// Stage pixels per CSS px. St scales the stylesheet by it, so sizes set from
// JS must be scaled too, or HiDPI screens get a half-size bar (EXT-13). Read
// it when used: it changes with the display settings.
function scaleFactor() {
    return St.ThemeContext.get_for_stage(global.stage).scale_factor;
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
// One row in the results list.

const ResultRow = GObject.registerClass(
class ResultRow extends St.Button {
    _init(result) {
        super._init({
            style_class: `wisp-row wisp-row-${result.kind}`,
            x_expand: true,
            can_focus: false,
        });
        this.result = result;

        const box = new St.BoxLayout({style_class: 'wisp-row-box', x_expand: true});
        this.set_child(box);

        const iconBin = new St.Bin({style_class: 'wisp-row-icon', y_align: Clutter.ActorAlign.CENTER});
        const icon = result.createIcon?.();
        if (icon)
            iconBin.set_child(icon);
        box.add_child(iconBin);

        const text = new St.BoxLayout({vertical: true, x_expand: true, y_align: Clutter.ActorAlign.CENTER});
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
        if (selected)
            this.add_style_pseudo_class('selected');
        else
            this.remove_style_pseudo_class('selected');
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

        // Full-screen catcher: a click outside the bar closes it.
        this._backdrop = new St.Widget({
            style_class: 'wisp-spotlight-backdrop',
            reactive: true,
            visible: false,
        });
        this._backdrop.connect('button-press-event', () => {
            this.close();
            return Clutter.EVENT_STOP;
        });

        this._bar = new St.BoxLayout({
            style_class: 'wisp-spotlight',
            vertical: true,
            reactive: true,
        });
        this._backdrop.add_child(this._bar);

        const inputRow = new St.BoxLayout({style_class: 'wisp-input-row'});
        const markFile = ext.dir.get_child('wisp-mark.svg');
        inputRow.add_child(new St.Icon({
            gicon: new Gio.FileIcon({file: markFile}),
            style_class: 'wisp-mark',
            y_align: Clutter.ActorAlign.CENTER,
        }));
        // The entry and, on top of it, the gray autofill ("fire|fox — Open app").
        // The ghost repeats the typed text invisibly so the gray part lines up.
        const field = new St.Widget({layout_manager: new Clutter.BinLayout(), x_expand: true});
        this._entry = new St.Entry({
            style_class: 'wisp-entry',
            hint_text: 'Search apps and files, or ask Will',
            can_focus: true,
            x_expand: true,
        });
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

        this._list = new St.BoxLayout({style_class: 'wisp-results', vertical: true});
        // On a short screen the rows scroll, so the bar never runs off the
        // bottom and "Ask Will" stays reachable (GAP2-08). open() caps it.
        this._scroll = new St.ScrollView({
            hscrollbar_policy: St.PolicyType.NEVER,
            vscrollbar_policy: St.PolicyType.AUTOMATIC,
            overlay_scrollbars: true,
            child: this._list,
        });
        this._bar.add_child(this._scroll);

        this._footer = new St.Label({
            style_class: 'wisp-footer',
            text: 'Tab for the next suggestion  ·  Ctrl+Enter to ask Will  ·  Double-tap Super for the overview',
        });
        this._bar.add_child(this._footer);

        this._entry.clutter_text.connect('text-changed', () => this._onTextChanged());
        this._entry.clutter_text.connect('key-press-event', (_a, event) => this._onKeyPress(event));

        Main.uiGroup.add_child(this._backdrop);
        this._overviewId = Main.overview.connect('showing', () => this.close(false));
        // A screen plugged in, unplugged or rescaled while the bar is open:
        // close it, so it never sits off screen holding the keyboard (GAP2-02).
        this._monitorsId = Main.layoutManager.connect('monitors-changed', () => this.close(false));
    }

    get isOpen() {
        return this._backdrop.visible && !this._closing;
    }

    open() {
        if (this.isOpen)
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

        this._entry.text = '';
        this._render();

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
        this._entry.grab_key_focus();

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
        this._cancelFileSearch();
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
        this._render();
        this._cancelFileSearch();
        const query = this._entry.text;
        if (query.trim().length < 2)
            return;
        this._fileTimeoutId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, FILE_SEARCH_DELAY_MS, () => {
            this._fileTimeoutId = 0;
            const cancellable = new Gio.Cancellable();
            this._fileCancellable = cancellable;
            this._searcher.searchFiles(query, cancellable).then(files => {
                if (cancellable.is_cancelled() || this._entry.text !== query)
                    return;
                this._fileResults = files;
                this._render();
            }).catch(e => console.warn(`Wisp spotlight: file search failed: ${e.message}`));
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

    // Q17 (app/file vs prompt) is still with the user; this is the
    // recommended "smart" behaviour: short text that matches opens the match,
    // a sentence or no match goes to Will, Ctrl+Enter always goes to Will.
    _render() {
        const query = this._entry.text.trim();
        this._list.destroy_all_children();
        this._rows = [];
        this._results = [];
        this._selected = 0;

        if (query.length === 0) {
            this._scroll.hide();
            this._updateGhost();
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
        // sentence, else the best match.
        this._results = [...matches];
        if (apps.length === 0 && !record && !isSentence && query.length >= 2)
            this._results.push(this._installRow(query));
        this._results.push(will);
        this._defaultIndex = isSentence && !prefixMatch ? this._results.length - 1 : 0;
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
            if (result.kind === 'record') {
                // UX-06 (D-4.07-6): a row that appears, or scrolls, under a
                // resting pointer gets a hover without the mouse moving, and
                // Enter would then start a recording the text did not ask
                // for. The record row is picked only when the mouse really
                // moves over it.
                row.connect('motion-event', () => {
                    if (this._selected !== i && this._pointerMoved())
                        this._pick(i, false);
                    return Clutter.EVENT_PROPAGATE;
                });
            } else {
                row.connect('notify::hover', () => {
                    if (row.hover)
                        this._pick(i, false);
                });
            }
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
        const action = {
            app: 'Open app', file: 'Open file', will: 'Ask Will', install: 'Ask Will to install',
        }[result.kind];
        let rest;
        if (result.kind !== 'will' && result.kind !== 'install' &&
            result.title.toLowerCase().startsWith(typed.toLowerCase()))
            rest = `${result.title.slice(typed.length)} — ${action}`;
        else if (result.kind === 'app' || result.kind === 'file')
            rest = ` — ${result.title}`;
        else
            rest = ` — ${action}`;
        const esc = GLib.markup_escape_text;
        this._ghost.clutter_text.set_markup(
            `<span fgalpha="1">${esc(typed, -1)}</span>` +
            `<span foreground="#9A9CA3">${esc(rest, -1)}</span>`);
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
        case Clutter.KEY_ISO_Enter: {
            const query = this._entry.text.trim();
            if (!query)
                return Clutter.EVENT_STOP;
            if (ctrl)
                this._ext.sendToWill(query, this._entry);
            else
                this._activate(this._selected);
            return Clutter.EVENT_STOP;
        }
        }
        return Clutter.EVENT_PROPAGATE;
    }

    destroy() {
        this.close(false);
        Main.overview.disconnect(this._overviewId);
        Main.layoutManager.disconnect(this._monitorsId);
        this._closing = false; // a fade still running must not touch it
        this._backdrop.destroy();
    }
}

// ---------------------------------------------------------------------------

export default class WispSpotlightExtension extends Extension {
    enable() {
        this._engine = new Engine();
        this._dots = new Dots(this.dir);
        this._dots.onChatClicked = chat => this._showChat(chat);
        this._dots.onShowAll = () => this._openHarness();
        this._approvals = new ApprovalPopups(this._dots.button,
            this.dir.get_child('will-icon.svg'),
            (request, choice) => this._answerApproval(request, choice));
        this._approvals.onExpired = chat => this._afterApproval(chat);
        this._link = new ChatLink(this);
        this.recorder = new Recorder({
            windowForPid: pid => this._link?.windowForPid(pid) ?? null,
            onStopped: (id, pid) => {
                if (!this._link?.openRecording(id, pid))
                    Main.notify('Recording saved', 'Open the Wisp app’s Skills page to check it and teach Will.');
            },
        });
        // A chat open in front of the user asks inside the Wisp app instead.
        this._approvals.quiet = chat => this._link?.isViewing(chat.sessionId) ?? false;
        // The widget opens in the same spot: the popup steps aside meanwhile.
        this._menuId = this._dots.button.menu.connect('open-state-changed',
            (_menu, open) => this._approvals?.hold(open));
        this._spotlight = new Spotlight(this);
        // Runs of scheduled jobs get dots and a notification (D-4.03-2).
        this._crons = new CronWatch(this._engine, {
            onStarted: row => this._onCronStarted(row),
            onFinished: (row, outcome) => this._onCronFinished(row, outcome).catch(logError),
        });
        this._lastTap = 0;
        this._superKey = new SuperKey(() => this._onSuper());
        // Will's eyes and hands on the desktop (Phase 2.06, D-2.06-3)
        this._desktop = new DesktopControl(this);
    }

    disable() {
        this._desktop?.destroy();
        this._desktop = null;
        this.recorder?.destroy();
        this.recorder = null;
        this._crons?.destroy();
        this._crons = null;
        this._notices?.destroy();
        this._notices = null;
        this._superKey?.destroy();
        this._spotlight?.destroy();
        this._approvals?.destroy();
        this._link?.destroy();
        if (this._menuId)
            this._dots?.button.menu.disconnect(this._menuId);
        this._dots?.destroy();
        this._engine?.destroy();
        this._superKey = this._spotlight = this._approvals = this._dots = this._engine = null;
        this._link = null;
        this._menuId = 0;
    }

    _onSuper() {
        this.recorder?.noteKey('Super');
        const now = GLib.get_monotonic_time() / 1000;
        const doubleTap = now - this._lastTap < DOUBLE_TAP_MS;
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

        const target = await this._dots.target(chat);
        if (!this._dots || !target) {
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

    // The Wisp Store's Send to agent (Phase 5.02, D-5.01-5): a new chat in
    // the background, like a prompt from the bar but with nothing flying,
    // since the store's window is in front. Its dot lights up at once.
    askInBackground(prompt) {
        if (!this._dots)
            return false;
        const chat = this._dots.add(new Chat(prompt, newSessionId()));
        this._dots.reveal(chat);
        this._startChat(chat).catch(logError);
        return true;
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
        // only the newest one moves its dot.
        const run = chat.runs = (chat.runs ?? 0) + 1;
        const current = () => chat.runs === run;
        return {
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
                this._setState(chat, ChatState.FAILED);
                if (!this._link?.isViewing(chat.sessionId))
                    Main.notify('Will hit a problem', e.message);
            },
        };
    }

    async _startChat(chat) {
        const fail = (title, body) => {
            chat.error = body;
            this._setState(chat, ChatState.FAILED);
            Main.notify(title, body);
        };
        try {
            chat.runId = await this._engine.startChat(chat.prompt, chat.sessionId,
                this._handlers(chat));
        } catch (e) {
            if (e.kind === 'not-set-up')
                fail('Will is not set up yet', 'Connect an AI first. Until setup exists, see the Wisp spotlight README.');
            else
                fail('Will could not start', e.message);
        }
    }

    // The user pressed Deny, Allow or Always allow on the popup.
    async _answerApproval(request, choice) {
        const chat = request.chat;
        try {
            await this._engine.answer(request, choice);
        } catch (e) {
            Main.notify('Will could not hear your answer', e.message);
        }
        // Drop it here too: the engine's echo may come later, or not at all.
        this._approvals?.resolve(chat, request.requestId);
        this._afterApproval(chat);
    }

    // Back to white once nothing is waiting for the user.
    _afterApproval(chat) {
        if (chat.state === ChatState.NEEDS_YOU && !this._approvals?.pending(chat))
            this._setState(chat, ChatState.WORKING);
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

    // A Wisp window opened, switched or focused a chat: an answer it shows
    // is seen, and its questions ask inside the app, not in a popup.
    onViewingChanged() {
        for (const chat of this._dots?.chats ?? []) {
            if (chat.state === ChatState.READY && this._link.isViewing(chat.sessionId))
                this._setState(chat, ChatState.SEEN);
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
            this._setState(chat, ChatState.FAILED);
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
        chat.reply = answer;
        this._notify(chat, outcome === 'failed'
            ? `Scheduled job had a problem: ${row.title || 'job'}`
            : `Scheduled job done: ${row.title || 'job'}`,
        outcome === 'failed' ? chat.error : (answer.replace(/\s+/g, ' ').slice(0, 300) || 'Will finished. Open it to see what it did.'));
    }

    // A notification from Will that opens the chat when clicked.
    _notify(chat, title, body) {
        if (!this._notices) {
            this._notices = new MessageTray.Source({
                title: 'Will',
                icon: new Gio.FileIcon({file: this.dir.get_child('will-icon.svg')}),
            });
            this._notices.connect('destroy', () => (this._notices = null));
            Main.messageTray.add(this._notices);
        }
        const notice = new MessageTray.Notification({source: this._notices, title, body});
        notice.connect('activated', () => this._showChat(chat));
        this._notices.addNotification(notice);
    }

    // A click on a chat in the widget opens it in the Wisp app (chat-view).
    _showChat(chat) {
        const busy = chat.state === ChatState.WORKING || chat.state === ChatState.NEEDS_YOU;
        // A chat that never reached the engine has nothing to show. A
        // scheduled run is always there, and is never followed live: its
        // run lives in Hermes's scheduler, not the run API.
        const started = typeof chat.runId === 'string' || chat.scheduled;
        const follow = busy && !chat.scheduled ? chat.runId : null;
        if (started && this._link.openChat(chat.sessionId, follow)) {
            if (chat.state === ChatState.READY)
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
            break;
        default:
            Main.notify('Will', chat.reply.slice(0, 400) || '(no answer)');
            this._setState(chat, ChatState.SEEN);
        }
    }
}
