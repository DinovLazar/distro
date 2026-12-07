// The chat widget (Phase 2.04): drops down from the taskbar dots on hover or
// click. Lists the 5 newest chats, each with its name, what it is doing and
// how long Will has been working on it. A "Show all chats" row under them
// opens the chat list in the Wisp app until the harness app (extended-view,
// Part 4) exists (D-2.04-1, D-3.02-1). Clicking a chat opens it in the Wisp
// app (Phase 3.02, see link.js). Look: the "calm list" the user picked
// (D-2.04-2). When Will's safety rules are off, a row at the top says so
// (D-4.03-7).

import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import Gio from 'gi://Gio';
import St from 'gi://St';

import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';

const TICK_MS = 1000;
const MAX_ROWS = 5;

// "8s", "2m 10s", "1h 5m"
function formatDuration(us) {
    const s = Math.max(0, Math.floor(us / GLib.USEC_PER_SEC));
    if (s < 60)
        return `${s}s`;
    const m = Math.floor(s / 60);
    if (m < 60)
        return `${m}m ${s % 60}s`;
    return `${Math.floor(m / 60)}h ${m % 60}m`;
}

// The same time in words, to the minute, for a row's spoken name: a name
// with seconds in it would change every second the widget is open, and a
// screen reader may read each change out (A11Y-11).
function spokenDuration(us) {
    const m = Math.floor(Math.max(0, us) / GLib.USEC_PER_SEC / 60);
    const minutes = n => `${n} minute${n === 1 ? '' : 's'}`;
    if (m < 1)
        return 'under a minute';
    if (m < 60)
        return minutes(m);
    const h = Math.floor(m / 60);
    const hours = `${h} hour${h === 1 ? '' : 's'}`;
    return m % 60 ? `${hours} ${minutes(m % 60)}` : hours;
}

// A chat's state in words, for screen readers (D-2.03-2). The dots, their
// top-bar button and the widget's rows all say the same.
const STATE_WORDS = Object.freeze({
    'working': 'working',
    'needs-you': 'waiting for your yes',
    'ready': 'answer ready',
    'seen': 'seen',
    'failed': 'didn’t finish',
});

export function stateWords(state) {
    return STATE_WORDS[state] ?? STATE_WORDS.seen;
}

// How many chats are in each state worth a look. Seen chats are caught up
// and not counted. Spoken most urgent first; the widget's line keeps the
// order D-2.04-1 shows ("2 working · 1 needs you"), failed last.
const SPOKEN_ORDER = ['needs-you', 'working', 'ready', 'failed'];
const SHOWN_ORDER = ['working', 'needs-you', 'ready', 'failed'];

function countStates(chats, order) {
    return order
        .map(state => [state, chats.filter(c => c.state === state).length])
        .filter(([, n]) => n > 0);
}

// "1 waiting for your yes, 2 working, 1 answer ready", or "all caught up":
// the dots' name for screen readers (A11Y-11).
export function chatSummary(chats) {
    const parts = countStates(chats, SPOKEN_ORDER).map(([state, n]) => `${n} ${stateWords(state)}`);
    return parts.length ? parts.join(', ') : 'all caught up';
}

// The widget's own summary line keeps its short words: "2 working · 1 needs you".
const SHORT_WORDS = {
    'needs-you': n => `${n} need${n === 1 ? 's' : ''} you`,
    'working': n => `${n} working`,
    'ready': n => `${n} ready`,
    'failed': n => `${n} didn’t finish`,
};

// Colour, status and time for each chat state (D-2.03-1). Failed chats get
// their own red dot (D-2.03-2).
function describe(chat) {
    const time = formatDuration(chat.elapsed);
    switch (chat.state) {
    case 'working':
        return {colour: 'white', status: 'Working…', time};
    case 'needs-you':
        return {colour: 'yellow', status: 'Waiting for your yes', time};
    case 'ready':
        return {colour: 'green', status: 'Answer ready', time};
    case 'failed':
        return {colour: 'red', status: 'Didn’t finish', time: ''};
    default:
        return {colour: 'gray', status: 'Seen', time};
    }
}

function capitalise(text) {
    return text ? text[0].toUpperCase() + text.slice(1) : text;
}

// Only when it changed: setting a label's text lays it out again.
function setText(label, text) {
    if (label.text !== text)
        label.text = text;
}

// Only when it changed: a screen reader may read a new name out.
function setName(actor, name) {
    if (actor.accessible_name !== name)
        actor.accessible_name = name;
}

// "Tidy Downloads, Waiting for your yes, 2 minutes" (A11Y-11).
function rowName(chat) {
    const {status, time} = describe(chat);
    return [capitalise(chat.title), status, time && spokenDuration(chat.elapsed)].filter(Boolean).join(', ');
}

export class ChatWidget {
    constructor(menu, iconFile, getChats, onChatClicked, onShowAll) {
        this._menu = menu;
        this._getChats = getChats;
        this._onChatClicked = onChatClicked;
        this._onShowAll = onShowAll;
        this._tickId = 0;
        this._destroyed = false;
        // chat id -> {item, chat, dot, title, status, time, state}, newest
        // first, as shown
        this._rows = new Map();
        this.onSafety = null; // set by the extension: opens the Wisp app

        menu.actor.add_style_class_name('wisp-widget');

        // Header: Will and a one-line summary, then a hairline.
        const header = new St.BoxLayout({style_class: 'wisp-widget-header'});
        const avatar = new St.Bin({
            style_class: 'wisp-widget-avatar',
            y_align: Clutter.ActorAlign.CENTER,
        });
        avatar.set_child(new St.Icon({
            gicon: new Gio.FileIcon({file: iconFile}),
            style_class: 'wisp-widget-will',
        }));
        header.add_child(avatar);
        const titles = new St.BoxLayout({
            orientation: Clutter.Orientation.VERTICAL,
            y_align: Clutter.ActorAlign.CENTER,
        });
        titles.add_child(new St.Label({style_class: 'wisp-widget-title', text: 'Will'}));
        this._summary = new St.Label({style_class: 'wisp-widget-summary'});
        titles.add_child(this._summary);
        header.add_child(titles);
        menu.box.add_child(header);
        menu.box.add_child(new St.Widget({style_class: 'wisp-widget-divider'}));

        // Will's safety rules are off (D-4.03-7, SEC-24): a calm row at the
        // top of the list, shown by setSafetyOff(). A click calls onSafety,
        // which opens the Wisp app; the app shows how to turn them back on.
        //  (!)  Will’s safety rules are off                 >
        //       Open Wisp to turn them back on
        this._safety = new PopupMenu.PopupBaseMenuItem({style_class: 'wisp-widget-safety'});
        this._safety._ornamentIcon?.hide();
        this._safety.add_child(new St.Icon({
            icon_name: 'dialog-warning-symbolic',
            style_class: 'wisp-widget-safety-icon',
            y_align: Clutter.ActorAlign.CENTER,
        }));
        const safetyText = new St.BoxLayout({
            orientation: Clutter.Orientation.VERTICAL,
            x_expand: true,
            y_align: Clutter.ActorAlign.CENTER,
        });
        const safetyTitle = new St.Label({
            style_class: 'wisp-widget-safety-title',
            text: 'Will’s safety rules are off',
        });
        safetyText.add_child(safetyTitle);
        safetyText.add_child(new St.Label({
            style_class: 'wisp-widget-safety-hint',
            text: 'Open Wisp to turn them back on',
        }));
        this._safety.add_child(safetyText);
        this._safety.add_child(new St.Icon({
            icon_name: 'go-next-symbolic',
            style_class: 'wisp-widget-more-icon',
            y_align: Clutter.ActorAlign.CENTER,
        }));
        this._safety.label_actor = safetyTitle;
        this._safety.connect('activate', () => this.onSafety?.());
        this._safety.visible = false;
        menu.addMenuItem(this._safety);

        this._section = new PopupMenu.PopupMenuSection();
        menu.addMenuItem(this._section);

        // Always under the list: everything else lives in the harness app.
        // [Show all chats  7]                                   >
        this._showAll = new PopupMenu.PopupBaseMenuItem({style_class: 'wisp-widget-more'});
        this._showAll._ornamentIcon?.hide();
        const more = new St.BoxLayout({
            style_class: 'wisp-widget-more-box',
            x_expand: true,
        });
        more.add_child(new St.Label({
            style_class: 'wisp-widget-more-label',
            text: 'Show all chats',
            y_align: Clutter.ActorAlign.CENTER,
        }));
        this._showAllCount = new St.Label({
            style_class: 'wisp-widget-more-count',
            y_align: Clutter.ActorAlign.CENTER,
        });
        more.add_child(this._showAllCount);
        more.add_child(new St.Widget({x_expand: true}));
        more.add_child(new St.Icon({
            icon_name: 'go-next-symbolic',
            style_class: 'wisp-widget-more-icon',
            y_align: Clutter.ActorAlign.CENTER,
        }));
        this._showAll.add_child(more);
        this._showAll.accessible_name = 'Show all chats';
        this._showAll.connect('activate', () => this._onShowAll());
        menu.addMenuItem(this._showAll);

        this._openId = menu.connect('open-state-changed', (_m, open) => {
            if (open) {
                this.refresh();
                this._startTick();
            } else {
                this._stopTick();
            }
        });
    }

    // Show or hide the "safety rules are off" row (D-4.03-7). The dots stay
    // as they are; only the widget says it.
    setSafetyOff(off) {
        this._safety.visible = off;
    }

    // The rows are built once and then updated in place. They are built
    // again only when the 5 newest chats or their order change, so hover,
    // keyboard focus and a click in progress survive (EXT-07, PERF-09,
    // UX-14). Called by the dots whenever a chat changes.
    refresh() {
        if (this._destroyed || !this._menu.isOpen)
            return;
        const chats = this._getChats().reverse(); // newest first
        const parts = countStates(chats, SHOWN_ORDER).map(([state, n]) => SHORT_WORDS[state](n));
        setText(this._summary, parts.length ? parts.join(' · ') : 'All caught up');

        const newest = chats.slice(0, MAX_ROWS);
        const ids = [...this._rows.keys()];
        const same = ids.length === newest.length && newest.every((c, i) => c.id === ids[i]);
        if (same) {
            for (const chat of newest)
                this._updateRow(this._rows.get(chat.id), chat);
        } else {
            // The keyboard was on a row: it stays on the same chat, or
            // on the list if that chat has left it (A11Y-11).
            const focused = [...this._rows.values()].find(r => r.item.has_key_focus());
            this._section.removeAll();
            this._rows.clear();
            for (const chat of newest) {
                const row = this._row(chat);
                this._rows.set(chat.id, row);
                this._section.addMenuItem(row.item);
            }
            if (focused) {
                const again = this._rows.get(focused.chat.id) ?? this._rows.values().next().value;
                (again?.item ?? this._showAll).grab_key_focus();
            }
        }
        setText(this._showAllCount, chats.length ? `${chats.length}` : '');
        setName(this._showAll, chats.length ? `Show all chats, ${chats.length}` : 'Show all chats');
    }

    // (dot)  Title                       2m 10s
    //        Working…
    // A plain dot in the same colour as the chat's dot in the top bar
    // (D-2.03-1), red for a chat that didn't finish (D-2.03-2): the calm
    // look stays (D-2.04-2). White gets a thin gray ring so it shows on the
    // white card.
    _row(chat) {
        const item = new PopupMenu.PopupBaseMenuItem({
            style_class: `wisp-widget-row wisp-widget-row-${chat.state}`,
        });
        item._ornamentIcon?.hide();

        const dot = new St.Widget({y_align: Clutter.ActorAlign.CENTER});
        item.add_child(dot);

        const text = new St.BoxLayout({
            orientation: Clutter.Orientation.VERTICAL,
            x_expand: true,
            y_align: Clutter.ActorAlign.CENTER,
        });
        const title = new St.Label({style_class: 'wisp-widget-chat'});
        title.clutter_text.ellipsize = 3; // Pango.EllipsizeMode.END
        text.add_child(title);
        // Screen readers read the row as one: its name says the chat, its
        // state and time in words (A11Y-11).
        item.label_actor = title;
        const status = new St.Label({style_class: 'wisp-widget-status'});
        text.add_child(status);
        item.add_child(text);

        const time = new St.Label({
            style_class: 'wisp-widget-time',
            y_align: Clutter.ActorAlign.CENTER,
        });
        item.add_child(time);

        const row = {item, chat, dot, title, status, time, state: chat.state};
        this._updateRow(row, chat);
        // The chat this row shows now, not the one it was built for.
        item.connect('activate', () => this._onChatClicked(row.chat));
        return row;
    }

    _updateRow(row, chat) {
        const {colour, status, time} = describe(chat);
        row.chat = chat;
        row.dot.style_class = `wisp-widget-dot wisp-widget-dot-${colour}`;
        setText(row.title, capitalise(chat.title));
        setText(row.status, status);
        setText(row.time, time);
        setName(row.item, rowName(chat));
        if (row.state !== chat.state) {
            // Only this class: setting style_class would drop the menu
            // item's own (popup-menu-item).
            row.item.remove_style_class_name(`wisp-widget-row-${row.state}`);
            row.item.add_style_class_name(`wisp-widget-row-${chat.state}`);
            row.state = chat.state;
        }
    }

    // Keep the "time working" counters live while the widget is open. Only
    // the times change here: nothing is rebuilt. Spoken names change at
    // most once a minute (rowName), and the row the keyboard is on keeps
    // its name until its chat changes, so a screen reader doesn't read it
    // out again.
    _updateTimes() {
        if (this._destroyed)
            return;
        for (const row of this._rows.values()) {
            setText(row.time, describe(row.chat).time);
            if (!row.item.has_key_focus())
                setName(row.item, rowName(row.chat));
        }
    }

    _startTick() {
        if (this._tickId)
            return;
        this._tickId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, TICK_MS, () => {
            this._updateTimes();
            return GLib.SOURCE_CONTINUE;
        });
    }

    _stopTick() {
        if (this._tickId) {
            GLib.source_remove(this._tickId);
            this._tickId = 0;
        }
    }

    destroy() {
        this._destroyed = true;
        this._stopTick();
        this._menu.disconnect(this._openId);
        this._rows.clear();
    }
}
