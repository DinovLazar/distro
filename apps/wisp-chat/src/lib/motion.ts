// Wisp's motion: one place for how things move in the app, so every panel,
// page, menu and message glides the same way (the user, 5 Dec: "smooth like
// Ubuntu"). Timings follow GNOME's own: quick for menus, a little longer for
// panels. The rules are in design/design-language.md, section Motion.
//
// GNOME's "Reduce animation" setting (Settings > Accessibility) reaches the
// app as prefers-reduced-motion; then everything here appears at once.
import { cubicOut } from "svelte/easing";
import { fly, scale, slide } from "svelte/transition";
import type { FlyParams, ScaleParams, SlideParams } from "svelte/transition";

export const MOTION = {
  /** menus and popovers opening */
  quick: 140,
  /** pages inside a panel, list rows opening */
  base: 180,
  /** extended-view's side panels; the shell grows the window as long */
  panel: 220,
  /** a new message rising into the chat */
  message: 240,
} as const;

const query =
  typeof window !== "undefined" && typeof window.matchMedia === "function"
    ? window.matchMedia("(prefers-reduced-motion: reduce)")
    : null;

export function reducedMotion(): boolean {
  return query?.matches ?? false;
}

function maybe<T extends { duration?: number }>(params: T): T {
  return reducedMotion() ? { ...params, duration: 0 } : params;
}

/** Slides in from the side (panels, pages). */
export function wispFly(node: Element, params: FlyParams = {}) {
  return fly(node, maybe({ duration: MOTION.base, easing: cubicOut, ...params }));
}

/** Opens and closes downwards (a job's details, a list). */
export function wispSlide(node: Element, params: SlideParams = {}) {
  return slide(node, maybe({ duration: MOTION.base, easing: cubicOut, ...params }));
}

/** Menus and popovers: a small grow and fade from where they open. */
export function pop(node: Element, params: ScaleParams = {}) {
  return scale(node, maybe({ start: 0.96, opacity: 0, duration: MOTION.quick, easing: cubicOut, ...params }));
}

/**
 * A message rising into the chat. Only messages that arrive while the chat
 * is open move; an old chat opens with its messages already in place.
 */
export function rise(node: Element, { enabled = true }: { enabled?: boolean } = {}) {
  return fly(node, {
    y: 12,
    opacity: 0,
    duration: enabled && !reducedMotion() ? MOTION.message : 0,
    easing: cubicOut,
  });
}
