// The desktop tour after setup (Phase 7.06, D-7.06-8 and D-7.06-9).
//
// The first-run setup ends with "Show me around": the Wisp app closes and
// asks the shell for this tour (link.js, StartTour). Like the coach marks
// of a phone app, it walks the user through the real thing, one hint at a
// time:
//   1. "Press the Super key": a card in the middle of the desktop with a
//      Super key drawn on it (the four-square window key most keyboards have).
//   2. The Super bar opens with a first message already typed, "Hi Will!
//      Let’s get to know each other.", and a hint: press Enter to meet Will.
//      Escape closes the bar and brings card 1 back.
//   3. Enter flies the message into a dot and opens Meet Will in the Wisp
//      app with that message (`wisp-chat --intro --intro-chat <id> --hello
//      <text>`). A hint under the dots says chats live there and keep
//      running in the background.
// Then, inside Meet Will, when Will asks how careful he should be, the app
// asks the shell for a practice question (Practice): a real allow/deny
// popup under the dots that changes nothing, with a hint beside it saying to
// press Allow (D-7.06-9). That part is in extension.js, startPractice().
//
// Without an AI connected (setup's "Skip AI setup for now") the tour is the
// card and the bar only: nothing goes to Will.
//
// Every hint is drawn here in St, above everything (top chrome), and goes
// when the tour ends or the extension turns off. "Skip the tour" ends it at
// once; nothing of it is kept, so Settings > Getting started can run it
// again.

import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';

export const HELLO = 'Hi Will! Let’s get to know each other.';

const GAP = 10; // CSS px between a hint and what it points at
const ARROW = 14; // the little square turned 45° that makes the pointer
const SHOW_MS = 200;
const TOAST_MS = 5000;

function scaleFactor() {
    return St.ThemeContext.get_for_stage(global.stage).scale_factor;
}

function label(text, style, wrap = true) {
    const l = new St.Label({text, style_class: style});
    if (wrap) {
        l.clutter_text.line_wrap = true;
        l.clutter_text.ellipsize = 0;
    }
    return l;
}

/**
 * One hint: a white card with an optional pointer on one side.
 * side: 'up' (pointer on top, the card hangs under its target), 'down',
 * 'right' (pointer on the right, the card sits left of its target) or null.
 */
class Hint {
    constructor({step = '', title = '', body = '', buttons = [], side = null, width = 340, card = false}) {
        this.side = side;
        this.width = width;
        this.actor = new St.Widget({
            layout_manager: new Clutter.FixedLayout(),
            reactive: buttons.length > 0,
            visible: false,
        });
        this._arrow = new St.Widget({style_class: 'wisp-tour-arrow'});
        this._arrow.set_pivot_point(0.5, 0.5);
        this._arrow.rotation_angle_z = 45;
        this.actor.add_child(this._arrow);
        this._arrow.visible = side !== null;

        this.box = new St.BoxLayout({
            style_class: card ? 'wisp-tour-card' : 'wisp-tour-hint',
            orientation: Clutter.Orientation.VERTICAL,
        });
        this.actor.add_child(this.box);
        if (step)
            this.box.add_child(new St.Label({text: step, style_class: 'wisp-tour-step', x_align: Clutter.ActorAlign.START}));
        if (title)
            this.box.add_child(label(title, 'wisp-tour-title'));
        if (body)
            this.box.add_child(label(body, 'wisp-tour-body'));
        if (buttons.length) {
            const row = new St.BoxLayout({
                style_class: 'wisp-tour-buttons',
                x_expand: true,
                x_align: card ? Clutter.ActorAlign.CENTER : Clutter.ActorAlign.FILL,
            });
            for (const b of buttons) {
                const button = new St.Button({
                    label: b.label,
                    style_class: `wisp-tour-button ${b.primary ? 'wisp-tour-primary' : 'wisp-tour-link'}`,
                    can_focus: true,
                    x_expand: !card,
                    x_align: b.primary ? Clutter.ActorAlign.END : Clutter.ActorAlign.START,
                });
                button.connect('clicked', b.onClick);
                row.add_child(button);
            }
            this.box.add_child(row);
        }
        this.actor.accessible_name = [title, body].filter(Boolean).join('. ');
        Main.layoutManager.addTopChrome(this.actor, {affectsInputRegion: buttons.length > 0});
    }

    // Placed at (x, y), stage px, for its card's top-left corner. `point`
    // is where on the pointer's side the pointer goes (stage px along it).
    place(x, y, point = null) {
        const s = scaleFactor();
        const w = Math.round(this.width * s);
        this.box.set_width(w);
        this.box.set_height(-1);
        const [, h] = this.box.get_preferred_height(w);
        const a = ARROW * s;
        this.box.set_position(0, 0);
        this.box.set_height(h); // wrapped text: the fixed layout won't ask
        const along = (len, p) => Math.max(18 * s, Math.min(len - 18 * s - a, p - a / 2));
        switch (this.side) {
        case 'up':
            this._arrow.set_position(along(w, point ?? w / 2), -a / 2 + 1);
            break;
        case 'down':
            this._arrow.set_position(along(w, point ?? w / 2), h - a / 2 - 1);
            break;
        case 'right':
            this._arrow.set_position(w - a / 2 - 1, along(h, point ?? 28 * s));
            break;
        }
        this._arrow.set_size(a, a);
        this.actor.set_position(Math.round(x), Math.round(y));
        this.actor.set_size(w, h);
    }

    get height() {
        const w = Math.round(this.width * scaleFactor());
        const fixed = this.box.height;
        this.box.set_height(-1); // measure afresh, not the last size
        const h = this.box.get_preferred_height(w)[1];
        if (fixed > 0 && this.actor.visible)
            this.box.set_height(fixed);
        return h;
    }

    show() {
        Main.layoutManager.uiGroup.set_child_above_sibling(this.actor, null);
        this.actor.remove_all_transitions();
        this.actor.show();
        this.actor.opacity = 0;
        this.actor.translation_y = (this.side === 'up' ? -6 : 6) * scaleFactor();
        this.actor.ease({
            opacity: 255, translation_y: 0,
            duration: SHOW_MS,
            mode: Clutter.AnimationMode.EASE_OUT_CUBIC,
        });
    }

    hide() {
        this.actor.remove_all_transitions();
        this.actor.hide();
    }

    destroy() {
        this.actor.destroy();
    }
}

export class Tour {
    /**
     * @param {object} host - the extension: openSpotlight(), meetWill(text,
     *   fromActor) -> the chat's dot target, dotsButton, approvalsActor()
     */
    constructor(host) {
        this._host = host;
        this._step = null; // 'super' | 'bar' | 'dots' | null
        this._withWill = false;
        this._hints = [];
        this._card = null;
        this._barHint = null;
        this._dotsHint = null;
        this._practiceHint = null;
        this._toast = null;
        this._toastId = 0;
        this._monitorsId = Main.layoutManager.connect('monitors-changed', () => this._replace());
    }

    get active() {
        return this._step !== null;
    }

    // What the setup asked for: with Will, or (AI skipped) the bar only.
    start(withWill) {
        if (Main.sessionMode.isLocked)
            return false;
        this.stop();
        this._withWill = withWill;
        this._total = withWill ? 3 : 2;
        this._step = 'super';
        this._showCard();
        return true;
    }

    stop() {
        this._step = null;
        this._clearHints();
        this._host.dotsButton?.remove_style_class_name('wisp-tour-target');
    }

    // --- 1. Press the Super key -----------------------------------------

    _showCard() {
        if (!this._card) {
            const hint = new Hint({card: true, width: 440, buttons: [
                {label: 'Skip the tour', onClick: () => this.stop()},
            ]});
            // The key itself, on top: the four-square window key.
            const key = new St.BoxLayout({
                style_class: 'wisp-tour-key',
                orientation: Clutter.Orientation.VERTICAL,
                x_align: Clutter.ActorAlign.CENTER,
            });
            const glyph = new St.BoxLayout({
                orientation: Clutter.Orientation.VERTICAL,
                style_class: 'wisp-tour-glyph',
                x_align: Clutter.ActorAlign.CENTER,
            });
            for (let r = 0; r < 2; r++) {
                const row = new St.BoxLayout({style_class: 'wisp-tour-glyph'});
                for (let c = 0; c < 2; c++)
                    row.add_child(new St.Widget({style_class: 'wisp-tour-pane'}));
                glyph.add_child(row);
            }
            key.add_child(glyph);
            key.add_child(new St.Label({text: 'Super', style_class: 'wisp-tour-key-name', x_align: Clutter.ActorAlign.CENTER}));
            hint.box.insert_child_at_index(key, 0);
            hint.box.insert_child_at_index(label('Press the Super key', 'wisp-tour-title wisp-tour-big'), 1);
            hint.box.insert_child_at_index(label(
                'It’s the key with the window symbol, next to Alt. It opens the Wisp bar from anywhere: apps, files and Will.',
                'wisp-tour-body wisp-tour-centered'), 2);
            hint.box.insert_child_at_index(new St.Label({
                text: `1 of ${this._total}`,
                style_class: 'wisp-tour-count',
                x_align: Clutter.ActorAlign.CENTER,
            }), 3);
            hint.actor.accessible_name = 'Press the Super key. It opens the Wisp bar from anywhere.';
            this._card = hint;
            this._hints.push(hint);
        }
        this._placeCard();
        this._card.show();
    }

    _placeCard() {
        const m = Main.layoutManager.primaryMonitor;
        if (!m || !this._card)
            return;
        const s = scaleFactor();
        const w = this._card.width * s;
        this._card.place(m.x + (m.width - w) / 2, m.y + (m.height - this._card.height) / 2);
    }

    // --- 2. The bar, with the first message ------------------------------

    // The spotlight opened (spotlight.open()). Returns the text to put in
    // it, if any.
    barOpened(bar) {
        if (this._step !== 'super' && this._step !== 'bar')
            return null;
        this._step = 'bar';
        this._card?.hide();
        if (!this._barHint) {
            this._barHint = this._withWill
                ? new Hint({step: `2 of ${this._total}`, side: 'down', width: 380, title: 'This is the Wisp bar',
                    body: 'Type an app, a file or anything for Will. Your first message is ready: press Enter to meet Will.'})
                : new Hint({step: `2 of ${this._total}`, side: 'down', width: 380, title: 'This is the Wisp bar',
                    body: 'Type an app or a file and press Enter to open it. Will joins in once you connect an AI in Wisp’s Settings.'});
            this._hints.push(this._barHint);
        }
        this._barActor = bar;
        // After the bar has its place (open() sets it before calling here).
        GLib.idle_add(GLib.PRIORITY_DEFAULT, () => {
            this._placeBarHint();
            if (this._step === 'bar')
                this._barHint?.show();
            return GLib.SOURCE_REMOVE;
        });
        return this._withWill ? HELLO : null;
    }

    _placeBarHint() {
        const bar = this._barActor;
        if (!bar || !this._barHint || !bar.get_parent())
            return;
        const s = scaleFactor();
        const parent = bar.get_parent();
        const bx = parent.x + bar.x;
        const by = parent.y + bar.y;
        const w = this._barHint.width * s;
        const h = this._barHint.height;
        const gap = GAP * s;
        const x = bx + (bar.width - w) / 2;
        const area = Main.layoutManager.getWorkAreaForMonitor(Main.layoutManager.primaryIndex);
        // Above the bar where there's room, else under its first row.
        if (by - h - gap >= area.y) {
            this._barHint.side = 'down';
            this._barHint.place(x, by - h - gap);
        } else {
            this._barHint.side = 'up';
            this._barHint.place(x, by + bar.height + gap);
        }
    }

    // Enter in the bar while the tour waits for it. True: the tour took it.
    takeEnter(text, entry) {
        if (this._step !== 'bar' || !this._withWill)
            return false;
        this._step = 'dots';
        this._barHint?.hide();
        this._host.meetWill(text || HELLO, entry, () => this._showDotsHint());
        return true;
    }

    // The bar closed (Escape, a click outside, or Enter).
    barClosed() {
        if (this._step !== 'bar')
            return;
        this._barHint?.hide();
        if (!this._withWill) {
            // Without Will the bar was the last step.
            this.stop();
            return;
        }
        this._step = 'super';
        this._showCard();
    }

    // --- 3. The dots -----------------------------------------------------

    _showDotsHint() {
        if (this._step !== 'dots')
            return;
        if (!this._dotsHint) {
            this._dotsHint = new Hint({step: `3 of ${this._total}`, side: 'up', width: 330,
                title: 'Your chats live here',
                body: 'Each dot is a chat with Will. They keep running in the background, even with every window closed. Hover a dot to see them.',
                buttons: [{label: 'Got it', primary: true, onClick: () => this.stop()}]});
            this._hints.push(this._dotsHint);
        }
        this._host.dotsButton?.add_style_class_name('wisp-tour-target');
        this._placeDotsHint();
        this._dotsHint.show();
    }

    _placeDotsHint() {
        const button = this._host.dotsButton;
        if (!this._dotsHint || !button?.mapped)
            return;
        const s = scaleFactor();
        const [bx, by] = button.get_transformed_position();
        const [bw, bh] = button.get_transformed_size();
        const w = this._dotsHint.width * s;
        const area = Main.layoutManager.getWorkAreaForMonitor(Main.layoutManager.primaryIndex);
        const cx = bx + bw / 2;
        const x = Math.max(area.x + GAP * s, Math.min(cx - w / 2, area.x + area.width - w - GAP * s));
        this._dotsHint.place(x, by + bh + GAP * s, cx - x);
    }

    // --- Practice question (asked by Meet Will, extension.js) -------------

    // The practice question is showing: it comes as a GNOME notification
    // at the top of the screen (D-2.05-10), and the hint hangs under the
    // chat's dot, which blinks yellow.
    practiceShown() {
        // The dots hint makes way.
        if (this._step === 'dots')
            this.stop();
        this._hideToast();
        if (!this._practiceHint) {
            this._practiceHint = new Hint({side: 'up', width: 320,
                title: 'Will asks before risky steps',
                body: 'When he needs your yes, a notification asks at the top of the screen and his dot turns yellow. This one is only practice: press Allow on it.'});
        }
        GLib.idle_add(GLib.PRIORITY_DEFAULT, () => {
            this._placePracticeHint();
            this._practiceHint?.show();
            return GLib.SOURCE_REMOVE;
        });
    }

    _placePracticeHint() {
        const button = this._host.dotsButton;
        if (!this._practiceHint || !button?.mapped)
            return;
        const s = scaleFactor();
        const [bx, by] = button.get_transformed_position();
        const [bw, bh] = button.get_transformed_size();
        const w = this._practiceHint.width * s;
        const area = Main.layoutManager.getWorkAreaForMonitor(Main.layoutManager.primaryIndex);
        const cx = bx + bw / 2;
        const x = Math.max(area.x + GAP * s, Math.min(cx - w / 2, area.x + area.width - w - GAP * s));
        this._practiceHint.place(x, by + bh + GAP * s, cx - x);
    }

    practiceAnswered(choice) {
        this._practiceHint?.destroy();
        this._practiceHint = null;
        this._showToast(choice === 'deny'
            ? 'That’s how you say no. Will stops and finds another way.'
            : 'Nice, that’s how you say yes.');
    }

    practiceGone() {
        this._practiceHint?.destroy();
        this._practiceHint = null;
    }

    // --- shared ----------------------------------------------------------

    _showToast(text) {
        this._hideToast();
        const m = Main.layoutManager.primaryMonitor;
        if (!m)
            return;
        const toast = new Hint({title: text, width: 300});
        const s = scaleFactor();
        const button = this._host.dotsButton;
        // Under the top bar, ending under the dots, where the question was.
        const top = m.y + Main.panel.height + GAP * s;
        if (button?.mapped) {
            const [bx] = button.get_transformed_position();
            const [bw] = button.get_transformed_size();
            const right = Math.min(m.x + m.width - GAP * s, bx + bw / 2 + 40 * s);
            toast.place(Math.max(m.x + GAP * s, right - toast.width * s), top);
        } else {
            toast.place(m.x + m.width - toast.width * s - 16 * s, m.y + Main.panel.height + 16 * s);
        }
        toast.show();
        this._toast = toast;
        this._toastId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, TOAST_MS, () => {
            this._toastId = 0;
            this._hideToast();
            return GLib.SOURCE_REMOVE;
        });
    }

    _hideToast() {
        if (this._toastId)
            GLib.source_remove(this._toastId);
        this._toastId = 0;
        this._toast?.destroy();
        this._toast = null;
    }

    // A screen plugged in, unplugged or rescaled: put the hints back.
    _replace() {
        if (this._step === 'super')
            this._placeCard();
        if (this._step === 'dots')
            this._placeDotsHint();
        this._placePracticeHint();
    }

    _clearHints() {
        for (const h of this._hints)
            h.destroy();
        this._hints = [];
        this._card = this._barHint = this._dotsHint = null;
        this._barActor = null;
    }

    destroy() {
        this.stop();
        this.practiceGone();
        this._hideToast();
        Main.layoutManager.disconnect(this._monitorsId);
    }
}
