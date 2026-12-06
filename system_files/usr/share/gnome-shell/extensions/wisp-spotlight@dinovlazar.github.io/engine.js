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
        this.kind = kind; // 'not-set-up' | 'offline' | 'failed'
    }
}

export class Engine {
    constructor() {
        // Every running chat keeps one event stream open, and libsoup allows
        // only 2 connections per host by default: a third chat would wait
        // for one of the first two to finish. Allow plenty.
        this._session = new Soup.Session({
            timeout: 0,
            idle_timeout: 30,
            max_conns: 128,
            max_conns_per_host: 64,
        });
        this._cancellable = new Gio.Cancellable();
        this._keyWarned = false; // the missing approval key is logged once
    }

    destroy() {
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

    /**
     * Start a chat with Will.
     *
     * @param {string} prompt - what the user typed
     * @param {string} sessionId - the chat's id; Hermes keeps the chat under
     *   it, so the Wisp app can open it later (linked chats, Phase 3.02)
     * @param {object} handlers - onDelta(text), onTool(name), onApproval(event),
     *   onApprovalResolved(requestId), onDone(output), onError(EngineError)
     * @returns {Promise<string>} the run id
     */
    async startChat(prompt, sessionId, handlers = {}) {
        const {base, key} = this._config();
        const msg = this._message('POST', `${base}/v1/runs`, key,
            {input: prompt, session_id: sessionId});

        let bytes;
        try {
            bytes = await this._session.send_and_read_async(
                msg, GLib.PRIORITY_DEFAULT, this._cancellable);
        } catch (e) {
            throw new EngineError('offline', `Will's engine is not running (${e.message}).`);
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
     * @param {object} handlers - as for startChat
     */
    follow(runId, handlers = {}) {
        let config;
        try {
            config = this._config();
        } catch (e) {
            handlers.onError?.(e);
            return;
        }
        this._follow(config.base, config.key, runId, handlers).catch(e => {
            if (!e.matches?.(Gio.IOErrorEnum, Gio.IOErrorEnum.CANCELLED))
                handlers.onError?.(new EngineError('failed', e.message));
        });
    }

    /**
     * Stop a run, as the Wisp app's stop button does (the Stop button of
     * "Will is using your computer", Phase 2.06).
     *
     * @param {string} runId - the run to stop
     */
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
            bytes = await this._session.send_and_read_async(
                msg, GLib.PRIORITY_DEFAULT, this._cancellable);
        } catch (e) {
            throw new EngineError('offline', `Will's engine is not running (${e.message}).`);
        }
        const status = msg.get_status();
        if (status === Soup.Status.OK)
            return true;
        if (status === 404 || status === 409)
            return false; // nothing pending any more
        // The engine did not accept the approval key: nothing was answered.
        if (status === 403)
            // The popup lets go of the question after a failed answer (SEC-05);
            // the chat in the Wisp app still holds it.
            throw new EngineError('failed', 'Wisp couldn’t confirm this answer. Open the chat in the Wisp app to answer again.');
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
            bytes = await this._session.send_and_read_async(
                msg, GLib.PRIORITY_DEFAULT, this._cancellable);
        } catch (e) {
            throw new EngineError('offline', `Will's engine is not running (${e.message}).`);
        }
        if (msg.get_status() !== Soup.Status.OK)
            throw new EngineError('failed', `Will's engine answered ${msg.get_status()}.`);
        const page = JSON.parse(new TextDecoder().decode(bytes.get_data()));
        return Array.isArray(page?.data) ? page.data : [];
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
        const bytes = await this._session.send_and_read_async(
            msg, GLib.PRIORITY_DEFAULT, this._cancellable);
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

    async _follow(base, key, runId, handlers) {
        const msg = this._message('GET', `${base}/v1/runs/${runId}/events`, key);
        msg.request_headers.append('Accept', 'text/event-stream');
        const stream = await this._session.send_async(
            msg, GLib.PRIORITY_DEFAULT, this._cancellable);
        const lines = new Gio.DataInputStream({base_stream: stream});
        const decoder = new TextDecoder();

        for (;;) {
            // eslint-disable-next-line no-await-in-loop
            const [line] = await lines.read_line_async(GLib.PRIORITY_DEFAULT, this._cancellable);
            if (line === null)
                break;
            const text = decoder.decode(line);
            if (!text.startsWith('data:'))
                continue; // ids, keep-alive comments, blank lines
            let event;
            try {
                event = JSON.parse(text.slice(5).trim());
            } catch {
                continue;
            }
            switch (event.event) {
            case 'message.delta':
                handlers.onDelta?.(event.delta ?? '');
                break;
            case 'tool.started':
                handlers.onTool?.(event.tool ?? '');
                break;
            case 'approval.request':
                // Will waits for a yes: the allow/deny popup (Phase 2.05).
                handlers.onApproval?.(event);
                break;
            case 'approval.responded':
            case 'approval.resolved':
            case 'approval.settled':
                // Answered, here or somewhere else (another Wisp window).
                handlers.onApprovalResolved?.(event.request_id ?? event.prompt_id ?? null);
                break;
            case 'run.completed':
                handlers.onDone?.(event.output ?? '');
                lines.close(null);
                return;
            case 'run.failed':
            case 'run.interrupted':
            case 'run.cancelled':
                handlers.onError?.(new EngineError('failed', event.error ?? event.event));
                lines.close(null);
                return;
            }
        }
    }
}
