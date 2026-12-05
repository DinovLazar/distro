// The model and effort picker. The choice is remembered for the next chats;
// an empty choice means "Will's default" (Hermes's own settings).
import { invoke } from "@tauri-apps/api/core";

export type ModelInfo = { id: string; reasoning: boolean };
export type ProviderInfo = { slug: string; name: string; models: ModelInfo[] };
export type ModelOptions = { provider: string; model: string; providers: ProviderInfo[] };

export type ModelChoice = {
  provider: string | null; // null = Will's default model
  model: string | null;
  effort: string | null; // null = Will's default effort
};

export const modelOptions = () => invoke<ModelOptions>("model_options");

/** Effort levels, as Hermes names them (reasoning_effort). */
export const EFFORTS: Array<{ value: string | null; label: string }> = [
  { value: null, label: "Auto" },
  { value: "low", label: "Low" },
  { value: "medium", label: "Medium" },
  { value: "high", label: "High" },
  { value: "xhigh", label: "Max" },
];

const KEY = "wisp.model-choice";

export function loadChoice(): ModelChoice {
  try {
    const c = JSON.parse(localStorage.getItem(KEY) ?? "null");
    if (c && typeof c === "object") return { provider: c.provider ?? null, model: c.model ?? null, effort: c.effort ?? null };
  } catch {
    // fall through
  }
  return { provider: null, model: null, effort: null };
}

export function saveChoice(c: ModelChoice) {
  localStorage.setItem(KEY, JSON.stringify(c));
}

/** "anthropic/claude-sonnet-5" -> "claude-sonnet-5", "us.anthropic.claude-…" -> "claude-…" */
export function shortName(id: string): string {
  const afterSlash = id.split("/").pop() ?? id;
  return afterSlash.replace(/^(us|eu|apac|global)\.[a-z]+\./, "");
}
