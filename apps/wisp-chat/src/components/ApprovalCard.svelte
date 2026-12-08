<script lang="ts" module>
  /** What became of a question, in words. App also says these to screen
   *  readers when a question here is answered elsewhere or goes. */
  export const OUTCOME: Record<string, string> = {
    allowed: "You allowed this.",
    always: "You allowed this, and Will won’t ask again for this kind of step.",
    denied: "You said no.",
    gone: "This question has gone (it timed out or was answered elsewhere).",
  };
</script>

<script lang="ts">
  // Will needs a yes, inside the chat you are looking at. Same choices as the
  // popups over the taskbar dots (D-2.05-1): Deny, Allow (the blue one, in
  // the middle) and Always allow; always-ask steps only get Deny / Allow once.
  // Keyboard and screen readers (D-2.05-9): App announces the question; the
  // card takes focus on Deny (never Allow) unless your keyboard is busy
  // elsewhere (a text box above all), and gives focus to the outcome when it
  // closes, so focus isn't lost.
  import { tick, untrack } from "svelte";
  import type { Approval } from "../lib/approval";
  import Icon from "./Icon.svelte";

  let { approval, onAnswer }: { approval: Approval; onAnswer: (choice: "once" | "always" | "deny") => void } =
    $props();
  const open = $derived(approval.state === "open" || approval.state === "answering");
  const busy = $derived(approval.state === "answering");

  // The buttons arm a moment after a question appears, like the popup over
  // the dots, so a double-click or a stray click can't answer a question
  // nobody has read yet (D-2.05-6, EXT-03, UX-04). Keyed on the question
  // itself, so a change of state on the same question doesn't re-arm it.
  // They arm again when the window comes back, or when the card moves
  // because a card above it closed, so a click aimed elsewhere can't land.
  const ARM_MS = 700;
  let armed = $state(false);
  let card: HTMLElement | undefined = $state();
  let timer: ReturnType<typeof setTimeout> | undefined;
  let lastTop: number | undefined;
  function disarm() {
    armed = false;
    clearTimeout(timer);
    timer = setTimeout(() => (armed = true), ARM_MS);
  }
  // Where the card sits in the page, scrolling aside.
  function layoutTop(): number | undefined {
    let y = 0;
    for (let n: HTMLElement | null = card ?? null; n; n = n.offsetParent as HTMLElement | null) y += n.offsetTop;
    return card ? y : undefined;
  }
  function moved(): boolean {
    const now = layoutTop();
    const shifted = now !== undefined && lastTop !== undefined && Math.abs(now - lastTop) > 2;
    lastTop = now;
    return shifted;
  }
  const question = $derived(`${approval.runId}|${approval.requestId ?? ""}|${approval.generation ?? ""}`);
  $effect(() => {
    void question;
    disarm();
    return () => clearTimeout(timer);
  });
  $effect(() => {
    if (!open) return;
    const onFocus = () => disarm();
    const onVisible = () => {
      if (document.visibilityState === "visible") disarm();
    };
    window.addEventListener("focus", onFocus);
    document.addEventListener("visibilitychange", onVisible);
    lastTop = layoutTop();
    const poll = setInterval(() => {
      if (moved()) disarm();
    }, 150);
    return () => {
      window.removeEventListener("focus", onFocus);
      document.removeEventListener("visibilitychange", onVisible);
      clearInterval(poll);
    };
  });
  // The buttons stay focusable while they wait (aria-disabled, not
  // disabled), so focus isn't dropped while they arm or while an answer is
  // on its way (A11Y-14); answer() above does the waiting.
  function answer(choice: "once" | "always" | "deny") {
    if (moved()) {
      disarm();
      return;
    }
    if (armed && !busy) onAnswer(choice);
  }

  // Only take focus when nobody is using the keyboard somewhere else: from
  // nowhere (the page), from the chat itself, or from another question's
  // card. A text box keeps it even when empty: right after Enter sends a
  // message the box is empty and still focused, and the next keys are a
  // follow-up, not an answer (D-2.05-9, D-2.05-2). App's announcement still
  // says the question, and Shift+Tab from the message box reaches the card.
  function mayTakeFocus(): boolean {
    const a = document.activeElement;
    if (!a || a === document.body || a === document.documentElement) return true;
    if (a instanceof HTMLTextAreaElement || a instanceof HTMLInputElement || (a instanceof HTMLElement && a.isContentEditable))
      return false;
    const chat = card?.closest('[role="log"]');
    return !!a.closest("[data-approval]") || (!!chat && chat.contains(a));
  }

  // A new open question: focus on Deny, so Enter or Space can only say no
  // (D-2.05-9). Never on Allow.
  $effect(() => {
    void question;
    if (untrack(() => approval.state) !== "open") return;
    tick().then(() => {
      if (approval.state === "open" && mayTakeFocus()) card?.querySelector<HTMLElement>(".deny")?.focus();
    });
  });

  // Focus was in the card when it closed (answered here or elsewhere): the
  // outcome takes it, instead of the page.
  let inside = false;
  function focusOut(e: FocusEvent) {
    const to = e.relatedTarget as Node | null;
    if (to && !card?.contains(to)) inside = false;
  }
  $effect(() => {
    if (open || !inside) return;
    inside = false;
    const now = document.activeElement;
    if (!now || now === document.body || card?.contains(now)) card?.querySelector<HTMLElement>(".outcome")?.focus();
  });

  const id = $props.id();
</script>

<!-- A group named by its question; App announces it, so the card is no live
     region: one inserted with its words is rarely read (A11Y-04). -->
<section
  class="card"
  class:done={!open}
  role="group"
  aria-labelledby="{id}-title"
  data-approval
  bind:this={card}
  onfocusin={() => (inside = true)}
  onfocusout={focusOut}
>
  <p class="title" id="{id}-title">{approval.title}</p>
  {#if approval.detail}
    <!-- Focusable, so a long command can be scrolled and read with the
         keyboard before you allow it (A11Y-V02). -->
    <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
    <pre class="detail" tabindex="0" role="region" aria-label="What Will wants to run">{approval.detail}</pre>
  {/if}
  {#if approval.note && open}<p class="note">{approval.note}</p>{/if}
  {#if open}
    <div class="buttons">
      <button class="pill deny" aria-disabled={busy || !armed} onclick={() => answer("deny")}>Deny</button>
      <button class="pill allow" aria-disabled={busy || !armed} onclick={() => answer("once")}>
        {approval.canAlwaysAllow ? "Allow" : "Allow once"}
      </button>
      {#if approval.canAlwaysAllow}
        <button class="pill" aria-disabled={busy || !armed} onclick={() => answer("always")}>Always allow</button>
      {/if}
    </div>
  {:else}
    <p class="outcome" class:no={approval.state === "denied"} tabindex="-1">
      <Icon name={approval.state === "denied" || approval.state === "gone" ? "close" : "check"} size={12} />
      {OUTCOME[approval.state]}
    </p>
  {/if}
</section>

<style>
  .card {
    margin: 12px 0;
    border-radius: var(--wisp-radius-card);
    background: var(--wisp-surface);
    box-shadow: var(--wisp-shadow-raised);
    padding: 16px 18px;
  }
  .card.done { box-shadow: 0 0 0 1px var(--wisp-border); padding: 12px 16px; }
  .title { font-weight: 600; font-size: 15px; }
  .detail {
    margin-top: 8px;
    padding: 8px 10px;
    border-radius: 10px;
    background: var(--wisp-surface-sunken);
    font-size: 13px;
    white-space: pre-wrap;
    word-break: break-word;
    max-height: 160px;
    overflow: auto;
  }
  .note { margin-top: 8px; font-size: 13px; color: var(--wisp-text-secondary); }
  .buttons { display: flex; gap: 8px; margin-top: 14px; }
  .pill {
    height: 34px;
    padding: 0 16px;
    border-radius: var(--wisp-radius-pill);
    background: var(--wisp-surface-sunken);
    font-size: 13px;
    font-weight: 600;
  }
  .pill:hover:not([aria-disabled="true"]) { background: var(--wisp-fill-hover); }
  /* Allow stays blue (D-2.05-1), the darker blue so white text is readable
     (D-7.02-9, VIS-03). */
  .pill.allow { background: var(--wisp-accent-strong); color: var(--wisp-on-accent); }
  .pill.allow:hover:not([aria-disabled="true"]) { background: var(--wisp-accent-strong-hover); }
  .pill.allow:active:not([aria-disabled="true"]) { background: var(--wisp-accent-strong-pressed); }
  .pill[aria-disabled="true"] { opacity: 0.55; cursor: default; }
  .outcome { margin-top: 6px; font-size: 13px; color: var(--wisp-text-secondary); display: flex; gap: 6px; align-items: center; border-radius: 6px; }
  .done .title { font-size: 14px; }
</style>
