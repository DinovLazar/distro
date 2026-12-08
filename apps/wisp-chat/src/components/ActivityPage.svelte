<script lang="ts">
  // Activity (Phase 4.04): Will's log. Every step Will took, in every
  // chat, newest first: each command, file, web page and question
  // (D-4.04-4). It follows along live while the page is open; a step Will
  // is still on pulses. "Problems" keeps only the steps that went wrong.
  // Click a step to open its chat.
  import { onMount } from "svelte";
  import { asEngineError } from "../lib/engine";
  import { sourceLabel, whenLabel } from "../lib/chats";
  import { dayHeading, getActivity, type Step } from "../lib/harness";
  import { toolLabel } from "../lib/tools";

  let { onOpenChat }: { onOpenChat: (id: string) => void } = $props();

  let steps = $state<Step[] | null>(null);
  let problem = $state("");
  let onlyProblems = $state(false);
  let openId = $state<string | null>(null);

  async function load() {
    try {
      steps = await getActivity();
      problem = "";
    } catch (e) {
      problem = asEngineError(e).message;
      steps ??= [];
    }
  }

  onMount(() => {
    load();
    // Live while Will works; slower when nothing is running.
    let timer: ReturnType<typeof setTimeout>;
    const tick = async () => {
      await load();
      const busy = steps?.some((s) => s.state === "running");
      timer = setTimeout(tick, busy ? 3000 : 10_000);
    };
    timer = setTimeout(tick, 3000);
    return () => clearTimeout(timer);
  });

  const failed = $derived((steps ?? []).filter((s) => s.state === "failed").length);
  const shown = $derived((steps ?? []).filter((s) => !onlyProblems || s.state === "failed"));
  const days = $derived.by(() => {
    const out: { day: string; list: Step[] }[] = [];
    for (const s of shown) {
      const day = dayHeading(s.at);
      if (out.at(-1)?.day !== day) out.push({ day, list: [] });
      out.at(-1)!.list.push(s);
    }
    return out;
  });

  function time(s: Step): string {
    return new Date(s.at * 1000).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
  }

  // "Show": one tab stop, the arrow keys move and choose (A11Y-13).
  function showKeys(e: KeyboardEvent) {
    if (!["ArrowDown", "ArrowRight", "ArrowUp", "ArrowLeft"].includes(e.key)) return;
    e.preventDefault();
    onlyProblems = !onlyProblems; // two choices: any arrow goes to the other
    const radios = (e.currentTarget as HTMLElement).parentElement?.querySelectorAll<HTMLElement>('[role="radio"]');
    radios?.[onlyProblems ? 1 : 0]?.focus();
  }

  function glyph(tool: string): string {
    if (tool === "terminal" || tool === "process" || tool === "execute_code") return "›_";
    if (["read_file", "write_file", "patch", "search_files"].includes(tool)) return "▤";
    if (tool.startsWith("web_") || tool.startsWith("browser_")) return "◍";
    if (tool === "clarify") return "?";
    if (tool.startsWith("mcp_")) return "⧉";
    return "•";
  }
</script>

<div class="hp">
  <p class="hp-intro">Every step Will took, in every chat. Click one to open its chat.</p>

  <div class="filter" role="radiogroup" aria-label="Show">
    <button
      role="radio"
      aria-checked={!onlyProblems}
      tabindex={onlyProblems ? -1 : 0}
      class:on={!onlyProblems}
      onclick={() => (onlyProblems = false)}
      onkeydown={showKeys}>All steps</button
    >
    <button
      role="radio"
      aria-checked={onlyProblems}
      aria-label={failed ? `Problems, ${failed}` : undefined}
      tabindex={onlyProblems ? 0 : -1}
      class:on={onlyProblems}
      onclick={() => (onlyProblems = true)}
      onkeydown={showKeys}
    >
      Problems{#if failed}<span class="badge">{failed}</span>{/if}
    </button>
  </div>

  {#if problem}<p class="hp-note bad">{problem}</p>{/if}

  {#if steps === null}
    <div class="hp-loading"><span class="hp-spin"></span>Reading Will’s log…</div>
  {:else if shown.length === 0}
    {#if !problem}
      <p class="hp-empty">
        {onlyProblems ? "Nothing went wrong lately." : "Nothing yet. When Will runs a command, opens a file or looks something up, it shows here."}
      </p>
    {/if}
  {:else}
    {#each days as group (group.day)}
      <h3 class="hp-section">{group.day}</h3>
      <div class="hp-list">
        {#each group.list as s (s.id)}
          {@const open = openId === s.id}
          <div class="step {s.state}" class:open>
            <button
              class="step-main"
              onclick={() => (s.state === "failed" && !open ? (openId = s.id) : onOpenChat(s.chat_id))}
              title={s.state === "failed" && !open ? "See what went wrong" : "Open the chat"}
            >
              <span class="glyph" aria-hidden="true">{glyph(s.tool)}</span>
              <span class="hp-row-text">
                <span class="what">
                  <span class="label">{toolLabel(s.tool)}</span>
                  {#if s.state === "running"}<span class="live" title="Will is on it"><span class="sr-only">Will is on it</span></span>{/if}
                  {#if s.state === "failed"}<span class="hp-tag red">Problem</span>{/if}
                  <span class="time">{time(s)}</span>
                </span>
                {#if s.detail}<code class="detail">{s.detail}</code>{/if}
                <span class="hp-sub chat">{s.chat_name}{sourceLabel(s.source) ? ` · ${sourceLabel(s.source)}` : ""}</span>
              </span>
            </button>
            {#if open && s.problem}
              <div class="why">
                <p>{s.problem}</p>
                <div class="hp-actions start">
                  <button class="hp-btn small" onclick={() => onOpenChat(s.chat_id)}>Open the chat</button>
                  <button class="hp-btn small" onclick={() => (openId = null)}>Close</button>
                </div>
              </div>
            {/if}
          </div>
        {/each}
      </div>
    {/each}
    {#if (steps?.length ?? 0) >= 200}<p class="hp-sub more">Showing the newest 200 steps. Older ones are in each chat.</p>{/if}
  {/if}
</div>

<style>
  .filter {
    display: grid;
    grid-template-columns: 1fr 1fr;
    padding: 3px;
    border-radius: var(--wisp-radius-control);
    background: var(--wisp-surface-sunken);
  }
  .filter button {
    height: 26px;
    border-radius: 8px;
    font-size: 12px;
    font-weight: 600;
    color: var(--wisp-text-secondary);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
  }
  .filter button.on { background: var(--wisp-surface); color: var(--wisp-text); box-shadow: 0 1px 3px rgba(var(--wisp-shadow-rgb), 0.08); }
  .badge {
    min-width: 16px;
    height: 16px;
    padding: 0 5px;
    border-radius: 8px;
    background: var(--danger);
    color: #fff;
    font-size: 10.5px;
    line-height: 16px;
  }
  .step { border-radius: var(--wisp-radius-control); }
  .step.open { background: var(--wisp-surface-sunken); }
  .step-main {
    width: 100%;
    display: flex;
    align-items: flex-start;
    gap: 10px;
    padding: 7px 8px;
    border-radius: var(--wisp-radius-control);
    text-align: left;
  }
  .step-main:hover { background: var(--wisp-surface-sunken); }
  .glyph {
    width: 24px;
    height: 24px;
    flex: none;
    border-radius: 7px;
    background: var(--wisp-surface-sunken);
    display: grid;
    place-items: center;
    font-family: var(--wisp-font-mono, "JetBrains Mono", monospace);
    font-size: 10.5px;
    font-weight: 600;
    color: var(--wisp-text-secondary);
  }
  .step-main:hover .glyph { background: var(--wisp-fill-hover); }
  .failed .glyph { background: rgba(194, 65, 45, 0.1); color: var(--wisp-danger-text); }
  .running .glyph { background: rgba(var(--wisp-accent-rgb), 0.1); color: var(--accent-text); }
  .what { display: flex; align-items: center; gap: 6px; min-width: 0; }
  .label { font-size: 13px; font-weight: 600; line-height: 1.4; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .what .hp-tag { margin: 0; }
  .time { margin-left: auto; font-size: 11.5px; color: var(--t3); font-variant-numeric: tabular-nums; flex: none; }
  .live {
    width: 7px;
    height: 7px;
    flex: none;
    border-radius: 50%;
    background: #fff;
    box-shadow: 0 0 0 1.5px var(--wisp-control-edge);
    animation: pulse 1.2s ease-in-out infinite;
  }
  @keyframes pulse { 50% { opacity: 0.3; } }
  .detail {
    margin-top: 2px;
    font-family: var(--wisp-font-mono, "JetBrains Mono", monospace);
    font-size: 11.5px;
    line-height: 1.45;
    color: var(--wisp-text);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .chat { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .why { padding: 0 10px 10px 42px; display: flex; flex-direction: column; gap: 8px; }
  /* Red words in the darker danger shade, 5.4:1 on the open row (A11Y-V01). */
  .why p { font-size: 12.5px; line-height: 1.5; color: var(--wisp-danger-text); overflow-wrap: anywhere; }
  .why .hp-btn { background: var(--wisp-surface); box-shadow: 0 0 0 1px var(--wisp-border); }
  .start { justify-content: flex-start; }
  .more { text-align: center; padding: 8px; }
  @media (prefers-reduced-motion: reduce) { .live { animation: none; } }
</style>
