<script lang="ts">
  import { untrack } from "svelte";
  import { openUrl } from "@tauri-apps/plugin-opener";
  import avatar from "../assets/will-avatar.png";
  import type { Approval } from "../lib/approval";
  import { willText, type WillTurn } from "../lib/turns";
  import Icon from "./Icon.svelte";
  import { chatLinkId, renderMarkdown } from "../lib/markdown";
  import { chatLinkNames, isChatReference } from "../lib/chatlinks";
  import ApprovalCard from "./ApprovalCard.svelte";
  import { rise } from "../lib/motion";
  import { announce } from "../lib/a11y.svelte";


  let {
    turn,
    onAnswer,
    fresh = false,
    onNote,
    onRetry,
    onOpenChat,
  }: {
    turn: WillTurn;
    onAnswer: (a: Approval, choice: "once" | "always" | "deny") => void;
    /** arrived while the chat was open: it rises in */
    fresh?: boolean;
    /** a short note for the user, such as a link that can't open */
    onNote?: (message: string) => void;
    /** Try again (D-3.01-8): only on Will's last answer, once he has finished */
    onRetry?: () => void;
    /** open one of the user's old chats, from a link in the answer (D-6.04-1) */
    onOpenChat?: (id: string) => void;
  } = $props();


  let rendered = $state<string[]>([]);
  $effect(() => {
    const parts = turn.parts.map(p => p.kind === "text" ? p.text : "");
    const frame = requestAnimationFrame(() => {
      rendered = parts.map((text, i) => untrack(() => text === previousText[i] ? rendered[i] : renderMarkdown(text)));
      previousText = parts;
    });
    return () => cancelAnimationFrame(frame);
  });
  let previousText: string[] = [];

  // Copy the whole answer, as Will wrote it (Markdown), characters that
  // reorder text included: on screen only code, inline or in a block, shows
  // those as ⟨U+…⟩ markers (markdown.ts), and a code block's own Copy
  // copies what is shown.
  // "Copied" is also said to screen readers, which don't hear the button's
  // text change behind its label (A11Y-04).
  let copied = $state(false);
  let copyTimer: ReturnType<typeof setTimeout> | undefined;
  function copyAnswer() {
    navigator.clipboard.writeText(willText(turn).trim());
    copied = true;
    announce("Copied");
    clearTimeout(copyTimer);
    copyTimer = setTimeout(() => (copied = false), 2000);
  }
  const ended = $derived(turn.status === "done" || turn.status === "stopped");
  const hasText = $derived(turn.parts.some((p) => p.kind === "text" && p.text.trim()));

  // Links open in the browser, never inside the chat window (D-3.01-7).
  // markdown.ts keeps only http(s) and mailto addresses; any other link
  // (a file, a path, an in-page #anchor) arrives here with no href and
  // says so instead of doing nothing (CHF-25). The raw href decides:
  // link.href would resolve a path against the app's own origin.
  function onClick(e: MouseEvent) {
    const target = e.target as HTMLElement;
    const link = target.closest("a");
    if (link) {
      const raw = (link.getAttribute("href") ?? "").trim();
      e.preventDefault();
      // A link to an old chat opens it here (D-6.04-1).
      const chat = chatLinkId(raw);
      if (chat) {
        if (link.dataset.gone) onNote?.("That chat was deleted.");
        else if (onOpenChat) onOpenChat(chat);
        else onNote?.("Open that chat from the chat list.");
        return;
      }
      // new URL() writes the scheme in lower case, as the opener's
      // case-sensitive scope wants it: HTTPS://… opens too.
      let url = "";
      try {
        url = new URL(raw).href;
      } catch {
        // a relative or broken link: nothing to open
      }
      if (/^(https?:|mailto:)/.test(url)) openUrl(url).catch(() => onNote?.("Couldn’t open that link."));
      else onNote?.("This link can’t be opened from here.");
      return;
    }
    const copy = target.closest("button.copy") as HTMLButtonElement | null;
    if (copy) {
      const code = copy.parentElement?.querySelector("code")?.textContent ?? "";
      navigator.clipboard.writeText(code);
      copy.textContent = "Copied";
      setTimeout(() => (copy.textContent = "Copy"), 1500);
    }
  }

  // A link to an old chat shows the chat's name (D-6.04-1): until it is
  // known, the "@session:…" words Will wrote; a chat that is gone says so.
  function chatLinks(node: HTMLElement, _html: string) {
    let alive = true;
    const name = () => {
      const links = [...node.querySelectorAll<HTMLAnchorElement>("a[href^='#wisp-chat:']")];
      const ids = links.map((a) => chatLinkId(a.getAttribute("href") ?? "")).filter((id): id is string => !!id);
      if (!ids.length) return;
      chatLinkNames(ids).then((names) => {
        if (!alive) return;
        for (const a of links) {
          const id = chatLinkId(a.getAttribute("href") ?? "");
          if (!id || !names.has(id)) continue;
          const known = names.get(id);
          a.classList.add("chat-link");
          if (known === null) {
            a.dataset.gone = "1";
            if (isChatReference(a.textContent ?? "")) a.textContent = "a deleted chat";
          } else if (known !== undefined && isChatReference(a.textContent ?? "")) {
            a.textContent = known;
          }
        }
      });
    };
    name();
    return {
      update: name,
      destroy: () => (alive = false),
    };
  }

  // A Copy button on every code block.
  function codeButtons(node: HTMLElement, _html: string) {
    const add = () => {
      for (const pre of node.querySelectorAll("pre")) {
        if (pre.querySelector("button.copy")) continue;
        const b = document.createElement("button");
        b.className = "copy";
        b.type = "button";
        b.textContent = "Copy";
        pre.appendChild(b);
      }
    };
    add();
    return { update: add };
  }
</script>

<!-- Busy while words stream in: read once it is whole (CHF-15). -->
<article
  class="will"
  class:streaming={turn.status === "streaming" && !turn.activity}
  aria-busy={turn.status === "streaming"}
  in:rise|global={{ enabled: fresh }}
>
  <img class="av" src={avatar} alt="" />
  <div class="body">
    <div class="name">Will</div>
    {#each turn.parts as part, i (i)}
      {#if part.kind === "text"}
        {#if part.text.trim()}
          {@const html = rendered[i] ?? ""}
          <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
          <div class="md" onclick={onClick} use:codeButtons={html} use:chatLinks={html}>{@html html}</div>
        {/if}
      {:else}
        <ApprovalCard approval={part.approval} onAnswer={(c) => onAnswer(part.approval, c)} />
      {/if}
    {/each}
    {#if turn.status === "thinking" || (turn.status === "streaming" && turn.activity)}
      <p class="activity">
        <span class="spark" aria-hidden="true"><i></i><i></i><i></i></span>
        {turn.activity ?? "Thinking"}
      </p>
    {/if}
    {#if turn.status === "stopped"}
      <p class="aside">You stopped Will.</p>
    {:else if turn.status === "error"}
      <p class="aside error">{turn.error}</p>
    {/if}
    {#if (hasText && ended) || (onRetry && (ended || turn.status === "error"))}
      <div class="actions">
        {#if hasText && ended}
          <button class="act" class:done={copied} onclick={copyAnswer} aria-label="Copy Will’s answer">
            <Icon name={copied ? "check" : "copy"} size={13} />
            <span>{copied ? "Copied" : "Copy"}</span>
          </button>
        {/if}
        {#if onRetry}
          <!-- Your message goes again and this answer leaves the chat. -->
          <button class="act" class:shown={turn.status === "error"} onclick={onRetry} aria-label="Try again: Will answers your last message again">
            <Icon name="retry" size={13} />
            <span>Try again</span>
          </button>
        {/if}
      </div>
    {/if}
  </div>
</article>

<style>
  .will { display: flex; gap: 14px; align-items: flex-start; }
  .av {
    width: 36px;
    height: 36px;
    border-radius: 50%;
    flex: none;
    box-shadow: 0 0 0 2px var(--wisp-surface), 0 2px 8px rgba(var(--wisp-shadow-rgb), 0.15);
  }
  .body { flex: 1; min-width: 0; }
  .name {
    font-size: 12px;
    font-weight: 700;
    color: var(--wisp-text-secondary);
    letter-spacing: 0.04em;
    text-transform: uppercase;
    margin-bottom: 3px;
  }
  .md + .md { margin-top: 10px; }
  .md { line-height: 1.6; overflow-wrap: anywhere; user-select: text; }
  .md :global(p + p), .md :global(p + ul), .md :global(p + ol), .md :global(ul + p),
  .md :global(ol + p), .md :global(pre + p), .md :global(p + pre) { margin-top: 10px; }
  .md :global(ul), .md :global(ol) { padding-left: 22px; }
  .md :global(li + li) { margin-top: 3px; }
  .md :global(h1), .md :global(h2), .md :global(h3) { font-size: 16px; font-weight: 600; margin: 14px 0 6px; }
  .md :global(a) { color: var(--accent-text); text-decoration: underline; text-underline-offset: 2px; }
  /* A link to an old chat (D-6.04-1): a small pill with the chat's name. */
  .md :global(a.chat-link) {
    text-decoration: none;
    padding: 0 8px;
    border: 1px solid var(--wisp-border);
    border-radius: var(--wisp-radius-pill);
    background: var(--wisp-surface-sunken);
    white-space: nowrap;
  }
  .md :global(a.chat-link:hover) { background: var(--wisp-fill-hover); }
  .md :global(a.chat-link[data-gone]) { color: var(--wisp-text-tertiary); }
  .md :global(code) {
    font-size: 13px;
    background: var(--wisp-surface-sunken);
    padding: 1px 5px;
    border-radius: 6px;
  }
  .md :global(pre) {
    position: relative;
    margin: 10px 0;
    padding: 12px 14px;
    border-radius: 12px;
    background: var(--wisp-surface-sunken);
    overflow-x: auto;
  }
  .md :global(pre code) { background: none; padding: 0; font-size: 13px; line-height: 1.55; }
  .md :global(pre button.copy) {
    position: absolute;
    top: 6px;
    right: 6px;
    height: 24px;
    padding: 0 10px;
    border-radius: 999px;
    background: var(--wisp-surface);
    font-size: 12px;
    font-weight: 600;
    color: var(--wisp-text-secondary);
    opacity: 0;
    transition: opacity 0.15s;
  }
  .md :global(pre:hover button.copy), .md :global(pre button.copy:focus-visible) { opacity: 1; }
  .md :global(pre button.copy:hover) { color: var(--wisp-text); }
  .md :global(blockquote) { border-left: 3px solid var(--wisp-border); padding-left: 12px; color: var(--wisp-text-secondary); }
  .md :global(table) { border-collapse: collapse; margin: 10px 0; font-size: 14px; }
  .md :global(th), .md :global(td) { border: 1px solid var(--wisp-border); padding: 5px 10px; }
  .md :global(hr) { border: 0; border-top: 1px solid var(--wisp-border); margin: 14px 0; }
  .activity {
    margin-top: 6px;
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 13px;
    color: var(--wisp-text-secondary);
  }
  /* Three sparks from Will's tail, softly pulsing. */
  .spark { display: inline-flex; gap: 3px; }
  .spark i {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--wisp-accent);
    animation: pulse 1.2s ease-in-out infinite;
  }
  .spark i:nth-child(2) { animation-delay: 0.15s; }
  .spark i:nth-child(3) { animation-delay: 0.3s; }
  @keyframes pulse { 0%, 100% { opacity: 0.25; transform: scale(0.8); } 50% { opacity: 1; transform: scale(1); } }
  @media (prefers-reduced-motion: reduce) { .spark i { animation: none; opacity: 0.7; } }
  /* While words stream in, Will's blue cursor dot (the logo's cursor)
     sits after the last one and breathes. */
  .streaming .md:last-of-type > :global(:last-child:not(ul, ol, pre, table))::after,
  .streaming .md:last-of-type > :global(:is(ul, ol):last-child > li:last-child)::after {
    content: "";
    display: inline-block;
    width: 8px;
    height: 8px;
    margin-left: 4px;
    border-radius: 50%;
    background: var(--wisp-accent);
    vertical-align: 0.05em;
    animation: breathe 1s ease-in-out infinite;
  }
  @keyframes breathe { 50% { opacity: 0.35; transform: scale(0.8); } }
  @media (prefers-reduced-motion: reduce) {
    .streaming .md > :global(*)::after, .streaming .md :global(li)::after { animation: none !important; }
  }
  /* Under a finished answer: Copy, and Try again on the last one. Faint until you point at the answer. */
  .actions { margin-top: 2px; margin-left: -8px; margin-bottom: -6px; display: flex; gap: 2px; height: 28px; }
  .act {
    height: 28px;
    padding: 0 9px 0 8px;
    border-radius: var(--wisp-radius-pill);
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 12.5px;
    font-weight: 500;
    color: var(--t3);
    opacity: 0;
  }
  .will:hover .act, .act:focus-visible, .act.done, .act.shown { opacity: 1; }
  .act:hover { background: var(--wisp-surface-sunken); color: var(--wisp-text); }
  .act.done { color: var(--wisp-text-secondary); }
  .aside { margin-top: 6px; font-size: 13px; color: var(--wisp-text-secondary); }
  .aside.error { color: var(--wisp-danger-text); }
</style>
