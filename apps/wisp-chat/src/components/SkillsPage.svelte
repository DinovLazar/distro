<script lang="ts">
  // Skills (Phase 4.03): ready-made know-how Will can use. Every skill Will
  // has, in three groups (made by Will, added, built in), each with an
  // on/off switch. "Add skills" searches the official skills and the
  // community hubs (D-4.03-3); Hermes safety-scans each one before it
  // installs. Will can also write its own skills when asked: "Teach Will a
  // new skill" starts a chat for that.
  //
  // Skill recording (Phase 4.07): "Record a skill" records a job on screen
  // (the GNOME extension does the recording, the window steps aside); when
  // it stops, the recording opens here to be checked (RecordingPage). Every
  // recording is listed under Recordings and kept until deleted (D-4.07-3).
  // Only the one the shell is recording right now can't be opened; one cut
  // off by GNOME Shell going away opens and deletes like any other (CHB-V01).
  import { onDestroy, onMount, tick } from "svelte";
  import { asEngineError, imagePreview } from "../lib/engine";
  import {
    hubName,
    installSkill,
    listRecordings,
    listSkills,
    recordingState,
    removeSkill,
    searchSkills,
    setSkillEnabled,
    skillTitle,
    startRecording,
    stopRecording,
    whenRecorded,
    type HubSkill,
    type Lesson,
    type RecordingState,
    type RecordingSummary,
    type Skill,
  } from "../lib/harness";
  import Icon from "./Icon.svelte";
  import RecordingPage from "./RecordingPage.svelte";
  import Switch from "./Switch.svelte";

  let {
    onAsk,
    onSub,
    onTeach,
    onOpenChat,
    openRecording = null,
  }: {
    onAsk: (text: string) => void;
    /** The page's own sub-page title, or null when back on the list. */
    onSub: (title: string | null) => void;
    /** Teach Will a checked recording in a new chat; resolves to its id. */
    onTeach: (lesson: Lesson, recording: string) => Promise<string | null>;
    onOpenChat: (id: string) => void;
    /** Open this recording's check page first (a recording just stopped). */
    openRecording?: string | null;
  } = $props();

  // Recordings.
  let recordings = $state<RecordingSummary[]>([]);
  let thumbs = $state<Record<string, string>>({});
  let checking = $state<string | null>(null); // the recording whose page is open
  let recPage = $state<{ back: () => boolean }>();
  let live = $state<RecordingState | null>(null); // one started from here
  let recProblem = $state("");
  let pollId = 0;

  let skills = $state<Skill[] | null>(null);
  let problem = $state("");
  let filter = $state("");
  let busy = $state<Record<string, boolean>>({});
  let openName = $state<string | null>(null);
  // Ids for each row's Remove area (aria-controls), and the page's own
  // elements that keep keyboard focus after a skill is removed (A11Y-14).
  const uid = $props.id();
  let listEl = $state<HTMLElement>();
  let addButton = $state<HTMLButtonElement>();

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

  async function loadRecordings() {
    recordings = await listRecordings().catch(() => recordings);
    for (const r of recordings) {
      if (r.thumb && !thumbs[r.id]) imagePreview(r.thumb).then((u) => (thumbs[r.id] = u)).catch(() => {});
    }
  }

  onMount(() => {
    load();
    loadRecordings();
    if (openRecording) check(openRecording);
    // A recording still running (this window was closed and opened again):
    // keep waiting for it.
    recordingState().then((s) => {
      if (["starting", "recording", "paused"].includes(s.state)) follow(s);
    });
  });
  onDestroy(() => clearInterval(pollId));

  async function check(id: string) {
    checking = id;
    onSub("Check the recording");
    await tick();
  }

  async function record() {
    recProblem = "";
    try {
      const id = await startRecording();
      follow({ state: "starting", id });
    } catch (e) {
      recProblem = asEngineError(e).message;
    }
  }

  // Wait for the recording to stop; the shell brings this window back.
  function follow(s: RecordingState) {
    live = s;
    clearInterval(pollId);
    pollId = window.setInterval(async () => {
      const now = await recordingState();
      if (now.id && now.id !== live?.id && live?.id) return;
      live = now;
      if (now.state === "stopped" || now.state === "discarded" || now.state === "idle") {
        clearInterval(pollId);
        live = null;
        await loadRecordings();
        if (now.state === "stopped" && now.id) check(now.id);
      }
    }, 1000);
  }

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
    if (busy[skill.name]) return;
    // Where focus goes once the row is gone: the row that takes its place,
    // or the one before it at the end of the list (A11Y-14).
    const heads = [...(listEl?.querySelectorAll<HTMLElement>(".hp-row-head") ?? [])];
    const at = heads.findIndex((h) => h.dataset.skill === skill.name);
    busy[skill.name] = true;
    try {
      await removeSkill(skill.name);
      openName = null;
      await load();
      await tick();
      const left = [...(listEl?.querySelectorAll<HTMLElement>(".hp-row-head") ?? [])];
      (left[Math.min(Math.max(at, 0), left.length - 1)] ?? addButton)?.focus();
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
    if (checking) {
      if (recPage?.back()) return true;
      checking = null;
      onSub(null);
      loadRecordings();
      load();
      return true;
    }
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

{#if checking}
  {#key checking}
    <RecordingPage
      bind:this={recPage}
      id={checking}
      {onTeach}
      {onOpenChat}
      onDeleted={() => back()}
    />
  {/key}
{:else if adding}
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
              <span class="hp-spin" title="Checking and adding…"><span class="sr-only">Checking and adding…</span></span>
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
    <button bind:this={addButton} class="hp-primary" onclick={openAdd}><Icon name="plus" size={15} /><span>Add skills</span></button>
    {#if live}
      <div class="hp-card live">
        <span class="rec-line">
          <span class="rec-dot" class:paused={live.state === "paused"}></span>
          <strong>{live.state === "starting" ? "Get ready…" : live.state === "paused" ? "Recording paused" : "Recording"}</strong>
          {#if live.steps}<span class="hp-sub">· {live.steps} {live.steps === 1 ? "step" : "steps"}</span>{/if}
        </span>
        <span class="hp-desc">Show Will the job, and talk if you like. Stop with the red button at the top, or here.</span>
        <span class="hp-actions">
          <button class="hp-btn small" onclick={() => stopRecording()}>Stop and check</button>
        </span>
      </div>
    {:else}
      <button class="hp-primary" onclick={record}>
        <span class="rec-icon"><Icon name="record" size={15} /></span><span>Record a skill</span>
      </button>
    {/if}
    {#if recProblem}<p class="hp-note bad">{recProblem}</p>{/if}
    <button class="hp-link" onclick={() => onAsk("Make yourself a new skill: ")}>
      <Icon name="compose" size={13} /><span>Teach Will a new skill</span>
    </button>

    {#if recordings.length}
      <h3 class="hp-section">Recordings <span class="hp-count">{recordings.length}</span></h3>
      <div class="hp-list">
        {#each recordings as r (r.id)}
          <button class="hp-row click rec" onclick={() => check(r.id)} disabled={r.recording}>
            <span class="rec-thumb">
              {#if thumbs[r.id]}<img src={thumbs[r.id]} alt="" />{:else}<Icon name="record" size={14} />{/if}
            </span>
            <span class="hp-row-text">
              <span class="hp-name">{r.name || "Untitled recording"}</span>
              <span class="hp-sub">{whenRecorded(r.started)} · {r.steps} {r.steps === 1 ? "step" : "steps"}</span>
            </span>
            {#if r.recording}
              <span class="hp-tag red">Recording</span>
            {:else if r.taught}
              <span class="hp-tag green">Taught</span>
            {:else if r.cut_off}
              <span class="hp-tag">Cut off</span>
            {:else}
              <span class="hp-tag yellow">Check</span>
            {/if}
          </button>
        {/each}
      </div>
    {/if}

    <!-- Always there, so a failed switch or Remove is read out (A11Y-15). -->
    <div class="hp-live" role="alert">{#if problem}<p class="hp-note bad">{problem}</p>{/if}</div>

    {#if skills === null}
      <div class="hp-loading"><span class="hp-spin"></span>Reading Will’s skills…</div>
    {:else if skills.length > 0}
      <label class="hp-search">
        <Icon name="search" size={14} />
        <input bind:value={filter} placeholder="Search {skills.length} skills" aria-label="Search Will’s skills" />
      </label>
      {#if offCount > 0 && !filter}<p class="hp-sub off">{offCount} switched off</p>{/if}
      <div class="groups" bind:this={listEl}>
        {#each groups as group, g (group.title)}
          {#if group.list.length}
            <h3 class="hp-section">{group.title} <span class="hp-count">{group.list.length}</span></h3>
            <div class="hp-list">
              {#each group.list as skill, i (skill.name)}
                {@const open = openName === skill.name}
                {@const removable = skill.origin === "hub"}
                {@const moreId = `${uid}-more-${g}-${i}`}
                <div class="hp-item" class:open>
                  <button
                    class="hp-row-head"
                    data-skill={skill.name}
                    aria-expanded={open}
                    aria-controls={removable ? moreId : undefined}
                    onclick={() => (openName = open ? null : skill.name)}
                  >
                    <span class="hp-row-text">
                      <span class="hp-name">{skillTitle(skill.name)}{#if !skill.enabled}<span class="hp-off">Off</span>{/if}</span>
                      {#if skill.category}<span class="hp-sub">{skillTitle(skill.category)}</span>{/if}
                      <span class="hp-desc">{skill.description}</span>
                    </span>
                  </button>
                  <span class="hp-switch">
                    <Switch
                      on={skill.enabled}
                      busy={busy[skill.name]}
                      label="Use {skillTitle(skill.name)}"
                      onChange={(on) => flip(skill, on)}
                    />
                  </span>
                  {#if removable}
                    <div class="hp-more">
                      <div id={moreId} class="hp-actions start" hidden={!open}>
                        <button
                          class="hp-btn small"
                          aria-disabled={busy[skill.name]}
                          onclick={() => remove(skill)}>Remove skill</button>
                      </div>
                    </div>
                  {/if}
                </div>
              {/each}
            </div>
          {/if}
        {/each}
      </div>
      {#if shown.length === 0}<p class="hp-empty">No skill matches “{filter}”.</p>{/if}
    {/if}
  </div>
{/if}

<style>
  .hit { align-items: flex-start; }
  .hit .hp-row-text { gap: 3px; }
  .tags { display: flex; align-items: center; }
  .added { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; font-weight: 600; color: var(--wisp-success-text); padding-top: 3px; white-space: nowrap; }
  .off { padding: 0 8px; }
  .start { justify-content: flex-start; }
  .hp-more .start { margin-top: -2px; }
  .groups { display: flex; flex-direction: column; gap: 8px; }
  .rec-icon { display: inline-flex; color: #E5484D; }
  .hp-primary .rec-icon :global(svg) { color: #E5484D; }
  .live { gap: 6px; }
  .rec-line { display: flex; align-items: center; gap: 7px; font-size: 13px; }
  .rec-dot { width: 9px; height: 9px; border-radius: 50%; background: #E5484D; animation: rec-blink 1s steps(1) infinite; }
  .rec-dot.paused { background: var(--wisp-dot-gray); animation: none; }
  @keyframes rec-blink { 50% { opacity: 0.35; } }
  @media (prefers-reduced-motion: reduce) { .rec-dot { animation: none; } }
  .rec { align-items: center; }
  .rec:disabled { cursor: default; }
  .rec-thumb {
    flex: none;
    width: 48px;
    height: 30px;
    border-radius: 6px;
    overflow: hidden;
    display: grid;
    place-items: center;
    color: #E5484D;
    background: var(--wisp-surface-sunken);
    box-shadow: 0 0 0 1px var(--wisp-border);
  }
  .rec-thumb img { width: 100%; height: 100%; object-fit: cover; object-position: top left; }
  .rec .hp-tag { flex: none; margin-right: 0; }
</style>
