// One allow/deny question from Will, read from an approval.request event.
// Same rules as the GNOME Shell popups (approvals.js, Phase 2.05):
//   - the wisp-autonomy plugin ends its text with "[wisp-ask]" or
//     "[wisp-always:<category>]";
//   - "ask" steps get Deny / Allow / Always allow (D-2.05-1),
//   - always-ask steps and Hermes's own safety checks only Deny / Allow once.
import type { EngineEvent } from "./engine";

const TAG = /\n?\[wisp-(ask|always)(?::([a-z-]+))?\]\s*$/;
const KEY = /^plugin_rule:wisp-(ask|always)(?::([a-z-]+))?/;

const ALWAYS_NOTES: Record<string, string> = {
  delete: "Deleting always asks, whatever level you picked.",
  admin: "Admin and system changes always ask, whatever level you picked.",
  money: "Money and passwords always ask, whatever level you picked.",
  self: "Changing Will’s own rules always asks.",
  build: "Every change Will makes to Wisp asks first. You can undo it on the Self-building page.",
};

export type Approval = {
  runId: string;
  requestId: string | null;
  generation: number | null;
  title: string;
  detail: string;
  note: string;
  canAlwaysAllow: boolean;
  state: "open" | "answering" | "allowed" | "always" | "denied" | "gone";
};

const capitalise = (t: string) => (t ? t[0].toUpperCase() + t.slice(1) : t);

export function readApproval(e: EngineEvent, runId: string): Approval {
  let description = String(e.description ?? "").trim();
  const choices = Array.isArray(e.choices) ? (e.choices as string[]) : ["once", "deny"];
  const tag = description.match(TAG) ?? String(e.pattern_key ?? "").match(KEY);
  let title: string;
  let detail: string;
  if (tag) {
    description = description.replace(TAG, "");
    const [first, ...rest] = description.split("\n");
    title = first.trim() || "Will wants to do something";
    detail = rest.join("\n").trim();
  } else {
    title = capitalise(description) || "Run a command that needs care";
    detail = String(e.command ?? "").trim();
  }
  const alwaysAsks = !tag || tag[1] !== "ask";
  const category = tag?.[1] === "always" ? (tag[2] ?? "") : "";
  return {
    runId: String(e.run_id ?? runId),
    requestId: (e.request_id ?? e.prompt_id ?? null) as string | null,
    generation: Number.isInteger(e.execution_generation) ? (e.execution_generation as number) : null,
    title,
    detail,
    note: alwaysAsks ? (ALWAYS_NOTES[category] ?? "This always asks, whatever level you picked.") : "",
    canAlwaysAllow: !alwaysAsks && choices.includes("always"),
    state: "open",
  };
}
