// Allow/deny popups (Phase 2.05).
//
// When Will needs a yes, Hermes sends an approval.request on the chat's event
// stream. The popup drops down under the taskbar dots, where the widget opens
// (D-2.01-3), while the chat's dot blinks yellow (D-2.03-1).
//
// What asks and what does not is the user's autonomy level (D-2.01-4), worked
// out by the wisp-autonomy Hermes plugin (system_files/usr/share/wisp/
// hermes-plugins/wisp-autonomy). This file only shows the question and sends
// the answer back:
//   - A request the plugin marks "ask" (installs, settings, files outside the
//     free folders, sending or posting) gets Deny, Allow and Always allow
//     (the user, 5 Dec). Always allow is remembered by Hermes for that kind of
//     step (say, "flatpak install"), in every chat, until removed.
//   - Anything on the always-ask list (deleting, admin or system changes,
//     money or passwords), and anything Hermes's own safety check flags, only
//     gets Deny and Allow once: every single one asks again (D-2.01-4).
//
// The popup drops down by itself but does not take the keyboard: a stray
// Enter typed into another app can never answer it (the user, 5 Dec).

import Atk from 'gi://Atk';
import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import Gio from 'gi://Gio';
import Pango from 'gi://Pango';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';

// How the popup appears when Will asks:
//   'auto'     - drops down by itself, does not take the keyboard
//   'dot'      - only the dot blinks; the popup opens from the widget
//   'keyboard' - drops down by itself and takes the keyboard
//                (Enter allows once, Escape denies)
export const OPEN_MODE = 'auto';

// Hermes counts a request nobody answers as a no. Wisp sets this to an hour
// (approvals.timeout: 3600); the event says the real value when it has one.
const DEFAULT_TIMEOUT_S = 3600;
const TICK_MS = 15 * 1000;
// CSS px, multiplied by the display scale where they are used (EXT-13).
const GAP = 8; // px between the top bar and the popup, and from screen edges
const MIN_WIDTH = 360;
const SHOW_MS = 200;
const HIDE_MS = 150;
const NEXT_MS = 180; // the next question slides in when one is answered

// The plugin ends its text with a tag line, "[wisp-ask]" or
// "[wisp-always:delete]": Hermes's run API does not pass the rule key on.
const TAG = /\n?\[wisp-(ask|always)(?::([a-z-]+))?\]\s*$/;
// Older Hermes runs also send the rule key itself.
const KEY = /^plugin_rule:wisp-(ask|always)(?::([a-z-]+))?/;

// What the always-ask note says, by the plugin's category.
const ALWAYS_NOTES = {
    delete: 'Deleting always asks, whatever level you picked.',
    admin: 'Admin and system changes always ask, whatever level you picked.',
    money: 'Money and passwords always ask, whatever level you picked.',
    self: 'Changing Will’s own rules always asks.',
    build: 'Every change Will makes to Wisp asks first. You can undo it on the Self-building page.',
};

function capitalise(text) {
    return text ? text[0].toUpperCase() + text.slice(1) : text;
}

// Stage pixels per CSS px. St scales the stylesheet by it; sizes and moves
// set from JS must follow, or they are half size on HiDPI screens (EXT-13).
function scaleFactor() {
    return St.ThemeContext.get_for_stage(global.stage).scale_factor;
}

// "59 min", "12 min", "under a minute"
function formatLeft(seconds) {
    if (seconds < 60)
        return 'under a minute';
    const m = Math.ceil(seconds / 60);
    if (m < 60)
        return `${m} min`;
    const h = Math.floor(m / 60);
    return m % 60 ? `${h} h ${m % 60} min` : `${h} h`;
}

// One question from Will, from an approval.request event.
export class ApprovalRequest {
    constructor(chat, event) {
        this.chat = chat;
        this.runId = event.run_id ?? chat.runId;
        // Newer Hermes runs name a request prompt_id and want its generation back.
        this.requestId = event.request_id ?? event.prompt_id ?? null;
        this.generation = Number.isInteger(event.execution_generation) ? event.execution_generation : null;
        let description = (event.description ?? '').trim();
        const choices = Array.isArray(event.choices) ? event.choices : ['once', 'deny'];

        const tag = description.match(TAG) ?? (event.pattern_key ?? '').match(KEY);
        if (tag) {
            // The plugin writes "Title\ndetail\n[tag]".
            description = description.replace(TAG, '');
            const [first, ...rest] = description.split('\n');
            this.title = first.trim() || 'Will wants to do something';
            this.detail = rest.join('\n').trim();
        } else {
            // Hermes's own safety check: a short reason and the command.
            this.title = capitalise(description) || 'Run a command that needs care';
            this.detail = (event.command ?? '').trim();
        }

        this.alwaysAsks = !tag || tag[1] !== 'ask';
        const category = tag?.[1] === 'always' ? tag[2] ?? '' : '';
        this.note = this.alwaysAsks
            ? ALWAYS_NOTES[category] ?? 'This always asks, whatever level you picked.'
            : '';
        this.canAlwaysAllow = !this.alwaysAsks && choices.includes('always');

        const timeout = Number(event.timeout_s) || DEFAULT_TIMEOUT_S;
        this.expiresAt = GLib.get_monotonic_time() + timeout * GLib.USEC_PER_SEC;
        this.expireId = 0;
    }

    get secondsLeft() {
        return Math.max(0, (this.expiresAt - GLib.get_monotonic_time()) / GLib.USEC_PER_SEC);
    }

    matches(chat, requestId) {
        return this.chat === chat && (!requestId || !this.requestId || this.requestId === requestId);
    }
}

export class ApprovalPopups {
    // anchor: the dots' top-bar button; the popup hangs under it.
    // onAnswer(request, choice) -> Promise; choice is 'once', 'always' or 'deny'.
    constructor(anchor, iconFile, onAnswer) {
        this._anchor = anchor;
        this._onAnswer = onAnswer;
        this._queue = [];
        this._current = null;
        this._held = false; // true while the widget is open over the same spot
        this._tickId = 0;
        this._busy = false;

        this.actor = new St.BoxLayout({
            style_class: 'wisp-approval',
            vertical: true,
            reactive: true,
            can_focus: true,
            track_hover: true,
            visible: false,
            accessible_role: Atk.Role.DIALOG,
        });

        // Header: Will asks, about which chat, and "1 of 2" when more wait.
        const header = new St.BoxLayout({style_class: 'wisp-approval-header'});
        const avatar = new St.Bin({
            style_class: 'wisp-approval-avatar',
            y_align: Clutter.ActorAlign.CENTER,
        });
        avatar.set_child(new St.Icon({
            gicon: new Gio.FileIcon({file: iconFile}),
            style_class: 'wisp-approval-will',
        }));
        header.add_child(avatar);
        const heading = new St.BoxLayout({
            vertical: true,
            x_expand: true,
            y_align: Clutter.ActorAlign.CENTER,
        });
        heading.add_child(new St.Label({
            style_class: 'wisp-approval-heading',
            text: 'Will needs your yes',
        }));
        this._chatLabel = new St.Label({style_class: 'wisp-approval-chat'});
        this._chatLabel.clutter_text.ellipsize = Pango.EllipsizeMode.END;
        heading.add_child(this._chatLabel);
        header.add_child(heading);
        this._count = new St.Label({
            style_class: 'wisp-approval-count',
            y_align: Clutter.ActorAlign.START,
        });
        header.add_child(this._count);
        this.actor.add_child(header);

        // What Will wants to do.
        const body = this._body = new St.BoxLayout({style_class: 'wisp-approval-body', vertical: true});
        this._title = new St.Label({style_class: 'wisp-approval-title'});
        this._title.clutter_text.line_wrap = true;
        body.add_child(this._title);
        this._detail = new St.Label({style_class: 'wisp-approval-detail'});
        this._detail.clutter_text.line_wrap = true;
        this._detail.clutter_text.line_wrap_mode = Pango.WrapMode.WORD_CHAR;
        this._detail.clutter_text.ellipsize = Pango.EllipsizeMode.END;
        body.add_child(this._detail);
        this._note = new St.Label({style_class: 'wisp-approval-note'});
        this._note.clutter_text.line_wrap = true;
        body.add_child(this._note);
        this.actor.add_child(body);

        // Deny, Allow and Always allow in a row; Allow, the blue one, sits in
        // the middle (the user, 5 Dec).
        const buttons = new St.BoxLayout({style_class: 'wisp-approval-buttons'});
        const button = (label, style, choice) => {
            const b = new St.Button({
                style_class: `wisp-approval-button ${style}`,
                label,
                x_expand: true,
                can_focus: true,
            });
            b.connect('clicked', () => this._answer(choice));
            buttons.add_child(b);
            return b;
        };
        this._deny = button('Deny', 'wisp-approval-deny', 'deny');
        this._allow = button('Allow', 'wisp-approval-allow', 'once');
        this._always = button('Always allow', 'wisp-approval-always', 'always');
        this.actor.add_child(buttons);

        this._footer = new St.Label({
            style_class: 'wisp-approval-footer',
            x_align: Clutter.ActorAlign.CENTER,
        });
        this.actor.add_child(this._footer);

        this.actor.connect('key-press-event', (_a, event) => this._onKeyPress(event));

        Main.layoutManager.addTopChrome(this.actor);

        // Never answerable from the lock screen.
        this._sessionId = Main.sessionMode.connect('updated', () => this._sync());

        // A screen plugged in, unplugged or rescaled: show, hide or move the
        // popup to match. With no screen at all it waits (GAP2-03, GAP2-06).
        this._monitorsId = Main.layoutManager.connect('monitors-changed', () => this._sync());

        // Stay under the dots when they move: the button grows with a new
        // dot, icons come and go beside it, and the top bar follows the
        // primary screen. Each actor from the button up can be the one that
        // moved, and the top bar's new place is only known after the layout
        // that comes after monitors-changed (EXT-28, GAP2-03).
        this._allocationIds = [];
        for (let a = anchor; a && a !== global.stage; a = a.get_parent()) {
            const id = a.connect('notify::allocation', () => {
                if (this.actor.visible && !this._closing)
                    this._place();
            });
            this._allocationIds.push([a, id]);
        }
    }

    // How many questions are waiting, for one chat or all.
    pending(chat = null) {
        return this._queue.filter(r => !chat || r.chat === chat).length;
    }

    add(chat, event) {
        const request = new ApprovalRequest(chat, event);
        // The same request can come twice if the event stream reconnects.
        if (request.requestId && this._queue.some(r => r.requestId === request.requestId))
            return null;
        request.expireId = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT,
            Math.ceil(request.secondsLeft) + 1, () => {
                // Hermes has already counted it as a no.
                request.expireId = 0;
                this._drop(request);
                this.onExpired?.(request.chat);
                return GLib.SOURCE_REMOVE;
            });
        this._queue.push(request);
        if (OPEN_MODE !== 'dot' || this._current)
            this._showNext();
        else
            this._sync();
        return request;
    }

    // A request was answered somewhere else, or the chat moved on.
    resolve(chat, requestId = null) {
        for (const r of this._queue.filter(q => q.matches(chat, requestId)))
            this._drop(r);
    }

    removeChat(chat) {
        for (const r of this._queue.filter(q => q.chat === chat))
            this._drop(r);
    }

    // Open the popup for this chat's question (a click on its row in the widget).
    showFor(chat) {
        const request = this._queue.find(r => r.chat === chat);
        if (!request)
            return false;
        this._current = request;
        this._render();
        this._sync(true);
        return true;
    }

    // The widget drops down over the same spot: step aside while it is open.
    hold(held) {
        this._held = held;
        this._sync();
    }

    // Chats open in front of the user in the Wisp app ask there, inside the
    // chat (Phase 3.02): their questions wait here without popping up.
    // `quiet(chat)` is set by the extension.
    recheck() {
        if (this._current && this.quiet?.(this._current.chat))
            this._current = null;
        this._showNext();
    }

    _showNext() {
        if (!this._current || !this._queue.includes(this._current))
            this._current = this._queue.find(r => !this.quiet?.(r.chat)) ?? null;
        this._render();
        this._sync(true);
    }

    _drop(request) {
        if (request.expireId) {
            GLib.source_remove(request.expireId);
            request.expireId = 0;
        }
        const wasCurrent = request === this._current;
        this._queue = this._queue.filter(r => r !== request);
        if (wasCurrent) {
            this._current = null;
            if (OPEN_MODE === 'dot')
                this._sync();
            else
                this._showNext();
        } else {
            this._render();
        }
    }

    async _answer(choice) {
        const request = this._current;
        if (!request || this._busy)
            return;
        this._busy = true;
        this.actor.add_style_pseudo_class('insensitive');
        try {
            await this._onAnswer(request, choice);
        } catch (e) {
            logError(e, 'Wisp: could not send the answer');
        } finally {
            this._busy = false;
            this.actor.remove_style_pseudo_class('insensitive');
        }
        this._drop(request);
    }

    _render() {
        const r = this._current;
        if (!r)
            return;
        // Another question in the popup that is already showing: it slides
        // in from the right instead of the text just changing.
        if (r !== this._rendered && this.actor.visible && !this._closing) {
            this._body.remove_all_transitions();
            this._body.opacity = 0;
            this._body.translation_x = 16 * scaleFactor();
            this._body.ease({
                opacity: 255, translation_x: 0,
                duration: NEXT_MS,
                mode: Clutter.AnimationMode.EASE_OUT_CUBIC,
            });
        }
        this._rendered = r;
        const title = r.chat.title;
        this._chatLabel.text = title ? capitalise(title) : '';
        const total = this._queue.length;
        this._count.text = total > 1 ? `${this._queue.indexOf(r) + 1} of ${total}` : '';
        this._count.visible = total > 1;

        this._title.text = r.title;
        this._detail.text = r.detail;
        this._detail.visible = r.detail.length > 0;
        this._note.text = r.note;
        this._note.visible = r.note.length > 0;
        this._always.visible = r.canAlwaysAllow;
        this._allow.label = r.alwaysAsks ? 'Allow once' : 'Allow';
        this.actor.accessible_name = `Will needs your yes: ${r.title}`;
        this._updateFooter();
    }

    _updateFooter() {
        const r = this._current;
        if (r)
            this._footer.text = `No answer in ${formatLeft(r.secondsLeft)} counts as a no`;
    }

    // Show or hide the popup to match the queue, the widget and the lock screen.
    _sync(animate = false) {
        const want = this._current !== null && !this._held && !Main.sessionMode.isLocked;
        const shown = this.actor.visible && !this._closing;
        if (want === shown) {
            // The screen went away: hide until monitors-changed brings one.
            if (want && !this._place())
                this._close();
            return;
        }
        if (want)
            this._open(animate || this._closing);
        else
            // Answered or gone: it slides back up. The widget opening over
            // the same spot, or the screen locking: it goes at once.
            this._close(!this._held && !Main.sessionMode.isLocked);
    }

    // Puts the popup under the dots, inside the primary screen's work area
    // (D-2.05-8). Returns false when there is no screen to put it on.
    _place() {
        const layout = Main.layoutManager;
        const monitor = layout.primaryMonitor;
        if (!monitor)
            return false;
        const s = scaleFactor();
        const gap = GAP * s;
        const area = layout.getWorkAreaForMonitor(layout.primaryIndex);
        const [, natWidth] = this.actor.get_preferred_width(-1);
        const width = Math.max(natWidth, MIN_WIDTH * s);
        const [, natHeight] = this.actor.get_preferred_height(width);
        let x, y;
        if (this._anchor.mapped && this._anchor.has_allocation()) {
            // Centred under the dots like the widget.
            const [ax, ay] = this._anchor.get_transformed_position();
            const [aw, ah] = this._anchor.get_transformed_size();
            x = ax + aw / 2 - width / 2;
            y = ay + ah + gap;
        } else {
            // The dots are not laid out yet, or the top bar is hidden: the
            // top-right corner, just under the top bar (EXT-28).
            x = area.x + area.width - width - gap;
            y = monitor.y + Main.panel.height + gap;
        }
        // Always kept inside the work area.
        x = Math.max(area.x + gap, Math.min(x, area.x + area.width - width - gap));
        y = Math.max(area.y, Math.min(y, area.y + area.height - natHeight - gap));
        this.actor.set_position(Math.round(x), Math.round(y));
        return true;
    }

    _open(animate) {
        // No screen to show it on: it waits in the queue, the dot blinks,
        // and the next monitors-changed shows it (GAP2-06).
        if (!this._place())
            return;
        this._closing = false;
        this.actor.remove_all_transitions();
        this.actor.show();
        this._startTick();
        if (OPEN_MODE === 'keyboard')
            this._allow.grab_key_focus();
        if (animate) {
            this.actor.opacity = 0;
            this.actor.translation_y = -12 * scaleFactor();
            this.actor.ease({
                opacity: 255,
                translation_y: 0,
                duration: SHOW_MS,
                mode: Clutter.AnimationMode.EASE_OUT_CUBIC,
            });
        } else {
            this.actor.opacity = 255;
            this.actor.translation_y = 0;
        }
    }

    _close(animate = false) {
        this._stopTick();
        this.actor.remove_all_transitions();
        this._rendered = null;
        if (!animate) {
            this.actor.hide();
            return;
        }
        this._closing = true;
        this.actor.ease({
            opacity: 0,
            translation_y: -8 * scaleFactor(),
            duration: HIDE_MS,
            mode: Clutter.AnimationMode.EASE_IN_QUAD,
            onStopped: () => {
                // Not when _open() stopped this to show the popup again.
                if (this._closing)
                    this.actor.hide();
                this._closing = false;
            },
        });
    }

    _onKeyPress(event) {
        const key = event.get_key_symbol();
        if (key === Clutter.KEY_Escape) {
            this._answer('deny');
            return Clutter.EVENT_STOP;
        }
        if (OPEN_MODE === 'keyboard' && (key === Clutter.KEY_Return || key === Clutter.KEY_KP_Enter) &&
            global.stage.key_focus === this._allow) {
            this._answer('once');
            return Clutter.EVENT_STOP;
        }
        return Clutter.EVENT_PROPAGATE;
    }

    _startTick() {
        if (this._tickId)
            return;
        this._tickId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, TICK_MS, () => {
            this._updateFooter();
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
        for (const r of this._queue) {
            if (r.expireId)
                GLib.source_remove(r.expireId);
        }
        this._queue = [];
        Main.sessionMode.disconnect(this._sessionId);
        Main.layoutManager.disconnect(this._monitorsId);
        for (const [actor, id] of this._allocationIds)
            actor.disconnect(id);
        this._allocationIds = [];
        this._closing = false; // a fade still running must not touch it
        this.actor.destroy();
    }
}
