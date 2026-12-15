# Wisp audit remediation
Why: resolve the approved December audit and Will windows refusing to close.
Model: GPT-6 in Codex; no VM or desktop launch.
Skills: writing-phase-prompts, writing-completion-reports, syncing-project-state.
Context: CLAUDE.md, _project-state/current-state.md, December 15 chat audit at b458a409.
Scope: chat navigation/retry/completion/streaming/closing, widget actions, Store identity/update/error/concurrency/cache/version handling, automation announcement races, audit test isolation and performance. Preserve user files and running engine jobs when windows close.
Tasks: reproduce close failure, implement fixes with regression coverage, validate both frontends and Python suite, compile Rust where available, document remaining native runtime checks.
Done: no known code defect remains in approved fixes; checks pass or exact environment blockers recorded; report and state filed. No GUI/VM opened. Existing architectural limitations must not be misrepresented as solved.
