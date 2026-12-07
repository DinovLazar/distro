<script lang="ts">
  // Installed (D-5.02-3): apps, skills and add-ons this computer has, with
  // Remove. Apps that came with the system are listed too.
  import { tick } from "svelte";
  import { api, type Card, type Installed, type Platform } from "../lib/api";
  import { jobs, key, results, run, spoken } from "../lib/jobs.svelte";
  import Icon from "./Icon.svelte";
  import ItemIcon from "./ItemIcon.svelte";
  let { platform, onopen }: { platform: Platform; onopen: (c: Card) => void } = $props();

  let lib = $state<{ apps: Installed[]; skills: Installed[]; addons: Installed[] } | null>(null);
  let page: HTMLElement | undefined = $state();
  let removed = $state(""); // what a screen reader hears when a row goes
  async function load() {
    lib = await api.installed().catch(() => ({ apps: [], skills: [], addons: [] }));
  }
  load();

  async function remove(item: Installed, e: MouseEvent) {
    const k = key(item.kind, item.id);
    // The Remove button gives way to "Removing…": keep focus on the row's
    // name meanwhile, not on the page (A11Y-14).
    const button = e.currentTarget as HTMLElement;
    const row = button.closest("li");
    const at = page && row ? [...page.querySelectorAll("li")].indexOf(row) : -1;
    if (document.activeElement === button) row?.querySelector<HTMLElement>(".main")?.focus();
    const ok = await run(k, "remove", (on) => api.removeItem(item.kind, item.id, item.source, on), item.name);
    if (ok && lib) {
      const drop = (l: Installed[]) => l.filter((i) => !(i.kind === item.kind && i.id === item.id));
      // A layered package stays until the next restart: reload instead.
      if (item.source === "distro" && platform.image_based) await load();
      else lib = { apps: drop(lib.apps), skills: drop(lib.skills), addons: drop(lib.addons) };
      removed = spoken[k] ?? "";
      // The row is gone: focus the one that took its place, if focus went with it.
      await tick();
      const now = document.activeElement;
      if (at >= 0 && (!now || now === document.body)) {
        const rows = page ? [...page.querySelectorAll("li")] : [];
        rows[Math.min(at, rows.length - 1)]?.querySelector<HTMLElement>(".main")?.focus();
      }
    }
  }
  const groups = $derived(
    lib
      ? [
          { title: "Apps", items: lib.apps },
          { title: platform.wisp ? "Will's skills" : "Skills", items: lib.skills },
          { title: "Add-ons", items: lib.addons },
        ].filter((g) => g.items.length)
      : [],
  );
  const kindText: Record<string, string> = { extension: "Desktop add-on", plugin: "Will's plugin", skill: "Skill" };
</script>

<div bind:this={page}>
  <!-- Says when a removal worked; the row then goes (A11Y-15). -->
  <p class="sr-only" role="status">{removed}</p>
  {#if !lib}
    {#each Array(6) as _, i (i)}<div class="ghost" style="height: 60px; margin: 0 12px 8px"></div>{/each}
  {:else if !groups.length}
    <p class="empty">Nothing installed from the store yet.</p>
  {:else}
    {#each groups as g (g.title)}
      <section>
        <h2>{g.title} <span class="count">{g.items.length}</span></h2>
        <ul>
          {#each g.items as item (item.kind + item.id)}
            {@const k = key(item.kind, item.id)}
            <li>
              <button class="main" onclick={() => onopen(item)}>
                <ItemIcon icon={item.icon} kind={item.kind} name={item.name} size={40} />
                <span class="text">
                  <span class="name">{item.name}</span>
                  <span class="sub">
                    {kindText[item.kind] ?? (item.source === "distro" ? platform.distro : "Flathub")}{item.version ? ` · ${item.version}` : ""}
                    {#if item.pending_restart}<span class="restart"> · Restart to finish</span>{/if}
                  </span>
                </span>
              </button>
              <!-- Always there, so "Removing…" and "Couldn't remove" are read
                   out when they appear, with the reason (A11Y-15). -->
              <span role="status">
                {#if jobs[k]}
                  <span class="busy">Removing…</span>
                {:else if results[k] && !results[k].ok}
                  <span class="bad" title={results[k].text}><Icon name="warn" size={14} /> Couldn't remove<span class="sr-only">: {results[k].text}</span></span>
                {/if}
              </span>
              {#if !jobs[k]}
                {#if results[k] && !results[k].ok}
                  <button class="pill small danger" onclick={(e) => remove(item, e)}>Try again</button>
                {:else if !item.locked}
                  <button class="pill small danger" onclick={(e) => remove(item, e)}>Remove</button>
                {:else}
                  <span class="part" title="It comes with the system, so it can't be removed here">Part of {platform.wisp ? "Wisp" : "the system"}</span>
                {/if}
              {/if}
            </li>
          {/each}
        </ul>
      </section>
    {/each}
  {/if}
</div>

<style>
  section { margin: 0 12px 24px; }
  h2 { font-size: 18px; font-weight: 600; margin-bottom: 6px; display: flex; align-items: center; gap: 8px; }
  .count { font-size: 12px; font-weight: 600; color: var(--wisp-text-secondary); background: var(--wisp-surface-sunken); border-radius: 999px; padding: 0 8px; }
  ul { list-style: none; padding: 0; }
  li { display: flex; align-items: center; gap: 10px; padding: 4px 8px 4px 0; border-bottom: 1px solid var(--wisp-border); }
  li:last-child { border-bottom: 0; }
  .main { flex: 1; display: flex; align-items: center; gap: 12px; text-align: left; padding: 8px; border-radius: 12px; min-width: 0; }
  .main:hover { background: var(--wisp-surface-sunken); }
  .text { display: flex; flex-direction: column; min-width: 0; }
  .name { font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .sub { font-size: 12.5px; color: var(--wisp-text-secondary); }
  .restart { color: var(--wisp-warning-text); font-weight: 600; } /* 5.3:1 (A11Y-07) */
  .part { font-size: 13px; color: var(--t3); padding-right: 14px; }
  .busy { font-size: 13px; color: var(--accent-text); font-weight: 600; }
  .bad { font-size: 13px; color: var(--danger); display: inline-flex; gap: 4px; align-items: center; }
</style>
