// Will's questions (Phase 2.05): allow or deny.
//
// When Will needs a yes, Hermes sends an approval.request on the chat's event
// stream. The question comes as a GNOME notification from "Will" with Deny,
// Allow and Always allow on it, while the chat's dot blinks yellow (D-2.03-1).
// Built only from GNOME's own parts (the user, 13 Dec, D-2.05-10): the
// notification, and GNOME's own dialog when the keyboard is wanted. It used
// to be a card of Wisp's own under the dots (D-2.05-2), which the chat
// widget could cover.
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
// A notification never takes the keyboard: a stray Enter typed into another
// app can never answer it (the user, 5 Dec). The keyboard comes to a
// question only on purpose (D-2.05-9): Super+Y, a click on the notification
// itself, or its chat in the widget open GNOME's dialog with the whole
// question and Deny holding the keyboard, never Allow; with a screen reader
// on the dialog opens by itself. Allow and Always allow wait a moment after
// a question shows (D-2.05-6), so a double-click or a click meant for
// something else cannot answer a question nobody has read.

import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import Gio from 'gi://Gio';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Dialog from 'resource:///org/gnome/shell/ui/dialog.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as MessageTray from 'resource:///org/gnome/shell/ui/messageTray.js';
import * as ModalDialog from 'resource:///org/gnome/shell/ui/modalDialog.js';

// The "Answer Will" shortcut, Super+Y by default (D-2.05-9), in
// /usr/share/glib-2.0/schemas/org.gnome.shell.extensions.wisp-spotlight.gschema.xml.
const SCHEMA_ID = 'org.gnome.shell.extensions.wisp-spotlight';
const ANSWER_KEY = 'answer-will';
// GNOME's "Screen Reader" switch.
const A11Y_APPS_SCHEMA = 'org.gnome.desktop.a11y.applications';
const SCREEN_READER_KEY = 'screen-reader-enabled';

// Hermes counts a request nobody answers as a no. Wisp sets this to an hour
// (approvals.timeout: 3600); the event says the real value when it has one.
const DEFAULT_TIMEOUT_S = 3600;
// Allow and Always allow take no clicks for this long after a question
// shows (EXT-03, D-2.05-6). Deny always works at once.
const ARM_MS = 700;
// A notification's text stays short; the dialog shows the whole command.
const BODY_DETAIL_CHARS = 240;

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

// "Show you how I ask." A full stop unless it ends in one already.
function sentence(text) {
    return /[.!?…]$/.test(text) ? text : `${text}.`;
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
        this.notice = null; // its notification, while it shows
        this.dismissed = false; // its notification was closed by the user
        this.armedUntil = 0; // monotonic µs; Allow before this is ignored
        this.error = null; // "Couldn't send your answer", after a failure
    }

    get secondsLeft() {
        return Math.max(0, (this.expiresAt - GLib.get_monotonic_time()) / GLib.USEC_PER_SEC);
    }

    matches(chat, requestId) {
        return this.chat === chat && (!requestId || !this.requestId || this.requestId === requestId);
    }
}

export class ApprovalPopups {
    // anchor: the dots' top-bar button (its menu is the chat widget).
    // onAnswer(request, choice) -> Promise; choice is 'once', 'always' or
    // 'deny'. It resolves once Will has the answer, or the question had
    // already gone, and the request has been resolved by then; it rejects if
    // the answer didn't reach Will (EXT-08).
    constructor(anchor, _iconFile, onAnswer) {
        this._anchor = anchor;
        this._onAnswer = onAnswer;
        this._queue = [];
        this._busy = false;
        this._destroyed = false;
        this._dialog = null; // GNOME's dialog, while one question shows in it
        this._dialogFor = null;

        // Never answerable from the lock screen: the dialog closes, and the
        // notifications wait in GNOME's list.
        this._sessionId = Main.sessionMode.connect('updated', () => {
            if (Main.sessionMode.isLocked)
                this._closeDialog();
        });

        // The rest can fail only in odd setups; if it does, take it all
        // down again (EXT-27).
        try {
            // With a screen reader on, the dialog opens by itself (D-2.05-9).
            this._a11yApps = new Gio.Settings({schema_id: A11Y_APPS_SCHEMA});
            this._screenReaderId = this._a11yApps.connect(`changed::${SCREEN_READER_KEY}`,
                () => (this._screenReader = this._a11yApps.get_boolean(SCREEN_READER_KEY)));
            this._screenReader = this._a11yApps.get_boolean(SCREEN_READER_KEY);

            // Super+Y opens the question in GNOME's dialog (D-2.05-9).
            // Without the schema (a copy of the extension outside the
            // image) there is no shortcut; the notification still opens it.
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

    // Nothing of its own on screen any more: the tour points at the dots.
    get actor() {
        return null;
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
        // A question in a chat open in the Wisp app is shown and said by
        // the app instead (Phase 3.02).
        if (!this.quiet?.(chat)) {
            this._notifyQuestion(request);
            if (this._screenReader && !this._dialog)
                this.focus(request);
        }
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

    // Open this chat's question in GNOME's dialog (its row in the widget).
    showFor(chat) {
        const request = this._queue.find(r => r.chat === chat);
        if (!request)
            return false;
        this.focus(request);
        return true;
    }

    // Opens the question in GNOME's dialog, Deny holding the keyboard
    // (D-2.05-9): Super+Y, a click on the notification, the widget.
    // `request` is the one asked about; else the first one waiting.
    focus(request = null) {
        if (this._destroyed || Main.sessionMode.isLocked || !this._queue.length)
            return;
        if (!request || !this._queue.includes(request))
            request = this._queue.find(r => !this.quiet?.(r.chat)) ?? this._queue[0];
        // Out of the calendar's message list or the widget, if open.
        Main.panel.closeCalendar?.();
        this._anchor.menu?.close();
        this._openDialog(request);
    }

    // Chats open in front of the user in the Wisp app ask there, inside the
    // chat (Phase 3.02): their notifications go, and come back when the
    // chat is no longer in front. `quiet(chat)` is set by the extension.
    recheck() {
        for (const r of this._queue) {
            const quiet = this.quiet?.(r.chat) ?? false;
            if (quiet && r.notice)
                this._unnotify(r);
            else if (!quiet && !r.notice && !r.dismissed)
                this._notifyQuestion(r);
        }
    }

    _drop(request) {
        if (this._destroyed)
            return;
        if (request.expireId) {
            GLib.source_remove(request.expireId);
            request.expireId = 0;
        }
        // Answered, gone or timed out: its notification goes too.
        this._unnotify(request);
        this._queue = this._queue.filter(r => r !== request);
        if (this._dialogFor === request)
            this._closeDialog();
    }

    async _answer(request, choice, fromDialog = false) {
        if (!request || this._busy || this._destroyed || !this._queue.includes(request))
            return;
        // Not armed yet: this click cannot have been meant for this question
        // (EXT-03). Deny always works at once.
        if (choice !== 'deny' && GLib.get_monotonic_time() < request.armedUntil)
            return;
        this._busy = true;
        let failure = null;
        try {
            await this._onAnswer(request, choice);
        } catch (e) {
            failure = e;
            logError(e, 'Wisp: could not send the answer');
        } finally {
            this._busy = false;
        }
        // Turned off meanwhile (log-out, or the extension switched off)
        // (EXT-23).
        if (this._destroyed)
            return;
        if (!failure) {
            // Normally the extension has dropped it already.
            if (this._queue.includes(request))
                this._drop(request);
            // Answered in the dialog: the next question, if any, follows.
            const next = this._queue.find(r => !this.quiet?.(r.chat));
            if (fromDialog && next)
                this._openDialog(next);
            return;
        }
        // Will is still waiting: keep the question and say so, so it can be
        // answered again (EXT-08, UX-05). A key the engine refused says
        // why (D-2.05-5).
        const text = failure?.kind === 'refused' ? failure.message : 'Couldn’t send your answer. Try again.';
        request.error = text;
        if (this._dialogFor === request && this._dialogError) {
            this._dialogError.text = text;
            this._dialogError.show();
        } else if (!this.quiet?.(request.chat)) {
            this._unnotify(request);
            this._notifyQuestion(request);
        }
    }

    // --- The notification ------------------------------------------------

    // "Will needs your yes" in GNOME's notifications, with the answers on
    // it. From the extension's own "Will" source (`noticeSource`, set by
    // extension.js), so GNOME's list shows one Will, not two. Urgent, so it
    // stays on screen until answered, even with Do Not Disturb on, and
    // resident, so a button that isn't armed yet doesn't take it away.
    _notifyQuestion(request) {
        try {
            const source = this.noticeSource?.();
            if (!source || Main.sessionMode.isLocked)
                return;
            const chat = request.chat.title ? capitalise(request.chat.title) : '';
            // GNOME's banner runs the lines together, so each reads as a
            // sentence on its own.
            const lines = [];
            if (request.detail) {
                const detail = request.detail.length > BODY_DETAIL_CHARS
                    ? `${request.detail.slice(0, BODY_DETAIL_CHARS)}…`
                    : request.detail;
                lines.push(`${request.title}:`, `“${detail}”`);
            } else {
                lines.push(sentence(request.title));
            }
            if (request.note)
                lines.push(request.note);
            lines.push(request.practice
                ? 'Only practice: nothing changes, whatever you press.'
                : `No answer in ${formatLeft(request.secondsLeft)} counts as a no.`);
            if (request.error)
                lines.unshift(request.error);
            const notice = new MessageTray.Notification({
                source,
                title: chat ? `Will needs your yes · ${chat}` : 'Will needs your yes',
                body: lines.join('\n'),
            });
            notice.urgency = MessageTray.Urgency.CRITICAL;
            notice.resident = true;
            // Deny, then Allow in the middle, then Always allow (the
            // user, 5 Dec).
            notice.addAction('Deny', () => this._answer(request, 'deny'));
            notice.addAction(request.alwaysAsks ? 'Allow once' : 'Allow', () => this._answer(request, 'once'));
            if (request.canAlwaysAllow)
                notice.addAction('Always allow', () => this._answer(request, 'always'));
            // A click on the notification itself opens the whole question.
            notice.connect('activated', () => this.focus(request));
            notice.connect('destroy', (_n, reason) => {
                if (request.notice !== notice)
                    return;
                request.notice = null;
                // Closed by the user: the dot still blinks, and the widget
                // or Super+Y bring the question back.
                if (reason === MessageTray.NotificationDestroyedReason.DISMISSED)
                    request.dismissed = true;
            });
            request.notice = notice;
            request.armedUntil = GLib.get_monotonic_time() + ARM_MS * 1000;
            source.addNotification(notice);
        } catch (e) {
            // The dot and the widget still show the question.
            logError(e, 'Wisp: could not show the notification for Will’s question');
        }
    }

    _unnotify(request) {
        const notice = request.notice;
        request.notice = null;
        notice?.destroy(MessageTray.NotificationDestroyedReason.SOURCE_CLOSED);
    }

    // --- GNOME's dialog, when the keyboard is wanted -----------------------

    _openDialog(request) {
        if (this._destroyed || Main.sessionMode.isLocked)
            return;
        this._closeDialog();
        const dialog = new ModalDialog.ModalDialog({styleClass: 'wisp-dialog wisp-question'});
        const chat = request.chat.title ? `In “${capitalise(request.chat.title)}”` : '';
        const content = new Dialog.MessageDialogContent({
            title: request.title,
            description: [chat, request.note].filter(Boolean).map(sentence).join(' '),
        });
        if (request.detail) {
            // The whole command, scrolled when long.
            const detail = new St.Label({style_class: 'wisp-question-detail', text: request.detail});
            detail.clutter_text.line_wrap = true;
            detail.clutter_text.selectable = true;
            const scroll = new St.ScrollView({
                style_class: 'wisp-question-scroll',
                hscrollbar_policy: St.PolicyType.NEVER,
                vscrollbar_policy: St.PolicyType.AUTOMATIC,
                overlay_scrollbars: true,
            });
            scroll.set_child(detail);
            content.add_child(scroll);
        }
        const footer = new St.Label({
            style_class: 'wisp-question-footer',
            x_align: Clutter.ActorAlign.CENTER,
            text: request.practice
                ? 'Only practice: nothing changes, whatever you press.'
                : `No answer in ${formatLeft(request.secondsLeft)} counts as a no.`,
        });
        content.add_child(footer);
        this._dialogError = new St.Label({
            style_class: 'wisp-question-error',
            x_align: Clutter.ActorAlign.CENTER,
            text: request.error ?? '',
            visible: !!request.error,
        });
        content.add_child(this._dialogError);
        dialog.contentLayout.add_child(content);

        // Deny first, with the keyboard and Escape; Allow in the middle.
        this._deny = dialog.addButton({
            label: 'Deny',
            action: () => this._answer(request, 'deny', true),
            key: Clutter.KEY_Escape,
        });
        const allow = dialog.addButton({
            label: request.alwaysAsks ? 'Allow once' : 'Allow',
            action: () => this._answer(request, 'once', true),
        });
        const always = request.canAlwaysAllow
            ? dialog.addButton({label: 'Always allow', action: () => this._answer(request, 'always', true)})
            : null;
        dialog.setInitialKeyFocus(this._deny);

        // Allow and Always allow wait a moment (D-2.05-6).
        request.armedUntil = GLib.get_monotonic_time() + ARM_MS * 1000;
        const waiting = [allow, always].filter(Boolean);
        for (const b of waiting) {
            b.reactive = false;
            b.add_style_pseudo_class('insensitive');
        }
        this._armId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, ARM_MS, () => {
            this._armId = 0;
            for (const b of waiting) {
                b.reactive = true;
                b.remove_style_pseudo_class('insensitive');
            }
            return GLib.SOURCE_REMOVE;
        });

        dialog.connect('destroy', () => {
            if (this._dialog === dialog) {
                this._dialog = null;
                this._dialogFor = null;
                this._dialogError = null;
                this._deny = null;
            }
        });
        if (!dialog.open()) {
            // GNOME could not give it the keyboard; the notification stays.
            dialog.destroy();
            return;
        }
        this._dialog = dialog;
        this._dialogFor = request;
        this._deny.grab_key_focus();
    }

    _closeDialog() {
        if (this._armId) {
            GLib.source_remove(this._armId);
            this._armId = 0;
        }
        const dialog = this._dialog;
        this._dialog = null;
        this._dialogFor = null;
        this._dialogError = null;
        this._deny = null;
        dialog?.close();
    }

    // Also tidies up after a constructor that failed half way (EXT-27).
    destroy() {
        // First: an answer still on its way must not touch anything (EXT-23).
        this._destroyed = true;
        if (this._keyBound)
            Main.wm.removeKeybinding(ANSWER_KEY);
        this._keyBound = false;
        if (this._screenReaderId)
            this._a11yApps.disconnect(this._screenReaderId);
        this._screenReaderId = 0;
        this._closeDialog();
        // Its notifications go with it; the shared source is extension.js's.
        for (const r of this._queue) {
            if (r.expireId)
                GLib.source_remove(r.expireId);
            this._unnotify(r);
        }
        this._queue = [];
        if (this._sessionId)
            Main.sessionMode.disconnect(this._sessionId);
        this._sessionId = 0;
    }
}
