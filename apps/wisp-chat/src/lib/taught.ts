// Undo for the skill Will saves when taught a recording (D-4.07-5). Just
// before the lesson goes, the app keeps the skill as it is; once the chat
// has its id, that copy is tied to it. The chat then shows the skill Will
// saved, with View and Undo. The work happens in src-tauri/src/taught.rs.
import { invoke } from "@tauri-apps/api/core";

export type TaughtSkill = {
  /** The skill's folder name, as Will was asked to save it. */
  skill: string;
  name: string;
  description: string;
  /** Will saved it in this chat: it is there, and new or changed. */
  saved: boolean;
  undone: boolean;
  /** It was there before this chat (Undo puts the old one back). */
  updated: boolean;
};

/** Keep the skill as it is now; gives a token for `bindSkillUndo`. */
export const prepareSkillUndo = (skill: string) => invoke<string>("prepare_skill_undo", { skill });
export const bindSkillUndo = (token: string, chat: string) => invoke<void>("bind_skill_undo", { token, chat });
export const taughtSkill = (chat: string) => invoke<TaughtSkill | null>("taught_skill", { chat });
export const undoTaughtSkill = (chat: string) => invoke<TaughtSkill>("undo_taught_skill", { chat });
export const openTaughtSkill = (chat: string) => invoke<void>("open_taught_skill", { chat });
