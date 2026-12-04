# Part X · Phase YY — Completion Report

Copy this file to `Part-X-Phase-YY-Completion.md` in this folder. Filing it and updating the state files is what closes a phase. Report what is true, prove every "done", and list every decision made without the user. Plain language. Never paste secrets or API keys; say where they were put.

**Date:** YYYY-MM-DD
**Commit range:** <first..last commit of this phase>
**Outcome (one line):** <what exists now that did not before>

## 1. What shipped (plain language)
Two or three sentences the user can read at a glance.

## 2. Definition of done
Each item from the phase, marked ✅ done / ⚠️ partial / ❌ not done, with proof beside it (command output, file path, screenshot from the VM).

## 3. Decisions made during this phase
Anything the user did not decide in advance. For each: what, why, the alternative rejected, and its ID in decisions.md. Write "None." if none. Significant choices (apps, packages, desktop, name, licence) must never appear here: those are asked first.

## 4. Deviations
Anything not done, deferred or changed, and why. "None." if none.

## 5. Changed files
New, edited and deleted files, and the commit range.

## 6. State files updated
Confirm current-state.md (including NEXT), file-map.md, 00_stack-and-config.md, decisions.md and open-questions.md match reality.

## 7. Tested in the VM
What was booted and checked on the Ubuntu PC, and what was not. "Not applicable" only for documentation phases.

## 8. Risks and notes for the next phase
Blockers, surprises, anything the next step needs to know.
