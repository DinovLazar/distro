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

export const engineStatus = () => invoke<void>("engine_status");
export const initialChat = () => invoke<string | null>("initial_chat");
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
): Promise<string> {
  const channel = new Channel<EngineEvent>();
  channel.onmessage = onEvent;
  return invoke<string>("send_message", { sessionId, text, images, choice: { ...choice }, onEvent: channel });
}

export const voiceStart = () => invoke<void>("voice_start");
export const voiceStop = () => invoke<string>("voice_stop");
export const voiceCancel = () => invoke<void>("voice_cancel");
