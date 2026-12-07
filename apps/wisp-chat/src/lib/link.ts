// Linked chats (Phase 3.02): keeps the taskbar dots in step with this app.
// The Rust side (src-tauri/src/link.rs) talks to the Wisp GNOME Shell
// extension over D-Bus; without it every call quietly does nothing.
import { invoke } from "@tauri-apps/api/core";

export type DotState = "working" | "needs-you" | "ready" | "seen" | "failed";

/** A run started here gets a dot too (D-3.02-2). */
export const shellStarted = (session: string, run: string, title: string) =>
  invoke<void>("shell_started", { session, run, title }).catch(() => {});

/** Which chat this window shows ("" for a new chat, or a chat id). */
export const shellViewing = (view: string, focused: boolean) =>
  invoke<void>("shell_viewing", { view, focused }).catch(() => {});

/** The run Will is still on in this chat, if the dots know one. */
export const shellActiveRun = (session: string) =>
  invoke<string | null>("shell_active_run", { session }).catch(() => null);

/** Bring another window that shows this chat forward; false if none does. */
export const shellFocusChat = (session: string) =>
  invoke<boolean>("shell_focus_chat", { session }).catch(() => false);

/** Grow this window by `side` CSS px on both sides, or give the room back
 *  (Phase 3.03). `width` is the window's width in CSS px, so the shell can
 *  turn CSS px into screen px at any display scale (GAP2-07). False when the
 *  shell can't, so the app does it itself. */
export const shellExtend = (on: boolean, side: number, width: number) =>
  invoke<boolean>("shell_extend", { on, side, width: Math.round(width) }).catch(() => false);

/** The dot state of every chat that has a dot. */
export async function shellStates(): Promise<Map<string, DotState>> {
  try {
    const list = JSON.parse(await invoke<string>("shell_states")) as { session: string; state: DotState }[];
    return new Map(list.map((c) => [c.session, c.state]));
  } catch {
    return new Map();
  }
}
