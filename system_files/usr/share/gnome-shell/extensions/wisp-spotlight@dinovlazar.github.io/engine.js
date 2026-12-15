// Talks to Will's engine (Hermes Agent's local API server, D-2.01-2).
// Phase 2.02 prototype: start a run, follow its event stream, report back.
// Phase 2.05: pass approval requests up and send the user's answer back.
// Phase 3.02: follow runs the Wisp app started, so they get dots too.
// Phase 4.03: list the chats of scheduled jobs, for their dots.
//
// The engine listens on 127.0.0.1 (default port 8642) and needs a bearer key.
// For now both are read from ~/.hermes/.env (API_SERVER_KEY, API_SERVER_PORT).
// Answers to Will's questions also carry a second secret, the approval key
// in /run/user/<uid>/wisp/approval.key, which Will's own tools may not read
// without asking (D-2.05-5, SEC-05).

import GLib from 'gi://GLib';
import Gio from 'gi://Gio';
import Soup from 'gi://Soup?version=3.0';

Gio._promisify(Soup.Session.prototype, 'send_async');
Gio._promisify(Soup.Session.prototype, 'send_and_read_async');
Gio._promisify(Gio.DataInputStream.prototype, 'read_line_async');

const DEFAULT_PORT = 8642;

// How long Will's engine gets to answer one request, or to start sending an
// event stream (EXT-04). Reading a stream has no limit: a run can take hours.
const REQUEST_TIMEOUT_S = 15;

// When a run's event stream breaks before the run ended, it is opened again
// after these waits, up to 3 times in a row (EXT-04).
const RECONNECT_WAITS_S = [1, 2, 4];

// A stream that stayed open this long was working, even with no news.
const WORKED_S = 60;

/**
 * A file in Wisp's runtime folder, /run/user/<uid>/wisp. The uid comes from
 * the shell's own credentials, not $XDG_RUNTIME_DIR, so nothing in the
 * environment can point it elsewhere.
 *
 * @param {string} name - the file's name
 * @returns {string} its path
 */
export function runtimePath(name) {
    const uid = new Gio.Credentials().get_unix_user();
    return GLib.build_filenamev(['/run/user', `${uid}`, 'wisp', name]);
}

function readEnvFile() {
    const path = GLib.build_filenamev([GLib.get_home_dir(), '.hermes', '.env']);
    const env = {};
    try {
        const [, bytes] = GLib.file_get_contents(path);
        const text = new TextDecoder().decode(bytes);
        for (const raw of text.split('\n')) {
            const line = raw.trim();
            if (!line || line.startsWith('#') || !line.includes('='))
                continue;
            const i = line.indexOf('=');
            let value = line.slice(i + 1).trim();
            if ((value.startsWith('"') && value.endsWith('"')) ||
                (value.startsWith("'") && value.endsWith("'")))
                value = value.slice(1, -1);
            env[line.slice(0, i).trim()] = value;
        }
    } catch {
        // No engine settings yet.
    }
    return env;
}

export class EngineError extends Error {
    constructor(kind, message) {
        super(message);
        this.kind = kind; // 'not-set-up' | 'offline' | 'failed' | 'refused'
    }
}

function isCancelled(e) {
    return e?.matches?.(Gio.IOErrorEnum, Gio.IOErrorEnum.CANCELLED) ?? false;
}

// What a failed request means for the caller. A timeout is already an
// EngineError. A cancel (the extension is being turned off) passes through
// as it is, so the caller can tell it apart and stay quiet (EXT-23).
function sendError(e) {
    if (e instanceof EngineError || isCancelled(e))
        return e;
    return new EngineError('offline', `Will's engine is not running (${e.message}).`);
}

// Let go of an event stream without waiting for its end. A plain close()
// would read the rest of the body first and block the shell while it does.
function abandon(stream) {
    stream.close_async(GLib.PRIORITY_DEFAULT, null, (s, res) => {
        try {
            s.close_finish(res);
        } catch {
            // Broken already: nothing left to tidy.
        }
    });
}

export class Engine {
    constructor() {
        // Every running chat keeps one event stream open, and libsoup allows
        // only 2 connections per host by default: a third chat would wait
        // for one of the first two to finish. Allow plenty. No timeout for
        // the session, since event streams are long: each request gets its
        // own limit instead (see _send).
        this._session = new Soup.Session({
            timeout: 0,
            idle_timeout: 30,
            max_conns: 128,
            max_conns_per_host: 64,
        });
        this._cancellable = new Gio.Cancellable();
        // Request time limits and reconnect waits, removed in destroy().
        this._sources = new Set();
        this._keyWarned = false; // the missing approval key is logged once
    }

    destroy() {
        for (const id of this._sources)
            GLib.source_remove(id);
        this._sources.clear();
        this._cancellable.cancel();
        this._session.abort();
    }

    _config() {
        const env = readEnvFile();
        const key = env.API_SERVER_KEY;
        if (!key || env.API_SERVER_ENABLED?.toLowerCase() !== 'true')
            throw new EngineError('not-set-up', 'Will is not set up yet.');
        const port = Number(env.API_SERVER_PORT) || DEFAULT_PORT;
        return {base: `http://127.0.0.1:${port}`, key};
    }

    // The approval key, read fresh for every answer: wisp-engine-setup makes
    // a new one at every engine start. Never logged. Empty when it can't be
    // read; the engine then refuses the answer, which is the safe way round.
    _approvalKey() {
        let problem;
        try {
            const [, bytes] = GLib.file_get_contents(runtimePath('approval.key'));
            const key = new TextDecoder().decode(bytes).trim();
            if (key) {
                this._keyWarned = false;
                return key;
            }
            problem = 'the file is empty';
        } catch (e) {
            problem = e.message;
        }
        if (!this._keyWarned) {
            this._keyWarned = true;
            console.warn(`Wisp: no approval key, so Will's engine will refuse answers (${problem})`);
        }
        return '';
    }

    _message(method, url, key, body = null) {
        const msg = Soup.Message.new(method, url);
        msg.request_headers.append('Authorization', `Bearer ${key}`);
        if (body !== null) {
            const bytes = new GLib.Bytes(new TextEncoder().encode(JSON.stringify(body)));
            msg.set_request_body_from_bytes('application/json', bytes);
        }
        return msg;
    }

    _timeout(seconds, callback) {
        const id = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, seconds, () => {
            this._sources.delete(id);
            callback();
            return GLib.SOURCE_REMOVE;
        });
        this._sources.add(id);
        return id;
    }

    _clearTimeout(id) {
        // destroy() may have removed it already.
        if (this._sources.delete(id))
            GLib.source_remove(id);
    }

    // A pause before opening a broken event stream again. After destroy()
    // its timer is gone and it never resolves, so the retries stop there.
    _wait(seconds) {
        return new Promise(resolve => this._timeout(seconds, resolve));
    }

    /**
     * Send one request. Will's engine gets REQUEST_TIMEOUT_S to answer it
     * or, for an event stream, to send the headers; a hung engine used to
     * leave a dot white for ever (EXT-04). Turning the extension off still
     * cancels it at once.
     *
     * @param {Soup.Message} msg - the request
     * @param {object} [options]
     * @param {boolean} [options.stream] - true for an event stream: resolve
     *   with the open body stream instead of the whole body
     * @returns {Promise<GLib.Bytes|Gio.InputStream>} the body
     */
    async _send(msg, {stream = false} = {}) {
        const cancellable = new Gio.Cancellable();
        let late = false;
        const timer = this._timeout(REQUEST_TIMEOUT_S, () => {
            late = true;
            cancellable.cancel();
        });
        const cancelId = this._cancellable.connect(() => cancellable.cancel());
        try {
            if (stream)
                return await this._session.send_async(msg, GLib.PRIORITY_DEFAULT, cancellable);
            return await this._session.send_and_read_async(msg, GLib.PRIORITY_DEFAULT, cancellable);
        } catch (e) {
            if (late)
                throw new EngineError('offline', "Will's engine didn't answer in time.");
            throw e;
        } finally {
            this._clearTimeout(timer);
            this._cancellable.disconnect(cancelId);
        }
    }

    /**
     * Start a chat with Will.
     *
     * @param {string} prompt - what the user typed
     * @param {string} sessionId - the chat's id; Hermes keeps the chat under
     *   it, so the Wisp app can open it later (linked chats, Phase 3.02)
     * @param {object} handlers - as for follow()
     * @returns {Promise<string>} the run id
     */
    async startChat(prompt, sessionId, handlers = {}) {
        const {base, key} = this._config();
        const msg = this._message('POST', `${base}/v1/runs`, key,
            {input: prompt, session_id: sessionId});

        let bytes;
        try {
            bytes = await this._send(msg);
        } catch (e) {
            throw sendError(e);
        }
        if (msg.get_status() !== Soup.Status.OK && msg.get_status() !== 202)
            throw new EngineError('failed', `Will's engine answered ${msg.get_status()}.`);

        const reply = JSON.parse(new TextDecoder().decode(bytes.get_data()));
        const runId = reply.run_id;
        this.follow(runId, handlers);
        return runId;
    }

    /**
     * Follow a run that is already going, for example one the Wisp app
     * started (Phase 3.02). The engine replays its events from the start,
     * so nothing is missed.
     *
     * @param {string} runId - the run to follow
     * @param {object} handlers - onDelta(text), onTool(name),
     *   onApproval(event), onApprovalResolved(requestId), onDone(output),
     *   onError(EngineError), and the optional onRestart(): the event stream
     *   broke, was opened again, and the reply has to be built again: the
     *   engine replays the run's text from the start, or no longer has all
     *   of it, so drop what onDelta gave so far (EXT-04). After a break the
     *   engine normally carries on from the last event seen, and then it
     *   isn't called.
     */
    follow(runId, handlers = {}) {
        try {
            this._config();
        } catch (e) {
            handlers.onError?.(e);
            return;
        }
        this._follow(runId, handlers).catch(e => {
            if (!isCancelled(e))
                handlers.onError?.(e instanceof EngineError ? e : new EngineError('failed', e.message));
        });
    }

    /**
     * Stop a run, as the Wisp app's stop button does (the Stop button of
     * "Will is using your computer", Phase 2.06).
     *
     * @param {string} runId - the run to stop
     */
    async waitStopped(runId) {
        for (let i = 0; i < 15; i++) {
            const {base, key} = this._config();
            const msg = this._message('GET', `${base}/v1/runs/${encodeURIComponent(runId)}`, key);
            const bytes = await this._send(msg);
            if (msg.get_status() === 404) return;
            if (msg.get_status() !== 200) throw new EngineError('failed', 'Could not confirm Will stopped.');
            const run = JSON.parse(new TextDecoder().decode(bytes.get_data()));
            if (['completed', 'failed', 'cancelled', 'interrupted'].includes(run.status)) return;
            await this._wait(1);
        }
        throw new EngineError('failed', 'Will has not stopped yet. Try again.');
    }

    async stop(runId) {
        const {base, key} = this._config();
        const msg = this._message('POST', `${base}/v1/runs/${runId}/stop`, key, {});
        await this._session.send_and_read_async(msg, GLib.PRIORITY_DEFAULT, this._cancellable);
        return msg.get_status() === Soup.Status.OK;
    }

    /**
     * Answer an approval request.
     *
     * @param {object} request - from approvals.js: runId, requestId, generation
     * @param {string} choice - 'once' | 'always' | 'deny'
     * @returns {Promise<boolean>} true if the engine took the answer, false if
     *   the request had already gone (timed out, or answered elsewhere)
     * @throws {EngineError} also when the engine refused the approval key
     *   (403): nothing was answered
     */
    async answer(request, choice) {
        const {base, key} = this._config();
        // Newer Hermes runs want exactly these three fields; older ones take
        // the choice and, optionally, which request it answers.
        let body = {choice};
        if (request.generation !== null && request.requestId)
            body = {request_id: request.requestId, execution_generation: request.generation, choice};
        else if (request.requestId)
            body.request_id = request.requestId;
        const msg = this._message('POST', `${base}/v1/runs/${request.runId}/approval`, key, body);
        const approvalKey = this._approvalKey();
        if (approvalKey)
            msg.request_headers.append('X-Wisp-Approval', approvalKey);
        let bytes;
        try {
            bytes = await this._send(msg);
        } catch (e) {
            throw sendError(e);
        }
        const status = msg.get_status();
        if (status === Soup.Status.OK)
            return true;
        if (status === 404 || status === 409)
            return false; // nothing pending any more
        // The engine did not accept the approval key: nothing was answered.
        // The popup keeps the question and shows this line (EXT-08), so it can
        // be answered again; the key is read afresh each time (SEC-05).
        if (status === 403)
            throw new EngineError('refused', 'Wisp couldn’t confirm this answer. Try again.');
        const text = new TextDecoder().decode(bytes?.get_data() ?? new Uint8Array());
        throw new EngineError('failed', `Will's engine answered ${status}. ${text.slice(0, 200)}`);
    }

    /**
     * The newest chats of scheduled jobs (Phase 4.03): Hermes keeps each
     * run of a cron job as a chat with source "cron".
     *
     * @returns {Promise<object[]>} session rows: id, title, ended_at,
     *   end_reason, preview
     */
    async cronSessions() {
        const {base, key} = this._config();
        const msg = this._message('GET', `${base}/api/sessions?source=cron&limit=20`, key);
        let bytes;
        try {
            bytes = await this._send(msg);
        } catch (e) {
            throw sendError(e);
        }
        if (msg.get_status() !== Soup.Status.OK)
            throw new EngineError('failed', `Will's engine answered ${msg.get_status()}.`);
        const page = JSON.parse(new TextDecoder().decode(bytes.get_data()));
        return Array.isArray(page?.data) ? page.data : [];
    }

    /**
     * One chat, looked up by its id: for a scheduled job's run that has
     * dropped off cronSessions()'s page while it was still going (EXT-04).
     *
     * @param {string} sessionId - the chat
     * @returns {Promise<object|null>} the session row (id, title, ended_at,
     *   end_reason, ...), or null if the engine no longer has the chat
     */
    async session(sessionId) {
        const {base, key} = this._config();
        const msg = this._message('GET',
            `${base}/api/sessions/${encodeURIComponent(sessionId)}`, key);
        let bytes;
        try {
            bytes = await this._send(msg);
        } catch (e) {
            throw sendError(e);
        }
        const status = msg.get_status();
        if (status === 404)
            return null;
        if (status !== Soup.Status.OK)
            throw new EngineError('failed', `Will's engine answered ${status}.`);
        // {object: 'hermes.session', session: {id, title, ended_at, ...}}
        const session = JSON.parse(new TextDecoder().decode(bytes.get_data()))?.session;
        if (!session?.id)
            throw new EngineError('failed', "Will's engine sent a chat without an id.");
        return session;
    }

    /**
     * Change a chat in Will's engine, as the Wisp app's chat menu does
     * (rename, pin, delete), for the widget's right-click actions.
     *
     * @param {string} sessionId - the chat
     * @param {string} method - 'PATCH' (with `body`) or 'DELETE'
     * @param {object|null} body - e.g. {title} or {pinned}
     * @returns {Promise<void>}
     */
    async changeSession(sessionId, method, body = null) {
        const {base, key} = this._config();
        const msg = this._message(method,
            `${base}/api/sessions/${encodeURIComponent(sessionId)}`, key, body);
        let bytes;
        try {
            bytes = await this._send(msg);
        } catch (e) {
            throw sendError(e);
        }
        const status = msg.get_status();
        // A chat that is already gone is deleted, not a problem.
        if ((status >= 200 && status < 300) || (status === 404 && method === 'DELETE'))
            return;
        const text = new TextDecoder().decode(bytes?.get_data() ?? new Uint8Array());
        let detail = '';
        try {
            detail = JSON.parse(text)?.error?.message ?? '';
        } catch {}
        throw new EngineError('failed', detail || `Will's engine answered ${status}.`);
    }

    /**
     * The last thing Will said in a chat, for a notification.
     *
     * @param {string} sessionId - the chat
     * @returns {Promise<string>} the text, or '' if there is none
     */
    async lastAnswer(sessionId) {
        const {base, key} = this._config();
        const msg = this._message('GET',
            `${base}/api/sessions/${encodeURIComponent(sessionId)}/messages?inline_images=false`, key);
        let bytes;
        try {
            bytes = await this._send(msg);
        } catch (e) {
            throw sendError(e);
        }
        if (msg.get_status() !== Soup.Status.OK)
            return '';
        const list = JSON.parse(new TextDecoder().decode(bytes.get_data()))?.data ?? [];
        const last = list.findLast(m => m.role === 'assistant' && m.content);
        if (!last)
            return '';
        if (typeof last.content === 'string')
            return last.content;
        return (Array.isArray(last.content) ? last.content : [])
            .filter(p => p.type === 'text' || p.type === 'output_text')
            .map(p => p.text ?? '')
            .join('\n');
    }

    // Follow a run's events until it ends. If the stream breaks first (Will's
    // engine restarting, a dropped connection), open it again: up to 3 times
    // in a row, after 1, 2 and 4 s, then report the engine offline. Before,
    // a broken stream ended quietly and the dot stayed white for ever (EXT-04).
    async _follow(runId, handlers) {
        // The newest event seen (Hermes numbers them), and whether the last
        // connection brought any new one.
        const run = {seen: -1, news: false};
        let tries = 0;
        for (;;) {
            run.news = false;
            const opened = GLib.get_monotonic_time();
            try {
                const {base, key} = this._config();
                // eslint-disable-next-line no-await-in-loop
                if (await this._stream(base, key, runId, handlers, run))
                    return;
            } catch (e) {
                // Only a broken connection (an I/O error) is worth another
                // try. A wrong status (a 404 means the run is gone), a
                // timeout, no setup or the extension turning off is final.
                if (!(e instanceof GLib.Error) || isCancelled(e))
                    throw e;
            }
            if (this._cancellable.is_cancelled())
                return;
            // A connection that brought news, or stayed open a while (Hermes
            // sends a keep-alive every 10 s), was working: count afresh, so
            // a run that lasts hours, or waits long for an answer, can
            // survive more than 3 breaks.
            if (run.news || GLib.get_monotonic_time() - opened > WORKED_S * GLib.USEC_PER_SEC)
                tries = 0;
            if (tries >= RECONNECT_WAITS_S.length)
                throw new EngineError('offline', "Will's engine stopped answering.");
            // eslint-disable-next-line no-await-in-loop
            await this._wait(RECONNECT_WAITS_S[tries++]);
            if (this._cancellable.is_cancelled())
                return;
        }
    }

    // One connection to a run's event stream. Resolves true once the run has
    // ended (its last event came), false if the stream broke off first.
    async _stream(base, key, runId, handlers, run) {
        const msg = this._message('GET', `${base}/v1/runs/${runId}/events`, key);
        msg.request_headers.append('Accept', 'text/event-stream');
        // Opened again after a break: ask only for what came after the last
        // event seen, so the reply carries on where it was (EXT-04).
        const seen = run.seen;
        if (seen >= 0)
            msg.request_headers.append('Last-Event-ID', String(seen));
        const stream = await this._send(msg, {stream: true});
        const status = msg.get_status();
        if (status !== Soup.Status.OK) {
            // An error body has no events: reading it used to end quietly
            // and leave the dot white for ever (EXT-04). A run the engine
            // no longer knows mostly went with an engine restart; Hermes
            // also lets go of an old run's events while nobody listens, so
            // the chat itself may still show where Will got to.
            abandon(stream);
            if (status === 404)
                throw new EngineError('failed', "Will's engine lost this reply, likely in a restart. Open the chat, or ask again.");
            throw new EngineError(status === 401 ? 'not-set-up' : 'failed',
                `Will's engine answered ${status}.`);
        }
        const lines = new Gio.DataInputStream({base_stream: stream});
        const decoder = new TextDecoder();
        // Whether the reply was begun afresh on this connection.
        let rebuilt = seen < 0;
        const rebuild = () => {
            if (rebuilt)
                return;
            rebuilt = true;
            this._call(handlers.onRestart);
        };

        for (;;) {
            let line;
            try {
                // eslint-disable-next-line no-await-in-loop
                [line] = await lines.read_line_async(GLib.PRIORITY_DEFAULT, this._cancellable);
            } catch (e) {
                if (isCancelled(e))
                    throw e;
                abandon(stream);
                return false; // the connection broke
            }
            if (line === null) {
                abandon(stream);
                return false; // it ended without the run's last event
            }
            const text = decoder.decode(line);
            if (!text.startsWith('data:'))
                continue; // ids, keep-alive comments, blank lines
            let event;
            try {
                event = JSON.parse(text.slice(5).trim());
            } catch {
                continue;
            }
            if (event.event === 'replay.truncated') {
                // Hermes no longer has every event since the last one seen:
                // build the reply again from what it has. The run's final
                // answer brings the whole text anyway.
                rebuild();
                continue;
            }
            if (Number.isInteger(event.seq)) {
                if (event.seq <= seen) {
                    // An engine that ignores Last-Event-ID replays the run
                    // from the start. Only the text is wanted again, from
                    // the beginning; a question already answered must not
                    // pop up again.
                    if (event.event !== 'message.delta')
                        continue;
                    rebuild();
                } else {
                    run.seen = event.seq;
                    run.news = true;
                }
            } else {
                run.news = true; // an engine that doesn't number its events
            }
            if (this._handle(event, handlers)) {
                lines.close(null);
                return true;
            }
        }
    }

    // A handler's own error is not a broken stream: log it and carry on,
    // instead of opening the stream again (EXT-04).
    _call(handler, ...args) {
        try {
            handler?.(...args);
        } catch (e) {
            logError(e, 'Wisp: a run handler failed');
        }
    }

    // Pass one event on. True once the run has ended.
    _handle(event, handlers) {
        switch (event.event) {
        case 'message.delta':
            this._call(handlers.onDelta, event.delta ?? '');
            return false;
        case 'tool.started':
            this._call(handlers.onTool, event.tool ?? '');
            return false;
        case 'approval.request':
            // Will waits for a yes: the allow/deny popup (Phase 2.05).
            this._call(handlers.onApproval, event);
            return false;
        case 'approval.responded':
        case 'approval.resolved':
        case 'approval.settled':
            // Answered, here or somewhere else (another Wisp window).
            this._call(handlers.onApprovalResolved, event.request_id ?? event.prompt_id ?? null);
            return false;
        case 'run.completed':
            this._call(handlers.onDone, event.output ?? '');
            return true;
        case 'run.failed':
        case 'run.interrupted':
        case 'run.cancelled':
            this._call(handlers.onError, new EngineError('failed', event.error ?? event.event));
            return true;
        default:
            return false;
        }
    }
}
