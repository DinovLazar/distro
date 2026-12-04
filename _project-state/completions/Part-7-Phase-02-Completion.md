# Part 7 · Phase 02 — Completion Report

**Date:** 2026-12-04
**Commit range:** see the commit "Add Wisp design language, logo and tokens"
**Outcome (one line):** The distro has a name, Wisp, plus a logo and a written design language in `design/`.

## 1. What shipped (plain language)
After two rounds of visual options, the user picked the name Wisp, the Prompt logo, Inter with JetBrains Mono, the soft style with depth, and the light, soft app style. These are now in `design/`: the logo files, a design-language doc and design tokens. brand.md and facts.md use them.

## 2. Definition of done
- ✅ User picks the name: Wisp (D-7.02-1), in facts.md and CLAUDE.md.
- ✅ Logo made: `design/logo/wisp-mark.svg` and `wisp-mark-on-dark.svg`, PNGs from 1024 px down to 16 px, and lockup PNGs.
- ⚠️ ASCII logo: not made. The user will make it (Q26).
- ✅ Beyond this phase: fonts, colours, shape and app style are written down in `design/design-language.md` and `design/tokens/`.

## 3. Decisions made during this phase
The user made all the choices (D-7.02-1 to D-7.02-5). Claude filled in these details from what was on the boards the user picked, and they can be changed:
- The exact token values: hex colours, radii, shadows and the type scale.
- Writing the name as "Wisp" in sentences, with a lowercase wordmark.
- The advice to darken blue for small text, for contrast.

## 4. Deviations
Wallpapers were postponed by the user, which leaves Phase 7.03 open. The ASCII logo is left to the user. The lockup wordmark is a PNG of live text; an outlined SVG is still to do.

## 5. Changed files
New: design/README.md, design/design-language.md, design/logo/*, design/tokens/tokens.json, design/tokens/tokens.css, this report. Edited: brand.md, facts.md, CLAUDE.md, open-questions.md, _project-state/decisions.md, 00_stack-and-config.md, file-map.md, current-state.md.

## 6. State files updated
current-state.md (Built table and summary; NEXT unchanged, because the VM work is separate), file-map.md, 00_stack-and-config.md (fonts), decisions.md (D-7.02-1 to 5) and open-questions.md (Q11 answered; Q13 narrowed; Q25 and Q26 added).

## 7. Tested in the VM
Not applicable. Nothing is in the image yet, and the image recipe and GNOME settings were not touched.

## 8. Risks and notes for the next phase
- No trademark search has been done for "Wisp".
- The working tree here was based on origin/main at 92805ba. The GNOME switch from the other thread is not on main yet, so expect small merge conflicts in CLAUDE.md, current-state.md and decisions.md.
- The options canvases are https://claude.ai/artifact/L9qfJcTFemP97bTacXDgHt (round 1) and https://claude.ai/artifact/6ttwXGUEFdKhps6TSSEJyr (round 2).
