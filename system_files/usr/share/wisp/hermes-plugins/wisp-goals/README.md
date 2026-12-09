# wisp-goals (Hermes Agent plugin)

Goals and loops in Wisp's own chats (D-3.01-9). Hermes Agent's `/goal` and `/loop` work in its terminal chat and phone chats, but not in chats from its API server, which is how the Wisp app and the Super bar talk to Will. This plugin drives them there, with Hermes's own `GoalManager` and `LoopManager` (state in Hermes's chat database).

- **Goals**: Will calls `wisp_goal` (`set` with what done looks like) when you ask him to keep going until something is done. After each of his answers in that chat, `post_llm_call` waits for the run to end, asks Hermes's goal judge (the auxiliary model), and if the goal isn't met starts the next run with Hermes's continuation prompt. It stops when the judge says done or blocked, after `goals.max_turns` (20), when you stop Will (the goal pauses), or when you write yourself (your message goes first).
- **Loops**: Will calls `wisp_loop` (`start`, a task, `every` 30s / 10m / 2h or empty to pace himself, `times`, `until`). A thread in Will's engine (`hermes gateway` with the API server on, never `hermes chat` or `hermes serve`) checks every 15 s and starts each due run in the chat; the answer goes to Hermes's `complete_tick`, which stops the loop on LOOP_COMPLETE, the `until` condition, the count, or `loops.max_ticks` (100). A loop waits while Will is answering in that chat or a goal is running there. Its route is `{"wisp": "api_server"}`, which Hermes's own loop watcher skips.
- **Seeing them**: each run the plugin starts is added to `/run/user/<uid>/wisp/auto-runs.json` (newest 30), which the Wisp extension watches (`autoruns.js`) to give it a dot; the Wisp app follows it when the chat is open, and shows the goal or loop above the message box with Pause and Stop (`/usr/libexec/wisp/wisp-goals`).
- **Safety**: every step Will takes still goes through wisp-autonomy. Setting a goal asks on Careful only; starting a loop asks like a cron job.
- **Phone chats**: the tools answer that you can type `/goal` or `/loop` there; Hermes drives those itself.

Tests: `tests/test_wisp_goals.py`.
