// The harness pages built in Phase 4.03: Crons, Skills and Plugins. The
// work happens on the Rust side (src-tauri/src/crons.rs, skills.rs,
// plugins.rs), which talks to Hermes Agent, Will's engine.
import { invoke } from "@tauri-apps/api/core";
import type { ChatSummary } from "./engine";

// --- Crons ---------------------------------------------------------------

export type Job = {
  id: string;
  name: string;
  prompt: string;
  /** The schedule as typed ("every weekday at 8am") or Hermes's reading. */
  when: string;
  state: "scheduled" | "paused" | "running" | "completed" | "error" | string;
  next_run: string | null;
  last_run: string | null;
  last_status: string | null;
  last_error: string | null;
};

export const listJobs = () => invoke<Job[]>("list_jobs");
export const createJob = (name: string, prompt: string, when: string) =>
  invoke<Job>("create_job", { name, prompt, when });
export const jobAction = (id: string, action: "pause" | "resume" | "run") => invoke<void>("job_action", { id, action });
export const deleteJob = (id: string) => invoke<void>("delete_job", { id });
export const jobRuns = (id: string) => invoke<ChatSummary[]>("job_runs", { id });

/** Quick picks under "When" in the New job form (D-4.03-1). */
export const WHEN_PICKS: { label: string; when: string }[] = [
  { label: "Every morning", when: "every day at 8am" },
  { label: "Weekdays 9am", when: "every weekday at 9am" },
  { label: "Every hour", when: "every 1h" },
  { label: "Mondays", when: "every monday 9am" },
  { label: "In 1 hour, once", when: "in 1h" },
];

/** "every 60m" -> "Every hour", "every weekday at 9am" -> "Every weekday at 9am". */
export function whenText(when: string): string {
  const w = when.trim();
  const m = /^every (\d+)m$/i.exec(w);
  if (m) {
    const min = Number(m[1]);
    if (min % 1440 === 0) return min === 1440 ? "Every day" : `Every ${min / 1440} days`;
    if (min % 60 === 0) return min === 60 ? "Every hour" : `Every ${min / 60} hours`;
    return min === 1 ? "Every minute" : `Every ${min} minutes`;
  }
  const once = /^once at (.+)$/i.exec(w);
  if (once) return `Once, ${dayTime(new Date(once[1].replace(" ", "T")))}`;
  if (/^(\S+\s+){4}\S+$/.test(w)) return `Cron: ${w}`;
  return w ? w[0].toUpperCase() + w.slice(1) : "";
}

/** "Today 08:00", "Tomorrow 09:00", "Mon 09:00", "12 Dec 09:00". */
export function dayTime(t: Date): string {
  if (Number.isNaN(t.getTime())) return "";
  const time = t.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
  const day = new Date(t.getFullYear(), t.getMonth(), t.getDate()).getTime();
  const now = new Date();
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const days = Math.round((day - today) / 86_400_000);
  if (days === 0) return `Today ${time}`;
  if (days === 1) return `Tomorrow ${time}`;
  if (days === -1) return `Yesterday ${time}`;
  if (days > 1 && days < 7) return `${t.toLocaleDateString(undefined, { weekday: "short" })} ${time}`;
  return `${t.toLocaleDateString(undefined, { day: "numeric", month: "short" })} ${time}`;
}

/** The small line under a job's name. */
export function jobStatus(j: Job): string {
  if (j.state === "running") return "Running now";
  if (j.state === "paused") return "Paused";
  if (j.state === "completed") return "Done, won’t run again";
  if (j.state === "error" && !j.next_run) return "Stopped after a problem";
  if (j.next_run) return `Next: ${dayTime(new Date(j.next_run))}`;
  return "";
}

// --- Skills --------------------------------------------------------------

export type Skill = {
  name: string;
  description: string;
  category: string;
  /** Comes with Hermes, added from a hub, or made by Will. */
  origin: "builtin" | "hub" | "will";
  enabled: boolean;
};

export type HubSkill = {
  name: string;
  identifier: string;
  description: string;
  source: string;
  trust: string;
};

export type Added =
  | { kind: "installed"; message: string }
  | { kind: "already-there"; message: string }
  | { kind: "needs-ok"; message: string }
  | { kind: "blocked"; message: string };

export const listSkills = () => invoke<Skill[]>("list_skills");
export const setSkillEnabled = (name: string, enabled: boolean) =>
  invoke<void>("set_skill_enabled", { name, enabled });
export const searchSkills = (query: string) => invoke<HubSkill[]>("search_skills", { query });
export const installSkill = (identifier: string, anyway = false) =>
  invoke<Added>("install_skill", { identifier, anyway });
export const removeSkill = (name: string) => invoke<void>("remove_skill", { name });

/** The hub's name the way people know it. */
export function hubName(source: string): string {
  const names: Record<string, string> = {
    official: "Official",
    "skills-sh": "skills.sh",
    clawhub: "ClawHub",
    lobehub: "LobeHub",
    github: "GitHub",
    "well-known": "Website",
    "browse-sh": "browse.sh",
    huggingface: "Hugging Face",
    openai: "OpenAI",
    anthropic: "Anthropic",
    nvidia: "NVIDIA",
  };
  return names[source] ?? source;
}

/** "my-skill-name" -> "My skill name". */
export function skillTitle(name: string): string {
  const s = name.replace(/[-_]+/g, " ").trim();
  return s ? s[0].toUpperCase() + s.slice(1) : name;
}

// --- Plugins -------------------------------------------------------------

export type Plugin = {
  name: string;
  description: string;
  version: string;
  enabled: boolean;
  origin: "wisp" | "hermes" | "catalog" | "link";
  removed: boolean;
};

export type CatalogPlugin = {
  name: string;
  title: string;
  description: string;
  category: string;
  tier: string;
  maintainer: string;
  too_new: boolean;
};

export const listPlugins = () => invoke<Plugin[]>("list_plugins");
export const setPluginEnabled = (name: string, enabled: boolean) =>
  invoke<void>("set_plugin_enabled", { name, enabled });
export const searchPlugins = (query: string) => invoke<CatalogPlugin[]>("search_plugins", { query });
export const installPlugin = (from: { name: string } | { link: string }) =>
  invoke<void>("install_plugin", { name: "name" in from ? from.name : null, link: "link" in from ? from.link : null });
export const removePlugin = (name: string) => invoke<void>("remove_plugin", { name });

export const ORIGIN_LABEL: Record<Plugin["origin"], string> = {
  wisp: "Comes with Wisp",
  hermes: "Comes with Hermes",
  catalog: "From the catalog",
  link: "From a link",
};
