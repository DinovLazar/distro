// Projects (Phase 4.02): a project is a folder with its chats (D-4.02-1).
// A project has its own New chat, and any chat can be moved in or out
// from its menu (D-4.02-2). The list lives on the Rust side
// (src-tauri/src/projects.rs), which also tells Will the project's folder
// and notes in each of its chats.
import { invoke } from "@tauri-apps/api/core";

export type Project = {
  id: string;
  name: string;
  /** Its folder, where Will keeps the project's documents and code. */
  folder: string;
  /** What Will is told in every chat of the project. */
  notes: string;
  /** Its chats (Hermes ids), the newest added first. */
  chats: string[];
  created: number;
  /** "will" when Will made it for a chat (Phase 6.02). */
  made_by?: string;
};

export const listProjects = () => invoke<Project[]>("list_projects");
/** A new folder in the projects folder, or (`folder`) one the user picked (Phase 6.02). */
export const createProject = (name: string, folder: string | null = null) =>
  invoke<Project>("create_project", { name, folder });
/** The projects folder, "~/Projects" (Phase 6.02). */
export const projectsFolder = () => invoke<string>("projects_folder");
/** Whether Will makes a project on his own when a chat turns into new work (Phase 6.02). */
export const willMakesProjects = () => invoke<boolean>("will_makes_projects");
export const setWillMakesProjects = (on: boolean) => invoke<void>("set_will_makes_projects", { on });
export const renameProject = (id: string, name: string) => invoke<Project>("rename_project", { id, name });
export const setProjectNotes = (id: string, notes: string) => invoke<void>("set_project_notes", { id, notes });
/** The project goes; its chats and its folder stay. */
export const deleteProject = (id: string) => invoke<void>("delete_project", { id });
/** Into a project, or (null) into none. */
export const moveChat = (chat: string, project: string | null) => invoke<void>("move_chat", { chat, project });
export const openProjectFolder = (id: string) => invoke<void>("open_project_folder", { id });

/** The project a chat is in, if any. */
export function projectOf(projects: Project[], chat: string | null): Project | null {
  if (!chat) return null;
  return projects.find((p) => p.chats.includes(chat)) ?? null;
}

/** "~/Projects/Garden" for "/home/lazar/Projects/Garden". */
export function shortPath(path: string): string {
  return path.replace(/^\/(home|var\/home)\/[^/]+(?=\/|$)/, "~");
}

/** "No chats", "1 chat", "4 chats". */
export function chatCount(n: number): string {
  return n === 0 ? "No chats yet" : n === 1 ? "1 chat" : `${n} chats`;
}
