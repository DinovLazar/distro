// What the chat shows: the user's messages and Will's answers.
import type { Approval } from "./approval";
import type { Attachment } from "./engine";

export type UserTurn = {
  id: number;
  role: "user";
  text: string;
  items: Attachment[];
  previews: Record<string, string>;
};

/** Will's answer, in the order it happened: words, then a question, then more words. */
export type WillPart = { kind: "text"; text: string } | { kind: "approval"; approval: Approval };

export type WillTurn = {
  id: number;
  role: "will";
  parts: WillPart[];
  /** the next words start a new paragraph (Will just used a tool) */
  breakNext: boolean;
  status: "thinking" | "streaming" | "done" | "error" | "stopped";
  activity: string | null;
  error?: string;
  runId?: string;
};

export type Turn = UserTurn | WillTurn;

export function willText(turn: WillTurn): string {
  return turn.parts.map((p) => (p.kind === "text" ? p.text : "")).join("");
}

export function addWillText(turn: WillTurn, text: string) {
  const last = turn.parts[turn.parts.length - 1];
  if (last?.kind === "text") {
    if (turn.breakNext && last.text.trim()) last.text += "\n\n";
    last.text += text;
  } else {
    turn.parts.push({ kind: "text", text });
  }
  turn.breakNext = false;
}

export function willApprovals(turn: WillTurn): Approval[] {
  return turn.parts.flatMap((p) => (p.kind === "approval" ? [p.approval] : []));
}
