// Runs Will starts on his own (D-3.01-9): the next step of a goal, or a
// loop's next run. The wisp-goals Hermes plugin starts them through the API
// server like the Wisp app does and lists each one in
// /run/user/<uid>/wisp/auto-runs.json ({"runs": [{session, run, title, at}]},
// newest last). This watches the file and gives each new run a dot, the same
// way as a run the Wisp app started (onAppStarted), so the dot follows it,
// Will's questions in it pop up and the app can follow it live.
//
// Anything running as the user could write the file. The worst it can do is
// make a dot follow a run of Will's that exists (a made-up id finds nothing),
// so the ids are only checked to be plain.

import GLib from 'gi://GLib';
import Gio from 'gi://Gio';

import {newRuns} from './autorunlist.js';
import {runtimePath} from './engine.js';

const POLL_S = 10; // also look now and then, in case a change is missed
const EVENTS = [
    Gio.FileMonitorEvent.CHANGED,
    Gio.FileMonitorEvent.CHANGES_DONE_HINT,
    Gio.FileMonitorEvent.CREATED,
];

export class AutoRunWatch {
    /**
     * @param {(session: string, run: string, title: string) => void} onRun
     */
    constructor(onRun) {
        this._onRun = onRun;
        this._seen = new Set();
        // Runs listed before the shell started are over or already followed.
        this._since = GLib.get_real_time() / 1e6 - 5;
        this._file = Gio.File.new_for_path(runtimePath('auto-runs.json'));
        this._cancellable = new Gio.Cancellable();
        this._reading = false;
        try {
            this._monitor = this._file.monitor_file(Gio.FileMonitorFlags.WATCH_MOVES, null);
            this._monitorId = this._monitor.connect('changed', (_m, _f, _o, event) => {
                if (EVENTS.includes(event) || event === Gio.FileMonitorEvent.MOVED_IN ||
                    event === Gio.FileMonitorEvent.RENAMED)
                    this._read();
            });
        } catch (e) {
            console.warn(`Wisp: can't watch Will's own runs, checking every ${POLL_S} s: ${e.message}`);
            this._monitor = null;
        }
        this._pollId = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, POLL_S, () => {
            this._read();
            return GLib.SOURCE_CONTINUE;
        });
    }

    destroy() {
        this._onRun = null;
        this._cancellable.cancel();
        if (this._monitor) {
            this._monitor.disconnect(this._monitorId);
            this._monitor.cancel();
            this._monitor = null;
        }
        if (this._pollId)
            GLib.source_remove(this._pollId);
        this._pollId = 0;
    }

    async _read() {
        if (this._reading || !this._onRun)
            return;
        this._reading = true;
        try {
            const [bytes] = await new Promise((resolve, reject) => {
                this._file.load_contents_async(this._cancellable, (f, res) => {
                    try {
                        const [, contents] = f.load_contents_finish(res);
                        resolve([contents]);
                    } catch (e) {
                        reject(e);
                    }
                });
            });
            for (const r of newRuns(new TextDecoder().decode(bytes), this._since, this._seen)) {
                this._seen.add(r.run);
                this._onRun?.(r.session, r.run, r.title);
            }
            if (this._seen.size > 200)
                this._seen = new Set([...this._seen].slice(-100));
        } catch {
            // No file yet, or caught half-written: the next change reads it.
        } finally {
            this._reading = false;
        }
    }
}
