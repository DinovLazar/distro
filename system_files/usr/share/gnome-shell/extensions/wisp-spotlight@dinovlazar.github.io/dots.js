// Taskbar dots (Phase 2.03).
//
// One dot per active chat, on the right of the top bar just left of the tray
// and system icons, in two rows. Dots fill column by column: the first chat
// is top-left, the second sits under it, the third starts the next column.
// The newest chat is always on the right, nearest the corner.
//
// What each colour means is D-2.03-1, with shapes added by D-2.03-2
// (STATE_CLASSES below). Hovering or clicking the dots opens the chat widget
// (widget.js, Phase 2.04). When Will needs a yes, a GNOME notification
// asks (approvals.js, Phase 2.05) and the chat's dot blinks yellow.

import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';

import {ChatWidget, chatSummary, stateWords} from './widget.js';

// A chat's state, as the engine reports it.
//   working   - Will is on it
//   needs-you - Will waits for an allow/deny (approval.request)
//   ready     - finished, answer not looked at yet
//   seen      - finished and looked at
//   failed    - the run failed or the engine is not set up
export const ChatState = Object.freeze({
    WORKING: 'working',
    NEEDS_YOU: 'needs-you',
    READY: 'ready',
    SEEN: 'seen',
    FAILED: 'failed',
});

// Q15, answered by the user (D-2.03-1): white while Will works, yellow and
// blinking when Will needs you, green when an answer is ready, gray once
// seen. D-2.03-2 adds shapes, so colour is not the only cue: working is a
// white ring, ready a filled green dot, seen a hollow gray ring, and a chat
// that didn't finish gets its own red dot that stays until seen. The look is
// in stylesheet.css, from design/tokens.
const STATE_CLASSES = {
    [ChatState.WORKING]: 'wisp-dot-working',
    [ChatState.NEEDS_YOU]: 'wisp-dot-needs-you',
    [ChatState.READY]: 'wisp-dot-ready',
    [ChatState.SEEN]: 'wisp-dot-seen',
    [ChatState.FAILED]: 'wisp-dot-failed',
};
// A needs-you dot once its blink is over, or at once with Reduce
// Animation: steady, with a ring so it still stands out (D-2.03-2).
const HELD_CLASS = 'wisp-dot-held';

const COLUMNS = 6; // 2 rows x 6 = 12 dots; more shows a "+N" count
const DOT_GAP = 4; // CSS px between dots, times the display scale
const SEEN_KEEP_MS = 10 * 60 * 1000; // a seen chat's dot stays this long
// The blink: every BLINK_MS a short fade, then a hold, for every blinking
// dot at once (PERF-16). It stops BLINK_FOR_MS after the dot turned yellow.
const BLINK_MS = 600;
const BLINK_FADE_MS = 120;
const BLINK_FOR_MS = 5000;
const DIM_OPACITY = 60;
const REMOVE_MS = 200;

// Whether a dot may blink. Not with Reduce Animation (D-2.03-2): GNOME 51's
// Settings switch is "Reduced Motion" (org.gnome.desktop.a11y.interface
// reduced-motion); animations turned off (enable-animations, or no 3D
// graphics) count too. recorder.js uses it for the red recording dot, so
// both blinks follow the same settings.
export function blinkAllowed() {
    const settings = St.Settings.get();
    const reduce = St.ReducedMotion?.REDUCE;
    return settings.enable_animations &&
        (reduce === undefined || settings.reduced_motion !== reduce);
}

let nextChatId = 1;

// One chat as the dots (and later the widget) know it.
export class Chat {
    // `sessionId` is the chat's id in Will's engine, the same one the Wisp
    // app uses (linked chats, Phase 3.02).
    constructor(prompt, sessionId) {
        this.id = nextChatId++;
        this.sessionId = sessionId;
        this.prompt = prompt;
        this.title = prompt.length > 48 ? `${prompt.slice(0, 47)}…` : prompt;
        this.startedAt = GLib.get_monotonic_time();
        this.finishedAt = 0;
        this.state = ChatState.WORKING;
        this.reply = '';
        this.error = '';
        this.runId = null;
    }

    // How long Will has been working, or worked, in microseconds.
    get elapsed() {
        return (this.finishedAt || GLib.get_monotonic_time()) - this.startedAt;
    }
}

export class Dots {
    constructor(extDir) {
        this._chats = [];
        this._dots = new Map(); // chat id -> St.Widget
        this._expireIds = new Map(); // chat id -> timeout id
        this._blinking = new Map(); // chat id -> monotonic µs its blink ends
        this._blinkId = 0; // the one blink timer, while any dot blinks
        this._dim = false;
        this._targetWaits = new Set(); // target() calls still waiting: each gives up

        this.box = new St.BoxLayout({
            style_class: 'wisp-dots',
            y_align: Clutter.ActorAlign.CENTER,
        });
        this._grid = new St.Widget({
            style_class: 'wisp-dots-grid',
            layout_manager: new Clutter.GridLayout({
                orientation: Clutter.Orientation.VERTICAL,
            }),
            y_align: Clutter.ActorAlign.CENTER,
        });
        // The grid's gaps are stage pixels while the dots' CSS size is
        // scaled: keep them in step with the display scale (EXT-13).
        this._themeContext = St.ThemeContext.get_for_stage(global.stage);
        this._scaleId = this._themeContext.connect('notify::scale-factor',
            () => this._updateSpacing());
        this._updateSpacing();
        this._more = new St.Label({
            style_class: 'wisp-dots-more',
            y_align: Clutter.ActorAlign.CENTER,
            visible: false,
        });
        // Older chats hide behind "+N" on the left; the newest stay by the corner.
        this.box.add_child(this._more);
        this.box.add_child(this._grid);

        // The dots are one top-bar button: hover or click opens the widget.
        this.button = new PanelMenu.Button(0.5, 'Will’s chats', false);
        this.button.add_style_class_name('wisp-dots-button');
        this.button.add_child(this.box);
        this.button.hide();
        try {
            this.widget = new ChatWidget(this.button.menu,
                extDir.get_child('will-icon.svg'), () => this.chats,
                chat => this.onChatClicked?.(chat), () => this.onShowAll?.());
        } catch (e) {
            // The button's menu already sits in the stage: take it away
            // with the button rather than leave it there (EXT-27).
            this._themeContext.disconnect(this._scaleId);
            this.button.destroy();
            throw e;
        }
        this.button.connect('enter-event', () => {
            if (!this.button.menu.isOpen && !Main.sessionMode.isLocked)
                this.button.menu.open();
        });
        // A right-click on a dot shows that chat's actions in the widget
        // (the user, 13 Dec). While the widget is open the widget sees the
        // press first (widget.js); this is for when it is closed. Caught on
        // the way down, before the button's own click opens the list.
        this.widget.dotsActor = this.button;
        this.widget.chatAtPointer = () => this._chatAtPointer();
        this.button.connect('captured-event', (_b, event) => {
            const type = event.type();
            if ((type !== Clutter.EventType.BUTTON_PRESS && type !== Clutter.EventType.BUTTON_RELEASE) ||
                event.get_button() !== Clutter.BUTTON_SECONDARY || Main.sessionMode.isLocked)
                return Clutter.EVENT_PROPAGATE;
            if (type === Clutter.EventType.BUTTON_PRESS) {
                const chat = this._chatAtPointer();
                if (chat)
                    this.widget.showActions(chat);
                else if (!this.button.menu.isOpen)
                    this.button.menu.open();
            }
            return Clutter.EVENT_STOP;
        });
        // Into the top bar: if that or anything below throws, take it all
        // down again, since disable() never gets a half-built Dots (EXT-27).
        try {
            Main.panel.addToStatusArea('wisp-dots', this.button, 0, 'right');

            // Left of everything on the right of the top bar (tray icons,
            // then volume, network and power stay at the far right; the
            // user, 5 Dec). Tray icons can arrive later and land at the
            // start too, so keep the dots first. _rightBox is GNOME's
            // private field: without it the dots just stay where the top
            // bar put them (EXT-27).
            const right = this._rightBox = Main.panel._rightBox ?? null;
            const container = this.button.container;
            this._childAddedId = right?.connect('child-added', (_box, child) => {
                if (child !== container && right.get_child_at_index(0) !== container)
                    right.set_child_at_index(container, 0);
            }) ?? 0;

            // The extension stays on while the screen is locked (EXT-02):
            // the chats and their timers carry on, but the dots and the
            // widget don't show on the lock screen.
            this._lockId = Main.sessionMode.connect('updated', () => this._syncLock());
            this._syncLock();

            // Reduce Animation turned on: a blink running now stops at once.
            const settings = St.Settings.get();
            this._motionIds = ['notify::enable-animations', 'notify::reduced-motion']
                .map(signal => settings.connect(signal, () => this._syncMotion()));
        } catch (e) {
            this.destroy();
            throw e;
        }
    }

    get chats() {
        return [...this._chats];
    }

    // The chat whose dot is under the pointer, or nearest to it within a few
    // pixels (the dots are small), or null.
    _chatAtPointer() {
        const [px, py] = global.get_pointer();
        const slack = 6 * St.ThemeContext.get_for_stage(global.stage).scale_factor;
        let best = null;
        let bestDistance = Infinity;
        for (const chat of this._chats) {
            const dot = this._dots.get(chat.id);
            if (!dot?.get_parent() || !dot.mapped || !dot._wispRevealed)
                continue;
            const [x, y] = dot.get_transformed_position();
            const [w, h] = dot.get_transformed_size();
            const dx = Math.max(x - px, 0, px - (x + w));
            const dy = Math.max(y - py, 0, py - (y + h));
            const distance = Math.hypot(dx, dy);
            if (distance <= slack && distance < bestDistance) {
                best = chat;
                bestDistance = distance;
            }
        }
        return best;
    }

    // Add a chat. Its dot starts invisible so the fly animation can aim at
    // its exact slot (see target()); reveal() shows it when the prompt lands.
    add(chat) {
        this._chats.push(chat);
        const dot = new St.Widget({
            style_class: 'wisp-dot',
            y_align: Clutter.ActorAlign.CENTER,
            opacity: 0,
        });
        dot._wispRevealed = false;
        this._dots.set(chat.id, dot);
        this._layout();
        this.update(chat);
        return chat;
    }

    reveal(chat) {
        const dot = this._dots.get(chat.id);
        if (!dot)
            return;
        dot._wispRevealed = true;
        dot.set_pivot_point(0.5, 0.5);
        dot.scale_x = dot.scale_y = 1.8;
        dot.ease({
            opacity: 255, scale_x: 1, scale_y: 1,
            duration: 220,
            mode: Clutter.AnimationMode.EASE_OUT_BACK,
            onComplete: () => this._pulse(chat),
        });
    }

    // Call after changing chat.state (or anything else shown).
    update(chat) {
        const dot = this._dots.get(chat.id);
        if (!dot)
            return;
        const was = dot._wispState;
        if (was !== chat.state) {
            if (was)
                dot.remove_style_class_name(STATE_CLASSES[was]);
            dot.add_style_class_name(STATE_CLASSES[chat.state]);
            dot._wispState = chat.state;
            // Turning yellow (again) starts the blink afresh.
            if (chat.state === ChatState.NEEDS_YOU)
                dot._wispBlinkUntil = GLib.get_monotonic_time() + BLINK_FOR_MS * 1000;
        }
        // "Tidy Downloads: waiting for your yes", not the state's id (UX-16).
        dot.accessible_name = `${chat.title}: ${stateWords(chat.state)}`;

        // A seen dot goes after a while; a failed one stays until it is
        // seen (D-2.03-2).
        if (chat.state === ChatState.SEEN)
            this._expireLater(chat);
        else
            this._cancelExpire(chat);

        this._pulse(chat);
        this._updateName();
        this.widget.refresh();
    }

    remove(chat) {
        this._cancelExpire(chat);
        this._stopBlink(chat.id);
        const dot = this._dots.get(chat.id);
        this._dots.delete(chat.id);
        this._chats = this._chats.filter(c => c !== chat);
        this._updateName();
        if (!dot?.get_parent() || !dot._wispRevealed) {
            dot?.remove_all_transitions();
            dot?.destroy();
            this._layout();
            return;
        }
        // The dot shrinks away first; the others close the gap after.
        dot.remove_all_transitions();
        dot.set_pivot_point(0.5, 0.5);
        dot.ease({
            opacity: 0, scale_x: 0.3, scale_y: 0.3,
            duration: REMOVE_MS,
            mode: Clutter.AnimationMode.EASE_IN_QUAD,
            onStopped: () => {
                if (this._destroyed)
                    return;
                dot.destroy();
                this._layout();
            },
        });
    }

    // Where the chat's dot is, in stage coordinates (its centre). A new dot
    // has no place on screen until the top bar lays it out, so this waits
    // for its first allocation (at most a few frames).
    // Resolves null if the chat or the dots go away meanwhile (EXT-23).
    target(chat) {
        const dot = this._dots.get(chat.id);
        if (!dot || this._destroyed)
            return Promise.resolve(null);
        const centre = () => {
            if (this._destroyed || this._dots.get(chat.id) !== dot)
                return null;
            const [x, y] = dot.get_transformed_position();
            const [w, h] = dot.get_transformed_size();
            return [x + w / 2, y + h / 2];
        };
        if (dot.has_allocation())
            return Promise.resolve(centre());
        return new Promise(resolve => {
            let timeoutId = 0;
            let handlerId = 0;
            const finish = place => {
                this._targetWaits.delete(giveUp);
                if (handlerId)
                    dot.disconnect(handlerId);
                handlerId = 0;
                if (timeoutId)
                    GLib.source_remove(timeoutId);
                timeoutId = 0;
                resolve(place);
            };
            const giveUp = () => finish(null);
            handlerId = dot.connect('notify::allocation', () => finish(centre()));
            timeoutId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 100, () => {
                timeoutId = 0;
                finish(centre());
                return GLib.SOURCE_REMOVE;
            });
            this._targetWaits.add(giveUp);
        });
    }

    // Place the dots in the grid: two rows, filled column by column, newest
    // on the right. Past 12 chats the oldest hide behind a "+N".
    _layout() {
        const layout = this._grid.layout_manager;
        for (const child of this._grid.get_children())
            this._grid.remove_child(child);

        const shown = this._chats.slice(-COLUMNS * 2);
        const hidden = this._chats.length - shown.length;
        shown.forEach((chat, i) => {
            layout.attach(this._dots.get(chat.id), Math.floor(i / 2), i % 2, 1, 1);
        });
        this._more.text = `+${hidden}`;
        this._more.visible = hidden > 0;
        this._syncLock();
        this._updateName();
        this.widget?.refresh();
    }

    // The button says in words what is going on, for screen readers:
    // "Will’s chats: 1 waiting for your yes, 2 working" (A11Y-11).
    _updateName() {
        const name = `Will’s chats: ${chatSummary(this._chats)}`;
        if (this.button.accessible_name !== name)
            this.button.accessible_name = name;
        // Runs on every add, change and removal: the dock badge and the
        // keep-awake hold follow the chats (extension.js, D-7.04-11, D-7.04-13).
        this.onChange?.();
    }

    // The button shows while there are chats, and never on the lock screen.
    _syncLock() {
        this.button.visible = this._chats.length > 0 && !Main.sessionMode.isLocked;
        if (!this.button.visible)
            this.button.menu.close();
    }

    _updateSpacing() {
        const layout = this._grid.layout_manager;
        layout.row_spacing = layout.column_spacing = DOT_GAP * this._themeContext.scale_factor;
    }

    // A dot that needs you blinks for about 5 s from when it turned yellow,
    // then stays steady with a ring (D-2.03-2, WCAG 2.2.2). With Reduce
    // Animation it never blinks: it is steady with the ring at once.
    _pulse(chat) {
        const dot = this._dots.get(chat.id);
        if (!dot?._wispRevealed)
            return;
        if (chat.state !== ChatState.NEEDS_YOU) {
            this._stopBlink(chat.id);
            dot.remove_style_class_name(HELD_CLASS);
            return;
        }
        const until = dot._wispBlinkUntil ?? 0;
        if (!blinkAllowed() || GLib.get_monotonic_time() >= until) {
            this._hold(chat.id);
            return;
        }
        dot.remove_style_class_name(HELD_CLASS);
        this._blinking.set(chat.id, until);
        // One timer for every blinking dot, so they blink together (PERF-16).
        this._blinkId ||= GLib.timeout_add(GLib.PRIORITY_DEFAULT, BLINK_MS,
            () => this._blinkStep());
    }

    // One blink step for every blinking dot: a 120 ms fade, then a hold
    // until the next step, so the screen is redrawn for a fifth of the
    // time instead of all of it (PERF-16). A dot whose time is up holds.
    _blinkStep() {
        const now = GLib.get_monotonic_time();
        this._dim = !this._dim;
        for (const [id, until] of [...this._blinking]) {
            if (now >= until) {
                this._hold(id);
                continue;
            }
            this._dots.get(id)?.ease({
                opacity: this._dim ? DIM_OPACITY : 255,
                duration: BLINK_FADE_MS,
                mode: Clutter.AnimationMode.EASE_OUT_QUAD,
            });
        }
        if (this._blinking.size)
            return GLib.SOURCE_CONTINUE;
        this._blinkId = 0;
        this._dim = false;
        return GLib.SOURCE_REMOVE;
    }

    // Steady at full opacity with the ring.
    _hold(id) {
        this._stopBlink(id);
        this._dots.get(id)?.add_style_class_name(HELD_CLASS);
    }

    // Takes the dot out of the blink; the timer goes by itself once no dot
    // blinks. Only a dot that was blinking is touched, so a reveal still
    // fading in is left alone.
    _stopBlink(id) {
        if (!this._blinking.delete(id))
            return;
        const dot = this._dots.get(id);
        if (dot) {
            dot.remove_transition('opacity');
            dot.opacity = 255;
        }
    }

    // Reduce Animation turned on: every blink stops and holds now.
    _syncMotion() {
        if (this._destroyed || blinkAllowed())
            return;
        for (const id of [...this._blinking.keys()])
            this._hold(id);
    }

    _expireLater(chat) {
        if (this._expireIds.has(chat.id))
            return;
        const id = GLib.timeout_add(GLib.PRIORITY_DEFAULT, SEEN_KEEP_MS, () => {
            this._expireIds.delete(chat.id);
            this.remove(chat);
            return GLib.SOURCE_REMOVE;
        });
        this._expireIds.set(chat.id, id);
    }

    _cancelExpire(chat) {
        const id = this._expireIds.get(chat.id);
        if (id) {
            GLib.source_remove(id);
            this._expireIds.delete(chat.id);
        }
    }

    destroy() {
        this._destroyed = true;
        if (this._lockId)
            Main.sessionMode.disconnect(this._lockId);
        this._lockId = 0;
        const settings = St.Settings.get();
        for (const id of this._motionIds ?? [])
            settings.disconnect(id);
        this._motionIds = [];
        // A fly animation waiting for its dot's place gets null and stops.
        for (const giveUp of [...this._targetWaits])
            giveUp();
        this._targetWaits.clear();
        for (const id of this._expireIds.values())
            GLib.source_remove(id);
        this._expireIds.clear();
        if (this._blinkId)
            GLib.source_remove(this._blinkId);
        this._blinkId = 0;
        this._blinking.clear();
        for (const dot of this._dots.values()) {
            dot.remove_all_transitions();
            dot.destroy(); // hidden dots (past 12) have no parent
        }
        this._dots.clear();
        this._themeContext.disconnect(this._scaleId);
        if (this._childAddedId)
            this._rightBox?.disconnect(this._childAddedId);
        this._childAddedId = 0;
        this.widget.destroy();
        this.button.destroy();
    }
}
