<script lang="ts">
  // Usage (Phase 4.04): how much Will has used, so a bill never surprises
  // you. Tokens and the cost estimate for 7, 30 or 90 days, a bar per day,
  // the models that used the most, and how much came from the cache. With
  // a subscription (ChatGPT, Claude) or OpenRouter credit, the plan's own
  // limits show on top.
  import { onMount } from "svelte";
  import { asEngineError } from "../lib/engine";
  import { compact, dollars, fillDays, getUsage, planLimits, type Plan, type Usage } from "../lib/harness";
  import { prettyModel } from "../lib/models";
  import { toolLabel } from "../lib/tools";

  const RANGES = [7, 30, 90];
  let days = $state(30);
  let usage = $state<Usage | null>(null);
  let plan = $state<Plan | null>(null);
  let problem = $state("");
  let loading = $state(true);
  let hover = $state<number | null>(null);

  async function load() {
    loading = true;
    try {
      usage = await getUsage(days);
      problem = "";
    } catch (e) {
      problem = asEngineError(e).message;
    } finally {
      loading = false;
    }
  }

  onMount(() => {
    load();
    planLimits()
      .then((p) => (plan = p))
      .catch(() => {});
  });

  const bars = $derived(usage ? fillDays(usage) : []);
  const most = $derived(Math.max(1, ...bars.map((b) => b.tokens)));
  const total = $derived(usage ? usage.totals.input + usage.totals.output : 0);
  const cost = $derived(usage ? Math.max(usage.totals.cost, usage.totals.actual_cost) : 0);
  const cachedShare = $derived(
    usage && usage.totals.input + usage.totals.cache_read > 0
      ? Math.round((100 * usage.totals.cache_read) / (usage.totals.input + usage.totals.cache_read))
      : 0,
  );
  const shown = $derived(hover !== null ? bars[hover] : null);

  // Range: one tab stop, the arrow keys move and choose (A11Y-13).
  function rangeKeys(e: KeyboardEvent) {
    const step = e.key === "ArrowDown" || e.key === "ArrowRight" ? 1 : e.key === "ArrowUp" || e.key === "ArrowLeft" ? -1 : 0;
    if (!step) return;
    e.preventDefault();
    const radios = [...((e.currentTarget as HTMLElement).parentElement?.querySelectorAll<HTMLElement>('[role="radio"]') ?? [])];
    const i = (radios.indexOf(e.currentTarget as HTMLElement) + step + radios.length) % radios.length;
    pickRange(RANGES[i]);
    radios[i]?.focus();
  }

  function pickRange(r: number) {
    days = r;
    load();
  }

  // The bars are drawn for the eye; the days with use are also a table
  // for Orca (A11Y-18).
  const usedDays = $derived(bars.filter((b) => b.tokens > 0));

  // Which bar the pointer is over, from one listener on the chart.
  function hoverBar(e: PointerEvent) {
    const i = (e.target as HTMLElement).closest<HTMLElement>("[data-i]")?.dataset.i;
    hover = i === undefined ? null : Number(i);
  }

  function dayLabel(key: string): string {
    const [y, m, d] = key.split("-").map(Number);
    return new Date(y, m - 1, d).toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
  }

  function resets(at: string | null): string {
    if (!at) return "";
    const t = new Date(at);
    if (Number.isNaN(t.getTime())) return "";
    return `Resets ${t.toLocaleDateString(undefined, { weekday: "short" })} ${t.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" })}`;
  }
</script>

<div class="hp">
  <p class="hp-intro">How much Will has used, so a bill never surprises you.</p>

  {#if plan}
    <div class="hp-card plan">
      <span class="hp-name">{plan.title}{plan.plan ? ` · ${plan.plan}` : ""}</span>
      {#each plan.windows as w (w.label)}
        <div class="meter">
          <div class="meter-top">
            <span>{w.label}</span>
            {#if w.used_percent !== null}<span class="num">{Math.round(w.used_percent)}% used</span>{/if}
          </div>
          {#if w.used_percent !== null}
            <div class="track"><div class="fill" class:high={w.used_percent >= 80} style="width: {Math.min(100, w.used_percent)}%"></div></div>
          {/if}
          {#if w.detail || w.resets_at}<span class="hp-sub">{w.detail ?? resets(w.resets_at)}</span>{/if}
        </div>
      {/each}
    </div>
  {/if}

  <div class="range" role="radiogroup" aria-label="Range">
    {#each RANGES as r (r)}
      <button
        role="radio"
        aria-checked={days === r}
        tabindex={days === r ? 0 : -1}
        class:on={days === r}
        onclick={() => pickRange(r)}
        onkeydown={rangeKeys}>{r} days</button
      >
    {/each}
  </div>

  {#if problem}<p class="hp-note bad">{problem}</p>{/if}

  {#if usage === null && loading}
    <div class="hp-loading"><span class="hp-spin"></span>Adding it up…</div>
  {:else if usage}
    <div class="totals" class:fade={loading}>
      <div class="stat">
        <span class="big num">{compact(total)}</span>
        <span class="hp-sub">tokens</span>
      </div>
      <div class="stat">
        <span class="big num">{dollars(cost)}</span>
        <span class="hp-sub">{usage.totals.actual_cost > 0 ? "charged" : "estimated"}</span>
      </div>
      <div class="stat">
        <span class="big num">{usage.totals.chats}</span>
        <span class="hp-sub">{usage.totals.chats === 1 ? "chat" : "chats"}</span>
      </div>
    </div>

    <div class="chart" class:fade={loading}>
      <div class="chart-head">
        {#if shown}
          <span class="hp-sub">{dayLabel(shown.day)}</span>
          <span class="hp-sub num">{compact(shown.tokens)} tokens{shown.cost > 0 ? ` · ${dollars(shown.cost)}` : ""}</span>
        {:else}
          <span class="hp-sub">Tokens per day</span>
          <span class="hp-sub num">most {compact(most === 1 ? 0 : most)}</span>
        {/if}
      </div>
      <!-- Hidden from Orca: the table below says the same in words. -->
      <div class="bars" aria-hidden="true" style="--n: {bars.length}" onpointerover={hoverBar} onpointerleave={() => (hover = null)}>
        {#each bars as b, i (b.day)}
          <span class="bar" class:hot={hover === i} data-i={i} title="{dayLabel(b.day)}: {compact(b.tokens)} tokens">
            <span class="bar-fill" style="height: {b.tokens ? Math.max(4, (100 * b.tokens) / most) : 0}%"></span>
          </span>
        {/each}
      </div>
      {#if usedDays.length}
        <!-- The wrapper does the hiding: a table won't shrink to 1 px itself. -->
        <div class="sr-only">
          <table>
            <caption>Tokens on each day Will was used, last {usage.days} days</caption>
            <thead><tr><th scope="col">Day</th><th scope="col">Used</th></tr></thead>
            <tbody>
              {#each usedDays as b (b.day)}
                <tr>
                  <th scope="row">{dayLabel(b.day)}</th>
                  <td>{compact(b.tokens)} tokens{b.cost > 0 ? ` · ${dollars(b.cost)}` : ""}</td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      {/if}
    </div>

    {#if total === 0 && usage.totals.chats === 0}
      <p class="hp-empty">Nothing used in the last {days} days.</p>
    {:else}
      {#if cost === 0 && total > 0}
        <p class="hp-note">No cost estimate: the models were a subscription, a local model, or ones whose prices Hermes doesn’t know.</p>
      {/if}
      {#if cachedShare > 0}
        <p class="hp-note good">{cachedShare}% of what Will read came from the cache ({compact(usage.totals.cache_read)} tokens), which costs much less.</p>
      {/if}

      {#if usage.models.length}
        <h3 class="hp-section">Models <span class="hp-count">{usage.models.length}</span></h3>
        <div class="hp-list">
          {#each usage.models as m (m.model)}
            <div class="model">
              <div class="model-top">
                <span class="hp-name model-name" title={m.model}>{prettyModel(m.model)}</span>
                <span class="hp-sub num">{compact(m.tokens)}{m.cost > 0 ? ` · ${dollars(m.cost)}` : ""}</span>
              </div>
              <div class="track thin"><div class="fill" style="width: {(100 * m.tokens) / Math.max(1, usage.models[0].tokens)}%"></div></div>
            </div>
          {/each}
        </div>
      {/if}

      {#if usage.tools.length}
        <h3 class="hp-section">Most used steps</h3>
        <div class="tools">
          {#each usage.tools as t (t.tool)}
            <span class="tool"><span>{toolLabel(t.tool)}</span><span class="num">{t.count}</span></span>
          {/each}
        </div>
      {/if}
    {/if}
  {/if}
</div>

<style>
  .num { font-variant-numeric: tabular-nums; }
  .range {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    padding: 3px;
    border-radius: var(--wisp-radius-control);
    background: var(--wisp-surface-sunken);
  }
  .range button {
    height: 26px;
    border-radius: 8px;
    font-size: 12px;
    font-weight: 600;
    color: var(--wisp-text-secondary);
  }
  .range button.on { background: var(--wisp-surface); color: var(--wisp-text); box-shadow: 0 1px 3px rgba(var(--wisp-shadow-rgb), 0.08); }
  .totals { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; padding: 4px 4px 0; transition: opacity 0.15s; }
  .stat { display: flex; flex-direction: column; padding: 4px; }
  .big { font-size: 20px; font-weight: 650; letter-spacing: -0.01em; line-height: 1.2; }
  .fade { opacity: 0.5; }
  .chart { padding: 2px 4px; transition: opacity 0.15s; }
  .chart-head { display: flex; justify-content: space-between; padding: 0 4px 6px; }
  .bars {
    height: 72px;
    display: grid;
    grid-template-columns: repeat(var(--n), 1fr);
    gap: 2px;
    align-items: end;
    border-bottom: 1px solid var(--wisp-border);
  }
  .bar { height: 100%; display: flex; align-items: flex-end; cursor: default; }
  /* Solid darker accent, 5.5:1 on the panel; was the accent at 55 %,
     2.1:1 (D-7.02-9; A11Y-18, A11Y-09). The bar under the pointer goes
     darker still. */
  .bar-fill {
    width: 100%;
    border-radius: 3px 3px 0 0;
    background: var(--wisp-accent-strong);
    transition: background 0.12s, height 0.25s cubic-bezier(0.2, 0.8, 0.2, 1);
  }
  .bar.hot .bar-fill { background: var(--wisp-accent-strong-pressed); }
  .plan { gap: 8px; }
  .meter { display: flex; flex-direction: column; gap: 4px; }
  .meter-top { display: flex; justify-content: space-between; font-size: 12.5px; }
  .track { height: 6px; border-radius: 3px; background: var(--wisp-surface-sunken); overflow: hidden; }
  .track.thin { height: 4px; }
  .fill { height: 100%; border-radius: 3px; background: var(--wisp-accent); }
  .fill.high { background: var(--wisp-dot-yellow, #F5B83D); }
  .model { padding: 6px 8px; display: flex; flex-direction: column; gap: 5px; }
  .model-top { display: flex; align-items: baseline; gap: 8px; }
  .model-name { flex: 1; min-width: 0; font-size: 12.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .tools { display: flex; flex-wrap: wrap; gap: 5px; padding: 2px 4px; }
  .tool {
    display: inline-flex;
    gap: 6px;
    align-items: center;
    height: 24px;
    padding: 0 9px;
    border-radius: var(--wisp-radius-pill);
    background: var(--wisp-surface-sunken);
    font-size: 11.5px;
    color: var(--wisp-text-secondary);
  }
  .tool .num { font-weight: 600; color: var(--wisp-text); }
</style>
