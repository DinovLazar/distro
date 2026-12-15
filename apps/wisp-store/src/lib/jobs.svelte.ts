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
export const results: Record<string, { ok: boolean; text: string; done?: Done; action?: Action }> = $state({});
/**
 * What a screen reader hears about each job: once when it starts, once
 * about halfway and once when it ends (the result). Never every percent,
 * which would drown out everything else (A11Y-15).
 */
export const spoken: Record<string, string> = $state({});

export const toast = $state({ text: "", id: 0, error: false });

/**
 * A short message at the bottom of the window. Plain ones go after about
 * 4 s; errors stay until closed, so there is time to read them (A11Y-15).
 */
export function say(text: string, error = false) {
  toast.text = text;
  toast.error = error;
  toast.id += 1;
  if (error) return;
  const id = toast.id;
  setTimeout(() => {
    if (toast.id === id) toast.text = "";
  }, 4200);
}

/** Closes the message (an error's Close button). */
export function dismiss() {
  toast.text = "";
  toast.error = false;
}

export function key(kind: string, id: string) {
  return `${kind}:${id}`;
}

const VERB: Record<Action, string> = { install: "Installing", remove: "Removing", update: "Updating" };
const FINISHED: Record<Action, string> = { install: "Added", remove: "Removed", update: "Updated" };

/** "Installing GIMP": what a job is doing, in words. */
export function doing(action: Action, name = "") {
  return name ? `${VERB[action]} ${name}` : VERB[action];
}

/**
 * The note a finished job leaves on its page when it needs a restart or a
 * new login, or "". One place for the words, so what is shown and what a
 * screen reader hears can't drift apart.
 */
export function finishNote(done: Done, action: Action = "install"): string {
  // A removal can need a restart too (a Fedora package on an image-based PC).
  if (done.restart) return `${FINISHED[action]}. Restart the computer to finish.`;
  if (done.relogin) return "Done. Log out and back in to see it.";
  return "";
}

/** The words for a job that worked; an install's match the note its page shows. */
function doneText(action: Action, done: Done, name: string) {
  const note = finishNote(done, action);
  if (note) return note;
  if (action === "install" && done.message) return done.message;
  const what = { install: "is installed", remove: "is removed", update: "is up to date" }[action];
  const said = name ? `${name} ${what}.` : "Done.";
  return done.message ? `${said} ${done.message}` : said;
}

/** Run one job; at most one per item at a time. `name` is for the words a screen reader hears. */
export async function run(
  k: string,
  action: Action,
  work: (on: (p: Progress) => void) => Promise<Done>,
  name = "",
): Promise<boolean> {
  if (Object.keys(jobs).length) { say("Another change is running. Wait for it to finish.", true); return false; }
  delete results[k];
  jobs[k] = { action, progress: { percent: null, text: action === "remove" ? "Removing" : "Getting ready" } };
  spoken[k] = doing(action, name);
  let halfway = false;
  try {
    const done = await work((p) => {
      if (!jobs[k]) return;
      jobs[k].progress = { percent: p.percent ?? jobs[k].progress.percent, text: p.text || jobs[k].progress.text };
      const percent = jobs[k].progress.percent;
      if (!halfway && percent !== null && percent >= 50 && percent < 100) {
        halfway = true;
        spoken[k] = `${doing(action, name)}, about halfway`;
      }
    });
    results[k] = { ok: true, text: done.message, done, action };
    spoken[k] = doneText(action, done, name);
    return true;
  } catch (e) {
    results[k] = { ok: false, text: errorText(e) };
    // An empty error is a question the page asks instead (a skill's safety check).
    spoken[k] = results[k].text;
    return false;
  } finally {
    delete jobs[k];
  }
}
