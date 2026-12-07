// Keyboard and screen-reader helpers for the Wisp app (audit batch E:
// A11Y-04, A11Y-13, A11Y-15, CHF-14, CHF-15). A .svelte.ts file, because
// the announcer's text is $state.
//   - announce(): App mounts two live regions once and only their text
//     changes; text that is already there when a region appears is usually
//     not read.
//   - menu: role=menu popups. Focus moves in, the arrow keys, Home and End
//     move, Escape closes, and focus goes back when the menu goes.
//   - popover: small non-modal dialogs. Focus moves in, Escape closes, focus
//     goes back. No trap: Tab can leave.
//   - roving: one tab stop per radiogroup; the arrow keys move and pick.
import { tick } from "svelte";

/** What App's live regions say. */
export const live = $state({ polite: "", assertive: "" });

/** Tell screen readers something. The region empties first and the words
 *  come on the next frame, so the same words twice are read twice. */
export function announce(text: string, urgency: "polite" | "assertive" = "polite") {
  live[urgency] = "";
  requestAnimationFrame(() => (live[urgency] = text));
}

/** The first sentence of Will's answer, as plain words for a screen reader:
 *  Markdown marks and code blocks out, at most `max` characters. */
export function firstSentence(markdown: string, max = 120): string {
  const plain = markdown
    .replace(/```[\s\S]*?(```|$)/g, " ")
    .replace(/`([^`]*)`/g, "$1")
    .replace(/!?\[([^\]]*)\]\([^)]*\)/g, "$1")
    .replace(/^[ \t]*(>+|#+|[-*+]|\d+[.)])[ \t]+/gm, "")
    .replace(/\*\*|__|\*|~~/g, "")
    .replace(/\s+/g, " ")
    .trim();
  const sentence = plain.match(/^.*?[.!?](?=\s|$)/)?.[0] ?? plain;
  return sentence.length > max ? `${sentence.slice(0, max - 1).trimEnd()}…` : sentence;
}

const FOCUSABLE =
  'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

/**
 * Gives focus back when a popup goes, but only if it was still inside, or
 * was lost because the popup's parts went away (WebKit then drops it on the
 * page). `target()` undefined: whatever had focus when the popup opened;
 * null: the caller puts focus somewhere itself.
 */
function keeper(node: HTMLElement, target: () => HTMLElement | null | undefined) {
  const before = document.activeElement instanceof HTMLElement ? document.activeElement : null;
  let inside = node.contains(document.activeElement);
  const onIn = () => (inside = true);
  const onOut = (e: FocusEvent) => {
    // No relatedTarget: focus went nowhere (a part went, the popup is
    // fading out, the window lost focus). Only a move elsewhere counts.
    const to = e.relatedTarget as Node | null;
    if (to && !node.contains(to)) inside = false;
  };
  node.addEventListener("focusin", onIn);
  node.addEventListener("focusout", onOut);
  return () => {
    node.removeEventListener("focusin", onIn);
    node.removeEventListener("focusout", onOut);
    const to = target() === undefined ? before : target();
    const now = document.activeElement;
    const lost = !now || now === document.body || node.contains(now);
    if (to?.isConnected && inside && lost) to.focus();
  };
}

export type MenuOptions = {
  /** Escape: close the menu (or go back a step). */
  onClose?: () => void;
  /** Where focus goes back to (see keeper). */
  returnTo?: HTMLElement | null;
  /** Changes when the menu shows other items: the first one gets focus. */
  view?: unknown;
};

/** A role=menu popup, from ChatMenu's own keys (A11Y-13, CHF-14). */
export function menu(node: HTMLElement, options: MenuOptions = {}) {
  let opts = options;
  let view = opts.view;
  const release = keeper(node, () => opts.returnTo);
  const items = () => [...node.querySelectorAll<HTMLElement>('[role^="menuitem"]:not([disabled])')];
  // A step without items (a "Delete this?" question) starts on its first button.
  const first = () => {
    if (node.isConnected) (items()[0] ?? node.querySelector<HTMLElement>(FOCUSABLE))?.focus();
  };
  const onKey = (e: KeyboardEvent) => {
    if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      opts.onClose?.();
      return;
    }
    const list = items();
    if (!list.length) return;
    const i = list.indexOf(document.activeElement as HTMLElement);
    let next: number;
    if (e.key === "ArrowDown") next = i < 0 ? 0 : (i + 1) % list.length;
    else if (e.key === "ArrowUp") next = i < 0 ? list.length - 1 : (i - 1 + list.length) % list.length;
    else if (e.key === "Home") next = 0;
    else if (e.key === "End") next = list.length - 1;
    else return;
    e.preventDefault();
    list[next].focus();
  };
  node.addEventListener("keydown", onKey);
  first();
  return {
    update(next: MenuOptions) {
      opts = next;
      if (next.view !== view) {
        view = next.view;
        tick().then(first);
      }
    },
    destroy() {
      node.removeEventListener("keydown", onKey);
      release();
    },
  };
}

export type PopoverOptions = {
  /** Escape closes it. */
  onClose?: () => void;
  /** Where focus goes back to (see keeper). */
  returnTo?: HTMLElement | null;
  /** The part to focus first, such as the selected item; else the first control. */
  initial?: string;
};

/** A small non-modal dialog (A11Y-13, CHF-14). Give it tabindex="-1", so it
 *  can take focus itself while it has nothing else to focus yet. */
export function popover(node: HTMLElement, options: PopoverOptions = {}) {
  let opts = options;
  const release = keeper(node, () => opts.returnTo);
  const onKey = (e: KeyboardEvent) => {
    if (e.key !== "Escape") return;
    e.preventDefault();
    e.stopPropagation();
    opts.onClose?.();
  };
  node.addEventListener("keydown", onKey);
  // After this update, so radiogroups inside have their tab stops.
  tick().then(() => {
    if (!node.isConnected) return;
    const start =
      (opts.initial ? node.querySelector<HTMLElement>(opts.initial) : null) ??
      node.querySelector<HTMLElement>(FOCUSABLE) ??
      node;
    start.focus();
  });
  return {
    update(next: PopoverOptions) {
      opts = next;
    },
    destroy() {
      node.removeEventListener("keydown", onKey);
      release();
    },
  };
}

/** A radiogroup with one tab stop: the checked radio (or the first). The
 *  arrow keys, Home and End move and pick, like native radios (A11Y-13). */
export function roving(node: HTMLElement) {
  const radios = () =>
    [...node.querySelectorAll<HTMLElement>('[role="radio"]')].filter(
      (r) => !r.hasAttribute("disabled") && r.getAttribute("aria-disabled") !== "true",
    );
  const sync = () => {
    const all = radios();
    const on = all.find((r) => r.getAttribute("aria-checked") === "true") ?? all[0];
    for (const r of all) r.tabIndex = r === on ? 0 : -1;
  };
  const onKey = (e: KeyboardEvent) => {
    const all = radios();
    const i = all.indexOf(document.activeElement as HTMLElement);
    if (i < 0) return;
    let next: number;
    if (e.key === "ArrowDown" || e.key === "ArrowRight") next = (i + 1) % all.length;
    else if (e.key === "ArrowUp" || e.key === "ArrowLeft") next = (i - 1 + all.length) % all.length;
    else if (e.key === "Home") next = 0;
    else if (e.key === "End") next = all.length - 1;
    else return;
    e.preventDefault();
    all[next].focus();
    all[next].click();
  };
  sync();
  // Radios come and go (a list loading) and get checked by clicks too.
  const watch = new MutationObserver(sync);
  watch.observe(node, { subtree: true, childList: true, attributes: true, attributeFilter: ["aria-checked"] });
  node.addEventListener("keydown", onKey);
  return {
    destroy() {
      watch.disconnect();
      node.removeEventListener("keydown", onKey);
    },
  };
}
