// Talks to Will's engine (Hermes Agent's local API server, D-2.01-2).
// Phase 2.02 prototype: start a run, follow its event stream, report back.
// Phase 2.05: pass approval requests up and send the user's answer back.
// Phase 3.02: follow runs the Wisp app started, so they get dots too.
// Phase 4.03: list the chats of scheduled jobs, for their dots.
//
// The engine listens on 127.0.0.1 (default port 8642) and needs a bearer key.
// For now both are read from ~/.hermes/.env (API_SERVER_KEY, API_SERVER_PORT).

import GLib from 'gi://GLib';
import Gio from 'gi://Gio';
import Soup from 'gi://Soup?version=3.0';

Gio._promisify(Soup.Session.prototype, 'send_async');
Gio._promisify(Soup.Session.prototype, 'send_and_read_async');
Gio._promisify(Gio.DataInputStream.prototype, 'read_line_async');

const DEFAULT_PORT = 8642;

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
