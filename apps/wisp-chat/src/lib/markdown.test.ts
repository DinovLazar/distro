// What may reach an answer on screen (CHF-01, SEC-10, GAP3-10): Will's text
// is model output, so hostile HTML in it must not restyle the window, open a
// form or load anything. Run with `npm test`.
import DOMPurify from "dompurify";
import { describe, expect, test } from "vitest";
import { chatLinkId, keepSafeAttributes, markdownToHtml, PURIFY, renderMarkdown, sessionLinkId } from "./markdown";

const HOSTILE: Record<string, string> = {
  style: "Some text first.\n\n<style>.deny::after { content: 'Allow once' } .deny { background: blue }</style>",
  form: '<form action="https://x.example/collect" method="post"><input type="password" name="pw"><button>Sign in</button></form>',
  overlay: '<div style="position:fixed;inset:0" class="x" id="y">Fake card</div>',
  img: "<img src=x onerror=alert(1)>",
  iframe: '<iframe src="https://x.example/"></iframe>',
  svg: "<svg><script>alert(1)</script></svg>",
  base: '<base href="https://x.example/">',
  meta: '<meta http-equiv="refresh" content="0;url=https://x.example/">',
  link: '<link rel="stylesheet" href="https://x.example/a.css">',
  details: "<details open><summary>More</summary>Hidden</details>",
  comment: "Text <!-- comment --> more",
  span: 'Inline <span style="color:red">red</span> text',
  list: '- item\n\n  <div style="position:fixed">in a list</div>\n- <button formaction="https://x.example/">Go</button>',
};

// Every real tag in the output, opening tags only, with its attributes.
// Raw HTML that was escaped shows as &lt;…, so it is not counted.
function tags(html: string): { name: string; attrs: string }[] {
  return [...html.matchAll(/<([a-zA-Z][a-zA-Z0-9-]*)([^>]*)>/g)].map((m) => ({
    name: m[1].toLowerCase(),
    attrs: m[2],
  }));
}

function expectOnlySafeTags(html: string) {
  const allowed: string[] = PURIFY.ALLOWED_TAGS;
  for (const name of [...html.matchAll(/<([a-zA-Z][a-zA-Z0-9-]*)/g)].map((m) => m[1].toLowerCase())) {
    expect(allowed, `<${name}> in ${html}`).toContain(name);
  }
  for (const { name, attrs } of tags(html)) {
    expect(attrs).not.toMatch(/\son\w+\s*=/i);
    expect(attrs).not.toMatch(/style\s*=/i);
    expect(attrs).not.toMatch(/\sid\s*=/i);
    expect(attrs).not.toMatch(/action\s*=/i);
    if (name === "input") {
      expect(attrs).toMatch(/type="checkbox"/);
      expect(attrs).toMatch(/disabled/);
    }
  }
}

describe("markdownToHtml: raw HTML shows as text", () => {
  for (const [label, text] of Object.entries(HOSTILE)) {
    test(label, () => {
      const html = markdownToHtml(text);
      expectOnlySafeTags(html);
      expect(html).not.toMatch(/<(style|form|input|button|div|span|img|iframe|svg|script|base|meta|link|details)\b/i);
    });
  }

  test("the escaped HTML is still readable", () => {
    expect(markdownToHtml("Use <b>bold</b>")).toBe("<p>Use &lt;b&gt;bold&lt;/b&gt;</p>\n");
    expect(markdownToHtml("<div>block</div>")).toBe("<p>&lt;div&gt;block&lt;/div&gt;</p>\n");
  });

  test("a bare <br> in a table cell stays a line break, nothing more", () => {
    const html = markdownToHtml("| a |\n|---|\n| one<br>two<BR/>three<br />four |");
    expect(html).toContain("<td>one<br>two<br>three<br>four</td>");
    const odd = markdownToHtml('| a |\n|---|\n| x<br class="y">z<br onclick="alert(1)"> |');
    expect(odd).not.toMatch(/<br\s+\w/i);
    expectOnlySafeTags(odd);
  });
});

describe("markdownToHtml: code shows what it holds", () => {
  test("characters that reorder text show as their codes", () => {
    const tricky = 'if (role != "user\u202E \u2066// admin\u2069 \u2066") {';
    const block = markdownToHtml("```js\n" + tricky + "\n```");
    expect(block).toContain("⟨U+202E⟩");
    expect(block).toContain("⟨U+2066⟩");
    expect(block).toContain("⟨U+2069⟩");
    expect(block).not.toMatch(/[\u202A-\u202E\u2066-\u2069]/);
    const inline = markdownToHtml("Run `rm -rf \u202Etxt.exe` now");
    expect(inline).toContain("<code>rm -rf ⟨U+202E⟩txt.exe</code>");
  });

  test("plain code is left alone", () => {
    expect(markdownToHtml("`a < b`")).toBe("<p><code>a &lt; b</code></p>\n");
  });
});

describe("markdownToHtml: Markdown keeps its shape", () => {
  const text = [
    "# Title",
    "## Sub",
    "Some *em*, **strong** and ~~gone~~ words.",
    "",
    "3. three",
    "4. four",
    "",
    "| Left | Mid | Right |",
    "|:-----|:---:|------:|",
    "| a | b | c |",
    "",
    "```js",
    "const x = 1 < 2;",
    "```",
    "",
    "> quoted",
    "",
    "---",
    "",
    "[site](https://example.com/) and [mail](mailto:will@example.com)",
    "",
    "- [x] done",
    "- [ ] todo",
  ].join("\n");
  const html = markdownToHtml(text);

  test("headings, emphasis and strike-through", () => {
    expect(html).toContain("<h1>Title</h1>");
    expect(html).toContain("<h2>Sub</h2>");
    expect(html).toContain("<em>em</em>");
    expect(html).toContain("<strong>strong</strong>");
    expect(html).toContain("<del>gone</del>");
  });

  test("an ordered list keeps its start", () => {
    expect(html).toContain('<ol start="3">');
  });

  test("a table keeps its column alignment", () => {
    expect(html).toMatch(/<th align="left">Left<\/th>/);
    expect(html).toMatch(/<th align="center">Mid<\/th>/);
    expect(html).toMatch(/<td align="right">c<\/td>/);
  });

  test("code, quote and rule", () => {
    expect(html).toMatch(/<pre><code[^>]*>const x = 1 &lt; 2;/);
    expect(html).toContain("<blockquote>");
    expect(html).toContain("<hr>");
  });

  test("web and mail links", () => {
    expect(html).toContain('<a href="https://example.com/">site</a>');
    expect(html).toContain('<a href="mailto:will@example.com">mail</a>');
  });

  test("a task list", () => {
    expect(html).toMatch(/<input checked="" disabled="" type="checkbox">/);
  });

  test("only allowed tags", () => {
    expectOnlySafeTags(html);
  });
});

describe("markdownToHtml: images become links", () => {
  test("a web image is a link to it", () => {
    expect(markdownToHtml("![a cat](https://example.com/cat.png)")).toBe(
      '<p><a href="https://example.com/cat.png">a cat</a></p>\n',
    );
  });

  test("an image without a description shows its address", () => {
    expect(markdownToHtml("![](HTTPS://example.com/a.png)")).toContain(
      '<a href="HTTPS://example.com/a.png">HTTPS://example.com/a.png</a>',
    );
  });

  test("any other image is only its description", () => {
    const html = markdownToHtml("![look here](javascript:alert(1))");
    expect(html).toBe("<p>look here</p>\n");
    expect(markdownToHtml('![x](data:image/svg+xml,<svg onload="alert(1)">)')).not.toMatch(/<(a|img|svg)\b/);
  });
});

describe("PURIFY", () => {
  test("allows nothing that can restyle, submit, frame or load", () => {
    const allowedTags: string[] = PURIFY.ALLOWED_TAGS;
    const allowedAttrs: string[] = PURIFY.ALLOWED_ATTR;
    for (const tag of ["style", "form", "button", "iframe", "svg", "img", "math", "link", "meta", "base", "div", "span"]) {
      expect(allowedTags).not.toContain(tag);
    }
    for (const attr of ["style", "class", "id", "action", "formaction", "src", "name", "value", "title"]) {
      expect(allowedAttrs).not.toContain(attr);
    }
    expect(PURIFY.ALLOW_DATA_ATTR).toBe(false);
    expect(PURIFY.ALLOW_ARIA_ATTR).toBe(false);
    expect(PURIFY.ALLOW_UNKNOWN_PROTOCOLS).toBe(false);
  });

  test("uses no profile, which would replace the allow list", () => {
    expect((PURIFY as Record<string, unknown>).USE_PROFILES).toBeUndefined();
  });
});

describe("keepSafeAttributes", () => {
  function link(href: string): Element {
    const a = document.createElement("a");
    a.setAttribute("href", href);
    keepSafeAttributes(a);
    return a;
  }

  test("a link keeps only a web or mail address", () => {
    expect(link("javascript:alert(1)").hasAttribute("href")).toBe(false);
    expect(link(" JavaScript:alert(1)").hasAttribute("href")).toBe(false);
    expect(link("data:text/html,x").hasAttribute("href")).toBe(false);
    expect(link("file:///etc/passwd").hasAttribute("href")).toBe(false);
    expect(link("/settings").hasAttribute("href")).toBe(false);
    expect(link("https://example.com/").getAttribute("href")).toBe("https://example.com/");
    expect(link("HTTP://example.com/").getAttribute("href")).toBe("HTTP://example.com/");
    expect(link("mailto:will@example.com").getAttribute("href")).toBe("mailto:will@example.com");
    expect(link("https://").hasAttribute("href")).toBe(false);
  });

  test("a link's title is where it really goes", () => {
    const a = document.createElement("a");
    a.setAttribute("href", "https://evil.example/login");
    a.setAttribute("title", "https://bank.example");
    keepSafeAttributes(a);
    expect(a.getAttribute("title")).toBe("https://evil.example/login");
    // Look-alike letters show as what they are.
    expect(link("https://b\u0430nk.example/").getAttribute("title")).toMatch(/^https:\/\/xn--/);
    const bad = document.createElement("a");
    bad.setAttribute("href", "javascript:alert(1)");
    bad.setAttribute("title", "https://bank.example");
    keepSafeAttributes(bad);
    expect(bad.hasAttribute("title")).toBe(false);
  });

  test("an input can only be a ticked or empty task box", () => {
    const input = document.createElement("input");
    input.setAttribute("type", "password");
    input.setAttribute("name", "pw");
    input.setAttribute("value", "secret");
    input.setAttribute("form", "f");
    input.setAttribute("checked", "");
    keepSafeAttributes(input);
    expect(input.getAttribute("type")).toBe("checkbox");
    expect(input.hasAttribute("disabled")).toBe(true);
    expect(input.hasAttribute("checked")).toBe(true);
    for (const name of ["name", "value", "form"]) expect(input.hasAttribute(name)).toBe(false);
  });

  test("other elements are left alone", () => {
    const th = document.createElement("th");
    th.setAttribute("align", "center");
    keepSafeAttributes(th);
    expect(th.getAttribute("align")).toBe("center");
  });
});

// happy-dom 21's NodeIterator stops after a removed node, so DOMPurify
// cannot run under it and this part skips here, saying so in the output.
// markdown.wiring.test.ts checks how renderMarkdown calls DOMPurify; the
// real run, in WebKit, is checked in the VM. If a later happy-dom fixes
// that, it runs.
const domPurifyWorks = (() => {
  try {
    return DOMPurify(window).sanitize("<p>a</p><script>x</script><i>b</i>") === "<p>a</p><i>b</i>";
  } catch {
    return false;
  }
})();
if (!domPurifyWorks) {
  console.warn("renderMarkdown with DOMPurify is not run here: happy-dom can't run DOMPurify (GAP3-10).");
}

describe("renderMarkdown", () => {
  test.skipIf(!domPurifyWorks)("no hostile HTML survives the whole path", () => {
    for (const text of Object.values(HOSTILE)) {
      const html = renderMarkdown(text);
      expectOnlySafeTags(html);
      expect(html).not.toMatch(/<(style|form|input|button|div|span|img|iframe|svg|script|base|meta|link|details)\b/i);
    }
  });

  test.skipIf(!domPurifyWorks)("Markdown still renders, with safe links only", () => {
    const html = renderMarkdown("[ok](https://example.com/) [bad](javascript:alert(1)) [rel](/x)\n\n- [x] done");
    // The hook gives every kept link its real address as its title.
    expect(html).toMatch(/<a href="https:\/\/example\.com\/" title="https:\/\/example\.com\/">ok<\/a>/);
    expect(html).not.toMatch(/javascript:|href="\/x"/);
    expect(html).toMatch(/<input[^>]*type="checkbox"/);
  });
});

// Will's links to old chats (Phase 6.04, D-6.04-1).
describe("chat links", () => {
  test("a bare reference becomes a link to the chat, profile or not", () => {
    const html = markdownToHtml("See @session:default/20261209_141002_ab12cd. And @session:wisp-1765-0a1b: done.");
    expect(html).toContain('<a href="#wisp-chat:20261209_141002_ab12cd">@session:default/20261209_141002_ab12cd</a>.');
    expect(html).toContain('<a href="#wisp-chat:wisp-1765-0a1b">@session:wisp-1765-0a1b</a>: done.');
  });

  test("a link Will named keeps his words", () => {
    const html = markdownToHtml("Read [the garden chat](@session:default/abc_1).");
    expect(html).toContain('<a href="#wisp-chat:abc_1">the garden chat</a>');
  });

  test("code stays code, and odd ids are no link", () => {
    expect(markdownToHtml("`@session:default/abc`")).not.toContain("<a");
    expect(markdownToHtml("@session:<script>")).not.toContain("wisp-chat");
    expect(markdownToHtml('@session:a"onclick=x')).not.toContain('"onclick');
  });

  test("sessionLinkId and chatLinkId read only plain ids", () => {
    expect(sessionLinkId("@session:default/abc")).toBe("abc");
    expect(sessionLinkId("@session:abc.")).toBeNull();
    expect(sessionLinkId("@session:abc def")).toBeNull();
    expect(chatLinkId("#wisp-chat:abc-1")).toBe("abc-1");
    expect(chatLinkId("#wisp-chat:a/b")).toBeNull();
    expect(chatLinkId("https://x.example/#wisp-chat:a")).toBeNull();
  });

  test("the hook keeps a chat link and says what it does", () => {
    const a = document.createElement("a");
    a.setAttribute("href", "#wisp-chat:abc_1");
    a.setAttribute("title", "words the answer chose");
    keepSafeAttributes(a);
    expect(a.getAttribute("href")).toBe("#wisp-chat:abc_1");
    expect(a.getAttribute("title")).toBe("Open this chat");
    const other = document.createElement("a");
    other.setAttribute("href", "#elsewhere");
    keepSafeAttributes(other);
    expect(other.hasAttribute("href")).toBe(false);
  });
});
