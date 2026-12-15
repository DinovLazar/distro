// The window's side of the link to Will's engine. The Rust side
// (src-tauri/src/engine.rs) holds the key and does the HTTP.
import { Channel, invoke } from "@tauri-apps/api/core";
import type { ModelChoice } from "./models";

export type EngineError = {
  kind: "not-set-up" | "offline" | "failed";
  message: string;
};

export type EngineEvent = { event: string; [key: string]: unknown };

export type Attachment = {
  path: string;
  name: string;
  kind: "file" | "folder" | "image";
};

export type StoredMessage = { role: "user" | "assistant"; text: string; images: number };

export function asEngineError(e: unknown): EngineError {
  if (e && typeof e === "object" && "kind" in e) return e as EngineError;
  return { kind: "failed", message: String(e) };
}

export const unfollowRuns = () => invoke<void>("unfollow_runs");
export const engineStatus = () => invoke<void>("engine_status");
/** What to show first: `wisp-chat --chat <id> [--run <id>]`, `--all`, or a new chat. */
/** How the app was opened: a chat, all chats, or a skill recording that
 *  just stopped (`--recording <id>`, Phase 4.07). */
export type Launch = {
  chat: string | null;
  run: string | null;
  list: boolean;
  recording: string | null;
  /** `--setup`: the first-run setup, full screen (Phase 7.06). */
  setup: boolean;
  /** `--intro`: Meet Will (D-7.06-6). */
  intro: boolean;
  /** With `--intro`, from the desktop tour (D-7.06-8): the chat id whose
   *  dot already shows, and the first message typed in the Super bar. */
  intro_chat: string | null;
  hello: string | null;
};
export const launch = () => invoke<Launch>("launch");
export const newChatId = () => invoke<string>("new_chat_id");
export const describePaths = (paths: string[]) => invoke<Attachment[]>("describe_paths", { paths });
export const imagePreview = (path: string) => invoke<string>("image_preview", { path });
export const chatTitle = (sessionId: string) => invoke<string | null>("chat_title", { sessionId });
export const loadChat = (sessionId: string) =>
  invoke<{ title: string | null; messages: StoredMessage[] }>("load_chat", { sessionId });
export const stopRun = (runId: string) => invoke<void>("stop_run", { runId });
export const answerApproval = (
  runId: string,
  requestId: string | null,
  generation: number | null,
  choice: "once" | "always" | "deny",
) => invoke<boolean>("answer_approval", { runId, requestId, generation, choice });

export function sendMessage(
  sessionId: string,
  text: string,
  images: string[],
  choice: ModelChoice,
  onEvent: (e: EngineEvent) => void,
  /** Meet Will (D-7.06-6): the question just answered; Will then hears
   *  Wisp's fixed words for what to say next. */
  introStep: string | null = null,
): Promise<string> {
  const channel = new Channel<EngineEvent>();
  channel.onmessage = onEvent;
  return invoke<string>("send_message", { sessionId, text, images, choice: { ...choice }, introStep, onEvent: channel });
}

export const voiceStart = () => invoke<void>("voice_start");
export const voiceStop = () => invoke<string>("voice_stop");
export const voiceCancel = () => invoke<void>("voice_cancel");

// --- Linked chats (Phase 3.02) ---------------------------------------------

export type RunInfo = { session_id: string | null; live: boolean };
export const runStatus = (runId: string) => invoke<RunInfo | null>("run_status", { runId });

/** Follow a run already going: its events replay from the start. */
export function followRun(runId: string, onEvent: (e: EngineEvent) => void): Promise<void> {
  const channel = new Channel<EngineEvent>();
  channel.onmessage = onEvent;
  return invoke<void>("follow_run", { runId, onEvent: channel });
}

export type ChatSummary = {
  id: string;
  title: string | null;
  preview: string;
  last_active: number; // seconds
  source: string;
  /** Kept at the top of the list (Phase 4.02). */
  pinned: boolean;
};
export const listChats = (offset: number, limit: number) =>
  invoke<{ chats: ChatSummary[]; more: boolean }>("list_chats", { offset, limit });

// --- Old chats (Phase 4.02) --------------------------------------------------

export const renameChat = (sessionId: string, title: string) => invoke<void>("rename_chat", { sessionId, title });
export const pinChat = (sessionId: string, pinned: boolean) => invoke<void>("pin_chat", { sessionId, pinned });
/** Deletes the chat for good, and takes it out of its project. */
export const deleteChat = (sessionId: string) => invoke<void>("delete_chat", { sessionId });
/** Try again / Edit (D-3.01-8): take the last message and Will's answer out of the chat; gives back the message text. */
export const undoLastTurn = (sessionId: string) => invoke<string>("undo_last_turn", { sessionId });

/** A chat's goal (D-3.01-9): Will keeps going until a judge says it is met. */
export interface ChatGoal {
  text: string;
  status: "active" | "paused" | "done";
  turns: number;
  max_turns: number;
  reason: string;
}
/** A chat's loop (D-3.01-9): a task Will repeats in the chat. */
export interface ChatLoop {
  prompt: string;
  status: "active" | "paused" | "done";
  every: string; // "10m", "" when Will paces himself
  runs: number;
  times: number;
  until: string;
  next_in: number | null; // seconds
  reason: string;
}
export interface ChatAutomation {
  goal: ChatGoal | null;
  loop: ChatLoop | null;
}
/** The chat's goal and loop; with an action, pause, resume or stop one first. */
export const chatAutomation = (
  sessionId: string,
  action: "pause" | "resume" | "stop" | null = null,
  kind: "goal" | "loop" | null = null,
) => invoke<ChatAutomation>("chat_automation", { sessionId, action, kind });
/** These chats, newest first, however old (a project's page). */
export const chatsById = (ids: string[]) => invoke<ChatSummary[]>("chats_by_id", { ids });
