<script lang="ts">
  // Will needs a yes, inside the chat you are looking at. Same choices as the
  // popups over the taskbar dots (D-2.05-1): Deny, Allow (the blue one, in
  // the middle) and Always allow; always-ask steps only get Deny / Allow once.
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
  function answer(choice: "once" | "always" | "deny") {
    if (moved()) {
      disarm();
      return;
    }
    if (armed && !busy) onAnswer(choice);
  }

  const OUTCOME: Record<string, string> = {
    allowed: "You allowed this.",
    always: "You allowed this, and Will won’t ask again for this kind of step.",
    denied: "You said no.",
    gone: "This question has gone (it timed out or was answered elsewhere).",
  };
</script>

<section class="card" class:done={!open} aria-live="polite" bind:this={card}>
  <p class="title">{approval.title}</p>
  {#if approval.detail}<pre class="detail">{approval.detail}</pre>{/if}
  {#if approval.note && open}<p class="note">{approval.note}</p>{/if}
  {#if open}
    <div class="buttons">
      <button class="pill" disabled={busy || !armed} onclick={() => answer("deny")}>Deny</button>
      <button class="pill allow" disabled={busy || !armed} onclick={() => answer("once")}>
        {approval.canAlwaysAllow ? "Allow" : "Allow once"}
      </button>
      {#if approval.canAlwaysAllow}
        <button class="pill" disabled={busy || !armed} onclick={() => answer("always")}>Always allow</button>
      {/if}
    </div>
  {:else}
    <p class="outcome" class:no={approval.state === "denied"}>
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
  .pill:hover:not(:disabled) { background: #E9E8E3; }
  .pill.allow { background: var(--wisp-accent); color: var(--wisp-on-accent); }
  .pill.allow:hover:not(:disabled) { background: #4560F0; }
  .pill:disabled { opacity: 0.55; cursor: default; }
  .outcome { margin-top: 6px; font-size: 13px; color: var(--wisp-text-secondary); display: flex; gap: 6px; align-items: center; }
  .done .title { font-size: 14px; }
</style>
