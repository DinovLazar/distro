# wisp-self-building (Hermes Agent plugin)

Phase 4.06. Self-building lets Will improve Wisp and himself (D-4.06-1). It is **off by default** (D-0.00-6) and switched on and off on the Self-building page of the Wisp app.

| | Off (default) | On |
|---|---|---|
| **Wisp** | Will doesn't build anything new for Wisp (applying refuses). | Will drafts add-ons and fixes in his workshop and asks before each change goes live. |
| **Himself** | Will saves or changes a skill only when you ask. | Will saves what he works out as skills after long tasks, polishes them, and tidies old ones (Hermes's learning loop). |

Switching off only stops Will building and learning on his own. What he already built keeps working, and the Self-building page can still undo any of it (D-4.06-2).

## How it works

- **The switch** is `~/.config/wisp/self-building.json` (`{"on": true}`); a missing file is off. The Wisp app writes it through `wisp-workshop on|off`, and sets Hermes's learning loop at the same time (`skills.creation_nudge_interval` 10 or 0, `curator.enabled`).
- **The workshop** is `~/.local/share/wisp/workshop`, a git repository where Will drafts. Its layout is in `/usr/libexec/wisp/wisp-workshop`: desktop add-ons, apps, commands, background jobs, things that start at log-in, tools for Will (Hermes plugins) and desktop settings. Nothing in it is live until a change is applied.
- **Tools**: `wisp_build_apply(title, why)` commits the draft and makes it live (refused while off), `wisp_build_undo(id)` takes a change back, `wisp_build_list()` lists them. `wisp-workshop` does the work. They are always registered: a `check_fn` would not follow the switch, because a running Hermes keeps its tool list until its config file changes. Hermes lists plugin tools behind its `tool_search` bridge, so they cost little.
- **Asking first**: the wisp-autonomy plugin gives `wisp_build_apply` and `wisp_build_undo` the always-ask category `build` (while self-building is on; while off the tool refuses without asking), so the allow/deny popup shows the title, why and every file the change adds or changes, with only Deny and Allow once. Running `wisp-workshop apply` from a terminal, or writing into the live copy (`~/.local/share/wisp/workshop-live`) or its record (`~/.local/state/wisp`), counts as changing Will's own rules and asks too. Drafting inside the workshop is free while self-building is on (like a free folder) and asks like any other folder while it is off.
- **Telling Will**: once per chat, and again when the switch changes, `pre_llm_call` adds a short note saying whether self-building is on and how the workshop works. When off it also tells Will to make or change skills only when asked (Hermes's own prompt otherwise invites him to save workflows).
- **What Will can't do**: replace Wisp's own parts. The image (`/usr`) is read-only, and the workshop refuses an add-on with the same id as one of Wisp's.

## Turning it on in Hermes

On Wisp it is linked and enabled by `wisp-engine-setup`. On a hand-installed Hermes: `ln -s /usr/share/wisp/hermes-plugins/wisp-self-building ~/.hermes/plugins/` and `hermes plugins enable wisp-self-building`.

## Tests

```bash
python3 -m unittest discover -s tests     # from the repo root
```
