<script lang="ts">
  // Goals and loops (D-3.01-9): what Will is keeping at in this chat, above
  // the message box, with Pause or Resume and Stop. Will sets them himself
  // when you ask ("keep going until the tests pass", "check the download
  // every 10 minutes"); the wisp-goals Hermes plugin runs them.
  import type { ChatAutomation, ChatGoal, ChatLoop } from "../lib/engine";
  import { pop } from "../lib/motion";

  let {
    auto,
    busy = false,
    onAct,
  }: {
    auto: ChatAutomation;
    /** a change is on its way: the buttons wait */
    busy?: boolean;
    onAct: (action: "pause" | "resume" | "stop", kind: "goal" | "loop") => void;
  } = $props();

  function goalLine(g: ChatGoal): string {
    if (g.status === "done") return `Goal met${g.reason ? `: ${g.reason}` : ""}`;
    if (g.status === "paused") return `Goal paused${g.reason ? `: ${g.reason}` : ""}`;
    return `Working until: ${g.text}`;
  }
  function goalMeta(g: ChatGoal): string {
    return g.status === "done" ? g.text : `${g.turns} of ${g.max_turns} turns`;
  }

  function minutes(s: number): string {
    if (s < 60) return "in under a minute";
    const m = Math.round(s / 60);
    return m < 60 ? `in ${m} min` : `in ${Math.round(m / 6) / 10} h`;
  }
  function loopLine(l: ChatLoop): string {
    if (l.status === "done") return `Finished: ${l.prompt}`;
    const cadence = l.every ? `Every ${l.every}` : "Now and then";
    return `${l.status === "paused" ? "Paused · " : ""}${cadence}: ${l.prompt}`;
  }
  function loopMeta(l: ChatLoop): string {
    const runs = l.times ? `${l.runs} of ${l.times} runs` : `${l.runs} ${l.runs === 1 ? "run" : "runs"}`;
    if (l.status === "done") return [runs, l.reason].filter(Boolean).join(" · ");
    if (l.status === "paused") return [runs, l.reason].filter(Boolean).join(" · ");
    return l.next_in != null ? `${runs} · next ${minutes(l.next_in)}` : runs;
  }
</script>

<div class="bars" transition:pop>
  {#each [{ kind: "goal" as const, item: auto.goal }, { kind: "loop" as const, item: auto.loop }] as row (row.kind)}
    {#if row.item}
      {@const item = row.item}
      <div class="bar" class:quiet={item.status !== "active"} role="status">
        <span class="mark" aria-hidden="true">{row.kind === "goal" ? "◎" : "↻"}</span>
        <span class="words">
          <span class="line">{row.kind === "goal" ? goalLine(auto.goal!) : loopLine(auto.loop!)}</span>
          <span class="meta">{row.kind === "goal" ? goalMeta(auto.goal!) : loopMeta(auto.loop!)}</span>
        </span>
        {#if item.status === "active"}
          <button class="b" disabled={busy} onclick={() => onAct("pause", row.kind)}>Pause</button>
        {:else if item.status === "paused"}
          <button class="b" disabled={busy} onclick={() => onAct("resume", row.kind)}>Resume</button>
        {/if}
        <button
          class="b"
          disabled={busy}
          onclick={() => onAct("stop", row.kind)}
          aria-label={item.status === "done" ? "Close" : row.kind === "goal" ? "Stop the goal" : "Stop the loop"}
        >
          {item.status === "done" ? "Close" : "Stop"}
        </button>
      </div>
    {/if}
  {/each}
</div>

<style>
  .bars { width: min(680px, 100% - 48px); margin: 0 auto 8px; display: flex; flex-direction: column; gap: 6px; }
  .bar {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 6px 6px 6px 14px;
    border-radius: var(--wisp-radius-pill);
    background: var(--wisp-surface);
    box-shadow: 0 0 0 1px var(--wisp-border), 0 1px 2px rgba(var(--wisp-shadow-rgb), 0.04);
    font-size: 13px;
  }
  .mark { color: var(--accent-text); font-size: 15px; line-height: 1; }
  .quiet .mark { color: var(--wisp-text-secondary); }
  .words { flex: 1; min-width: 0; display: flex; flex-direction: column; }
  .line { color: var(--wisp-text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .meta { color: var(--wisp-text-secondary); font-size: 12px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .b {
    flex: none;
    height: 28px;
    padding: 0 12px;
    border-radius: var(--wisp-radius-pill);
    font-size: 12.5px;
    font-weight: 600;
    color: var(--wisp-text-secondary);
    background: var(--wisp-surface-sunken);
  }
  .b:hover:not(:disabled) { color: var(--wisp-text); }
  .b:disabled { opacity: 0.5; }
</style>
