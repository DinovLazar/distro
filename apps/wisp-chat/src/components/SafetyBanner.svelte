<script lang="ts">
  // Will's safety rules are off (D-4.03-7, SEC-24): the wisp-autonomy plugin
  // isn't running or approvals aren't manual, so Will could act without
  // asking. A calm banner over the chat says so, and its button turns them
  // back on. Nothing changes until the user clicks it.
  import { wispSlide } from "../lib/motion";
  import { fixSafetyRules, safetyStatus, type Safety } from "../lib/safety";

  const POLL_MS = 15_000;
  // After a fix, Will's engine restarts and checks itself again; the old
  // "off" can linger for a moment, so it doesn't bring the banner straight back.
  const SETTLE_MS = 60_000;

  let status = $state<Safety | null>(null);
  let busy = $state(false);
  let failed = $state(false);
  let quietUntil = 0;

  async function check() {
    let s: Safety;
    try {
      s = await safetyStatus();
    } catch {
      return; // not known: leave things as they are
    }
    if (s.safety === "off" && Date.now() < quietUntil) return;
    if (s.safety !== "off") {
      quietUntil = 0;
      failed = false;
    }
    status = s;
  }

  async function fix() {
    busy = true;
    failed = false;
    try {
      await fixSafetyRules();
      quietUntil = Date.now() + SETTLE_MS;
      status = null;
    } catch {
      failed = true;
    } finally {
      busy = false;
    }
  }

  $effect(() => {
    check();
    const id = setInterval(check, POLL_MS);
    window.addEventListener("focus", check);
    return () => {
      clearInterval(id);
      window.removeEventListener("focus", check);
    };
  });
</script>

{#if status?.safety === "off"}
  <section class="banner" role="status" transition:wispSlide>
    <span class="dot" aria-hidden="true"></span>
    <div class="text">
      <p class="title">Will’s safety rules are off</p>
      <p class="body">Will can act without asking you first.</p>
      {#if failed}<p class="body">That didn’t work. Try again in a moment.</p>{/if}
    </div>
    <button class="pill" disabled={busy} onclick={fix}>
      {busy ? "Turning them back on…" : "Turn them back on"}
    </button>
  </section>
{/if}

<style>
  .banner {
    flex: none;
    width: min(680px, 100% - 48px);
    margin: 4px auto 8px;
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 12px 12px 12px 16px;
    border-radius: var(--wisp-radius-card);
    background: var(--wisp-surface);
    box-shadow: var(--wisp-shadow-raised);
  }
  /* The "needs you" yellow of the taskbar dots (D-2.03-1). */
  .dot {
    flex: none;
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: var(--wisp-dot-yellow);
  }
  .text { flex: 1; min-width: 0; }
  .title { font-weight: 600; font-size: 14px; }
  .body { margin-top: 2px; font-size: 13px; color: var(--wisp-text-secondary); }
  .pill {
    flex: none;
    height: 34px;
    padding: 0 16px;
    border-radius: var(--wisp-radius-pill);
    background: var(--wisp-primary-button);
    color: var(--wisp-on-primary);
    font-size: 13px;
    font-weight: 600;
  }
  .pill:hover:not(:disabled) { background: var(--wisp-primary-button-hover); }
  .pill:disabled { opacity: 0.55; cursor: default; }
</style>
