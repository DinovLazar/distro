// How saved chats read in the chat list and on the new-chat screen (Phase 3.02).
import { splitAttachments } from "./attachments";
import type { ChatSummary } from "./engine";

/** The first message without its "[Attached …]" lines, on one line. */
export function chatPreview(c: ChatSummary): string {
  // A preview can stop half way through an "[Attached …]" line.
  const text = splitAttachments(c.preview ?? "").text.replace(/\[Attached [^\]]*$/, "");
  return text.replace(/\s+/g, " ").trim();
}

/** Will's name for the chat, or its first words until Will names it. */
export function chatName(c: ChatSummary): string {
  return c.title?.trim() || chatPreview(c) || "Untitled chat";
}

// Hermes's own doors, for chats started outside Wisp. Wisp's own chats
// (Super and this app) come through the API server and get no label.
const SOURCES: Record<string, string> = {
  api_server: "",
  cli: "Terminal",
  tui: "Terminal",
  oneshot: "Terminal",
  local: "Terminal",
  bluebubbles: "iMessage",
  whatsapp_cloud: "WhatsApp",
  whatsapp: "WhatsApp",
  msgraph_webhook: "Teams",
  cron: "Scheduled",
  webhook: "Webhook",
  sms: "SMS",
};

export function sourceLabel(source: string): string {
  if (!source) return "";
  if (source in SOURCES) return SOURCES[source];
  return source[0].toUpperCase() + source.slice(1).replace(/_/g, " ");
}

/** "14:02" today, "Tue" this week, "3 Dec" before that. */
export function whenLabel(seconds: number): string {
  if (!seconds) return "";
  const t = new Date(seconds * 1000);
  const now = new Date();
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  if (t.getTime() >= today) return t.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
  if (t.getTime() >= today - 6 * 86_400_000) return t.toLocaleDateString(undefined, { weekday: "short" });
  return t.toLocaleDateString(undefined, {
    day: "numeric",
    month: "short",
    year: t.getFullYear() === now.getFullYear() ? undefined : "numeric",
  });
}
