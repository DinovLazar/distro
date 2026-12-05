// Files and folders travel to Will as plain lines under the message, so the
// chat history stays readable everywhere (Will opens them with its own file
// tools). Pictures also go along as image parts a vision model can see.
import type { Attachment } from "./engine";

const LINE = /^\[Attached (file|folder|image): (.+)\]$/;
// Hermes adds its own copy of every picture under the message.
const HERMES_IMAGE = /^\[Image attached at: (.+)\]$/;
const PLACEHOLDER = /^\[(screenshot|image)\]$/;

export function withAttachments(text: string, items: Attachment[]): string {
  if (!items.length) return text;
  const lines = items.map((a) => `[Attached ${a.kind}: ${a.path}]`);
  return [text.trim(), lines.join("\n")].filter(Boolean).join("\n\n");
}

/** Split a stored message back into its words and its attachments. */
export function splitAttachments(text: string): { text: string; items: Attachment[] } {
  const items: Attachment[] = [];
  const hermesCopies: Attachment[] = [];
  const kept: string[] = [];
  const named = (path: string) => path.split("/").filter(Boolean).pop() ?? path;
  for (const line of text.split("\n")) {
    const trimmed = line.trim();
    const m = trimmed.match(LINE);
    const copy = trimmed.match(HERMES_IMAGE);
    if (m) items.push({ kind: m[1] as Attachment["kind"], path: m[2], name: named(m[2]) });
    else if (copy) hermesCopies.push({ kind: "image", path: copy[1], name: named(copy[1]) });
    else if (!PLACEHOLDER.test(trimmed)) kept.push(line);
  }
  // Pictures sent from somewhere else only have Hermes's copy: show that.
  if (!items.some((i) => i.kind === "image")) items.push(...hermesCopies);
  return { text: kept.join("\n").trim(), items };
}
