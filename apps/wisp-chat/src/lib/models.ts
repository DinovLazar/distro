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

/**
 * A model id the way people say it: "claude-sonnet-5-5" -> "Claude Sonnet 5.5",
 * "gpt-5.2-mini" -> "GPT-5.2 mini", "qwen3:8b" -> "Qwen3 8B". The raw id
 * stays in the row's tooltip.
 */
export function prettyModel(id: string): string {
  const name = shortName(id)
    .replace(/[-:]latest$/, "")
    .replace(/[-_]\d{8}$/, ""); // a release date at the end
  const words = name.split(/[-_:\s]+/).filter(Boolean);
  const out: string[] = [];
  for (const w of words) {
    const prev = out[out.length - 1];
    // "5-5" is a version: 5.5
    if (/^\d+$/.test(w) && prev && /\d$/.test(prev) && !/[a-z]\d+$/i.test(prev.split(" ").pop() ?? "")) {
      out[out.length - 1] = `${prev}.${w}`;
    } else if (/^o\d+$/.test(w)) {
      out.push(w); // OpenAI's o-series stays lowercase
    } else if (/^gpt$/i.test(w)) {
      out.push("GPT");
    } else if (/^\d+(\.\d+)?[bm]$/i.test(w)) {
      out.push(w.toUpperCase()); // 8b -> 8B parameters
    } else if (/^(mini|nano|turbo|preview|instruct|latest)$/i.test(w)) {
      out.push(w.toLowerCase());
    } else {
      out.push(w[0].toUpperCase() + w.slice(1));
    }
  }
  // GPT keeps its dash: "GPT-5.2"
  return out.join(" ").replace(/^GPT (\d)/, "GPT-$1");
}
