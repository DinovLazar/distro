// The chat widget (Phase 2.04): drops down from the taskbar dots on hover or
// click. Lists the 5 newest chats, each with its name, what it is doing and
// how long Will has been working on it. A "Show all chats" button under them
// opens the harness app (extended-view, Part 4) (the user, 5 Dec). Clicking a
// chat opens it; until chat-view exists (Part 3) that shows the answer as a
// notification.

import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import Gio from 'gi://Gio';
import St from 'gi://St';

import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';

const TICK_MS = 1000;
const MAX_ROWS = 5;

// Three looks for the user to pick from (5 Dec): 'calm' (A, plain dots),
// 'grouped' (B, chats under Needs you / Working / Ready) and 'pills'
// (C, a labelled status pill). Only the picked one stays.
const LAYOUTS = ['calm', 'grouped', 'pills'];
const LAYOUT = LAYOUTS.includes(GLib.getenv('WISP_WIDGET_LAYOUT'))
    ? GLib.getenv('WISP_WIDGET_LAYOUT') : 'calm';

// Layout B: the groups, in this order. Seen and failed chats go under Earlier.
const GROUPS = [
    ['Needs you', ['needs-you']],
    ['Working', ['working']],
    ['Ready', ['ready']],
    ['Earlier', ['seen', 'failed']],
];

// Layout C: the word in each pill.
const PILL_LABELS = {
    'working': 'Working',
    'needs-you': 'Needs you',
    'ready': 'Ready',
    'failed': 'Didn’t finish',
};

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

// Colour, status and time for each chat state (D-2.03-1).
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
        return {colour: 'gray', status: 'Didn’t finish', time: ''};
    default:
        return {colour: 'gray', status: 'Seen', time};
    }
}

function capitalise(text) {
    return text ? text[0].toUpperCase() + text.slice(1) : text;
}

export class ChatWidget {
    constructor(menu, iconFile, getChats, onChatClicked, onShowAll) {
        this._menu = menu;
        this._getChats = getChats;
        this._onChatClicked = onChatClicked;
        this._onShowAll = onShowAll;
        this._tickId = 0;

        menu.actor.add_style_class_name('wisp-widget');
        menu.actor.add_style_class_name(`wisp-widget-${LAYOUT}`);

        // Header: Will and a one-line summary.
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
        const titles = new St.BoxLayout({vertical: true, y_align: Clutter.ActorAlign.CENTER});
        titles.add_child(new St.Label({style_class: 'wisp-widget-title', text: 'Will'}));
        this._summary = new St.Label({style_class: 'wisp-widget-summary'});
        titles.add_child(this._summary);
        header.add_child(titles);
        menu.box.add_child(header);
        if (LAYOUT !== 'grouped')
            menu.box.add_child(new St.Widget({style_class: 'wisp-widget-divider'}));

        this._section = new PopupMenu.PopupMenuSection();
        menu.addMenuItem(this._section);

        // Always under the list: everything else lives in the harness app.
        //   A: [Show all chats  7]                    >   (a plain row)
        //   B: [     Open all 7 chats  >     ]            (a dark pill button)
        //   C:        Show all 7 chats  >                 (a blue link)
        this._showAll = new PopupMenu.PopupBaseMenuItem({
            style_class: `wisp-widget-more wisp-widget-more-${LAYOUT}`,
        });
        this._showAll._ornamentIcon?.hide();
        const more = new St.BoxLayout({
            style_class: 'wisp-widget-more-box',
            x_expand: true,
            x_align: LAYOUT === 'calm' ? Clutter.ActorAlign.FILL : Clutter.ActorAlign.CENTER,
        });
        this._showAllLabel = new St.Label({
            style_class: 'wisp-widget-more-label',
            y_align: Clutter.ActorAlign.CENTER,
        });
        more.add_child(this._showAllLabel);
        this._showAllCount = new St.Label({
            style_class: 'wisp-widget-more-count',
            y_align: Clutter.ActorAlign.CENTER,
        });
        if (LAYOUT === 'calm') {
            more.add_child(this._showAllCount);
            more.add_child(new St.Widget({x_expand: true}));
        }
        more.add_child(new St.Icon({
            icon_name: 'go-next-symbolic',
            style_class: 'wisp-widget-more-icon',
            y_align: Clutter.ActorAlign.CENTER,
        }));
        this._showAll.add_child(more);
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

    refresh() {
        if (!this._menu.isOpen)
            return;
        const chats = this._getChats().reverse(); // newest first
        const count = state => chats.filter(c => c.state === state).length;
        const parts = [];
        if (count('working'))
            parts.push(`${count('working')} working`);
        if (count('needs-you'))
            parts.push(`${count('needs-you')} need${count('needs-you') === 1 ? 's' : ''} you`);
        if (count('ready'))
            parts.push(`${count('ready')} ready`);
        this._summary.text = parts.length ? parts.join(' · ') : 'All caught up';

        this._section.removeAll();
        const shown = chats.slice(0, MAX_ROWS);
        if (LAYOUT === 'grouped') {
            for (const [caption, states] of GROUPS) {
                const group = shown.filter(c => states.includes(c.state));
                if (!group.length)
                    continue;
                this._section.addMenuItem(this._caption(caption));
                for (const chat of group)
                    this._section.addMenuItem(this._row(chat));
            }
        } else {
            for (const chat of shown)
                this._section.addMenuItem(this._row(chat));
        }

        const n = chats.length;
        if (LAYOUT === 'calm') {
            this._showAllLabel.text = 'Show all chats';
            this._showAllCount.text = n ? `${n}` : '';
        } else {
            const verb = LAYOUT === 'grouped' ? 'Open' : 'Show';
            this._showAllLabel.text = n > 1 ? `${verb} all ${n} chats` : `${verb} all chats`;
        }
    }

    // A small uppercase label over a group (layout B).
    _caption(text) {
        const item = new PopupMenu.PopupBaseMenuItem({
            style_class: 'wisp-widget-caption',
            reactive: false,
            can_focus: false,
        });
        item._ornamentIcon?.hide();
        item.add_child(new St.Label({
            style_class: 'wisp-widget-caption-label',
            text: text.toUpperCase(),
            x_expand: true,
        }));
        return item;
    }

    // A: (dot)  Title              2m 10s     B: the same, with the dot in a
    //           Working…                          round dark chip
    // C: Title                (• Working)
    //    2m 10s
    // The dot has the same colour as the chat's dot in the top bar (D-2.03-1).
    _row(chat) {
        const {colour, status, time} = describe(chat);
        const item = new PopupMenu.PopupBaseMenuItem({
            style_class: `wisp-widget-row wisp-widget-row-${chat.state}`,
        });
        item._ornamentIcon?.hide();

        const dot = new St.Widget({
            style_class: `wisp-widget-dot wisp-widget-dot-${colour}`,
            x_align: Clutter.ActorAlign.CENTER,
            y_align: Clutter.ActorAlign.CENTER,
        });
        if (LAYOUT === 'calm') {
            item.add_child(dot);
        } else if (LAYOUT === 'grouped') {
            // A little round piece of the black top bar with the dot in it.
            const chip = new St.Bin({
                style_class: 'wisp-widget-chip',
                y_align: Clutter.ActorAlign.CENTER,
            });
            chip.set_child(dot);
            item.add_child(chip);
        }

        const text = new St.BoxLayout({
            vertical: true,
            x_expand: true,
            y_align: Clutter.ActorAlign.CENTER,
        });
        const title = new St.Label({style_class: 'wisp-widget-chat', text: capitalise(chat.title)});
        title.clutter_text.ellipsize = 3; // Pango.EllipsizeMode.END
        text.add_child(title);
        if (LAYOUT === 'pills') {
            if (time)
                text.add_child(new St.Label({style_class: 'wisp-widget-time wisp-widget-time-under', text: time}));
        } else {
            text.add_child(new St.Label({style_class: 'wisp-widget-status', text: status}));
        }
        item.add_child(text);

        if (LAYOUT === 'pills') {
            const pill = new St.BoxLayout({
                style_class: `wisp-widget-pill wisp-widget-pill-${chat.state}`,
                y_align: Clutter.ActorAlign.CENTER,
            });
            pill.add_child(dot);
            pill.add_child(new St.Label({
                style_class: 'wisp-widget-pill-label',
                text: PILL_LABELS[chat.state] ?? 'Seen',
                y_align: Clutter.ActorAlign.CENTER,
            }));
            item.add_child(pill);
        } else {
            item.add_child(new St.Label({
                style_class: 'wisp-widget-time',
                text: time,
                y_align: Clutter.ActorAlign.CENTER,
            }));
        }

        item.connect('activate', () => this._onChatClicked(chat));
        return item;
    }

    // Keep the "time working" counters live while the widget is open.
    _startTick() {
        if (this._tickId)
            return;
        this._tickId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, TICK_MS, () => {
            this.refresh();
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
        this._stopTick();
        this._menu.disconnect(this._openId);
    }
}
