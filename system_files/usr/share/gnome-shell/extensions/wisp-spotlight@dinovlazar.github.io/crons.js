// Scheduled jobs (Phase 4.03). Will runs cron jobs on its own, and Hermes
// keeps each run as a chat (source "cron"). This watches for them: a run
// gets a dot like any other chat, white while Will works on it, and when it
// finishes the dot goes green and a notification says so; clicking the
// notification opens the chat in the Wisp app (D-4.03-2).
//
// Hermes has no event stream for cron runs, so this asks every 30 seconds.

import GLib from 'gi://GLib';

const POLL_SECONDS = 30;

// Runs still going that have dropped off the newest page are looked up one
// by one, at most this many per look (EXT-04).
const LOOKUPS_PER_LOOK = 10;

// How a run ended, from Hermes's cron scheduler.
const QUIET_ENDS = new Set(['cron_suppressed']); // its monitor saw nothing new
const FAILED_ENDS = new Set(['cron_incomplete_no_output']);

function outcomeOf(row) {
    return QUIET_ENDS.has(row.end_reason) ? 'quiet'
        : FAILED_ENDS.has(row.end_reason) ? 'failed' : 'done';
}

export class CronWatch {
    /**
     * @param {object} engine - engine.js Engine
     * @param {object} hooks - onStarted(row), onFinished(row, outcome) with
     *   outcome 'done', 'failed' or 'quiet' (nothing to tell)
     */
    constructor(engine, hooks) {
        this._engine = engine;
        this._hooks = hooks;
        this._known = null; // session id -> ended? (null until the first look)
        this._busy = false;
        this._look();
        this._timer = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, POLL_SECONDS, () => {
            this._look();
            return GLib.SOURCE_CONTINUE;
        });
    }

    destroy() {
        if (this._timer)
            GLib.source_remove(this._timer);
        this._timer = 0;
        this._hooks = null;
    }

    async _look() {
        if (this._busy || !this._hooks)
            return;
        this._busy = true;
        try {
            const rows = await this._engine.cronSessions();
            const first = this._known === null;
            const known = new Map();
            for (const row of rows) {
                if (!row?.id)
                    continue;
                const ended = Boolean(row.ended_at);
                const was = this._known?.get(row.id);
                known.set(row.id, ended);
                if (!this._hooks)
                    break;
                // Runs that were over before the shell started are old news.
                if (ended && (was === true || (first && was === undefined)))
                    continue;
                if (!ended) {
                    if (was === undefined)
                        this._hooks.onStarted(row);
                } else {
                    this._hooks.onFinished(row, outcomeOf(row));
                }
            }
            if (!first)
                await this._lookUpMissing(known);
            this._known = known;
        } catch {
            // Will's engine is off or not set up: try again next time.
        } finally {
            this._busy = false;
        }
    }

    // A run seen going last time can drop off the newest page while it is
    // still going (more than 20 newer runs). It is not forgotten: it stays
    // in `known` as not ended and is looked up on its own, or its white dot
    // would stay for ever (EXT-04).
    async _lookUpMissing(known) {
        const missing = [...this._known]
            .filter(([id, ended]) => !ended && !known.has(id))
            .map(([id]) => id);
        const now = missing.slice(0, LOOKUPS_PER_LOOK);
        // The rest wait for the next look. They go into `known` ahead of the
        // ones looked up now (a Map keeps that order), so the next look takes
        // them before those, and every one gets its turn.
        for (const id of missing.slice(LOOKUPS_PER_LOOK))
            known.set(id, false);
        for (const id of now) {
            if (!this._hooks)
                return;
            let row;
            try {
                // eslint-disable-next-line no-await-in-loop
                row = await this._engine.session(id);
            } catch {
                known.set(id, false); // try again next time
                continue;
            }
            if (!this._hooks)
                return;
            if (row === null) {
                // Will's engine no longer has it: just drop its dot.
                this._hooks.onFinished({id}, 'quiet');
            } else if (row.ended_at) {
                known.set(id, true);
                this._hooks.onFinished(row, outcomeOf(row));
            } else {
                known.set(id, false);
            }
        }
    }
}
