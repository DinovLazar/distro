# Part 2 · Phase 01 — Completion Report

**Date:** 2026-12-04
**Commit range:** see the PR for branch `claude/project-thread-aq07ag` (one commit on top of 0064d6b)
**Outcome (one line):** The AI app has an architecture: which AI providers Will uses, what Will's engine and screens are built with, and how much Will may do without asking.

## 1. What shipped (plain language)
Four decisions, made by the user one at a time on 2026-12-04, written into the project documents. No code: this was a planning phase.

## 2. Definition of done
- ✅ Which models and providers, and API key vs subscription: D-2.01-1 (sign-in rules checked against OpenAI's, Anthropic's and Google's own pages on 2026-12-04).
- ✅ What the agent engine is built with: D-2.01-2 (Hermes Agent).
- ✅ What the chat app and the Super spotlight, dots and widget are built with: D-2.01-3 (Tauri; GNOME Shell extension).
- ✅ How much the agent may do on its own: D-2.01-4 (Careful / Balanced / Free, Balanced default).
- ✅ Docs updated: decisions.md, 00_stack-and-config.md, open-questions.md (Q7, Q8, Q9, Q18, Q27 answered; Q29 added), product-spec.md, roadmap.md, current-state.md, file-map.md, CLAUDE.md.

## 3. Decisions made during this phase
None by Claude. Claude grouped actions into "safe", "needs a yes" and "always asks" when presenting the autonomy options; the user picked the option built on that grouping (D-2.01-4).

## 4. Deviations
- Decision 2 was split into two cards (engine, then chat app toolkit). The GNOME Shell extension for the spotlight, dots and widget was not offered as a choice: on GNOME it is the only way to use Super and the top bar.
- The user added a requirement during the phase: allow/deny popups appear above the taskbar dots (recorded in D-2.01-3 and product-spec.md).

## 5. Changed files
New: `_project-state/completions/Part-2-Phase-01-Completion.md`. Edited: `CLAUDE.md`, `product-spec.md`, `roadmap.md`, `open-questions.md`, `_project-state/decisions.md`, `_project-state/00_stack-and-config.md`, `_project-state/current-state.md`, `_project-state/file-map.md`.

## 6. State files updated
current-state.md (NEXT now Phase 2.02), file-map.md, 00_stack-and-config.md, decisions.md and open-questions.md match the decisions above.

## 7. Tested in the VM
Not applicable (documentation phase).

## 8. Risks and notes for the next phase
- Not yet checked: how cleanly a separate app can drive Hermes Agent (it is built mainly around its terminal and its chat-app gateway). Phase 2.02 should start with a small prototype of that.
- Provider sign-in rules changed several times in 2026. Recheck them before building onboarding screen 06 and the settings page.
- Claude Pro/Max works only through the official, unmodified Claude Code program, signed in through Anthropic's own screen. Wisp must never show its own Claude login or store Claude.ai tokens. Preinstalling Claude Code needs Anthropic's commercial terms, so for now the user installs it.
- Onboarding mockup 06 shows Gemini as a subscription example; Gemini plans are not allowed in outside apps, so the screen needs a change when it is built.
- Phase 1.04's completion report was not filed in this thread.
