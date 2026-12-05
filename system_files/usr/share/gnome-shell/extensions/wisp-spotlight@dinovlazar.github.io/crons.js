// Scheduled jobs (Phase 4.03). Will runs cron jobs on its own, and Hermes
// keeps each run as a chat (source "cron"). This watches for them: a run
// gets a dot like any other chat, white while Will works on it, and when it
// finishes the dot goes green and a notification says so; clicking the
// notification opens the chat in the Wisp app (D-4.03-2).
//
// Hermes has no event stream for cron runs, so this asks every 30 seconds.

import GLib from 'gi://GLib';

const POLL_SECONDS = 30;

// How a run ended, from Hermes's cron scheduler.
const QUIET_ENDS = new Set(['cron_suppressed']); // its monitor saw nothing new
const FAILED_ENDS = new Set(['cron_incomplete_no_output']);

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
                    const outcome = QUIET_ENDS.has(row.end_reason) ? 'quiet'
                        : FAILED_ENDS.has(row.end_reason) ? 'failed' : 'done';
                    this._hooks.onFinished(row, outcome);
                }
            }
            this._known = known;
        } catch {
            // Will's engine is off or not set up: try again next time.
        } finally {
            this._busy = false;
        }
    }
}
