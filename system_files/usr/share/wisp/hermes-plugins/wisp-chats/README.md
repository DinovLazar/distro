# wisp-chats (Hermes Agent plugin)

Phase 6.04. Will reads every old chat (D-6.04-1): from the Wisp app and the Super bar, phone chats, scheduled jobs and the terminal, any time back.

Hermes's own `session_search` already searches past chats and reads one whole by its id. Without search words, though, it shows only the ten newest chats, with no way to page back, and it knows nothing of Wisp's projects. This plugin adds the missing list.

| Part | What it does |
|---|---|
| `wisp_chats` | Lists the user's chats, newest (or oldest) first, 20 a page (`offset`, `limit` up to 50). Filters: `project` (a name, or `this` for the chat's own project, from `~/.config/wisp/projects.json`), `source` (`wisp`, `phone`, `scheduled`, `terminal`), `after` and `before` (a date like `2026-11-01` or a span back like `7d`, `2w`, `3m`), `words` (in the title or first message). Each chat has its `session_id`, Hermes's link (`@session:<profile>/<id>`), title, start, last activity, where it came from, project and message count. |

Reading a chat stays Hermes's `session_search` with its `session_id`. The tool only reads: it opens Hermes's store read-only, as `session_search` does, and leaves out the chats Hermes hides (kanban workers, sub-agents, integrations). It works in phone chats too, where only people on the allow list talk to Will (D-4.04-8), and doesn't depend on the Memory switch (D-4.05-2). wisp-autonomy counts it as read-only.

Two other plugins point Will at old chats: `wisp-recent` ends each Current.md line Will reads with `[chat: <id>]`, and `wisp-projects` does the same for a project's `.will/Current.md` and tells a project chat how many other chats the project has. The Wisp app shows Will's `@session:…` links as a button with the chat's name that opens it.

## Turning it on in Hermes

On Wisp it is linked and enabled by `wisp-engine-setup`, like every plugin in `/usr/share/wisp/hermes-plugins`. On a hand-installed Hermes: `ln -s /usr/share/wisp/hermes-plugins/wisp-chats ~/.hermes/plugins/` and `hermes plugins enable wisp-chats`.

## Tests

```bash
python3 -m unittest tests.test_wisp_chats     # from the repo root
```

The image build's Hermes contract check, `build_files/hermes-contract.py` (k), runs the tool against Hermes's real store.
