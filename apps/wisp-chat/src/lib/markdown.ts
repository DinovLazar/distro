// Will answers in Markdown. Render it, then clean it: the text comes from a
// model and from tools, and a prompt-injected page can make it carry HTML.
// A <style> or <form> in an answer could restyle the approval card or open
// a fake sign-in page in the window (CHF-01), so raw HTML shows as text and
// only plain Markdown tags and attributes are kept.
import { Marked } from "marked";
import DOMPurify, { type Config, type DOMPurify as Purifier } from "dompurify";

function escapeHtml(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

// Characters that reorder how text shows without showing themselves: in
// code, the copy could differ from what is on screen ("Trojan Source"), so
// there each one shows as its code, like ⟨U+202E⟩.
const HIDDEN_ORDER = /[\u061C\u200E\u200F\u202A-\u202E\u2066-\u2069]/g;

function showHidden(text: string): string {
  return text.replace(HIDDEN_ORDER, (c) => `⟨U+${c.charCodeAt(0).toString(16).toUpperCase().padStart(4, "0")}⟩`);
}

// A private instance, so other code can't change how answers render.
const md = new Marked({
  gfm: true,
  breaks: false,
  walkTokens(token) {
    if (token.type === "code" || token.type === "codespan") token.text = showHidden(token.text);
  },
  renderer: {
    // Will's answers never need raw HTML: show it as text. A bare <br>,
    // which models put in table cells, stays a line break.
    html({ text, block }) {
      if (!block && /^<br\s*\/?>$/i.test(text)) return "<br>";
      return block ? `<p>${escapeHtml(text.trim())}</p>\n` : escapeHtml(text);
    },
    // The window loads no remote pictures, so a web image becomes a link
    // to it; any other kind shows only its description. (A link's title is
    // set later, to where it goes.)
    image({ href, text, tokens }) {
      const alt = tokens ? this.parser.parseInline(tokens, this.parser.textRenderer) : text;
      if (!/^https?:/i.test(href)) return escapeHtml(alt);
      return `<a href="${escapeHtml(href)}">${escapeHtml(alt || href)}</a>`;
    },
  },
});

/** The Markdown layer only: answer text to HTML, raw HTML escaped. */
export function markdownToHtml(text: string): string {
  return md.parse(text, { async: false }) as string;
}

/** What may stay in an answer: the tags Markdown makes, nothing else. */
export const PURIFY = {
  ALLOWED_TAGS: [
    "p", "br", "hr", "a", "em", "strong", "del", "s", "code", "pre", "blockquote",
    "ul", "ol", "li", "h1", "h2", "h3", "h4", "h5", "h6",
    "table", "thead", "tbody", "tr", "th", "td", "input",
  ],
  // No "title": the hook gives every link its real address as its title.
  ALLOWED_ATTR: ["href", "align", "start", "type", "checked", "disabled"],
  ALLOW_DATA_ATTR: false,
  ALLOW_ARIA_ATTR: false,
  ALLOW_UNKNOWN_PROTOCOLS: false,
} satisfies Config;

/**
 * DOMPurify's afterSanitizeAttributes hook. An <input> can only be a task
 * list's ticked or empty box, and a link keeps its address only when it is
 * a web or mail link; WillMessage says so for any other. The window has no
 * status bar, so a kept link's title is where it really goes (in the form
 * that shows look-alike letters), never words the answer chose.
 */
export function keepSafeAttributes(node: Element): void {
  if (node.nodeName === "INPUT") {
    for (const name of node.getAttributeNames()) {
      if (name !== "checked") node.removeAttribute(name);
    }
    node.setAttribute("type", "checkbox");
    node.setAttribute("disabled", "");
  } else if (node.nodeName === "A") {
    node.removeAttribute("title");
    const href = (node.getAttribute("href") ?? "").trim();
    let target = "";
    if (/^(https?:|mailto:)/i.test(href)) {
      try {
        target = new URL(href).href;
      } catch {
        // not a real address: no link
      }
    }
    if (target) node.setAttribute("title", target);
    else node.removeAttribute("href");
  }
}

// One instance of its own, made on first use, so the hook touches nothing else.
let purifier: Purifier | undefined;
function purify(): Purifier {
  if (!purifier) {
    purifier = DOMPurify(window);
    purifier.addHook("afterSanitizeAttributes", keepSafeAttributes);
  }
  return purifier;
}

export function renderMarkdown(text: string): string {
  return purify().sanitize(markdownToHtml(text), PURIFY) as string;
}
