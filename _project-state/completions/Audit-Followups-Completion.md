# Audit · Follow-ups after the A to F merges — Completion Report

**Date:** 2026-12-08
**Commit range:** f4b27e2 on branch `claude/audit-followups`, on top of f3648a9 (main, batches A to F merged, D-0.00-15), then main merged in again (Phase 6.02, PR #39); PR #43
**Outcome (one line):** Phone chat's default step 2 can no longer leave `config.yaml` unreadable or override a choice the user wrote by hand, the image build checks what Hermes's gateway really does with strangers, the Updates part of Settings works with a screen reader and the keyboard, and Wisp Store adds only skills a hub lists.

## 1. What shipped (plain language)
When the user asked Claude to merge batches A to F, the review of the merges found four things it judged older than the merges or out of their scope. The user asked for them to be fixed in one more PR. All four are fixed. Nothing new was decided. None of it has run in the VM yet, and the new YAML handling in step 2 first runs for real in the image build's Hermes check (section 8).

## 2. Definition of done

| | Follow-up | Outcome | What changed |
|---|---|---|---|
| ✅ | Step 2 (batch D's Phone chat default, D-4.04-8, SEC-15) found the key with a line match, so a quoted key, a space before the colon or `gateway: {…}` in flow style made it add the key a second time. Hermes refuses to read a `config.yaml` with a key twice: its settings fall back and every write, the Wisp app's included, is refused | Fixed | `wisp_defaults_2` calls the new `wisp-engine-migrate phone-default`, which runs in Hermes's Python and reads the file with Hermes's own `hermes_yaml.safe_load`. Present at the top level or under `gateway:` in any spelling: left byte for byte. A file Hermes can't read, or one the lines can't be added to cleanly (a flow-style top level): nothing written, the step fails and runs again at the next start. Otherwise Wisp's lines go after the old bytes, and the new file is written whole only if it reads as the old one plus `ignore`. Proof: `tests/test_wisp_engine_setup.py` (PhoneGate, now running the real step code with a small stand-in reader: two new tests for an unreadable config and no Hermes Python) and `tests/test_wisp_engine_migrate.py` (new PhoneDefault, and PhoneDefaultYaml with real ruamel, which skips where ruamel is missing) |
| ✅ | `hermes-contract.py` checked `unauthorized_dm_behavior` by finding its name in `gateway.config`, which only sees the value after another module has read it, so it would stay green if Hermes stopped reading Wisp's line | Fixed | `READERS` names `gateway.config_loader`, which reads the top-level key. A new check (h), "strangers ignored", asks Hermes's gateway what it does with a stranger on WhatsApp, Telegram, Signal, Discord and Slack with Wisp's config, and wants `ignore`. A new section (j) runs `phone-default` with Hermes's own Python on 13 sample configs and checks the bytes, the exit code, the file mode, that no temp file is left, and what the gateway then reads. The user's value in the "left alone" cases is `decline`, not Hermes's default `pair`, so a missed spelling would show |
| ✅ | Updates (batch F, with batch E's pattern): a failed look for the previous Wisp was never read out | Fixed | `UpdatesSection.svelte`: the load error is in an alert region that is there from the first render, as on the other pages (A11Y-15) |
| ✅ | Updates: after a failed restart, keyboard focus was not given back | Fixed | Later, Restart now, Cancel and Go back are `aria-disabled` while busy, not `disabled`, and ignore presses then (A11Y-14). After a failed restart the keyboard goes back to Restart now, as it already did for Go back. Busy buttons keep their colour on hover; the busy row looks dimmed |
| ✅ | Wisp Store's `install_skill` passed any identifier to `hermes skills install` (CHB-17 was closed only in the Wisp app) | Fixed | `skills.rs`: only an identifier the store's Skills Index lists from a hub, never a website source (`well-known`, `url`), a link, `..`, spaces or control characters, for "Add anyway" too. Hermes's index builder also crawls websites' skill lists, so those rows are left out of what the store shows rather than offered and then refused (the Wisp app already drops them, CHB-17). Two Rust unit tests; they run with `cargo test`, which CI doesn't run yet (the `cargo test` in CI question, batch A §8) |

Checks on the Mac, 2026-12-08, on the final tree (main's Phase 6.02 merged in): `python3 -m unittest discover -s tests` 363 tests OK, 10 skipped (the 9 PhoneDefaultYaml tests, as no Python on the Mac has ruamel, and the older PyYAML one); svelte-check 0 errors (Wisp app 358 files, Wisp Store 184); vitest 34 passed, 2 skipped; `bash -n` on `wisp-engine-setup`; `py_compile` on `wisp-engine-migrate` and `hermes-contract.py`. How it was made: three fixer agents, then three reviewers per area each trying to break the change, and three skeptics voting on every finding. One finding was upheld and fixed (the "left alone" cases used Hermes's default value, so they could not fail); three about the store were voted down.

## 3. Decisions made during this phase
None. Every change follows an existing decision: D-4.04-8 and GAP1-06 (step 2), GAP1-16 (the contract), A11Y-14 and A11Y-15 (batch E's patterns), CHB-17 with D-4.03-3 and D-5.01-7 (skills from the hubs, no links).

## 4. Deviations
- Step 2 keeps its number: it has not reached a user yet, so it was fixed in place rather than followed by a step 3.
- The website-sourced rows left out of the store's Skills Index were not asked for by name. They follow from refusing their install, and the Wisp app already leaves them out. The store's `"well-known" => "A website"` label is now unused and was left in.

## 5. Changed files
Edited: `system_files/usr/libexec/wisp/wisp-engine-setup`, `system_files/usr/libexec/wisp/wisp-engine-migrate`, `build_files/hermes-contract.py`, `tests/test_wisp_engine_setup.py`, `tests/test_wisp_engine_migrate.py`, `apps/wisp-chat/src/components/UpdatesSection.svelte`, `apps/wisp-store/src-tauri/src/skills.rs`, and the state files below. New: this report. Nothing deleted.

## 6. State files updated
`current-state.md` (Last updated; NEXT unchanged, still the VM boot test), `file-map.md` (setup, migrate, contract, this report), `00_stack-and-config.md` (a new dated entry). `decisions.md` and `open-questions.md` unchanged: nothing was decided and no new question came up.

## 7. Tested in the VM
Not yet. With the rest of A to F, check:
- A new account: `~/.hermes/config.yaml` ends with Wisp's two comment lines and `unauthorized_dm_behavior: ignore`, once, and `journalctl --user -u wisp-engine` says strangers now get no answer.
- Write `"unauthorized_dm_behavior": decline` by hand into a copy of an account that hasn't run step 2 (stamp `wisp_defaults` 1): the file stays as written.
- Settings > Updates on a dev build (no previous Wisp to look for): with Orca, the error is read once. Restart now with the keyboard: focus stays on the button, and if the restart fails, Orca reads why and focus is still there.
- Wisp Store > Skills: install a hub skill (one with `official/...`, one bare ClawHub name); a website skill no longer shows.

## 8. Risks and notes for the next phase
- The YAML path of step 2 has not run anywhere yet: the Mac and the CI runner have no ruamel, so the real-reader tests skip there. The first real run is check (j) in the PR's image build, with Hermes's own Python. If (j) fails, the build stops and says which sample config.
- The contract now starts Hermes's Python 23 more times (13 sample configs, and 10 gateway reads, each in its own process). It should fit build.sh's 900 s limit; the PR's build shows the time.
- Noticed, not changed: `WISP_STORE_SKILLS_INDEX` still replaces the store's Skills Index in release builds, unlike `WISP_HERMES_BIN`, which SEC-06 limited to debug builds. Both index files are the user's own, so the "listed in the index" rule stops UI bugs and stray callers, not a program running as the same user; the link and website rules hold either way.
- The new Rust tests run only with `cargo test` in `apps/wisp-store/src-tauri`.
