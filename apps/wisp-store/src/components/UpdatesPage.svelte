<script lang="ts">
  // Updates (D-5.02-3): newer versions of apps, skills and Will's plugins,
  // one at a time or all at once. Desktop add-ons update by themselves at
  // the next login; the system image updates in the background.
  import { api, type Card, type Update } from "../lib/api";
  import { jobs, key, results, run } from "../lib/jobs.svelte";
  import Icon from "./Icon.svelte";
  import ItemIcon from "./ItemIcon.svelte";
  let { onopen, oncount }: { onopen: (c: Card) => void; oncount: (n: number) => void } = $props();

  let list = $state<{ items: Update[]; note: string } | null>(null);
  let checking = $state(false);
  async function load() {
    checking = true;
    list = await api.updates().catch(() => ({ items: [], note: "" }));
    checking = false;
    oncount(list.items.filter((u) => !u.automatic).length);
  }
  load();

  const ALL = "all:updates";
  async function one(u: Update) {
    const ok = await run(key(u.kind, u.id), "update", (on) => api.updateItem(u.kind, u.id, on));
    if (ok) load();
  }
  async function all() {
    const ok = await run(ALL, "update", (on) => api.updateAll(on));
    if (ok) load();
  }
  const manual = $derived(list?.items.filter((u) => !u.automatic) ?? []);
  const auto = $derived(list?.items.filter((u) => u.automatic) ?? []);
</script>

<div class="top">
  <p class="muted">
    {#if !list}Checking for updates…
    {:else if manual.length}{manual.length} {manual.length === 1 ? "update" : "updates"} ready
    {:else}Everything is up to date{/if}
  </p>
  <div class="row">
    <button class="pill small" onclick={load} disabled={checking || !!jobs[ALL]}><Icon name="updates" size={13} />Check again</button>
    {#if manual.length}
      <button class="pill small primary" onclick={all} disabled={!!jobs[ALL]}>{jobs[ALL] ? "Updating…" : "Update all"}</button>
    {/if}
  </div>
</div>
{#if jobs[ALL]}
  <p class="status">{jobs[ALL].progress.text}{jobs[ALL].progress.percent !== null ? ` · ${jobs[ALL].progress.percent}%` : "…"}</p>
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
          {#if jobs[k]}
            <span class="busy">{jobs[k].progress.text}{jobs[k].progress.percent !== null ? ` · ${jobs[k].progress.percent}%` : "…"}</span>
          {:else if results[k] && !results[k].ok}
            <span class="bad" title={results[k].text}><Icon name="warn" size={14} /> Didn't update</span>
          {/if}
          {#if !jobs[k]}
            <button class="pill small" disabled={!!jobs[ALL]} onclick={() => one(u)}>Update</button>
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
