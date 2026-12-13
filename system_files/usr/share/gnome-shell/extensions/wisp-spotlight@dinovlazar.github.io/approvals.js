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
// The keyboard comes to it only on purpose (D-2.05-9): Super+Y,
// Ctrl+Alt+Tab, or Answer on its notification; or by itself while a screen
// reader is on. Then Deny has the focus, never Allow.
// Its buttons arm a moment after it opens or shows a different question
// (D-2.05-6), so a double-click, a click meant for the app underneath, or a
// key pressed for something else cannot answer a question nobody has read.

import Atk from 'gi://Atk';
import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import Gio from 'gi://Gio';
import Meta from 'gi://Meta';
import Pango from 'gi://Pango';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as MessageTray from 'resource:///org/gnome/shell/ui/messageTray.js';

// How the popup appears when Will asks:
//   'auto' - drops down by itself, does not take the keyboard
//   'dot'  - only the dot blinks; the popup opens from the widget
export const OPEN_MODE = 'auto';

// The "Answer Will" shortcut, Super+Y by default (D-2.05-9), in
// /usr/share/glib-2.0/schemas/org.gnome.shell.extensions.wisp-spotlight.gschema.xml.
const SCHEMA_ID = 'org.gnome.shell.extensions.wisp-spotlight';
const ANSWER_KEY = 'answer-will';
// GNOME's "Screen Reader" switch.
const A11Y_APPS_SCHEMA = 'org.gnome.desktop.a11y.applications';
const SCREEN_READER_KEY = 'screen-reader-enabled';

// Keys that press a focused button, as St.Button takes them.
const PRESS_KEYS = new Set([
    Clutter.KEY_Return, Clutter.KEY_KP_Enter, Clutter.KEY_ISO_Enter, Clutter.KEY_space,
]);
// A key's own repeats while it is held down.
const REPEATED = Clutter.EventFlags?.FLAG_REPEATED ?? 0;

// Hermes counts a request nobody answers as a no. Wisp sets this to an hour
// (approvals.timeout: 3600); the event says the real value when it has one.
const DEFAULT_TIMEOUT_S = 3600;
const TICK_MS = 15 * 1000;
// CSS px, multiplied by the display scale where they are used (EXT-13).
const GAP = 8; // px between the top bar and the popup, and from screen edges
const MIN_WIDTH = 360;
// The command's box is at most 240px tall (the stylesheet); on a short
// screen it gets shorter still, down to this (EXT-17).
const MIN_DETAIL_PX = 60;
const SHOW_MS = 200;
const HIDE_MS = 150;
const NEXT_MS = 180; // the next question slides in when one is answered
// The buttons take no clicks for this long after the popup opens or shows a
// different question (EXT-03, D-2.05-6). Escape still denies, except while
// the popup has just taken the keyboard by itself (_onKeyPress).
const ARM_MS = 700;
// With a screen reader on and another part of GNOME holding the keyboard
// (the Super bar, a menu), the popup looks this often for it to let go.
const FOCUS_WAIT_MS = 250;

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
        // Meet Will's practice question (D-7.06-9): made by the extension,
        // never by Will, and its answer goes nowhere.
        this.practice = event.practice === true;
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

        this.alwaysAsks = !this.practice && (!tag || tag[1] !== 'ask');
        const category = tag?.[1] === 'always' ? tag[2] ?? '' : '';
        this.note = this.alwaysAsks
            ? ALWAYS_NOTES[category] ?? 'This always asks, whatever level you picked.'
            : '';
        this.canAlwaysAllow = !this.alwaysAsks && choices.includes('always');
        if (this.practice)
            this.note = 'Real questions show here what Will wants to run or change.';

        const timeout = Number(event.timeout_s) || DEFAULT_TIMEOUT_S;
        this.expiresAt = GLib.get_monotonic_time() + timeout * GLib.USEC_PER_SEC;
        this.expireId = 0;
        this.notice = null; // its notification, while it shows (D-2.05-9)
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
    // onAnswer(request, choice) -> Promise; choice is 'once', 'always' or
    // 'deny'. It resolves once Will has the answer, or the question had
    // already gone, and the request has been resolved by then; it rejects if
    // the answer didn't reach Will (EXT-08).
    constructor(anchor, iconFile, onAnswer) {
        this._anchor = anchor;
        this._iconFile = iconFile;
        this._onAnswer = onAnswer;
        this._queue = [];
        this._current = null;
        this._held = false; // true while the widget is open over the same spot
        this._tickId = 0;
        this._busy = false;
        this._destroyed = false;
        this._armId = 0;
        this._armedUntil = 0; // monotonic µs; clicks before this are ignored
        this._keyDown = null; // {button, request}: a key press on a button
        this._autoFocus = false; // the keyboard came by itself (screen reader)
        this._focusWaitId = 0;
        this._returnTo = null; // the window the keyboard goes back to
        this._returnToId = 0;

        // Not focusable itself: St moves the focus with Tab and the arrows
        // only inside a group whose root doesn't take the focus.
        this.actor = new St.BoxLayout({
            style_class: 'wisp-approval',
            orientation: Clutter.Orientation.VERTICAL,
            reactive: true,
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
            orientation: Clutter.Orientation.VERTICAL,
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
        const body = this._body = new St.BoxLayout({
            style_class: 'wisp-approval-body',
            orientation: Clutter.Orientation.VERTICAL,
        });
        this._title = new St.Label({style_class: 'wisp-approval-title'});
        this._title.clutter_text.line_wrap = true;
        body.add_child(this._title);
        // The command or the files, in full: the person approving must see
        // all of it, so nothing is cut. A long one (every file of a change to
        // Wisp, or a long command) scrolls inside its box, which keeps Deny
        // and Allow on screen (EXT-17, PERF-22).
        this._detail = new St.Label({style_class: 'wisp-approval-detail'});
        this._detail.clutter_text.line_wrap = true;
        this._detail.clutter_text.line_wrap_mode = Pango.WrapMode.WORD_CHAR;
        this._detail.clutter_text.ellipsize = Pango.EllipsizeMode.NONE;
        const detailBox = new St.BoxLayout({orientation: Clutter.Orientation.VERTICAL});
        detailBox.add_child(this._detail);
        // It takes the keyboard too, so all of a long command can be read
        // without a mouse: the arrows, Page Up/Down, Home and End scroll it
        // (A11Y-V02).
        this._detailScroll = new St.ScrollView({
            style_class: 'wisp-approval-detail-scroll',
            hscrollbar_policy: St.PolicyType.NEVER,
            vscrollbar_policy: St.PolicyType.AUTOMATIC,
            overlay_scrollbars: true,
            can_focus: true,
            accessible_name: 'What Will wants to run',
            child: detailBox,
        });
        this._detailScroll.connect('key-press-event',
            (_s, event) => this._onDetailKey(event));
        body.add_child(this._detailScroll);
        this._note = new St.Label({style_class: 'wisp-approval-note'});
        this._note.clutter_text.line_wrap = true;
        body.add_child(this._note);
        // Shown when an answer didn't reach Will, so it can be sent again
        // (EXT-08, UX-05).
        this._error = new St.Label({style_class: 'wisp-approval-error', visible: false});
        this._error.clutter_text.line_wrap = true;
        body.add_child(this._error);
        this._errorFor = null;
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
            // Enter and Space press it like a click, under the same arming:
            // see _onButtonKey().
            b.connect('key-press-event', (_b, event) => this._onButtonKey(b, choice, event, true));
            b.connect('key-release-event', (_b, event) => this._onButtonKey(b, choice, event, false));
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

        // Never answerable from the lock screen.
        this._sessionId = Main.sessionMode.connect('updated', () => this._sync());

        // Onto the stage last, and off again if that fails: disable() never
        // gets a half-built popup to tidy away (EXT-27). Destroying the actor
        // also takes it off Ctrl+Alt+Tab.
        try {
            Main.layoutManager.addTopChrome(this.actor);
            // Ctrl+Alt+Tab lists it while it shows, and moves the keyboard
            // to it the same safe way as Super+Y (D-2.05-9). It also lets
            // Tab and the arrows move between its parts.
            Main.ctrlAltTabManager.addGroup(this.actor, 'Will needs your yes',
                'dialog-question-symbolic', {focusCallback: () => this.focus()});
        } catch (e) {
            Main.sessionMode.disconnect(this._sessionId);
            this.actor.destroy();
            throw e;
        }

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

        // The rest can fail only in odd setups; if it does, take it all
        // down again (EXT-27).
        try {
            // With a screen reader on, the popup takes the keyboard by
            // itself when it opens, on Deny (D-2.05-9).
            this._a11yApps = new Gio.Settings({schema_id: A11Y_APPS_SCHEMA});
            this._screenReaderId = this._a11yApps.connect(`changed::${SCREEN_READER_KEY}`,
                () => (this._screenReader = this._a11yApps.get_boolean(SCREEN_READER_KEY)));
            this._screenReader = this._a11yApps.get_boolean(SCREEN_READER_KEY);

            // Super+Y moves the keyboard to the question (D-2.05-9).
            // Without the schema (a copy of the extension outside the
            // image) there is no shortcut; Ctrl+Alt+Tab and the
            // notification still work.
            const schema = Gio.SettingsSchemaSource.get_default()?.lookup(SCHEMA_ID, true);
            if (schema) {
                this._keySettings = new Gio.Settings({settings_schema: schema});
                this._keyBound = Main.wm.addKeybinding(ANSWER_KEY, this._keySettings,
                    Meta.KeyBindingFlags.NONE,
                    Shell.ActionMode.NORMAL | Shell.ActionMode.OVERVIEW,
                    () => this.focus()) !== Meta.KeyBindingAction.NONE;
                if (!this._keyBound)
                    console.warn('Wisp: could not add the Answer Will shortcut (Super+Y)');
            } else {
                console.warn(`Wisp: no settings schema ${SCHEMA_ID}, so the Answer Will shortcut (Super+Y) is off`);
            }
        } catch (e) {
            this.destroy();
            throw e;
        }
    }

    // How many questions are waiting, for one chat or all.
    pending(chat = null) {
        return this._queue.filter(r => !chat || r.chat === chat).length;
    }

    add(chat, event) {
        if (this._destroyed)
            return null;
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
        // A notification says it too, with Answer (D-2.05-9). A question in
        // a chat open in the Wisp app is shown and said by the app instead.
        if (!Main.sessionMode.isLocked && !this.quiet?.(chat) && !request.practice)
            this._notifyQuestion(request);
        return request;
    }

    // A request was answered somewhere else, or the chat moved on.
    resolve(chat, requestId = null) {
        for (const r of this._queue.filter(q => q.matches(chat, requestId)))
            this._drop(r);
    }

    // A practice question stays until it is answered (extension.js).
    removeChat(chat) {
        for (const r of this._queue.filter(q => q.chat === chat && !q.practice))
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

    // Moves the keyboard to the question, on Deny (D-2.05-9): Super+Y,
    // Ctrl+Alt+Tab and the notification's Answer. `request` is the one the
    // notification was about. Asked for on purpose, it may also show a
    // question the Wisp app is showing.
    focus(request = null) {
        if (this._destroyed || Main.sessionMode.isLocked || !this._queue.length)
            return;
        if (request && this._queue.includes(request))
            this._current = request;
        else if (!this._current || this.quiet?.(this._current.chat))
            this._current = this._queue.find(r => !this.quiet?.(r.chat)) ?? this._queue[0];
        this._render();
        // The widget is open over it: close it. Its open-state-changed
        // calls hold(false) at once (extension.js), which brings the popup
        // back.
        if (this._held)
            this._anchor.menu?.close();
        this._sync();
        this._takeFocus();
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
        if (this._destroyed)
            return;
        if (!this._current || !this._queue.includes(this._current))
            this._current = this._queue.find(r => !this.quiet?.(r.chat)) ?? null;
        this._render();
        this._sync(true);
    }

    _drop(request) {
        if (this._destroyed)
            return;
        if (request.expireId) {
            GLib.source_remove(request.expireId);
            request.expireId = 0;
        }
        // Answered, gone or timed out: its notification goes too.
        request.notice?.destroy(MessageTray.NotificationDestroyedReason.SOURCE_CLOSED);
        request.notice = null;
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
        if (!request || this._busy || this._destroyed)
            return;
        // Not armed yet: this click cannot have been meant for this question
        // (EXT-03). Deny (Escape) always works at once.
        if (choice !== 'deny' && GLib.get_monotonic_time() < this._armedUntil)
            return;
        this._busy = true;
        this._showError(null);
        this.actor.add_style_pseudo_class('insensitive');
        let sent = false;
        let failure = null;
        try {
            await this._onAnswer(request, choice);
            sent = true;
        } catch (e) {
            failure = e;
            logError(e, 'Wisp: could not send the answer');
        } finally {
            this._busy = false;
            if (!this._destroyed) {
                this.actor.remove_style_pseudo_class('insensitive');
                // The next question may have come in meanwhile: its own delay
                // decides when the buttons arm.
                this._arm();
            }
        }
        // Turned off meanwhile (log-out, or the extension switched off): its
        // actors are gone (EXT-23). A screen lock no longer turns it off.
        if (this._destroyed)
            return;
        if (sent) {
            // Normally the extension has dropped it already.
            if (this._queue.includes(request))
                this._drop(request);
        } else if (this._current === request) {
            // Will is still waiting: keep the question up and say so, so it
            // can be answered again. Dropping it here left the dot white
            // while the run sat blocked (EXT-08, UX-05).
            this._showError(request, failure);
        }
    }

    // The "couldn't send" line, for this request, or hidden (null). A key
    // the engine refused says so (D-2.05-5).
    _showError(request, error = null) {
        this._errorFor = request;
        const text = error?.kind === 'refused' ? error.message : 'Couldn’t send your answer. Try again.';
        this._error.text = request ? text : '';
        this._error.visible = request !== null;
        if (request) {
            this._sync(); // one more line: keep it on screen
            this._announce(text);
        }
    }

    get _buttons() {
        return [this._deny, this._allow, this._always];
    }

    // The buttons look insensitive and take no clicks for ARM_MS (EXT-03,
    // D-2.05-6). Called when the popup opens and when it shows a different
    // question.
    _disarm() {
        if (this._destroyed)
            return;
        this._armedUntil = GLib.get_monotonic_time() + ARM_MS * 1000;
        // A key pressed on the last question must not finish as a press on
        // this one either.
        this._keyDown = null;
        for (const b of this._buttons) {
            // A press that started on the last question must not finish
            // as a click on this one.
            b.fake_release();
            b.remove_style_pseudo_class('active');
            b.reactive = false;
            b.add_style_pseudo_class('insensitive');
        }
        if (this._armId)
            GLib.source_remove(this._armId);
        this._armId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, ARM_MS, () => {
            this._armId = 0;
            this._arm();
            return GLib.SOURCE_REMOVE;
        });
    }

    // Once the delay is over, and no answer is still on its way.
    _arm() {
        // An answer that came back after destroy() must not touch the buttons.
        if (this._armId || this._busy || this._destroyed)
            return;
        for (const b of this._buttons) {
            b.reactive = true;
            b.remove_style_pseudo_class('insensitive');
        }
    }

    _render() {
        if (this._destroyed)
            return;
        const r = this._current;
        if (!r)
            return;
        const fresh = r !== this._rendered;
        // A different question: the buttons wait again before they take
        // clicks. The same question re-rendered ("1 of 2" changing) keeps
        // them armed. Requests are made once per event, so identity is enough.
        if (fresh)
            this._disarm();
        // Another question in the popup that is already showing: it slides
        // in from the right instead of the text just changing.
        if (fresh && this.actor.visible && !this._closing) {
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
        this._detailScroll.visible = r.detail.length > 0;
        if (fresh)
            this._detailScroll.vadjustment.value = 0; // a new command starts at its top
        this._note.text = r.note;
        this._note.visible = r.note.length > 0;
        // The "couldn't send" line belongs to the question it was about.
        if (this._errorFor && this._errorFor !== r)
            this._showError(null);
        this._always.visible = r.canAlwaysAllow;
        this._allow.label = r.alwaysAsks ? 'Allow once' : 'Allow';
        this.actor.accessible_name = `Will needs your yes: ${r.title}`;
        this._updateFooter();
        // The keyboard is in the popup and a different question shows: back
        // to its Deny, and a screen reader says the new one (D-2.05-9).
        if (fresh && this._hasFocus()) {
            this._deny.grab_key_focus();
            this._announce(`Will needs your yes: ${r.title}`);
        }
    }

    _updateFooter() {
        const r = this._current;
        if (r?.practice)
            this._footer.text = 'Only practice: nothing changes, whatever you press';
        else if (r)
            this._footer.text = `No answer in ${formatLeft(r.secondsLeft)} counts as a no`;
    }

    // Show or hide the popup to match the queue, the widget and the lock screen.
    _sync(animate = false) {
        if (this._destroyed)
            return;
        // The widget's real state, not only what hold() last heard: a
        // missed open-state-changed left the popup showing under the
        // widget (the user, 13 Dec).
        if (this._anchor.menu)
            this._held = this._anchor.menu.isOpen;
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
            return false; // no screen for a moment (monitors changing)
        const s = scaleFactor();
        const gap = GAP * s;
        const area = layout.getWorkAreaForMonitor(layout.primaryIndex);
        const [, natWidth] = this.actor.get_preferred_width(-1);
        const width = Math.max(natWidth, MIN_WIDTH * s);
        let x, top;
        if (this._anchor.mapped && this._anchor.has_allocation()) {
            // Centred under the dots like the widget.
            const [ax, ay] = this._anchor.get_transformed_position();
            const [aw, ah] = this._anchor.get_transformed_size();
            x = ax + aw / 2 - width / 2;
            top = ay + ah + gap;
        } else {
            // The dots are not laid out yet, or the top bar is hidden: the
            // top-right corner, just under the top bar (EXT-28).
            x = area.x + area.width - width - gap;
            top = monitor.y + Main.panel.height + gap;
        }
        // Always kept inside the work area. Its bottom stays a gap above the
        // work area's, so Deny and Allow are always there to press (EXT-17).
        x = Math.max(area.x + gap, Math.min(x, area.x + area.width - width - gap));
        const bottom = area.y + area.height - gap;
        const height = this._fitDetail(width, bottom - top);
        const y = Math.max(area.y, Math.min(top, bottom - height));
        this.actor.set_position(Math.round(x), Math.round(y));
        return true;
    }

    // When even the command's 240px box doesn't fit under the dots, make the
    // box shorter (down to MIN_DETAIL_PX) so the rest of the popup fits in
    // `room`. Returns the popup's height. Measuring takes up to three
    // layouts of a long command, so the answer is kept for the same
    // question, width, room and error line (UX-14).
    _fitDetail(width, room) {
        const scroll = this._detailScroll;
        const error = this._error.visible;
        const last = this._fit;
        if (last && last.request === this._rendered && last.width === width &&
            last.room === room && last.error === error && last.style === scroll.style)
            return last.height;
        const height = this._measureDetail(width, room);
        this._fit = {request: this._rendered, width, room, error, style: scroll.style, height};
        return height;
    }

    // Heights are in stage pixels; the max-height in the style is in CSS px,
    // which St multiplies by the display scale (EXT-13).
    _measureDetail(width, room) {
        const scroll = this._detailScroll;
        const s = scaleFactor();
        const heightWith = style => {
            if (scroll.style !== style) {
                scroll.style = style;
                // Measure afresh, hidden or not.
                scroll.queue_relayout();
            }
            return this.actor.get_preferred_height(width)[1];
        };
        const height = heightWith(null);
        if (height <= room || !scroll.visible)
            return height;
        // Everything but the command, then the room left for it.
        const rest = heightWith('max-height: 0px;');
        const fit = Math.max(MIN_DETAIL_PX, Math.floor((room - rest) / s));
        return heightWith(`max-height: ${fit}px;`);
    }

    _open(animate) {
        // Never under the open widget (they share the spot under the dots).
        if (this._anchor.menu?.isOpen)
            return;
        // No screen to show it on: it waits in the queue, the dot blinks,
        // and the next monitors-changed shows it (GAP2-06).
        if (!this._place())
            return;
        this._closing = false;
        this.actor.remove_all_transitions();
        this.actor.show();
        this._startTick();
        // Shown again or for the first time: the buttons wait before they
        // take clicks, as the popup may land under a moving pointer.
        this._disarm();
        // With a screen reader on it takes the keyboard by itself, on Deny,
        // so the reader says it (D-2.05-9). Otherwise it never does.
        if (this._screenReader)
            this._takeFocus({automatic: true});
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
        // The keyboard was in the popup: give it back now, not after the
        // fade.
        if (this._hasFocus())
            this._giveFocusBack();
        this._autoFocus = false;
        this._stopWaitingForKeyboard();
        this._stopTick();
        // A hidden popup needs no arming; _open() starts a new delay.
        if (this._armId) {
            GLib.source_remove(this._armId);
            this._armId = 0;
        }
        this.actor.remove_all_transitions();
        this._rendered = null;
        this._fit = null; // measured afresh when it shows again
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

    // Escape denies, wherever the keyboard is in the popup. Not a held
    // key's repeats, and not before the buttons arm when the popup took the
    // keyboard by itself: that Escape was meant for something else (a menu
    // in an app), and the question may not have been heard yet (EXT-03,
    // D-2.05-9). Asked for on purpose (Super+Y, Ctrl+Alt+Tab, Answer), it
    // denies at once.
    _onKeyPress(event) {
        if (event.get_key_symbol() !== Clutter.KEY_Escape)
            return Clutter.EVENT_PROPAGATE;
        const repeat = (event.get_flags() & REPEATED) !== 0;
        const early = this._autoFocus && GLib.get_monotonic_time() < this._armedUntil;
        if (!repeat && !early)
            this._answer('deny');
        return Clutter.EVENT_STOP;
    }

    // Enter, Space and keypad Enter on a button answer like a click, and
    // under the same rule: the press and the release both come while the
    // buttons are armed, on the same question. While they are not armed
    // the keys do nothing, and a held key's repeats never count, so a key
    // pressed for something else can't answer, Deny included (D-2.05-6,
    // D-2.05-9). Escape still denies at once (_onKeyPress).
    _onButtonKey(button, choice, event, pressed) {
        if (!PRESS_KEYS.has(event.get_key_symbol()))
            return Clutter.EVENT_PROPAGATE;
        if (pressed) {
            const repeat = (event.get_flags() & REPEATED) !== 0;
            if (button.reactive && !repeat && !this._busy) {
                this._keyDown = {button, request: this._current};
                button.add_style_pseudo_class('active');
            }
        } else {
            const down = this._keyDown;
            this._keyDown = null;
            button.remove_style_pseudo_class('active');
            if (down?.button === button && down.request === this._current && button.reactive)
                this._answer(choice);
        }
        return Clutter.EVENT_STOP;
    }

    // Up and Down move a line, Page Up and Page Down a page, Home and End
    // to the start and the end of the command (A11Y-V02). At its top or
    // bottom the arrows move on to the buttons instead.
    _onDetailKey(event) {
        const adjustment = this._detailScroll.vadjustment;
        const {value, lower, upper, step_increment: step, page_increment: page} = adjustment;
        let next;
        switch (event.get_key_symbol()) {
        case Clutter.KEY_Up:
            next = value - step;
            break;
        case Clutter.KEY_Down:
            next = value + step;
            break;
        case Clutter.KEY_Page_Up:
            next = value - page;
            break;
        case Clutter.KEY_Page_Down:
            next = value + page;
            break;
        case Clutter.KEY_Home:
            next = lower;
            break;
        case Clutter.KEY_End:
            next = upper; // kept to the last page by the adjustment
            break;
        default:
            return Clutter.EVENT_PROPAGATE;
        }
        adjustment.value = next;
        return adjustment.value !== value ? Clutter.EVENT_STOP : Clutter.EVENT_PROPAGATE;
    }

    // Whether the keyboard is somewhere in the popup.
    _hasFocus() {
        const focus = global.stage.key_focus;
        return focus !== null && focus !== global.stage && this.actor.contains(focus);
    }

    // The keyboard to Deny, never Allow, with the buttons disarmed again so
    // a key that was down can't answer (D-2.05-9, D-2.05-6). `automatic`:
    // taken by itself for a screen reader, not asked for.
    _takeFocus({automatic = false} = {}) {
        if (this._destroyed || !this.actor.visible || this._closing)
            return;
        // Another part of GNOME holds the keyboard (the Super bar, a menu):
        // focus given now would sit behind its grab, and the reader would
        // say "Deny" for a popup that never had the keyboard. Wait for it to
        // let go (EXT-18). The overview's grab is the whole stage, so it
        // doesn't count.
        if (automatic && Main.modalCount > (Main.overview.visible ? 1 : 0)) {
            this._waitForKeyboard();
            return;
        }
        this._stopWaitingForKeyboard();
        if (!this._hasFocus()) {
            // From the overview the keyboard stays there afterwards:
            // activating a window would close it.
            this._rememberWindow(Main.overview.visible ? null : global.display.focus_window);
        }
        this._deny.grab_key_focus();
        this._disarm();
        this._autoFocus = automatic;
    }

    _waitForKeyboard() {
        if (this._focusWaitId)
            return;
        this._focusWaitId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, FOCUS_WAIT_MS, () => {
            if (this._destroyed || !this._screenReader || !this.actor.visible || this._closing) {
                this._focusWaitId = 0;
                return GLib.SOURCE_REMOVE;
            }
            if (Main.modalCount > (Main.overview.visible ? 1 : 0))
                return GLib.SOURCE_CONTINUE;
            this._focusWaitId = 0;
            this._takeFocus({automatic: true});
            return GLib.SOURCE_REMOVE;
        });
    }

    _stopWaitingForKeyboard() {
        if (this._focusWaitId)
            GLib.source_remove(this._focusWaitId);
        this._focusWaitId = 0;
    }

    // The popup closes with the keyboard in it: back to the window that had
    // it, if it is still there, else to nothing in GNOME's own UI.
    _giveFocusBack() {
        const window = this._returnTo;
        this._forgetWindow();
        global.stage.set_key_focus(null);
        if (window && !Main.sessionMode.isLocked)
            Main.activateWindow(window, global.get_current_time());
    }

    _rememberWindow(window) {
        this._forgetWindow();
        if (!window)
            return;
        this._returnTo = window;
        // A window that closes meanwhile is not activated afterwards.
        this._returnToId = window.connect('unmanaged', () => this._forgetWindow());
    }

    _forgetWindow() {
        if (this._returnToId)
            this._returnTo.disconnect(this._returnToId);
        this._returnTo = null;
        this._returnToId = 0;
    }

    // Says the text to a screen reader now, as GNOME's login prompt does.
    _announce(text) {
        try {
            this.actor.get_accessible()?.emit('notification', text, Atk.Live.ASSERTIVE);
        } catch (e) {
            logError(e, 'Wisp: could not announce to the screen reader');
        }
    }

    // "Will needs your yes" in GNOME's notifications, with Answer, which
    // moves the keyboard to this question like Super+Y (D-2.05-9). Orca
    // reads notifications out. It goes when the question does (_drop).
    // From the extension's own "Will" source (`noticeSource`, set by
    // extension.js), so GNOME's list shows one Will, not two.
    _notifyQuestion(request) {
        try {
            const source = this.noticeSource?.();
            if (!source)
                return;
            const chat = request.chat.title ? `${capitalise(request.chat.title)}: ` : '';
            const notice = new MessageTray.Notification({
                source,
                title: 'Will needs your yes',
                body: `${chat}${request.title}`,
            });
            const answer = () => {
                // Out of the calendar's message list, if it was there.
                Main.panel.closeCalendar();
                this.focus(request);
            };
            notice.addAction('Answer', answer);
            notice.connect('activated', answer);
            notice.connect('destroy', () => {
                if (request.notice === notice)
                    request.notice = null;
            });
            request.notice = notice;
            source.addNotification(notice);
        } catch (e) {
            // The popup and the dot still show the question.
            logError(e, 'Wisp: could not show the notification for Will’s question');
        }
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

    // Also tidies up after a constructor that failed half way (EXT-27).
    destroy() {
        // First: an answer still on its way must not touch the actors (EXT-23).
        this._destroyed = true;
        if (this._keyBound)
            Main.wm.removeKeybinding(ANSWER_KEY);
        this._keyBound = false;
        if (this._screenReaderId)
            this._a11yApps.disconnect(this._screenReaderId);
        this._screenReaderId = 0;
        this._forgetWindow();
        this._stopTick();
        this._stopWaitingForKeyboard();
        if (this._armId) {
            GLib.source_remove(this._armId);
            this._armId = 0;
        }
        // Its notifications go with it; the shared source is extension.js's.
        for (const r of this._queue) {
            if (r.expireId)
                GLib.source_remove(r.expireId);
            r.notice?.destroy(MessageTray.NotificationDestroyedReason.SOURCE_CLOSED);
            r.notice = null;
        }
        this._queue = [];
        Main.sessionMode.disconnect(this._sessionId);
        if (this._monitorsId)
            Main.layoutManager.disconnect(this._monitorsId);
        this._monitorsId = 0;
        for (const [actor, id] of this._allocationIds ?? [])
            actor.disconnect(id);
        this._allocationIds = [];
        this._closing = false; // a fade still running must not touch it
        Main.ctrlAltTabManager.removeGroup(this.actor);
        this.actor.destroy();
    }
}
