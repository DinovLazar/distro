// The harness pages: Crons, Skills and Plugins (Phase 4.03), Usage,
// Activity, Phone chat and Settings (Phase 4.04). The work happens on the
// Rust side (src-tauri/src/crons.rs, skills.rs, plugins.rs, usage.rs,
// activity.rs, phone.rs, settings.rs), which talks to Hermes Agent, Will's
// engine.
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
  /** The phone app the result also goes to (D-4.03-8), or null: this PC only. */
  send_to: string | null;
};

export const listJobs = () => invoke<Job[]>("list_jobs");
export const createJob = (name: string, prompt: string, when: string, sendTo: string | null = null) =>
  invoke<Job>("create_job", { name, prompt, when, sendTo });
export const jobSendTo = (id: string, sendTo: string | null) => invoke<void>("job_send_to", { id, sendTo });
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

// --- Usage (4.04) ----------------------------------------------------------

export type Usage = {
  days: number;
  totals: {
    input: number;
    output: number;
    cache_read: number;
    reasoning: number;
    cost: number;
    actual_cost: number;
    chats: number;
    calls: number;
  };
  daily: { day: string; tokens: number; cost: number; chats: number }[];
  models: { model: string; tokens: number; cost: number; chats: number }[];
  tools: { tool: string; count: number }[];
};

export type Plan = {
  title: string;
  plan: string | null;
  windows: { label: string; used_percent: number | null; resets_at: string | null; detail: string | null }[];
};

export const getUsage = (days: number) => invoke<Usage>("usage", { days });
export const planLimits = () => invoke<Plan | null>("plan_limits");

/** 1234 -> "1.2K", 3400000 -> "3.4M". */
export function compact(n: number): string {
  if (n < 1000) return String(Math.round(n));
  const units = ["K", "M", "B"];
  let v = n;
  let i = -1;
  while (v >= 1000 && i < units.length - 1) {
    v /= 1000;
    i++;
  }
  return `${v >= 100 ? Math.round(v) : v.toFixed(1).replace(/\.0$/, "")}${units[i]}`;
}

/** 0.004 -> "<$0.01", 1.5 -> "$1.50". */
export function dollars(n: number): string {
  if (n <= 0) return "$0";
  if (n < 0.01) return "<$0.01";
  return `$${n.toFixed(n < 100 ? 2 : 0)}`;
}

/** Every day of the range, oldest first, the missing ones as zero. */
export function fillDays(u: Usage, now = new Date()): Usage["daily"] {
  const byDay = new Map(u.daily.map((d) => [d.day, d]));
  const out: Usage["daily"] = [];
  for (let i = u.days - 1; i >= 0; i--) {
    const t = new Date(now.getFullYear(), now.getMonth(), now.getDate() - i);
    const key = `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, "0")}-${String(t.getDate()).padStart(2, "0")}`;
    out.push(byDay.get(key) ?? { day: key, tokens: 0, cost: 0, chats: 0 });
  }
  return out;
}

// --- Activity (4.04) -------------------------------------------------------

export type Step = {
  id: string;
  chat_id: string;
  chat_name: string;
  source: string;
  tool: string;
  detail: string;
  at: number;
  state: "running" | "done" | "failed";
  problem: string | null;
};

export const getActivity = () => invoke<Step[]>("activity");

/** "Today", "Yesterday", "Monday", "3 December". */
export function dayHeading(seconds: number, now = new Date()): string {
  const t = new Date(seconds * 1000);
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const day = new Date(t.getFullYear(), t.getMonth(), t.getDate()).getTime();
  const ago = Math.round((today - day) / 86_400_000);
  if (ago <= 0) return "Today";
  if (ago === 1) return "Yesterday";
  if (ago < 7) return t.toLocaleDateString(undefined, { weekday: "long" });
  return t.toLocaleDateString(undefined, { day: "numeric", month: "long" });
}

// --- Phone chat (4.04) -----------------------------------------------------

export type PhoneField = {
  key: string;
  label: string;
  help: string;
  secret: boolean;
  required: boolean;
  set: boolean;
  preview: string | null;
  url: string | null;
};

export type PhoneApp = {
  id: "telegram" | "whatsapp" | "signal" | "discord" | "slack" | string;
  name: string;
  state: "on" | "connecting" | "problem" | "off" | "not-set-up";
  problem: string | null;
  fields: PhoneField[];
  /** Set up, but nobody may talk to Will yet, so it can't be turned on (D-4.04-8). */
  needs_allow_list: boolean;
  /** WhatsApp only: "self-chat" or "bot"; null when not known. */
  mode: string | null;
};

export type QuickStart = { pairing_id: string; link: string; qr_svg: string | null; expires_at: string };
export type QuickState = { status: string; bot_username: string | null; owner_user_id: string | null };
export type WhatsAppState = {
  pairing_id: string;
  status: "starting" | "waiting" | "connected" | "error" | "expired" | "cancelled" | string;
  qr_svg: string | null;
  account_name: string | null;
  account_phone: string | null;
  problem: string | null;
};

export const phoneApps = () => invoke<PhoneApp[]>("phone_apps");
// A phone change answers with a note when it waits for Will to be free
// before the engine restarts (CHB-07): saved, so not a failure.
export const phoneSetEnabled = (id: string, enabled: boolean) => invoke<string | null>("phone_set_enabled", { id, enabled });
export const phoneSave = (id: string, values: Record<string, string>) => invoke<string | null>("phone_save", { id, values });
export const phoneForget = (id: string) => invoke<string | null>("phone_forget", { id });
export const telegramQuickStart = () => invoke<QuickStart>("telegram_quick_start");
export const telegramQuickPoll = (pairingId: string) => invoke<QuickState>("telegram_quick_poll", { pairingId });
export const telegramQuickFinish = (pairingId: string, ownerUserId: string) =>
  invoke<string | null>("telegram_quick_finish", { pairingId, ownerUserId });
// "bot" passes the numbers that may message Will; "self-chat" passes "" (D-4.04-8).
export const whatsappStart = (mode: string, allowed: string) => invoke<WhatsAppState>("whatsapp_start", { mode, allowed });
export const whatsappPoll = (pairingId: string) => invoke<WhatsAppState>("whatsapp_poll", { pairingId });
export const whatsappFinish = (pairingId: string, mode: string) => invoke<string | null>("whatsapp_finish", { pairingId, mode });
export const phoneCancelSetup = (app: string, pairingId: string) => invoke<void>("phone_cancel_setup", { app, pairingId });

export const PHONE_STATE: Record<PhoneApp["state"], string> = {
  on: "On",
  connecting: "Connecting…",
  problem: "Not working",
  off: "Off",
  "not-set-up": "Not set up",
};

/** Plain words for the form fields Hermes asks for. */
export const FIELD_WORDS: Record<string, { label: string; help: string; placeholder?: string }> = {
  TELEGRAM_BOT_TOKEN: { label: "Bot token", help: "BotFather gives it to you when you make the bot.", placeholder: "123456789:AA…" },
  TELEGRAM_ALLOWED_USERS: { label: "Who may talk to Will", help: "Your Telegram user ID (a number; @userinfobot tells you). Separate several with commas.", placeholder: "123456789" },
  DISCORD_BOT_TOKEN: { label: "Bot token", help: "From the Discord Developer Portal: your app, then Bot, then Reset Token." },
  DISCORD_ALLOWED_USERS: { label: "Who may talk to Will", help: "Discord user IDs, separated by commas.", placeholder: "284102345871466496" },
  SLACK_BOT_TOKEN: { label: "Bot token", help: "Starts with xoxb-. From your Slack app’s OAuth & Permissions page.", placeholder: "xoxb-…" },
  SLACK_APP_TOKEN: { label: "App token", help: "Starts with xapp-. From Basic Information, App-Level Tokens (with connections:write).", placeholder: "xapp-…" },
  SLACK_ALLOWED_USERS: { label: "Who may talk to Will", help: "Slack member IDs, separated by commas.", placeholder: "U01ABCDEF" },
  SIGNAL_HTTP_URL: { label: "signal-cli address", help: "Signal needs signal-cli running as a service on this PC or another one.", placeholder: "http://127.0.0.1:8080" },
  SIGNAL_ACCOUNT: { label: "Will’s Signal number", help: "The number signal-cli is registered with, with the country code.", placeholder: "+15551234567" },
  SIGNAL_ALLOWED_USERS: { label: "Who may talk to Will", help: "Phone numbers with the country code, separated by commas.", placeholder: "+15557654321" },
  WHATSAPP_ALLOWED_USERS: { label: "Allowed numbers", help: "Phone numbers that may message Will, with the country code. Separate several with commas.", placeholder: "+15557654321" },
};

// --- Settings (4.04) -------------------------------------------------------

export type Providers = {
  keys: { id: string; name: string; set: boolean; preview: string | null; url: string }[];
  chatgpt: { signed_in: boolean; who: string | null };
  claude_code: { signed_in: boolean; who: string | null };
  local: { id: string; name: string; address: string; model: string; in_use: boolean }[];
};
export type DefaultModel = { provider: string; model: string; effort: string };
export type McpServer = { name: string; reach: string; enabled: boolean; oauth: boolean; from_plugin: boolean };
export type CatalogMcp = { name: string; description: string; oauth: boolean; needs: string[]; installed: boolean };
export type Level = "careful" | "balanced" | "free";

export const getProviders = () => invoke<Providers>("providers");
export const saveKey = (id: string, key: string) => invoke<string | null>("save_key", { id, key });
export const removeKey = (id: string) => invoke<void>("remove_key", { id });
// Web search (Phase 2.06, D-2.06-1): free with no sign-up, or a service's key
export type WebSearch = { using: string; keys: Providers["keys"] };
export const getWebSearch = () => invoke<WebSearch>("web_search");
export const saveSearchKey = (id: string, key: string) => invoke<void>("save_search_key", { id, key });
export const removeSearchKey = (id: string) => invoke<void>("remove_search_key", { id });
export const chatgptSignIn = () => invoke<{ session_id: string; code: string; url: string }>("chatgpt_sign_in");
export const chatgptSignInStatus = (sessionId: string) =>
  invoke<[string, string | null]>("chatgpt_sign_in_status", { sessionId });
export const chatgptSignOut = () => invoke<void>("chatgpt_sign_out");
/** Remove a Claude plan sign-in an older Wisp saved (D-7.06-5). */
export const claudePlanRemove = () => invoke<void>("claude_plan_remove");
export const addLocalModel = (address: string, model: string) => invoke<void>("add_local_model", { address, model });
export const removeLocalModel = (id: string) => invoke<void>("remove_local_model", { id });
export const getDefaultModel = () => invoke<DefaultModel>("default_model");
export const setDefaultModel = (provider: string, model: string, sure = false) =>
  invoke<string | null>("set_default_model", { provider, model, sure });
export const setDefaultEffort = (effort: string) => invoke<void>("set_default_effort", { effort });
export const mcpServers = () => invoke<McpServer[]>("mcp_servers");
export const setMcpEnabled = (name: string, enabled: boolean) => invoke<void>("set_mcp_enabled", { name, enabled });
export const removeMcp = (name: string) => invoke<void>("remove_mcp", { name });
export const mcpSignIn = (name: string) => invoke<string>("mcp_sign_in", { name });
export const mcpCatalog = (query: string) => invoke<CatalogMcp[]>("mcp_catalog", { query });
export const addMcpFromCatalog = (name: string, env: Record<string, string>) =>
  invoke<void>("add_mcp_from_catalog", { name, env });
export const addMcp = (name: string, address: string) => invoke<void>("add_mcp", { name, address });
export const autonomyLevel = () => invoke<Level>("autonomy_level");
export const setAutonomyLevel = (level: Level) => invoke<void>("set_autonomy_level", { level });

/** The three levels (D-2.01-4), as the wisp-autonomy plugin applies them. */
export const LEVELS: { id: Level; name: string; about: string }[] = [
  { id: "careful", name: "Careful", about: "Asks before every change. Reading and looking around is free, except passwords and keys." },
  // Balanced: ~/Projects and ~/Will are free (D-2.05-7); scripts and other programs ask (D-2.05-4).
  { id: "balanced", name: "Balanced", about: "Works freely in your Projects folder and Will’s folder. Asks before running other programs or scripts, installing, changing settings or touching your other files." },
  { id: "free", name: "Free", about: "Only asks before deleting, admin changes, money and passwords." },
];

// --- Memory (Phase 4.05) -------------------------------------------------------

/** "you" is USER.md (about you), "notes" is MEMORY.md (Will's own notes). */
export type BookId = "you" | "notes";
export type Notebook = { entries: string[]; used: number; limit: number };
export type Memory = { on: boolean; about_you: Notebook; notes: Notebook };

export const getMemory = () => invoke<Memory>("memory");
/** Just whether memory is on, read straight from Hermes's config: cheap
 *  enough for the harness panel's tag, and never wakes the settings
 *  backend (GAP1-11). */
export const getMemoryOn = () => invoke<boolean>("memory_on");
export const setMemory = (on: boolean) => invoke<void>("set_memory", { on });
export const addMemory = (book: BookId, text: string) => invoke<Notebook>("add_memory", { book, text });
export const changeMemory = (book: BookId, old: string, text: string) =>
  invoke<Notebook>("change_memory", { book, old, text });
export const forgetMemory = (book: BookId, old: string) => invoke<Notebook>("forget_memory", { book, old });
export const forgetAllMemory = () => invoke<void>("forget_all_memory");
/** Will's recent memory, ~/Will/Current.md (D-6.03-1): its newest lines. */
export type RecentLine = { day: string; text: string };
export const getRecentWork = () => invoke<RecentLine[]>("recent_work");
export const openRecentWork = () => invoke<void>("open_recent_work");

// --- Self-building (Phase 4.06) ---------------------------------------------------

/** One part of a change, in page words: {kind: "App", name: "Pomodoro"}. */
export type BuildPart = { kind: string; name: string };
export type BuildChange = {
  id: string;
  title: string;
  why: string;
  when: string;
  /** When it was undone, or null. */
  undone: string | null;
  touches: BuildPart[];
};
/** on: Will can change Wisp. learning: Will learns from his work (null when
 * Hermes's settings couldn't be read). Two switches since D-6.03-4. */
export type SelfBuilding = { on: boolean; learning: boolean | null; folder: string; changes: BuildChange[] };
/** "logout" (a desktop add-on changed), "restart-will" (one of Will's tools did). */
export type BuildResult = { notes?: string[] };

export const getSelfBuilding = () => invoke<SelfBuilding>("self_building");
export const setSelfBuilding = (on: boolean) => invoke<BuildResult>("set_self_building", { on });
export const setLearning = (on: boolean) => invoke<void>("set_learning", { on });
export const undoBuild = (id: string) => invoke<BuildResult>("undo_build", { id });
export const openWorkshop = () => invoke<void>("open_workshop");

// --- Skill recording (Phase 4.07) ------------------------------------------------

export type Taught = { chat: string; skill: string; at: number };
export type RecordingSummary = {
  id: string;
  name: string;
  started: string;
  seconds: number;
  steps: number;
  shots: number;
  thumb: string | null;
  taught: Taught | null;
  /** Still being recorded right now. */
  recording: boolean;
  /** Never stopped: GNOME Shell went away mid-recording. It opens and deletes as usual. */
  cut_off: boolean;
};
export type RecordingStep = {
  n: number;
  at: string;
  kind: "click" | "type" | "keys" | "window" | string;
  text: string;
  shot: string | null;
  thumb: string | null;
  /** Where the click was, as shares of the picture (0..1). */
  mark: [number, number] | null;
  left_out: boolean;
  said: string | null;
};
export type Recording = {
  id: string;
  name: string;
  started: string;
  seconds: number;
  steps: RecordingStep[];
  said_end: string | null;
  has_voice: boolean;
  transcribed: boolean;
  taught: Taught[];
  skill: string;
  /** Never stopped: what was saved before it was cut off. */
  cut_off: boolean;
  /** At most this many pictures go to Will, spread over the job. */
  picture_limit: number;
};
export type RecordingState = {
  state: "idle" | "starting" | "recording" | "paused" | "stopped" | "discarded";
  id: string;
  seconds?: number;
  steps?: number;
};
/** What goes to Will: the message and its pictures. */
export type Lesson = { title: string; text: string; images: string[]; skill: string };

export const startRecording = () => invoke<string>("recording_start");
export const recordingState = () => invoke<RecordingState>("recording_state");
export const stopRecording = () => invoke<boolean>("recording_stop");
export const listRecordings = () => invoke<RecordingSummary[]>("list_recordings");
export const getRecording = (id: string) => invoke<Recording>("get_recording", { id });
export const transcribeRecording = (id: string) => invoke<Recording>("transcribe_recording", { id });
export const renameRecording = (id: string, name: string) => invoke<void>("rename_recording", { id, name });
export const setStepLeftOut = (id: string, n: number, leftOut: boolean) =>
  invoke<void>("set_step_left_out", { id, n, leftOut });
export const deleteRecording = (id: string) => invoke<void>("delete_recording", { id });
export const teachRecording = (id: string) => invoke<Lesson>("teach_recording", { id });
export const recordingTaught = (id: string, chat: string, skill: string) =>
  invoke<void>("recording_taught", { id, chat, skill });

/** "2:05" from seconds. */
export function duration(seconds: number): string {
  const s = Math.max(0, Math.round(seconds));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

/** "Today 14:02", "Yesterday 09:15" or "3 Dec 14:02". */
export function whenRecorded(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const time = d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  const day = new Date(d);
  day.setHours(0, 0, 0, 0);
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const diff = Math.round((today.getTime() - day.getTime()) / 86400000);
  if (diff === 0) return `Today ${time}`;
  if (diff === 1) return `Yesterday ${time}`;
  return `${d.getDate()} ${d.toLocaleString("en", { month: "short" })} ${time}`;
}

// --- Backup model, helpers and pictures (D-4.04-9) ---------------------------

export type Route = { provider: string; model: string };
export type Helpers = { provider: string; model: string; effort: string; at_once: number; steps: number };
export type Brain = { backup: Route | null; helpers: Helpers; more_backups: boolean };
export const getBrain = () => invoke<Brain>("brain");
export const setBackupModel = (provider: string, model: string) => invoke<void>("set_backup_model", { provider, model });
export const setHelpers = (h: Helpers) =>
  invoke<void>("set_helpers", { provider: h.provider, model: h.model, effort: h.effort, atOnce: h.at_once, steps: h.steps });

export type PictureMaker = {
  id: "chatgpt" | "openai" | "openrouter" | "fal" | string;
  name: string;
  about: string;
  status: "ready" | "needs_keys" | "needs_auth" | string;
  key: string | null;
  key_url: string | null;
  key_set: boolean;
  active: boolean;
};
export type Pictures = { on: boolean; makers: PictureMaker[]; model: string | null };
export type PictureModels = { models: { id: string; name: string }[]; default: string | null };
export const getPictures = () => invoke<Pictures>("pictures");
export const pictureModels = (makerId: string) => invoke<PictureModels>("picture_models", { makerId });
export const usePictureMaker = (makerId: string, key: string | null, model: string | null) =>
  invoke<void>("use_picture_maker", { makerId, key, model });
export const setPicturesOn = (on: boolean) => invoke<void>("set_pictures_on", { on });

/** "Hey Will" (D-2.02-4): start a chat by voice. Off by default. */
export interface Wake {
  on: boolean;
  phrase: string;
  /** The listener is running now. */
  running: boolean;
  /** Something to say, like "No microphone found.". */
  note: string;
}
export const getWake = () => invoke<Wake>("wake");
export const setWake = (on: boolean, phrase: string | null = null) => invoke<Wake>("set_wake", { on, phrase });

/** Helper choices on the Settings page. */
export const HELPERS_AT_ONCE = [1, 3, 5, 10];
export const HELPER_STEPS = [
  { value: 50, label: "50 (quick jobs)" },
  { value: 100, label: "100" },
  { value: 250, label: "250 (default)" },
  { value: 500, label: "500 (long jobs)" },
];
