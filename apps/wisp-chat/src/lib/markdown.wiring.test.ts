// How renderMarkdown uses DOMPurify (GAP3-10). happy-dom can't run DOMPurify
// itself (markdown.test.ts), so a stand-in checks the wiring: Wisp's own
// instance, the attribute hook added once, and the allow list on every call.
// The whole path in WebKit is checked in the VM.
import { expect, test, vi } from "vitest";

const seen = vi.hoisted(() => ({
  windows: [] as unknown[],
  hooks: [] as [string, unknown][],
  sanitized: [] as [string, unknown][],
}));

vi.mock("dompurify", () => ({
  // DOMPurify(window) makes an instance. The stand-in has no sanitize of
  // its own, so using the shared one would throw here.
  default: vi.fn((win: unknown) => {
    seen.windows.push(win);
    return {
      addHook: (name: string, hook: unknown) => seen.hooks.push([name, hook]),
      sanitize: (html: string, config: unknown) => {
        seen.sanitized.push([html, config]);
        return "clean";
      },
    };
  }),
}));

import DOMPurify from "dompurify";
import { keepSafeAttributes, markdownToHtml, PURIFY, renderMarkdown } from "./markdown";

test("renderMarkdown cleans with its own instance, its hook and its allow list", () => {
  expect(renderMarkdown("# Hi <b>x</b>")).toBe("clean");
  expect(renderMarkdown("two")).toBe("clean");

  expect(DOMPurify).toHaveBeenCalledTimes(1);
  expect(seen.windows).toEqual([window]);
  expect(seen.hooks).toHaveLength(1);
  expect(seen.hooks[0][0]).toBe("afterSanitizeAttributes");
  expect(seen.hooks[0][1]).toBe(keepSafeAttributes);

  expect(seen.sanitized.map(([html]) => html)).toEqual([markdownToHtml("# Hi <b>x</b>"), markdownToHtml("two")]);
  for (const [, config] of seen.sanitized) expect(config).toBe(PURIFY);
});
