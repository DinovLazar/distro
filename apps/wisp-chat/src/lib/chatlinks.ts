// The names on Will's links to old chats (Phase 6.04, D-6.04-1). An answer
// re-renders with every streamed word, so names are kept per chat id and
// asked for once: a name, null for a chat that is gone, or nothing while
// Will's engine can't be reached (the link keeps Will's own words).
import { chatsById } from "./engine";
import { chatName } from "./chats";

const names = new Map<string, string | null>();
const asking = new Map<string, Promise<void>>();

/** Words Will wrote for a link that still need the chat's name. */
export function isChatReference(text: string): boolean {
  return /^@session:\S+$/.test(text.trim());
}

/** Each id's chat name, null when the chat is gone; unknown ids are left out. */
export async function chatLinkNames(ids: string[]): Promise<Map<string, string | null>> {
  const wanted = [...new Set(ids)].filter((id) => !names.has(id));
  const fresh = wanted.filter((id) => !asking.has(id));
  if (fresh.length) {
    const ask = chatsById(fresh)
      .then((chats) => {
        const found = new Map(chats.map((c) => [c.id, chatName(c)]));
        for (const id of fresh) names.set(id, found.get(id) ?? null);
      })
      .catch(() => {})
      .finally(() => fresh.forEach((id) => asking.delete(id)));
    fresh.forEach((id) => asking.set(id, ask));
  }
  await Promise.all(wanted.map((id) => asking.get(id)).filter(Boolean));
  return new Map(ids.filter((id) => names.has(id)).map((id) => [id, names.get(id) ?? null]));
}

/** Forget a name (the chat was renamed or deleted here). */
export function forgetChatName(id: string): void {
  names.delete(id);
}
