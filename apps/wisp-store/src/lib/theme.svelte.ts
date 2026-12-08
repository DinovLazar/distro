// Wisp's themes (D-7.04-7). The app side (src-tauri/src/appearance.rs)
// says which theme to show; this puts it on <html> as data-wisp-theme
// (nothing for Wisp Paper), where design/tokens/tokens.css picks it up,
// and follows every change: a pick in Settings, here or in another Wisp
// window, or GNOME's Light/Dark switch. The same file is in wisp-store.

import { invoke } from "@tauri-apps/api/core";
import { listen } from "@tauri-apps/api/event";

export type ThemeName = "paper" | "night" | "forest" | "dusk";
export type Appearance = {
  /** "follow" (GNOME's Light/Dark) or one theme. */
  setting: "follow" | ThemeName;
  /** The theme on screen now. */
  theme: ThemeName;
  system_dark: boolean;
};

export const appearance = $state<Appearance>({ setting: "follow", theme: "paper", system_dark: false });

function apply(a: Appearance) {
  Object.assign(appearance, a);
  const root = document.documentElement;
  if (a.theme === "paper") delete root.dataset.wispTheme;
  else root.dataset.wispTheme = a.theme;
}

/** Called once at start, before the first screen is drawn. */
export async function startTheme() {
  try {
    apply(await invoke<Appearance>("appearance_get"));
  } catch {
    // Outside the app (tests, a browser preview): Wisp Paper.
  }
  try {
    await listen<Appearance>("wisp-appearance", (e) => apply(e.payload));
  } catch {
    // no event system: keep the first theme
  }
}

/** Pick "follow" or a theme. Every Wisp window and the shell follow. */
export async function setTheme(setting: Appearance["setting"]) {
  apply(await invoke<Appearance>("appearance_set", { setting }));
}
