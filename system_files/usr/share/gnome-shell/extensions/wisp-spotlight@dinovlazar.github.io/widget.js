// The chat widget (Phase 2.04): drops down from the taskbar dots on hover or
// click. Lists the 5 newest chats, each with its name, what it is doing and
// how long Will has been working on it. A "Show all chats" row under them
// opens the chat list in the Wisp app until the harness app (extended-view,
// Part 4) exists (D-2.04-1, D-3.02-1). Clicking a chat opens it in the Wisp
// app (Phase 3.02, see link.js). When Will's safety rules are off, a row at
// the top says so (D-4.03-7).
//
// Built only from GNOME's own menu parts (the user, 13 Dec, D-2.04-4): a
// labelled separator for the summary, one submenu row per chat, plain image
// rows for its actions, and GNOME's own dialogs for Rename and Delete. A
// right-click on a chat (or on its dot in the top bar), the Right arrow or
// the Menu key opens that chat's actions under it: Open, Rename, Pin to the
// top, Stop or Remove from the top bar, Delete (the user, 13 Dec, D-2.04-3).
// The extension does them (its `actions` object), through Will's engine.

import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import St from 'gi://St';

import * as Dialog from 'resource:///org/gnome/shell/ui/dialog.js';
import * as ModalDialog from 'resource:///org/gnome/shell/ui/modalDialog.js';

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

// The question dialogs Rename and Delete use: GNOME's own modal dialog with
// a title, a line of text and buttons. Escape is the first button.
function openDialog({title, description, buttons, extra = null, focus = null}) {
    const dialog = new ModalDialog.ModalDialog({styleClass: 'wisp-dialog'});
    const content = new Dialog.MessageDialogContent({title, description});
    if (extra)
        content.add_child(extra);
    dialog.contentLayout.add_child(content);
    dialog.setButtons(buttons.map((b, i) => ({
        label: b.label,
        action: () => {
            dialog.close();
            b.action?.();
        },
        key: i === 0 ? Clutter.KEY_Escape : undefined,
        default: b.default ?? false,
    })));
    if (focus)
        dialog.setInitialKeyFocus(focus);
    if (!dialog.open()) {
        // GNOME could not give it the keyboard (another one holds it).
        dialog.destroy();
        return null;
    }
    return dialog;
}

// One chat: GNOME's submenu row. A left click (or Enter) opens the chat; a
// right-click, the arrow, the Right key or the Menu key shows its actions
// under it.
const ChatRow = GObject.registerClass(
class ChatRow extends PopupMenu.PopupSubMenuMenuItem {
    _init(widget) {
        super._init('', false);
        this._widget = widget;
        this.add_style_class_name('wisp-widget-row');

        // The chat's colour, as in the top bar (D-2.03-1, D-2.03-2).
        this.dot = new St.Widget({y_align: Clutter.ActorAlign.CENTER});
        this.insert_child_below(this.dot, this.label);
        this.label.clutter_text.ellipsize = 3; // Pango.EllipsizeMode.END
        this.label.x_expand = true;
        // "Working · 2m 10s", dimmed, before the arrow.
        this.status = new St.Label({
            style_class: 'popup-inactive-menu-item wisp-widget-status',
            y_align: Clutter.ActorAlign.CENTER,
        });
        this.insert_child_below(this.status, this._triangleBin);

    }

    // GNOME opens an empty submenu not at all: the actions are made just
    // before it opens, so they match the chat now.
    setSubmenuShown(open) {
        if (open && !this.menu.isOpen)
            this._widget._fillActions(this);
        super.setSubmenuShown(open);
    }

    activate(event) {
        if (this._wantsActions(event)) {
            this.setSubmenuShown(!this.menu.isOpen);
            return;
        }
        // A plain click or Enter: open the chat. Emitting 'activate' also
        // closes the menu, as for any row.
        this.emit('activate', event);
    }

    _wantsActions(event) {
        if (!event)
            return false;
        const type = event.type();
        if (type === Clutter.EventType.BUTTON_PRESS || type === Clutter.EventType.BUTTON_RELEASE) {
            if (event.get_button() === Clutter.BUTTON_SECONDARY)
                return true;
            // A click on the arrow opens the actions too.
            const target = global.stage.get_event_actor(event);
            return this._triangleBin.contains(target);
        }
        return false;
    }

    vfunc_key_press_event(event) {
        const key = event.get_key_symbol();
        const shift = (event.get_state() & Clutter.ModifierType.SHIFT_MASK) !== 0;
        if (key === Clutter.KEY_Menu || (shift && key === Clutter.KEY_F10)) {
            this.setSubmenuShown(true);
            this.menu.actor.navigate_focus(null, St.DirectionType.DOWN, false);
            return Clutter.EVENT_STOP;
        }
        return super.vfunc_key_press_event(event);
    }
});

export class ChatWidget {
    constructor(menu, _iconFile, getChats, onChatClicked, onShowAll) {
        this._menu = menu;
        this._getChats = getChats;
        this._onChatClicked = onChatClicked;
        this._onShowAll = onShowAll;
        this._tickId = 0;
        this._destroyed = false;
        // chat id -> {item, chat, state}, newest first, as shown
        this._rows = new Map();
        this._extra = null; // a chat outside the newest 5 whose actions show
        this.onSafety = null; // set by the extension: opens the Wisp app
        this.actions = null; // set by the extension: open, rename, pin, ...

        menu.actor.add_style_class_name('wisp-widget');

        // "Will · 2 working · 1 needs you"
        this._header = new PopupMenu.PopupSeparatorMenuItem('Will');
        menu.addMenuItem(this._header);

        // Will's safety rules are off (D-4.03-7, SEC-24). A click opens
        // the Wisp app, which shows how to turn them back on.
        this._safety = new PopupMenu.PopupImageMenuItem(
            'Will’s safety rules are off. Open Wisp to fix', 'dialog-warning-symbolic');
        this._safety.add_style_class_name('wisp-widget-safety');
        this._safety.connect('activate', () => this.onSafety?.());
        this._safety.visible = false;
        menu.addMenuItem(this._safety);

        this._section = new PopupMenu.PopupMenuSection();
        menu.addMenuItem(this._section);

        menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        // Everything else lives in the harness app.
        this._showAll = new PopupMenu.PopupImageMenuItem('Show all chats', 'view-list-symbolic');
        this._showAll.connect('activate', () => this._onShowAll());
        menu.addMenuItem(this._showAll);

        this._openId = menu.connect('open-state-changed', (_m, open) => {
            if (open) {
                this.refresh();
                this._startTick();
            } else {
                this._stopTick();
                this._extra = null;
            }
        });

        // A press anywhere outside the menu closes it (the user, 13 Dec:
        // a click elsewhere did nothing until the dots or a chat was
        // pressed). GNOME's menus do this themselves; this makes sure,
        // since the widget also opens on hover. While it is open it holds
        // the pointer, so presses outside reach it first.
        this._outsideId = menu.actor.connect('captured-event', (_a, event) => {
            const type = event.type();
            if (type !== Clutter.EventType.BUTTON_PRESS && type !== Clutter.EventType.TOUCH_BEGIN)
                return Clutter.EVENT_PROPAGATE;
            const target = global.stage.get_event_actor(event);
            if (!this._menu.isOpen || this._inside(target))
                return Clutter.EVENT_PROPAGATE;
            // A right-click on a dot shows that chat's actions; any other
            // press on the dots closes the menu, as a press elsewhere does.
            if (this.dotsActor?.contains(target) && type === Clutter.EventType.BUTTON_PRESS &&
                event.get_button() === Clutter.BUTTON_SECONDARY) {
                const chat = this.chatAtPointer?.();
                if (chat) {
                    this.showActions(chat);
                    return Clutter.EVENT_STOP;
                }
            }
            this._menu.close();
            return Clutter.EVENT_STOP;
        });
        // GNOME's own handling closes the menu on any press outside it, the
        // dots included; with this, a press on the dots comes to the
        // handler above instead, which closes it too, or shows a dot's
        // actions.
        const box = menu.actor;
        const proto = Object.getPrototypeOf(box);
        box.contains = actor => proto.contains.call(box, actor) ||
            (this.dotsActor?.contains(actor) ?? false);
        this._boxContains = box;
    }

    // Inside the menu itself (not the dots).
    _inside(actor) {
        const box = this._menu.actor;
        return Object.getPrototypeOf(box).contains.call(box, actor);
    }

    // --- One chat's actions ----------------------------------------------

    // Open the menu with `chat`'s actions showing under its row (a
    // right-click on its dot).
    showActions(chat) {
        if (this._destroyed || !chat || !this.actions)
            return;
        if (!this._menu.isOpen)
            this._menu.open();
        if (!this._rows.has(chat.id)) {
            this._extra = chat;
            this.refresh();
        }
        const row = this._rows.get(chat.id);
        if (!row)
            return;
        row.item.setSubmenuShown(true);
        row.item.menu.actor.navigate_focus(null, St.DirectionType.DOWN, false);
    }

    // The actions under a row, made each time they open so Stop or Remove
    // and Pin or Unpin match the chat now.
    _fillActions(item) {
        const row = [...this._rows.values()].find(r => r.item === item);
        if (!row || !this.actions)
            return;
        const chat = row.chat;
        const a = this.actions;
        const sub = item.menu;
        sub.removeAll();
        const add = (label, icon, run) => {
            const action = new PopupMenu.PopupImageMenuItem(label, icon);
            action.connect('activate', () => run(action));
            sub.addMenuItem(action);
            return action;
        };
        add('Open chat', 'document-open-symbolic', () => a.open(chat));
        // The menu closes first; the dialog opens once it has.
        add('Rename…', 'document-edit-symbolic', () => this._later(() => this._askName(chat)));
        const pin = add('Pin to the top', 'view-pin-symbolic', () => a.pin(chat, !pin._pinned));
        pin.setSensitive(false);
        pin._pinned = false;
        a.isPinned(chat).then(pinned => {
            if (this._destroyed || !sub.isOpen)
                return;
            pin.setSensitive(true);
            pin._pinned = pinned;
            pin.label.text = pinned ? 'Unpin' : 'Pin to the top';
        }).catch(() => {});
        if (chat.state === 'working' || chat.state === 'needs-you')
            add('Stop Will', 'media-playback-stop-symbolic', () => a.stop(chat));
        else
            add('Remove from the top bar', 'window-close-symbolic', () => a.dismiss(chat));
        add('Delete chat…', 'user-trash-symbolic', () => this._later(() => this._askDelete(chat)));
    }

    _later(fn) {
        GLib.idle_add(GLib.PRIORITY_DEFAULT, () => {
            if (!this._destroyed)
                fn();
            return GLib.SOURCE_REMOVE;
        });
    }

    // Rename: GNOME's dialog with a name box. Enter saves, Escape cancels.
    _askName(chat) {
        const entry = new St.Entry({
            style_class: 'wisp-dialog-entry',
            text: chat.title,
            hint_text: 'Chat name',
            can_focus: true,
            x_expand: true,
            accessible_name: 'New name for the chat',
        });
        const save = () => {
            const name = entry.text.replace(/\s+/g, ' ').trim();
            if (name && name !== chat.title)
                this.actions.rename(chat, name);
        };
        const dialog = openDialog({
            title: 'Rename chat',
            description: 'A new name for this chat with Will.',
            extra: entry,
            focus: entry,
            buttons: [
                {label: 'Cancel'},
                {label: 'Rename', action: save, default: true},
            ],
        });
        if (!dialog)
            return;
        entry.clutter_text.connect('activate', () => {
            dialog.close();
            save();
        });
        entry.clutter_text.set_selection(0, -1);
    }

    // Delete: asked once more, as it can't be undone. Keep it has the
    // keyboard.
    _askDelete(chat) {
        openDialog({
            title: `Delete “${capitalise(chat.title)}”?`,
            description: 'The chat and its messages go for good.',
            buttons: [
                {label: 'Keep it'},
                {label: 'Delete', action: () => this.actions.delete(chat)},
            ],
        });
    }

    // Show or hide the "safety rules are off" row (D-4.03-7). The dots stay
    // as they are; only the widget says it.
    setSafetyOff(off) {
        this._safetyOff = off;
        this._safety.visible = off;
    }

    // The rows are built once and then updated in place. They are built
    // again only when the chats shown or their order change, so hover,
    // keyboard focus, an open row and a click in progress survive (EXT-07,
    // PERF-09, UX-14). Called by the dots whenever a chat changes.
    refresh() {
        if (this._destroyed || !this._menu.isOpen)
            return;
        const chats = this._getChats().reverse(); // newest first
        const parts = countStates(chats, SHOWN_ORDER).map(([state, n]) => SHORT_WORDS[state](n));
        setText(this._header.label, `Will · ${parts.length ? parts.join(' · ') : 'all caught up'}`);

        if (this._extra && !chats.includes(this._extra))
            this._extra = null;
        const shown = chats.slice(0, MAX_ROWS);
        if (this._extra && !shown.includes(this._extra))
            shown.push(this._extra);
        const ids = [...this._rows.keys()];
        const same = ids.length === shown.length && shown.every((c, i) => c.id === ids[i]);
        if (same) {
            for (const chat of shown)
                this._updateRow(this._rows.get(chat.id), chat);
        } else {
            // The keyboard was on a row: it stays on the same chat, or
            // on the list if that chat has left it (A11Y-11).
            const focused = [...this._rows.values()].find(r => r.item.has_key_focus());
            this._section.removeAll();
            this._rows.clear();
            for (const chat of shown) {
                const row = this._row(chat);
                this._rows.set(chat.id, row);
                // Its actions' submenu goes in under it with it.
                this._section.addMenuItem(row.item);
            }
            if (focused) {
                const again = this._rows.get(focused.chat.id) ?? this._rows.values().next().value;
                (again?.item ?? this._showAll).grab_key_focus();
            }
        }
        setText(this._showAll.label, chats.length ? `Show all chats (${chats.length})` : 'Show all chats');
        setName(this._showAll, chats.length ? `Show all chats, ${chats.length}` : 'Show all chats');
    }

    _row(chat) {
        const item = new ChatRow(this);
        const row = {item, chat, state: chat.state};
        this._updateRow(row, chat);
        // The chat this row shows now, not the one it was built for.
        item.connect('activate', () => this._onChatClicked(row.chat));
        return row;
    }

    _updateRow(row, chat) {
        const {colour, status, time} = describe(chat);
        row.chat = chat;
        row.item.dot.style_class = `wisp-widget-dot wisp-widget-dot-${colour}`;
        setText(row.item.label, capitalise(chat.title));
        setText(row.item.status, time ? `${status} · ${time}` : status);
        setName(row.item, rowName(chat));
        if (row.state !== chat.state) {
            // The actions under it change with the state (Stop or Remove).
            if (row.item.menu.isOpen)
                this._fillActions(row.item);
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
            const {status, time} = describe(row.chat);
            setText(row.item.status, time ? `${status} · ${time}` : status);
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
        if (this._outsideId)
            this._menu.actor.disconnect(this._outsideId);
        this._outsideId = 0;
        if (this._boxContains)
            delete this._boxContains.contains;
        this._boxContains = null;
        this._rows.clear();
    }
}
