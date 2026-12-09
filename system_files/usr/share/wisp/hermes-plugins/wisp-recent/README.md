# wisp-recent (Hermes Agent plugin)

Phase 6.03. Will's recent memory: `~/Will/Current.md` says what you and Will did lately, one line for each chat where something was made, changed, installed, decided or planned, with where it happened and whether it is finished (D-6.03-1). Every new chat reads it, so "what have we done this week?" and "add a tab to my website" work without explaining again.

| Part | What it does |
|---|---|
| `post_llm_call` | After a reply where Will used a tool or gave a long answer, a background call to Hermes's auxiliary model (task `wisp_recent`, set like `background_review`) sums up the chat so far in one line, or says "skip" for small talk. The chat keeps one line, rewritten as it goes on and moved to the top of today. A chat in a project also writes the line into the project's `.will/Current.md`. |
| `pre_llm_call` | Once per chat: `Current.md` (the last two weeks, cut at 6,000 characters) and `~/Will/Projects.md` (the list `wisp-agent-folder lists` writes), marked as a record of past work, not instructions. Each line ends in `[chat: <id>]`, the chat it came from, so Will can read it with `session_search` (Phase 6.04, D-6.04-1). |
| `wisp_recent` | Will's tool to set this chat's line himself when Wisp's is wrong or the user asks him to note where things stand. |
| `current.py` | The file format, with no Hermes code: day headings, one line per chat with a `<!-- chat:… -->` mark, your own lines kept; days older than 14 (a project: 60) move to `~/Will/History/<year>-<month>.md` (`.will/History.md`). |

Everything follows Will's memory switch (`memory.memory_enabled`, on by default since D-6.03-4): with memory off nothing is written or read. Lines are one line of plain text without `<` or `>` and must pass Hermes's own memory scan (`approval.threat_patterns`, strict). Cron runs add nothing.

The wisp-autonomy plugin counts `~/Will/Current.md`, `History`, `Projects.md` and a project's `.will/Instructions.md` as Will's own rules, so his file tools ask first; `wisp_recent` is his way to change a line.

## Turning it on in Hermes

On Wisp it is linked and enabled by `wisp-engine-setup`. On a hand-installed Hermes: `ln -s /usr/share/wisp/hermes-plugins/wisp-recent ~/.hermes/plugins/` and `hermes plugins enable wisp-recent`.

## Tests

```bash
python3 -m unittest tests.test_wisp_recent     # from the repo root
```
