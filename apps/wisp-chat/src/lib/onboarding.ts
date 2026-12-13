// Wisp's first-run setup and Meet Will (Phase 7.06, D-7.06-2 to 7). The
// Rust side is src-tauri/src/onboarding.rs.
import { invoke } from "@tauri-apps/api/core";

export type Progress = { setup_done: boolean; intro_done: boolean; intro_chat: string | null; ai_skipped: boolean };
export type Start = {
  progress: Progress;
  name: string;
  online: boolean;
  wifi: boolean;
  timezone: string;
  timezone_needed: boolean;
};
export type Network = { ssid: string; strength: number; secure: boolean; enterprise: boolean; active: boolean };
export type Zone = { id: string; city: string; region: string };

export const onboardingStart = () => invoke<Start>("onboarding_start");
export const onboardingProgress = () => invoke<Progress>("onboarding_progress");
export const markDone = (part: "setup" | "intro" | "ai-skipped", done = true) => invoke<Progress>("onboarding_mark", { part, done });
export const setIntroChat = (chat: string) => invoke<void>("onboarding_set_intro_chat", { chat });
/** "Set up Wisp again" and "Meet Will again" in Settings: a window of their own. */
export const openOnboarding = (part: "setup" | "intro") => invoke<void>("onboarding_open", { part });
export const timeZones = () => invoke<Zone[]>("time_zones");
export const setTimeZone = (zone: string) => invoke<void>("set_time_zone", { zone });
export const setAutomaticTimeZone = (on: boolean) => invoke<void>("set_automatic_time_zone", { on });
export const wifiNetworks = () => invoke<Network[]>("wifi_networks");
export const wifiConnect = (ssid: string, password: string | null) => invoke<void>("wifi_connect", { ssid, password });
export const openWifiSettings = () => invoke<void>("open_wifi_settings");
export type Scheme = "light" | "dark" | "auto";
export type WispTheme = "follow" | "paper" | "night" | "forest" | "dusk";
export const setLook = (scheme: Scheme, theme: WispTheme, largeText: boolean) =>
  invoke<void>("set_look", { scheme, theme, largeText });
export const introSaveStyle = (style: string, ownWords: string, name: string) =>
  invoke<void>("intro_save_style", { style, ownWords, name });
export const introSaveAbout = (name: string, about: string) => invoke<void>("intro_save_about", { name, about });
export const introSaveUses = (uses: string[], ownWords: string) => invoke<void>("intro_save_uses", { uses, ownWords });
/** The desktop tour after setup (the shell's tour.js, D-7.06-8); `will`
 *  false when no AI is connected. False without the Wisp extension. */
export const startTour = (will: boolean) => invoke<boolean>("shell_start_tour", { will });
/** Meet Will's practice question, a notification at the top (D-7.06-9, D-2.05-10). */
export const startPractice = (session: string) => invoke<boolean>("shell_practice", { session });
export type PracticeAnswer = "waiting" | "allow" | "deny" | "gone";
export const practiceAnswer = (session: string) => invoke<PracticeAnswer>("shell_practice_answer", { session });
export const introTexts = (name: string) =>
  invoke<{ greeting: string; fallbacks: Record<IntroStep, string> }>("intro_texts", { name });

// --- Part 1: which pages ---------------------------------------------------

export type Page = "welcome" | "wifi" | "timezone" | "look" | "ai" | "ready";

/** The pages, in order (D-7.06-3, Standard): Wi-Fi only when offline with
 *  Wi-Fi hardware, Time zone only when it was never set. "Try the Super
 *  key" became the desktop tour after Ready (D-7.06-8). */
export function setupPages(start: Pick<Start, "online" | "wifi" | "timezone_needed">): Page[] {
  const pages: Page[] = ["welcome"];
  if (!start.online && start.wifi) pages.push("wifi");
  if (start.timezone_needed) pages.push("timezone");
  pages.push("look", "ai", "ready");
  return pages;
}

/** The steps the pill at the top names; the pages only shown when needed
 *  join them when they show. */
export const STEP_NAMES: Partial<Record<Page, string>> = {
  wifi: "Wi‑Fi",
  timezone: "Time zone",
  look: "Look",
  ai: "Connect AI",
};

/** Zones whose city, region or id start a word with what was typed. */
export function findZones(zones: Zone[], typed: string, max = 8): Zone[] {
  const q = typed.trim().toLowerCase();
  if (!q) return [];
  const words = (z: Zone) => `${z.city} ${z.region} ${z.id.replace(/[/_]/g, " ")}`.toLowerCase().split(/\s+/);
  const starts = zones.filter((z) => z.city.toLowerCase().startsWith(q));
  const rest = zones.filter((z) => !starts.includes(z) && words(z).some((w) => w.startsWith(q)));
  return [...starts, ...rest].slice(0, max);
}

// --- Part 2: Meet Will ------------------------------------------------------

export type IntroStep = "style" | "about" | "uses" | "careful" | "memory";
export const INTRO_STEPS: IntroStep[] = ["style", "about", "uses", "careful", "memory"];

export const STYLES = [
  { id: "calm", name: "Calm and short", sub: "Straight answers, no fluff." },
  { id: "friendly", name: "Friendly and warm", sub: "Chatty, explains things kindly." },
  { id: "professional", name: "Professional", sub: "Clear, formal and precise." },
  { id: "playful", name: "Playful", sub: "Jokes and a bit of fun." },
] as const;

export const USES = [
  "Work",
  "School",
  "Coding",
  "Writing",
  "Photos and design",
  "Games",
  "Music and video",
  "Learning about AI",
  "Everyday things",
] as const;

export const LEVELS = [
  { id: "careful", name: "Careful", sub: "I ask before almost everything." },
  { id: "balanced", name: "Balanced", sub: "I ask before anything risky. Most people pick this." },
  { id: "free", name: "Free", sub: "I only ask before deleting, admin steps and payments." },
] as const;

/** The first job Will offers at the end (D-7.06-7), from what Wisp is for. */
const IDEAS: Record<string, string> = {
  Work: "Every weekday at 8, tell me the weather",
  School: "Make me a study plan for this week",
  Coding: "Make me a small website about something I like",
  Writing: "Help me write a short, friendly email",
  "Photos and design": "Find a good app for editing photos",
  Games: "Find a few good free games for me",
  "Music and video": "Find a good app for playing music",
  "Learning about AI": "Show me three things you can do on this computer",
  "Everyday things": "Tidy up my Downloads folder",
};
const DEFAULT_IDEAS = ["Tidy up my Downloads folder", "Why is my computer slow?", "Show me three things you can do on this computer"];

export function firstJobs(uses: string[]): string[] {
  const out: string[] = [];
  for (const u of uses) {
    const idea = IDEAS[u];
    if (idea && !out.includes(idea)) out.push(idea);
  }
  for (const d of DEFAULT_IDEAS) if (!out.includes(d)) out.push(d);
  return out.slice(0, 3);
}

/** What the person "says" in the chat for an answer picked on a card. */
export function aboutLine(name: string, about: string): string {
  const parts = [name.trim() ? `Call me ${name.trim()}.` : "", about.trim()].filter(Boolean);
  return parts.join(" ") || "I’d rather not say.";
}

export function usesLine(uses: string[], own: string): string {
  const low = (t: string) => t.charAt(0).toLowerCase() + t.slice(1);
  const items = uses.map(low);
  const list = items.length > 1 ? `${items.slice(0, -1).join(", ")} and ${items[items.length - 1]}` : (items[0] ?? "");
  const mine = low(own.trim());
  const said = list && mine ? `${list}, plus ${mine}` : list || mine;
  return said ? `Mostly for: ${said}` : "A bit of everything.";
}
