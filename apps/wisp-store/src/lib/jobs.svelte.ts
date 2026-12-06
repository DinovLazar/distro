// Installs, removals and updates in progress, kept outside the pages so a
// download carries on (and shows) after you leave its page.
import { errorText, type Done, type Progress } from "./api";

export type Action = "install" | "remove" | "update";

export interface Job {
  action: Action;
  progress: Progress;
}

export const jobs: Record<string, Job> = $state({});
/** What finished, for its page to pick up: key → done or the error text. */
export const results: Record<string, { ok: boolean; text: string; done?: Done }> = $state({});

export const toast = $state({ text: "", id: 0 });

export function say(text: string) {
  toast.text = text;
  toast.id += 1;
  const id = toast.id;
  setTimeout(() => {
    if (toast.id === id) toast.text = "";
  }, 4200);
}

export function key(kind: string, id: string) {
  return `${kind}:${id}`;
}

/** Run one job; at most one per item at a time. */
export async function run(
  k: string,
  action: Action,
  work: (on: (p: Progress) => void) => Promise<Done>,
): Promise<boolean> {
  if (jobs[k]) return false;
  delete results[k];
  jobs[k] = { action, progress: { percent: null, text: action === "remove" ? "Removing" : "Getting ready" } };
  try {
    const done = await work((p) => {
      if (jobs[k]) jobs[k].progress = { percent: p.percent ?? jobs[k].progress.percent, text: p.text || jobs[k].progress.text };
    });
    results[k] = { ok: true, text: done.message, done };
    return true;
  } catch (e) {
    results[k] = { ok: false, text: errorText(e) };
    return false;
  } finally {
    delete jobs[k];
  }
}
