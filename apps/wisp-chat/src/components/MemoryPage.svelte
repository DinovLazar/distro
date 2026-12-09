<script lang="ts">
  // Memory (Phase 4.05): what Will remembers between chats. On by default
  // since D-6.03-4. One switch; with it on, Will writes its own notes as you
  // chat (D-4.05-1), and Wisp keeps his recent memory, ~/Will/Current.md
  // (D-6.03-1), whose newest lines show under "Lately". Everything it remembers is Hermes's two small
  // notebooks on this PC (D-4.05-3), "About you" and "Will's notes", shown
  // here line by line to read, change or forget, or to add to. Searching
  // old chats is not memory and stays on (D-4.05-2). The work happens in
  // src-tauri/src/memory.rs.
  import { onMount, tick } from "svelte";
  import { asEngineError } from "../lib/engine";
  import {
    addMemory,
    changeMemory,
    forgetAllMemory,
    forgetMemory,
    getMemory,
    getRecentWork,
    openRecentWork,
    setMemory,
    type RecentLine,
    type BookId,
    type Memory,
    type Notebook,
  } from "../lib/harness";
  import Icon from "./Icon.svelte";
  import Switch from "./Switch.svelte";

  let { onState }: { onState?: (on: boolean) => void } = $props();

  let memory = $state<Memory | null>(null);
  let recent = $state<RecentLine[]>([]);
  let problem = $state("");
  let switching = $state(false);
  let saving = $state(false);

  /** The line open for changing, and its text being edited. */
  let editing = $state<{ book: BookId; old: string } | null>(null);
  let draft = $state("");
  /** The notebook with its "Tell Will something" box open. */
  let adding = $state<BookId | null>(null);
  let newText = $state("");
  let confirmAll = $state(false);
  let box = $state<HTMLTextAreaElement>();
  let root = $state<HTMLElement>();

  const BOOKS: { id: BookId; title: string; about: string; empty: string; placeholder: string }[] = [
    {
      id: "you",
      title: "About you",
      about: "Who you are and how you like things.",
      empty: "Nothing yet. Will adds things like your name or how you like answers.",
      placeholder: "My name is Ana. Keep answers short.",
    },
    {
      id: "notes",
      title: "Will’s notes",
      about: "Your computer, how it’s set up and what Will has learned.",
      empty: "Nothing yet. Will adds things like where your projects live.",
      placeholder: "My photos are in ~/Pictures/Camera.",
    },
  ];

  async function load() {
    try {
      memory = await getMemory();
      onState?.(memory.on);
      problem = "";
      recent = await getRecentWork().catch(() => []);
    } catch (e) {
      problem = asEngineError(e).message;
    }
  }

  onMount(load);

  // The first read failed: try again, with the loading row meanwhile.
  function retry() {
    problem = "";
    load();
  }

  const book = (id: BookId): Notebook | undefined => (id === "you" ? memory?.about_you : memory?.notes);
  const count = $derived((memory?.about_you.entries.length ?? 0) + (memory?.notes.entries.length ?? 0));

  function put(id: BookId, nb: Notebook) {
    if (!memory) return;
    if (id === "you") memory.about_you = nb;
    else memory.notes = nb;
  }

  async function flip(on: boolean) {
    switching = true;
    try {
      await setMemory(on);
      if (memory) memory.on = on;
      onState?.(on);
      problem = "";
    } catch (e) {
      problem = asEngineError(e).message;
    } finally {
      switching = false;
    }
  }

  async function open(id: BookId, line: string) {
    if (editing?.book === id && editing.old === line) {
      editing = null;
      return;
    }
    adding = null;
    editing = { book: id, old: line };
    draft = line;
    await tick();
    box?.focus();
  }

  async function startAdd(id: BookId) {
    editing = null;
    adding = id;
    newText = "";
    await tick();
    box?.focus();
  }

  /** Run a change; a line that changed meanwhile reloads the page. True when it went through. */
  async function run(id: BookId, job: () => Promise<Notebook>): Promise<boolean> {
    if (saving) return false;
    saving = true;
    try {
      put(id, await job());
      editing = null;
      adding = null;
      problem = "";
      return true;
    } catch (e) {
      problem = asEngineError(e).message;
      if (problem.includes("changed in the meantime")) {
        editing = null;
        await load();
      }
      return false;
    } finally {
      saving = false;
    }
  }

  // When the editor or the add box closes, focus goes back where the user
  // was: the line's row (the next one after a forget), or the notebook's
  // "Tell Will something" when no line is left (A11Y-14).
  async function focusLine(id: BookId, at: number) {
    await tick();
    const rows = root?.querySelectorAll<HTMLElement>(`[data-line="${id}"]`);
    const row = rows?.length ? rows[Math.min(at, rows.length - 1)] : null;
    (row ?? root?.querySelector<HTMLElement>(`[data-add="${id}"]`))?.focus();
  }

  async function finish(id: BookId, at: number, job: () => Promise<Notebook>) {
    if (await run(id, job)) focusLine(id, at);
  }

  function cancelEdit(id: BookId, at: number) {
    editing = null;
    focusLine(id, at);
  }

  async function addFocus(id: BookId) {
    await tick();
    root?.querySelector<HTMLElement>(`[data-add="${id}"]`)?.focus();
  }

  async function remember(id: BookId) {
    if (await run(id, () => addMemory(id, newText))) addFocus(id);
  }

  async function forgetAll() {
    saving = true;
    try {
      await forgetAllMemory();
      confirmAll = false;
      await load();
    } catch (e) {
      problem = asEngineError(e).message;
    } finally {
      saving = false;
    }
  }

  function keys(e: KeyboardEvent, save: () => void) {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
      e.preventDefault();
      save();
    }
  }

  async function openRecent() {
    try {
      await openRecentWork();
    } catch (e) {
      problem = asEngineError(e).message;
    }
  }

  const full = (nb: Notebook) => Math.min(100, Math.round((nb.used / Math.max(1, nb.limit)) * 100));
</script>

<div class="hp" bind:this={root}>
  {#if memory === null && !problem}
    <div class="hp-loading"><span class="hp-spin"></span>Reading what Will remembers…</div>
  {:else if memory === null}
    <!-- Not known: never On or Off until it is (CHF-20). -->
    <div class="hp-card master">
      <div class="top">
        <span class="text">
          <span class="hp-name">Memory</span>
          <span class="hp-sub">Couldn’t read this setting.</span>
        </span>
        <button class="hp-btn small" onclick={retry}>Try again</button>
      </div>
    </div>
    <p class="hp-note bad">{problem}</p>
  {:else}
    <div class="hp-card master" class:on={memory?.on}>
      <div class="top">
        <span class="text">
          <span class="hp-name">Memory</span>
          <span class="hp-sub">{memory?.on ? "On. Will remembers between chats." : "Off. Every chat starts fresh."}</span>
        </span>
        {#if memory}
          <Switch on={memory.on} busy={switching} label="Memory" onChange={flip} />
        {/if}
      </div>
      <p class="explain">
        {#if memory?.on}
          Will keeps short notes about you and your computer as you chat, and a list of what you did lately and where,
          and reads both at the start of every new chat.
        {:else}
          Turn it on and Will keeps short notes about you and your computer, and a list of what you did lately, so you
          don’t have to say things twice.
        {/if}
        They stay on this PC.
      </p>
    </div>

    <div class="hp-live" role="alert">{#if problem}<p class="hp-note bad">{problem}</p>{/if}</div>

    {#if memory}
      {#if !memory.on && count > 0}
        <p class="hp-note">Memory is off, so Will isn’t reading or adding to these notes. They stay until you forget them.</p>
      {/if}

      <h3 class="hp-section">Lately</h3>
      <p class="hp-sub pad">What you and Will did lately and where. Wisp adds a line after each chat where Will did something.</p>
      <div class="hp-list">
        {#each recent as r, i (i)}
          {#if i === 0 || recent[i - 1].day !== r.day}<p class="hp-sub pad day">{r.day}</p>{/if}
          <div class="hp-row line recent" class:dim={!memory.on}>
            <span class="hp-desc full">{r.text}</span>
          </div>
        {/each}
        {#if recent.length === 0}
          <p class="hp-sub pad empty">Nothing yet. After you and Will make or change something, it shows here.</p>
        {/if}
      </div>
      <button class="hp-link" onclick={openRecent}>
        <Icon name="folder" size={13} /><span>Open Current.md</span>
      </button>

      {#each BOOKS as b (b.id)}
        {@const nb = book(b.id)}
        {#if nb}
          <h3 class="hp-section">
            {b.title}
            {#if nb.used > 0}<span class="hp-count" title="{nb.used} of {nb.limit} characters">{full(nb)}% full</span>{/if}
          </h3>
          {#if nb.used > 0}
            <div class="meter" class:high={full(nb) >= 90} aria-hidden="true"><span style="width: {full(nb)}%"></span></div>
          {/if}
          <p class="hp-sub pad">{b.about}</p>
          <div class="hp-list">
            {#each nb.entries as line, i (line)}
              {@const isOpen = editing?.book === b.id && editing.old === line}
              {#if isOpen}
                <div class="hp-row open edit">
                  <textarea
                    bind:this={box}
                    bind:value={draft}
                    class="hp-textarea"
                    rows="3"
                    aria-label="Change what Will remembers"
                    onkeydown={(e) => keys(e, () => finish(b.id, i, () => changeMemory(b.id, line, draft)))}
                  ></textarea>
                  <div class="hp-actions">
                    <button class="hp-icon-btn forget" title="Forget this" aria-label="Forget this" aria-disabled={saving}
                      onclick={() => finish(b.id, i, () => forgetMemory(b.id, line))}>
                      <Icon name="trash" size={14} />
                    </button>
                    <span class="grow"></span>
                    <button class="hp-btn small" onclick={() => cancelEdit(b.id, i)}>Cancel</button>
                    <button class="hp-btn small blue" disabled={saving || !draft.trim() || draft.trim() === line}
                      onclick={() => finish(b.id, i, () => changeMemory(b.id, line, draft))}>Save</button>
                  </div>
                </div>
              {:else}
                <button class="hp-row click line" class:dim={!memory.on} data-line={b.id} onclick={() => open(b.id, line)}>
                  <span class="hp-desc full">{line}</span>
                </button>
              {/if}
            {/each}
            {#if nb.entries.length === 0 && adding !== b.id}
              <p class="hp-sub pad empty">{b.empty}</p>
            {/if}
          </div>

          {#if adding === b.id}
            <div class="hp-row open edit">
              <textarea
                bind:this={box}
                bind:value={newText}
                class="hp-textarea"
                rows="3"
                placeholder={b.placeholder}
                aria-label="Something for Will to remember"
                onkeydown={(e) => keys(e, () => remember(b.id))}
              ></textarea>
              <div class="hp-actions">
                <button
                  class="hp-btn small"
                  onclick={() => {
                    adding = null;
                    addFocus(b.id);
                  }}>Cancel</button
                >
                <button class="hp-btn small blue" disabled={saving || !newText.trim()} onclick={() => remember(b.id)}>Remember</button>
              </div>
            </div>
          {:else}
            <button class="hp-link" data-add={b.id} onclick={() => startAdd(b.id)}>
              <Icon name="plus" size={13} /><span>Tell Will something</span>
            </button>
          {/if}
        {/if}
      {/each}

      {#if memory.on}
        <p class="hp-sub pad foot">Changes reach Will in your next new chat.</p>
      {/if}
      <p class="hp-sub pad foot">Will can look back at your old chats when you ask, with memory on or off.</p>

      {#if count > 0}
        {#if confirmAll}
          <div class="hp-note">
            Forget everything in both notebooks and the list of what you did lately? Your chats stay.
            <div class="hp-actions" style="margin-top: 8px">
              <button class="hp-btn small" onclick={() => (confirmAll = false)}>Cancel</button>
              <button class="hp-btn small red" disabled={saving} onclick={forgetAll}>Forget everything</button>
            </div>
          </div>
        {:else}
          <button class="hp-link danger" onclick={() => (confirmAll = true)}>
            <Icon name="trash" size={13} /><span>Forget everything</span>
          </button>
        {/if}
      {/if}
    {/if}
  {/if}
</div>

<style>
  .day { font-size: 11px; padding-top: 4px; }
  .master { gap: 8px; }
  .master .top { display: flex; align-items: center; gap: 10px; }
  .master .text { flex: 1; min-width: 0; display: flex; flex-direction: column; }
  .master .hp-name { font-size: 14px; }
  .master.on { box-shadow: 0 0 0 1.5px var(--wisp-accent), 0 4px 14px rgba(var(--wisp-accent-rgb), 0.1); }
  .explain { font-size: 12.5px; line-height: 1.5; color: var(--wisp-text-secondary); }
  .meter { height: 4px; margin: 4px 8px 2px; border-radius: 2px; background: var(--wisp-surface-sunken); overflow: hidden; }
  .meter span { display: block; height: 100%; border-radius: 2px; background: var(--wisp-accent); transition: width 0.2s ease; }
  .meter.high span { background: #F5B83D; }
  .pad { padding: 0 8px; }
  .empty { padding: 4px 8px 2px; }
  .line { padding: 7px 8px 7px 10px; }
  .line .full { -webkit-line-clamp: 4; line-clamp: 4; font-size: 12.5px; color: var(--wisp-text); white-space: pre-line; }
  /* Memory off: the lines in the secondary gray, 5.7:1, instead of faded
     to 55 % (A11Y-07). */
  .line.dim .full { color: var(--wisp-text-secondary); }
  .edit { flex-direction: column; align-items: stretch; gap: 6px; padding: 6px; }
  .edit .hp-textarea { background: var(--wisp-surface); box-shadow: inset 0 0 0 1px var(--wisp-control-edge); }
  .grow { flex: 1; }
  /* Red words in the darker danger shade (A11Y-V01). */
  .forget:hover { color: var(--wisp-danger-text); }
  .foot { padding-top: 6px; font-size: 11.5px; }
  .danger { color: var(--wisp-danger-text); margin-top: 4px; }
  .danger:hover { background: rgba(194, 65, 45, 0.08); }
</style>
