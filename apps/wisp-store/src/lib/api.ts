// What the store's Rust side offers the window (src-tauri/src/lib.rs).
import { Channel, invoke } from "@tauri-apps/api/core";

export type Kind = "app" | "skill" | "extension" | "plugin";
export type Source = "flathub" | "distro" | "hub" | "gnome" | "hermes";

export interface Card {
  kind: Kind;
  id: string;
  name: string;
  summary: string;
  icon: string;
  source: Source;
  by: string;
  verified: boolean;
}

export interface Platform {
  wisp: boolean;
  hermes: boolean;
  gnome_shell: string;
  distro: string;
  packages: "packagekit" | "rpm-ostree" | "";
  image_based: boolean;
  flatpak: boolean;
}

export interface AppDetails {
  id: string;
  name: string;
  summary: string;
  description: string;
  icon: string;
  developer: string;
  license: string;
  homepage: string;
  screenshots: string[];
  version: string;
  released: number;
  source: Source;
  download_size: number;
  installed_size: number;
  verified: boolean;
  categories: string[];
  package: string;
}

export interface State {
  installed: boolean;
  update: boolean;
  pending_restart: boolean;
  can_open: boolean;
}

export interface Progress {
  percent: number | null;
  text: string;
}

export interface Done {
  restart: boolean;
  relogin: boolean;
  message: string;
}

export interface Installed extends Card {
  version: string;
  locked: boolean;
  pending_restart: boolean;
}

export interface Update extends Card {
  from: string;
  to: string;
  automatic: boolean;
}

export interface SkillDetails {
  identifier: string;
  name: string;
  description: string;
  hub: string;
  trust: string;
  tags: string[];
  link: string;
  text: string;
  license: string;
}

export interface ExtensionDetails {
  uuid: string;
  name: string;
  description: string;
  creator: string;
  icon: string;
  screenshot: string;
  homepage: string;
  page: string;
  downloads: number;
  version: string;
}

export interface PluginDetails {
  name: string;
  title: string;
  description: string;
  category: string;
  tier: string;
  maintainer: string;
  version: string;
  repo: string;
  docs: string;
  screenshots: string[];
  tools: string[];
  too_new: boolean;
  icon: string;
}

export type Added =
  | { kind: "installed"; message: string }
  | { kind: "saved"; message: string }
  | { kind: "needs-ok"; message: string }
  | { kind: "blocked"; message: string };

/** What a store link or install file opens (Phase 5.03). */
export type Opened =
  | { kind: "app"; card: Card }
  | { kind: "elsewhere"; name: string; icon: string; reason: string; app: string; file: string; can_hand_off: boolean };

export interface StoreError {
  kind: "offline" | "unavailable" | "cancelled" | "failed";
  message: string;
}

/** The sentence to show for anything a command threw. */
export function errorText(e: unknown): string {
  if (e && typeof e === "object" && "message" in e) return String((e as StoreError).message);
  return String(e);
}

function progressChannel(on: (p: Progress) => void): Channel<Progress> {
  const ch = new Channel<Progress>();
  ch.onmessage = on;
  return ch;
}

export const api = {
  platform: () => invoke<Platform>("platform"),
  home: () => invoke<{ popular: Card[]; trending: Card[]; new: Card[] }>("home"),
  categoryApps: (category: string, page: number) =>
    invoke<{ apps: Card[]; pages: number; distro: Card[] }>("category_apps", { category, page }),
  searchApps: (query: string) => invoke<Card[]>("search_apps", { query }),
  appDetails: (id: string, source: string) => invoke<AppDetails>("app_details", { id, source }),
  appState: (id: string, source: string, pkg = "") => invoke<State>("app_state", { id, source, package: pkg }),
  installApp: (id: string, source: string, pkg: string, on: (p: Progress) => void) =>
    invoke<Done>("install_app", { id, source, package: pkg, progress: progressChannel(on) }),
  removeApp: (id: string, source: string, pkg: string, on: (p: Progress) => void) =>
    invoke<Done>("remove_app", { id, source, package: pkg, progress: progressChannel(on) }),
  openApp: (id: string, source: string) => invoke<void>("open_app", { id, source }),

  skillsHome: () => invoke<{ official: Card[]; trusted: Card[]; community: Card[] }>("skills_home"),
  searchSkills: (query: string) => invoke<Card[]>("search_skills", { query }),
  skillDetails: (identifier: string) => invoke<SkillDetails>("skill_details", { identifier }),
  skillInstalled: (identifier: string) => invoke<boolean>("skill_installed", { identifier }),
  installSkill: (identifier: string, anyway: boolean, folder: string | null) =>
    invoke<Added>("install_skill", { identifier, anyway, folder }),
  removeSkill: (identifier: string) => invoke<Done>("remove_skill", { identifier }),

  addonsHome: () => invoke<{ desktop: Card[] | null; plugins: Card[] | null }>("addons_home"),
  searchAddons: (query: string) => invoke<{ desktop: Card[]; plugins: Card[] }>("search_addons", { queryText: query }),
  extensionDetails: (uuid: string) => invoke<ExtensionDetails>("extension_details", { uuid }),
  extensionInstalled: (uuid: string) => invoke<boolean>("extension_installed", { uuid }),
  installExtension: (uuid: string) => invoke<Done>("install_extension", { uuid }),
  removeExtension: (uuid: string) => invoke<Done>("remove_extension", { uuid }),
  pluginDetails: (name: string) => invoke<PluginDetails>("plugin_details", { name }),
  pluginInstalled: (name: string) => invoke<boolean>("plugin_installed", { name }),
  installPlugin: (name: string) => invoke<Done>("install_plugin", { name }),
  removePlugin: (name: string) => invoke<Done>("remove_plugin", { name }),

  installed: () => invoke<{ apps: Installed[]; skills: Installed[]; addons: Installed[] }>("installed"),
  updates: () => invoke<{ items: Update[]; note: string }>("updates"),
  updateItem: (kind: Kind, id: string, on: (p: Progress) => void) =>
    invoke<Done>("update_item", { kind, id, progress: progressChannel(on) }),
  updateAll: (on: (p: Progress) => void) => invoke<Done>("update_all", { progress: progressChannel(on) }),
  removeItem: (kind: Kind, id: string, source: string, on: (p: Progress) => void) =>
    invoke<Done>("remove_item", { kind, id, source, progress: progressChannel(on) }),

  sendToAgent: (kind: Kind, name: string, id: string) =>
    invoke<"to-will" | "copied">("send_to_agent", { kind, name, id }),

  startupLinks: () => invoke<string[]>("startup_links"),
  openLink: (link: string) => invoke<Opened>("open_link", { link }),
  openElsewhere: (app: string, file: string) => invoke<void>("open_elsewhere", { app, file }),
};

/** Flathub's main categories, in the order its own site shows them. */
export const CATEGORIES: { id: string; name: string; icon: string }[] = [
  { id: "audiovideo", name: "Audio & Video", icon: "music" },
  { id: "development", name: "Developer Tools", icon: "code" },
  { id: "education", name: "Education", icon: "school" },
  { id: "game", name: "Games", icon: "game" },
  { id: "graphics", name: "Graphics & Photography", icon: "image" },
  { id: "network", name: "Networking", icon: "globe" },
  { id: "office", name: "Productivity", icon: "office" },
  { id: "science", name: "Science", icon: "science" },
  { id: "system", name: "System", icon: "system" },
  { id: "utility", name: "Utilities", icon: "tool" },
];

export function sizeText(bytes: number): string {
  if (!bytes) return "";
  if (bytes < 1e6) return `${Math.max(1, Math.round(bytes / 1e3))} kB`;
  if (bytes < 1e9) return `${(bytes / 1e6).toFixed(bytes < 1e7 ? 1 : 0)} MB`;
  return `${(bytes / 1e9).toFixed(1)} GB`;
}
