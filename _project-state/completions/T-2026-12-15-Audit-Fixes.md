# Wisp December audit remediation — implementation report
Date: 2026-12-15 · Executing model: GPT-6, Codex
Base: b458a409 · Branch: fix/audit-december
Outcome: audit fixes implemented locally; Implemented and native-tested on GitHub at ccba558; draft PR #57, OS image build and GNOME runtime checks remain.

## 1. What changed
Will windows now authorize the destroy operation Tauri's close listener uses, so both X and dock close can finish. A failed handover cannot block closing, and closing does not stop Will's engine run.
Chat sends/retries bind to their original conversation; completion repairs truncated answers; health/Stop reject HTTP failures; event streams reconnect with sequence deduplication and idle deadlines. Navigation cancels obsolete event subscriptions. History search loads older pages, HTTP clients are reused, metadata concurrency is bounded, and Markdown rendering is coalesced per animation frame.
Widget deletion requires a successful stop and terminal run status, then cleans project membership under the shared lock. Pin waits for its actual state. Automation announcements use a file lock and unique atomic temporary files.
Store installed IDs retain user/system Flatpak scope through details, reinstall, updates, removal and launch. Requested scopes select their own remote. Explicit distro detail selections stay distro selections. Pending package removal now shows restart pending. Update sources propagate errors, add-on sources render independently with retry, failed Flathub index loads remain retryable, detail loads ignore stale responses, and versions use semver precedence. Store changes serialize within its existing single-instance process.

## 2. Definition of Done and evidence
- Implement the 16 code findings, two concurrency risks, four performance opportunities and close-window bug: implemented; source reviewed by independent brief and standards reviewers. Follow-on scope/remote/error issues corrected.
- Regression coverage: extracted actual retry and completion functions; close capability; concurrent goal announcements; project cleanup preserving future versions; Rust version and Flatpak identity tests.
- Both frontend checks: 0 errors / warnings. Both production frontend builds passed. Frontend tests: 52 passed, 2 skipped (existing full sanitizer path).
- Python suite before final two added regressions: 550 run, 539 passed, 11 skipped. Added concurrency/cleanup tests separately passed. Final aggregate: 552 run, 541 passed, 11 skipped; no failures.
- Actual extracted Rust semver function compiled and its regression tests passed in a standalone temporary harness.
- Changed Rust source parsed using rustfmt. Full Store cargo check attempted; blocked because pkg-config / GTK / WebKit development packages are absent. The subsequent GitHub native compilation and tests passed for both apps (run 49663845038).
- Added GitHub Rust test matrix with native dependencies and built frontend assets. User approved publication; branch pushed and draft PR #57 opened. GitHub run 49663063949: Store native tests, frontend tests, npm audits and cargo-deny passed; Chat found a lifetime error in buffered metadata fetching, corrected using explicit batches of eight. Follow-up run 49663845038 passed every check at ccba558: Chat Rust 95 passed / 3 ignored; Store Rust 40 passed; frontend unit tests, both npm audits and both cargo-deny checks passed.
- No VM, native app or desktop session was opened. Actual GNOME close/dock behavior, installs/removals and engine interruption remain runtime checks.

## 3. Decisions
Use scoped transport IDs for installed Flatpaks and keep unscoped catalog IDs compatible. Serialize Store mutations rather than allow package-manager contention; this sacrifices parallel installs (D-0.00-16). Use existing locked semver 1.0.28 as a direct dependency. Keep installation/release promotion outside this patch.

## 4. Deviations / limits
This is an implementation report, not release sign-off: Both apps compiled and passed their native tests on GitHub at ccba558. The full OS image build was still running when this report was updated. Prior architectural limitations (shared default engine TCP port, local-file link policy, bootc with layered RPMs, and absence of an OS sandbox) were context in the audit, not code fixes with an approved architecture; they remain unchanged. No claim of measured performance gain or universal bug coverage. History search scans pages because an engine-wide search contract was not established.

## 5. Deliverables
Changes are listed by git diff --stat from b458a409. New files: matching brief, this report, frontend audit-regressions.test.ts and Python test_audit_regressions.py. Modified chat Rust/Svelte, Store Rust/Svelte, widget/engine extension, projects helper, goal plugin, two existing test harnesses, CI and state files.

## 6. State synchronization
current-state.md records native test success and remaining OS-image/GNOME validation; file-map.md lists additions; stack/config log records semver and CI. Wisp has no HQ project dossier, so no company project status was invented.

## 7. Risks / next work
Two-way change: revert the branch commits. No user data migration or image promotion. Existing Installed transport identifiers now include scope; catalog IDs remain compatible. The GitHub matrix passed on code commit ccba558; the OS image build remains in progress, followed by GNOME runtime checks when the owner chooses to run Wisp. Local safety/model policies remain as before.

## 8. Newly possible
Close a Will window while its run continues, and exercise the repaired navigation, Store and widget paths with regression coverage.
