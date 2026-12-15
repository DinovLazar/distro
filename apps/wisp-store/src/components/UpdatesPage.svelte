<script lang="ts">
  // Updates (D-5.02-3): newer versions of apps, skills and Will's plugins,
  // one at a time or all at once. Desktop add-ons update by themselves at
  // the next login; the system image updates in the background.
  import { tick } from "svelte";
  import { api, type Card, type Update } from "../lib/api";
  import { jobs, key, results, run, spoken } from "../lib/jobs.svelte";
  import Icon from "./Icon.svelte";
  import ItemIcon from "./ItemIcon.svelte";
  let { onopen, oncount }: { onopen: (c: Card) => void; oncount: (n: number) => void } = $props();

  let list = $state<{ items: Update[]; note: string } | null>(null);
  let checking = $state(false);
  let page: HTMLElement | undefined = $state();
  let updated = $state(""); // what a screen reader hears when a row's update worked and the row goes
  let error = $state("");
  async function load() {
    checking = true;
    error = "";
    try { list = await api.updates(); } catch (e) { error = String(e); }
    checking = false;
    oncount((list?.items ?? []).filter((u) => !u.automatic).length);
  }
  load();

  // The buttons are aria-disabled, not disabled, while busy: a disabled
  // button drops keyboard focus in WebKit (A11Y-14). These guards do the
  // disabling.
  function checkAgain() {
    if (checking || jobs[ALL]) return;
    load();
  }

  const ALL = "all:updates";
  async function one(u: Update, e: MouseEvent) {
    if (jobs[ALL]) return;
    const k = key(u.kind, u.id);
    // The Update button gives way to the progress: keep focus on the row's
    // name meanwhile, not on the page (A11Y-14).
    const button = e.currentTarget as HTMLElement;
    const row = button.closest("li");
    const at = page && row ? [...page.querySelectorAll("li")].indexOf(row) : -1;
    if (document.activeElement === button) row?.querySelector<HTMLElement>(".main")?.focus();
    const ok = await run(k, "update", (on) => api.updateItem(u.kind, u.id, on), u.name);
    if (!ok) return;
    updated = spoken[k] ?? "";
    await load();
    // The row is gone once up to date: focus the one that took its place,
    // if focus went with it.
    await tick();
    const now = document.activeElement;
    if (at >= 0 && (!now || now === document.body)) {
      const rows = page ? [...page.querySelectorAll("li")] : [];
      rows[Math.min(at, rows.length - 1)]?.querySelector<HTMLElement>(".main")?.focus();
    }
  }
  async function all() {
    if (jobs[ALL]) return;
    const ok = await run(ALL, "update", (on) => api.updateAll(on), "everything");
    if (ok) load();
  }
  // Update all, for screen readers: the start, about halfway and the end,
  // never every percent (A11Y-15).
  const allSpoken = $derived(
    !jobs[ALL] && results[ALL]?.done?.restart ? "Updated. Restart the computer to finish." : (spoken[ALL] ?? ""),
  );
  const manual = $derived(list?.items.filter((u) => !u.automatic) ?? []);
  const auto = $derived(list?.items.filter((u) => u.automatic) ?? []);
</script>

<div bind:this={page}>
<!-- Live regions stay in the page and only their words change: words that
     come with a new region are usually not read (A11Y-15). -->
<p class="sr-only" role="status">{allSpoken}</p>
<p class="sr-only" role="status">{updated}</p>
<div class="top">
  <p class="muted">
    {#if error}Couldn’t check for updates. Try again.
    {:else if !list}Checking for updates…
    {:else if manual.length}{manual.length} {manual.length === 1 ? "update" : "updates"} ready
    {:else}Everything is up to date{/if}
  </p>
  <div class="row">
    <button class="pill small" onclick={checkAgain} aria-disabled={checking || !!jobs[ALL]}><Icon name="updates" size={13} />Check again</button>
    {#if manual.length}
      <button class="pill small primary" onclick={all} aria-disabled={!!jobs[ALL]}>{jobs[ALL] ? "Updating…" : "Update all"}</button>
    {/if}
  </div>
</div>
{#if jobs[ALL]}
  <p class="status" aria-hidden="true">{jobs[ALL].progress.text}{jobs[ALL].progress.percent !== null ? ` · ${jobs[ALL].progress.percent}%` : "…"}</p>
{:else if results[ALL] && !results[ALL].ok}
  <p class="status bad">{results[ALL].text}</p>
{:else if results[ALL]?.done?.restart}
  <p class="status">Updated. Restart the computer to finish.</p>
{/if}

{#if !list}
  {#each Array(4) as _, i (i)}<div class="ghost" style="height: 60px; margin: 0 12px 8px"></div>{/each}
{:else}
  {#if manual.length}
    <ul>
      {#each manual as u (u.kind + u.id)}
        {@const k = key(u.kind, u.id)}
        <li>
          <button class="main" onclick={() => u.id !== "system-packages" && onopen(u)}>
            <ItemIcon icon={u.icon} kind={u.kind} name={u.name} size={40} />
            <span class="text">
              <span class="name">{u.name}</span>
              <span class="sub">{u.from && u.to ? `${u.from} → ${u.to}` : u.to ? `New: ${u.to}` : u.summary || "A newer version is ready"}</span>
            </span>
          </button>
          <!-- Always there: the start, about halfway and a failure with its
               reason are read out, never every percent (A11Y-15). -->
          <span class="sr-only" role="status">{jobs[k] || (results[k] && !results[k].ok) ? (spoken[k] ?? "") : ""}</span>
          {#if jobs[k]}
            <span class="busy" aria-hidden="true">{jobs[k].progress.text}{jobs[k].progress.percent !== null ? ` · ${jobs[k].progress.percent}%` : "…"}</span>
          {:else if results[k] && !results[k].ok}
            <span class="bad" title={results[k].text}><Icon name="warn" size={14} /> Didn't update<span class="sr-only">: {results[k].text}</span></span>
          {/if}
          {#if !jobs[k]}
            <button class="pill small" aria-disabled={!!jobs[ALL]} onclick={(e) => one(u, e)}>Update</button>
          {/if}
        </li>
      {/each}
    </ul>
  {/if}
  {#if auto.length}
    <h2>Updating by themselves</h2>
    <p class="muted small">GNOME has these desktop add-ons' updates ready and applies them the next time you log in.</p>
    <ul>
      {#each auto as u (u.kind + u.id)}
        <li><span class="main static"><ItemIcon kind={u.kind} name={u.name} size={40} /><span class="name">{u.name}</span></span></li>
      {/each}
    </ul>
  {/if}
  {#if list.note}<p class="note"><Icon name="restart" size={14} />{list.note}</p>{/if}
{/if}
</div>

<style>
  .top { display: flex; align-items: center; justify-content: space-between; margin: 0 12px 14px; gap: 12px; }
  .row { display: flex; gap: 8px; }
  .status { margin: -6px 12px 12px; font-size: 13px; color: var(--accent-text); }
  .status.bad { color: var(--danger); }
  h2 { font-size: 18px; font-weight: 600; margin: 18px 12px 2px; }
  .small { font-size: 13px; margin: 0 12px 6px; }
  ul { list-style: none; padding: 0; margin: 0 12px; }
  li { display: flex; align-items: center; gap: 10px; padding: 4px 8px 4px 0; border-bottom: 1px solid var(--wisp-border); }
  li:last-child { border-bottom: 0; }
  .main { flex: 1; display: flex; align-items: center; gap: 12px; text-align: left; padding: 8px; border-radius: 12px; min-width: 0; }
  button.main:hover { background: var(--wisp-surface-sunken); }
  .text { display: flex; flex-direction: column; min-width: 0; }
  .name { font-weight: 600; }
  .sub { font-size: 12.5px; color: var(--wisp-text-secondary); }
  .busy { font-size: 13px; color: var(--accent-text); font-weight: 600; white-space: nowrap; }
  .bad { font-size: 13px; color: var(--danger); display: inline-flex; gap: 4px; align-items: center; }
  .note { display: flex; gap: 8px; align-items: center; margin: 20px 12px; font-size: 13px; color: var(--wisp-text-secondary); }
</style>
