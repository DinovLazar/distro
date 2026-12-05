<script lang="ts">
  // Skills (Phase 4.03): ready-made know-how Will can use. Every skill Will
  // has, in three groups (made by Will, added, built in), each with an
  // on/off switch. "Add skills" searches the official skills and the
  // community hubs (D-4.03-3); Hermes safety-scans each one before it
  // installs. Will can also write its own skills when asked: "Teach Will a
  // new skill" starts a chat for that.
  import { onMount, tick } from "svelte";
  import { asEngineError } from "../lib/engine";
  import {
    hubName,
    installSkill,
    listSkills,
    removeSkill,
    searchSkills,
    setSkillEnabled,
    skillTitle,
    type HubSkill,
    type Skill,
  } from "../lib/harness";
  import Icon from "./Icon.svelte";
  import Switch from "./Switch.svelte";

  let {
    onAsk,
    onSub,
  }: {
    onAsk: (text: string) => void;
    /** The page's own sub-page title, or null when back on the list. */
    onSub: (title: string | null) => void;
  } = $props();

  let skills = $state<Skill[] | null>(null);
  let problem = $state("");
  let filter = $state("");
  let busy = $state<Record<string, boolean>>({});
  let openName = $state<string | null>(null);

  // The "Add skills" sub-page.
  let adding = $state(false);
  let query = $state("");
  let results = $state<HubSkill[] | null>(null);
  let searching = $state(false);
  let searchError = $state("");
  let outcome = $state<Record<string, { kind: string; message: string }>>({});
  let installing = $state<string | null>(null);
  let searchField = $state<HTMLInputElement>();

  async function load() {
    try {
      skills = await listSkills();
      problem = "";
    } catch (e) {
      problem = asEngineError(e).message;
      skills ??= [];
    }
  }

  onMount(load);

  const shown = $derived.by(() => {
    const q = filter.trim().toLowerCase();
    const all = skills ?? [];
    return q
      ? all.filter((s) => `${s.name} ${s.description} ${s.category}`.toLowerCase().includes(q))
      : all;
  });
  const groups = $derived([
    { title: "Made by Will", list: shown.filter((s) => s.origin === "will") },
    { title: "Added", list: shown.filter((s) => s.origin === "hub") },
    { title: "Built in", list: shown.filter((s) => s.origin === "builtin") },
  ]);
  const offCount = $derived((skills ?? []).filter((s) => !s.enabled).length);
  const have = $derived(new Set((skills ?? []).map((s) => s.name)));

  async function flip(skill: Skill, on: boolean) {
    busy[skill.name] = true;
    try {
      await setSkillEnabled(skill.name, on);
      skill.enabled = on;
    } catch (e) {
      problem = asEngineError(e).message;
    } finally {
      busy[skill.name] = false;
    }
  }

  async function remove(skill: Skill) {
    busy[skill.name] = true;
    try {
      await removeSkill(skill.name);
      openName = null;
      await load();
    } catch (e) {
      problem = asEngineError(e).message;
    } finally {
      busy[skill.name] = false;
    }
  }

  async function openAdd() {
    adding = true;
    onSub("Add skills");
    await tick();
    searchField?.focus();
  }

  /** Called by the panel's back arrow and Esc: true if handled here. */
  export function back(): boolean {
    if (!adding) return false;
    adding = false;
    onSub(null);
    load();
    return true;
  }

  async function search() {
    const q = query.trim();
    if (!q || searching) return;
    searching = true;
    searchError = "";
    try {
      results = await searchSkills(q);
    } catch (e) {
      searchError = asEngineError(e).message;
      results = [];
    } finally {
      searching = false;
    }
  }

  async function add(hit: HubSkill, anyway = false) {
    installing = hit.identifier;
    try {
      outcome[hit.identifier] = await installSkill(hit.identifier, anyway);
    } catch (e) {
      outcome[hit.identifier] = { kind: "error", message: asEngineError(e).message };
    } finally {
      installing = null;
    }
  }

  function trustTag(t: string): { text: string; tone: string } {
    if (t === "builtin") return { text: "Official", tone: "green" };
    if (t === "trusted") return { text: "Trusted", tone: "green" };
    return { text: "Community", tone: "" };
  }
</script>

{#if adding}
  <div class="hp">
    <p class="hp-intro">Search the official skills and the community hubs. Hermes checks each skill for risky parts before it’s added.</p>
    <form
      class="hp-search"
      onsubmit={(e) => {
        e.preventDefault();
        search();
      }}
    >
      <Icon name="search" size={14} />
      <input bind:this={searchField} bind:value={query} placeholder="Slides, PDF, research…" aria-label="Search skill hubs" />
    </form>
    {#if searching}
      <div class="hp-loading"><span class="hp-spin"></span>Searching the hubs…</div>
    {:else if searchError}
      <p class="hp-note bad">{searchError}</p>
    {:else if results && results.length === 0}
      <p class="hp-empty">Nothing found. Try other words.</p>
    {:else if results}
      <div class="hp-list">
        {#each results as hit (hit.identifier)}
          {@const done = outcome[hit.identifier]}
          {@const tag = trustTag(hit.trust)}
          <div class="hp-row hit">
            <span class="hp-row-text">
              <span class="hp-name">{skillTitle(hit.name)}</span>
              <span class="tags">
                <span class="hp-tag {tag.tone}">{tag.text}</span>
                {#if hubName(hit.source) !== tag.text}<span class="hp-sub">{hubName(hit.source)}</span>{/if}
              </span>
              <span class="hp-desc">{hit.description}</span>
              {#if done?.kind === "needs-ok"}
                <div class="hp-note warn">
                  {done.message}
                  <div class="hp-actions" style="margin-top: 8px">
                    <button class="hp-btn small" onclick={() => delete outcome[hit.identifier]}>Don’t add</button>
                    <button class="hp-btn small" disabled={installing !== null} onclick={() => add(hit, true)}>Add anyway</button>
                  </div>
                </div>
              {:else if done?.kind === "blocked" || done?.kind === "error"}
                <p class="hp-note bad">{done.message}</p>
              {/if}
            </span>
            {#if done?.kind === "installed" || done?.kind === "already-there" || have.has(hit.name)}
              <span class="added"><Icon name="check" size={13} />Added</span>
            {:else if installing === hit.identifier}
              <span class="hp-spin" title="Checking and adding…"></span>
            {:else if !done || done.kind === "error"}
              <button class="hp-btn small" disabled={installing !== null} onclick={() => add(hit)}>Add</button>
            {/if}
          </div>
        {/each}
      </div>
    {:else}
      <p class="hp-empty">Type what you want Will to be good at, then press Enter.</p>
    {/if}
  </div>
{:else}
  <div class="hp">
    <p class="hp-intro">Ready-made know-how Will picks up when a job needs it. Switch one off and Will won’t use it.</p>
    <button class="hp-primary" onclick={openAdd}><Icon name="plus" size={15} /><span>Add skills</span></button>
    <button class="hp-link" onclick={() => onAsk("Make yourself a new skill: ")}>
      <Icon name="compose" size={13} /><span>Teach Will a new skill</span>
    </button>

    {#if problem}<p class="hp-note bad">{problem}</p>{/if}

    {#if skills === null}
      <div class="hp-loading"><span class="hp-spin"></span>Reading Will’s skills…</div>
    {:else if skills.length > 0}
      <label class="hp-search">
        <Icon name="search" size={14} />
        <input bind:value={filter} placeholder="Search {skills.length} skills" aria-label="Search Will’s skills" />
      </label>
      {#if offCount > 0 && !filter}<p class="hp-sub off">{offCount} switched off</p>{/if}
      {#each groups as group (group.title)}
        {#if group.list.length}
          <h3 class="hp-section">{group.title} <span class="hp-count">{group.list.length}</span></h3>
          <div class="hp-list">
            {#each group.list as skill (skill.name)}
              {@const open = openName === skill.name}
              <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
              <div class="hp-row click" class:open class:dim={!skill.enabled} onclick={() => (openName = open ? null : skill.name)}>
                <span class="hp-row-text">
                  <span class="hp-name">{skillTitle(skill.name)}</span>
                  {#if skill.category}<span class="hp-sub">{skillTitle(skill.category)}</span>{/if}
                  <span class="hp-desc">{skill.description}</span>
                  {#if open && skill.origin === "hub"}
                    <span class="hp-actions start">
                      <button
                        class="hp-btn small"
                        disabled={busy[skill.name]}
                        onclick={(e) => {
                          e.stopPropagation();
                          remove(skill);
                        }}>Remove skill</button>
                    </span>
                  {/if}
                </span>
                <span class="hp-switch">
                  <Switch
                    on={skill.enabled}
                    busy={busy[skill.name]}
                    label="Use {skillTitle(skill.name)}"
                    onChange={(on) => flip(skill, on)}
                  />
                </span>
              </div>
            {/each}
          </div>
        {/if}
      {/each}
      {#if shown.length === 0}<p class="hp-empty">No skill matches “{filter}”.</p>{/if}
    {/if}
  </div>
{/if}

<style>
  .hit { align-items: flex-start; }
  .hit .hp-row-text { gap: 3px; }
  .tags { display: flex; align-items: center; }
  .added { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; font-weight: 600; color: #1E7A4C; padding-top: 3px; white-space: nowrap; }
  .hp-row.dim .hp-name, .hp-row.dim .hp-desc { opacity: 0.55; }
  .off { padding: 0 8px; }
  .start { justify-content: flex-start; margin-top: 6px; }
</style>
