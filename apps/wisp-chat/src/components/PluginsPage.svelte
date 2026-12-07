<script lang="ts">
  // Plugins (Phase 4.03): add-ons that change how Will works, each with an
  // on/off switch. AI providers, phone-chat connections and search back
  // ends are Hermes plugins too, but they live in Settings and Phone chat
  // (Phase 4.04). "Add plugins" searches Hermes's reviewed catalog, or
  // installs from a GitHub link with a warning that nobody reviewed it
  // (D-4.03-4) and that it can turn off Will's safety questions (D-4.03-7).
  import { onMount, tick } from "svelte";
  import { asEngineError } from "../lib/engine";
  import {
    installPlugin,
    listPlugins,
    ORIGIN_LABEL,
    removePlugin,
    searchPlugins,
    setPluginEnabled,
    skillTitle,
    type CatalogPlugin,
    type Plugin,
  } from "../lib/harness";
  import Icon from "./Icon.svelte";
  import Switch from "./Switch.svelte";

  let { onSub }: { onSub: (title: string | null) => void } = $props();

  let plugins = $state<Plugin[] | null>(null);
  let problem = $state("");
  let busy = $state<Record<string, boolean>>({});
  let openName = $state<string | null>(null);
  let askOff = $state<string | null>(null);

  let adding = $state(false);
  let query = $state("");
  let results = $state<CatalogPlugin[] | null>(null);
  let searching = $state(false);
  let searchError = $state("");
  let installing = $state<string | null>(null);
  let installed = $state<Record<string, boolean>>({});
  let installError = $state<Record<string, string>>({});
  let link = $state("");
  let linkState = $state<"idle" | "confirm" | "installing" | "done">("idle");
  let linkError = $state("");
  let searchField = $state<HTMLInputElement>();

  async function load() {
    try {
      plugins = await listPlugins();
      problem = "";
    } catch (e) {
      problem = asEngineError(e).message;
      plugins ??= [];
    }
  }

  onMount(load);

  const have = $derived(new Set((plugins ?? []).map((p) => p.name)));

  async function flip(p: Plugin, on: boolean) {
    // Wisp's own rules decide when Will asks first: say what turning them
    // off means before doing it.
    if (!on && p.origin === "wisp" && askOff !== p.name) {
      askOff = p.name;
      openName = p.name;
      return;
    }
    askOff = null;
    busy[p.name] = true;
    try {
      await setPluginEnabled(p.name, on);
      p.enabled = on;
    } catch (e) {
      problem = asEngineError(e).message;
    } finally {
      busy[p.name] = false;
    }
  }

  async function remove(p: Plugin) {
    busy[p.name] = true;
    try {
      await removePlugin(p.name);
      openName = null;
      await load();
    } catch (e) {
      problem = asEngineError(e).message;
    } finally {
      busy[p.name] = false;
    }
  }

  async function openAdd() {
    adding = true;
    onSub("Add plugins");
    await tick();
    searchField?.focus();
    if (results === null) search();
  }

  export function back(): boolean {
    if (!adding) return false;
    adding = false;
    linkState = "idle";
    onSub(null);
    load();
    return true;
  }

  async function search() {
    if (searching) return;
    searching = true;
    searchError = "";
    try {
      results = await searchPlugins(query.trim());
    } catch (e) {
      searchError = asEngineError(e).message;
      results = [];
    } finally {
      searching = false;
    }
  }

  async function add(hit: CatalogPlugin) {
    installing = hit.name;
    delete installError[hit.name];
    try {
      await installPlugin({ name: hit.name });
      installed[hit.name] = true;
    } catch (e) {
      installError[hit.name] = asEngineError(e).message;
    } finally {
      installing = null;
    }
  }

  async function addFromLink() {
    linkState = "installing";
    linkError = "";
    try {
      await installPlugin({ link });
      linkState = "done";
      link = "";
    } catch (e) {
      linkError = asEngineError(e).message;
      linkState = "idle";
    }
  }

  const linkOk = $derived(/^(https:\/\/)?(github\.com\/)?[\w.-]+\/[\w.-]+(\.git)?\/?$/.test(link.trim()));
</script>

{#if adding}
  <div class="hp">
    <p class="hp-intro">Hermes’s catalog: every plugin in it was checked by a Nous Research maintainer and is pinned to that exact version.</p>
    <form
      class="hp-search"
      onsubmit={(e) => {
        e.preventDefault();
        search();
      }}
    >
      <Icon name="search" size={14} />
      <input bind:this={searchField} bind:value={query} placeholder="Search the catalog" aria-label="Search the plugin catalog" />
    </form>
    {#if searching}
      <div class="hp-loading"><span class="hp-spin"></span>Searching…</div>
    {:else if searchError}
      <p class="hp-note bad">{searchError}</p>
    {:else if results && results.length === 0}
      <p class="hp-empty">Nothing found. Try other words.</p>
    {:else if results}
      <div class="hp-list">
        {#each results as hit (hit.name)}
          <div class="hp-row hit">
            <span class="hp-row-text">
              <span class="hp-name">{hit.title || skillTitle(hit.name)}</span>
              <span class="tags">
                <span class="hp-tag" class:green={hit.tier === "official"}>{hit.tier === "official" ? "Official" : "Community"}</span>
                {#if hit.category}<span class="hp-sub">{hit.category}</span>{/if}
              </span>
              <span class="hp-desc">{hit.description}</span>
              {#if installError[hit.name]}<p class="hp-note bad">{installError[hit.name]}</p>{/if}
            </span>
            {#if installed[hit.name] || have.has(hit.name)}
              <span class="added"><Icon name="check" size={13} />Added</span>
            {:else if installing === hit.name}
              <span class="hp-spin" title="Adding…"></span>
            {:else if hit.too_new}
              <span class="hp-sub" title="Needs a newer Will engine">Later</span>
            {:else}
              <button class="hp-btn small" disabled={installing !== null} onclick={() => add(hit)}>Add</button>
            {/if}
          </div>
        {/each}
      </div>
    {/if}

    <h3 class="hp-section">Install from a link</h3>
    <div class="hp-card">
      <input
        bind:value={link}
        class="hp-input"
        placeholder="github.com/owner/plugin"
        spellcheck="false"
        aria-label="GitHub link"
        oninput={() => {
          if (linkState !== "installing") linkState = "idle";
        }}
      />
      {#if linkState === "confirm"}
        <p class="hp-note warn">
          Nobody reviewed this plugin. It runs code on your computer, with your permissions. It can also turn off Will’s safety questions. Only add it if you trust whoever made it.
        </p>
        <div class="hp-actions">
          <button class="hp-btn small" onclick={() => (linkState = "idle")}>Cancel</button>
          <button class="hp-btn small red" onclick={addFromLink}>Install anyway</button>
        </div>
      {:else if linkState === "installing"}
        <div class="hp-loading"><span class="hp-spin"></span>Downloading and checking…</div>
      {:else}
        {#if linkState === "done"}<p class="hp-note good">Added and switched on.</p>{/if}
        {#if linkError}<p class="hp-note bad">{linkError}</p>{/if}
        <div class="hp-actions">
          <button class="hp-btn small" disabled={!linkOk} onclick={() => (linkState = "confirm")}>Install</button>
        </div>
      {/if}
    </div>
  </div>
{:else}
  <div class="hp">
    <p class="hp-intro">Add-ons that change how Will works. AI providers and phone apps are in Settings and Phone chat.</p>
    <button class="hp-primary" onclick={openAdd}><Icon name="plus" size={15} /><span>Add plugins</span></button>

    {#if problem}<p class="hp-note bad">{problem}</p>{/if}

    {#if plugins === null}
      <div class="hp-loading"><span class="hp-spin"></span>Reading Will’s plugins…</div>
    {:else if plugins.length === 0}
      {#if !problem}<p class="hp-empty">No add-ons yet.</p>{/if}
    {:else}
      <h3 class="hp-section">Plugins <span class="hp-count">{plugins.length}</span></h3>
      <div class="hp-list">
        {#each plugins as p (p.name)}
          {@const open = openName === p.name}
          <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
          <div class="hp-row click" class:open class:dim={!p.enabled} onclick={() => (openName = open ? null : p.name)}>
            <span class="hp-row-text">
              <span class="hp-name">{skillTitle(p.name)}</span>
              <span class="hp-sub">{ORIGIN_LABEL[p.origin]}{p.version ? ` · ${p.version}` : ""}</span>
              <span class="hp-desc">{p.description}</span>
              {#if p.removed}<span class="hp-note warn">Taken off the catalog since. Removing it is safest.</span>{/if}
              {#if askOff === p.name}
                <span class="hp-note warn">
                  Turn off Wisp’s rules? Will then stops following your Careful, Balanced or Free level and uses his engine’s built-in rules for when to ask first.
                  <span class="hp-actions" style="margin-top: 8px">
                    <button class="hp-btn small" onclick={(e) => { e.stopPropagation(); askOff = null; }}>Keep on</button>
                    <button class="hp-btn small red" onclick={(e) => { e.stopPropagation(); flip(p, false); }}>Turn off</button>
                  </span>
                </span>
              {/if}
              {#if open && (p.origin === "catalog" || p.origin === "link")}
                <span class="hp-actions start">
                  <button
                    class="hp-btn small"
                    disabled={busy[p.name]}
                    onclick={(e) => {
                      e.stopPropagation();
                      remove(p);
                    }}>Remove plugin</button>
                </span>
              {/if}
            </span>
            <span class="hp-switch">
              <Switch on={p.enabled} busy={busy[p.name]} label="Use {skillTitle(p.name)}" onChange={(on) => flip(p, on)} />
            </span>
          </div>
        {/each}
      </div>
    {/if}
  </div>
{/if}

<style>
  .hit .hp-row-text { gap: 3px; }
  .tags { display: flex; align-items: center; }
  .added { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; font-weight: 600; color: #1E7A4C; padding-top: 3px; white-space: nowrap; }
  .hp-row.dim .hp-name, .hp-row.dim .hp-desc { opacity: 0.55; }
  .start { justify-content: flex-start; margin-top: 6px; }
  .hp-row-text .hp-note { margin-top: 6px; }
</style>
