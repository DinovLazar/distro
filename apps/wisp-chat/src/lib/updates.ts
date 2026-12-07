// Settings > Updates (D-1.02-4; GAP1-05, GAP1-12): which Wisp build this is,
// and "Go back to the previous Wisp" (src-tauri/src/updates.rs). Going back
// asks for an administrator's password, starts at the next restart, and
// never happens by itself.
import { invoke } from "@tauri-apps/api/core";

/** The running build; all null in a development build. */
export type WispBuild = {
  build_date: string | null;
  commit: string | null;
  engine_version: string | null;
};

/** One Wisp build on this PC. Older builds have only version and timestamp. */
export type BuildInfo = {
  build_date: string | null;
  commit: string | null;
  version: string | null;
  /** Seconds since 1970. */
  timestamp: number | null;
};

export type GoBackPreview = {
  version: number;
  can_go_back: boolean;
  /** Going back is already set for the next restart. */
  going_back: boolean;
  current: BuildInfo | null;
  previous: BuildInfo | null;
  /** The previous Wisp is the newer one: the user went back before. */
  previous_is_newer: boolean;
  /** An update waiting for a restart, which going back drops. */
  staged_update: boolean;
  /** System settings changed since this Wisp was made, which going back forgets. */
  forgets: string[];
  /** Apps the previous Wisp may remove (Flatpak ids). */
  apps_removed: string[];
  /** The same apps by name, in the same order; empty from an older wisp-go-back. */
  apps_removed_names?: string[];
};

export const wispBuild = () => invoke<WispBuild>("wisp_build");
export const goBackPreview = () => invoke<GoBackPreview>("go_back_preview");
/** true: Wisp goes back at the next restart. false: the password dialog was closed, nothing changed. */
export const goBack = () => invoke<boolean>("go_back");
/** GNOME's own restart dialog, which takes care of unsaved work. */
export const restartNow = () => invoke<void>("restart_now");

/** A build's day, like "6 December 2026", or null when it isn't known. */
export function buildDay(build: { build_date: string | null; timestamp?: number | null } | null): string | null {
  if (!build) return null;
  const raw = build.build_date?.trim() ?? "";
  let day: Date | null = null;
  // A plain date is that day here, not midnight UTC.
  const plain = /^(\d{4})-?(\d{2})-?(\d{2})$/.exec(raw);
  if (plain) day = new Date(Number(plain[1]), Number(plain[2]) - 1, Number(plain[3]));
  else if (raw) day = new Date(raw);
  if (day && Number.isNaN(day.getTime())) day = null;
  if (!day && build.timestamp) day = new Date(build.timestamp * 1000);
  if (!day) return raw || null;
  // The same form wisp-go-back uses in what going back forgets.
  return `${day.getDate()} ${day.toLocaleString("en", { month: "long" })} ${day.getFullYear()}`;
}
