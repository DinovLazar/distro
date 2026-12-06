// Will's safety rules (D-4.03-7, SEC-24): after Will's engine starts, a
// health check writes whether the wisp-autonomy plugin is running and
// approvals are manual. "off" means Will could act without asking, so the
// chat shows a banner whose button turns them back on
// (src-tauri/src/safety.rs).
import { invoke } from "@tauri-apps/api/core";

export type Safety = {
  /** "unknown" while there is no status yet, or one Wisp can't read. */
  safety: "on" | "off" | "unknown";
  /** What the health check found wrong: "autonomy-off", "approvals-not-manual", "approval-guard-off". */
  problems: string[];
};

export const safetyStatus = () => invoke<Safety>("safety_status");
/** wisp-autonomy on, approvals manual, then Will's engine restarts. */
export const fixSafetyRules = () => invoke<void>("fix_safety_rules");
