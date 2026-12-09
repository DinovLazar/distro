<script lang="ts">
  // Self-building (Phase 4.06): Will improves Wisp and himself (D-4.06-1).
  // Two switches since D-6.03-4. "Will learns from his work", on by
  // default: he saves and polishes skills on his own after long tasks.
  // "Will can change Wisp", off by default: he can build add-ons and fixes
  // for Wisp in his workshop, asking before each change. Every change he
  // made is listed here with Undo. Switching that off only stops Will
  // building: what he built keeps working and can still be undone here
  // (D-4.06-2). The work happens in src-tauri/src/selfbuild.rs and
  // /usr/libexec/wisp/wisp-workshop.
  import { onMount } from "svelte";
  import { asEngineError } from "../lib/engine";
  import {
    dayTime,
    getSelfBuilding,
    openWorkshop,
    setLearning,
    setSelfBuilding,
    undoBuild,
    type BuildChange,
    type BuildResult,
    type SelfBuilding,
  } from "../lib/harness";
  import Icon from "./Icon.svelte";
  import Switch from "./Switch.svelte";

  let { onState, onAsk }: { onState?: (on: boolean) => void; onAsk?: (text: string) => void } = $props();

  let sb = $state<SelfBuilding | null>(null);
  let problem = $state("");
  let switching = $state(false);
  let switchingLearning = $state(false);
  let busy = $state(false);
  /** The change with its details open, and the one asking "Undo?". */
  let openId = $state<string | null>(null);
  let confirmUndo = $state<string | null>(null);
  /** What to tell the user after a change: log out, or Will restarts. */
  let notes = $state<string[]>([]);

  const live = $derived(sb?.changes.filter((c) => !c.undone) ?? []);

  async function load() {
    try {
      sb = await getSelfBuilding();
      // The list's Off tag: only when both halves are off.
      onState?.(sb.on || sb.learning !== false);
      problem = "";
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

  function done(r: BuildResult) {
    notes = r.notes ?? [];
  }

  async function flip(on: boolean) {
    switching = true;
    try {
      done(await setSelfBuilding(on));
      await load();
    } catch (e) {
      problem = asEngineError(e).message;
    } finally {
      switching = false;
    }
  }

  async function flipLearning(on: boolean) {
    switchingLearning = true;
    try {
      await setLearning(on);
      await load();
    } catch (e) {
      problem = asEngineError(e).message;
    } finally {
      switchingLearning = false;
    }
  }

  async function undo(c: BuildChange) {
    // aria-disabled, not disabled, while busy: focus stays on the button (A11Y-14).
    if (busy) return;
    busy = true;
    try {
      done(await undoBuild(c.id));
      confirmUndo = null;
      await load();
    } catch (e) {
      problem = asEngineError(e).message;
    } finally {
      busy = false;
    }
  }

  async function folder() {
    try {
      await openWorkshop();
    } catch (e) {
      problem = asEngineError(e).message;
    }
  }

  const when = (iso: string) => dayTime(new Date(iso));
  const parts = (c: BuildChange) => c.touches.map((t) => (t.kind === "File" ? t.name : `${t.kind}: ${t.name}`));
</script>

<div class="hp">
  {#if sb === null && !problem}
    <div class="hp-loading"><span class="hp-spin"></span>Looking at what Will built…</div>
  {:else if sb === null}
    <!-- Not known: never On or Off until it is (CHF-20). -->
    <div class="hp-card master">
      <div class="top">
        <span class="text">
          <span class="hp-name">Self-building</span>
          <span class="hp-sub">Couldn’t read this setting.</span>
        </span>
        <button class="hp-btn small" onclick={retry}>Try again</button>
      </div>
    </div>
    <p class="hp-note bad">{problem}</p>
  {:else}
    <div class="hp-card master" class:on={sb?.learning === true}>
      <div class="top">
        <span class="text">
          <span class="hp-name">Will learns from his work</span>
          <span class="hp-sub">
            {sb?.learning === null ? "Couldn’t read this setting." : sb?.learning ? "On. Will saves what he works out as skills." : "Off. Will only learns the skills you give him."}
          </span>
        </span>
        {#if sb && sb.learning !== null}
          <Switch on={sb.learning} busy={switchingLearning} label="Will learns from his work" onChange={flipLearning} />
        {:else}
          <button class="hp-btn small" onclick={retry}>Try again</button>
        {/if}
      </div>
      <p class="explain">
        After a long job Will saves how he did it as a skill, and keeps his skills tidy and up to date, so he gets
        better at the things you ask often. His skills are in ~/Will/Skills.
      </p>
    </div>

    <div class="hp-card master" class:on={sb?.on}>
      <div class="top">
        <span class="text">
          <span class="hp-name">Will can change Wisp</span>
          <span class="hp-sub">{sb?.on ? "On. Will can build what you ask for into Wisp." : "Off. Will doesn’t build anything into Wisp."}</span>
        </span>
        {#if sb}
          <Switch on={sb.on} busy={switching} label="Will can change Wisp" onChange={flip} />
        {/if}
      </div>
      <p class="explain">
        {#if sb?.on}
          Ask Will for something Wisp doesn’t do yet, like an app, a desktop add-on or a setting, and he builds it. He asks
          you before each change, and you can undo any of them below.
        {:else}
          Turn it on and Will can build what you ask for into Wisp, like an app, a desktop add-on or a setting, asking you
          before each change.
        {/if}
      </p>
    </div>

    <!-- Always there, so a problem is read out when it appears (A11Y-15). -->
    <div class="hp-live" role="alert">{#if problem}<p class="hp-note bad">{problem}</p>{/if}</div>
    {#if notes.includes("logout")}
      <p class="hp-note">Log out and back in to see the change on your desktop.</p>
    {/if}
    {#if notes.includes("restart-will")}
      <p class="hp-note">Will can use his new tool from his next start, or after you log out and back in.</p>
    {/if}

    {#if sb}
      <h3 class="hp-section">
        What Will changed
        {#if live.length > 0}<span class="hp-count">{live.length}</span>{/if}
      </h3>
      {#if !sb.on && live.length > 0}
        <p class="hp-sub pad">“Will can change Wisp” is off. What Will built keeps working, and you can still undo it.</p>
      {/if}
      <div class="hp-list">
        {#each sb.changes as c (c.id)}
          {@const isOpen = openId === c.id}
          <div class="change" class:open={isOpen} class:gone={!!c.undone}>
            <button class="hp-row click head" aria-expanded={isOpen} onclick={() => (openId = isOpen ? null : c.id)}>
              <span class="text">
                <span class="title">{c.title}</span>
                <span class="hp-sub">{c.undone ? `Undone ${when(c.undone)}` : when(c.when)}</span>
              </span>
              <span class="chev" class:down={isOpen}><Icon name="chevron" size={12} /></span>
            </button>
            {#if isOpen}
              <div class="details">
                {#if c.why}<p class="why">{c.why}</p>{/if}
                {#if c.touches.length > 0}
                  <ul>
                    {#each parts(c) as p (p)}<li>{p}</li>{/each}
                  </ul>
                {/if}
                {#if !c.undone}
                  {#if confirmUndo === c.id}
                    <div class="hp-actions">
                      <span class="ask">Undo this change?</span>
                      <button class="hp-btn small" onclick={() => (confirmUndo = null)}>Cancel</button>
                      <button class="hp-btn small red" aria-disabled={busy} onclick={() => undo(c)}>Undo</button>
                    </div>
                  {:else}
                    <button class="hp-link" onclick={() => (confirmUndo = c.id)}>
                      <Icon name="back" size={13} /><span>Undo this change</span>
                    </button>
                  {/if}
                {/if}
              </div>
            {/if}
          </div>
        {/each}
        {#if sb.changes.length === 0}
          <p class="hp-sub pad empty">
            Nothing yet.{sb.on ? " Ask Will in a chat, for example to add a top bar button that switches dark mode." : ""}
          </p>
        {/if}
      </div>

      {#if sb.on && onAsk}
        <button class="hp-link" onclick={() => onAsk?.("Build into Wisp: ")}>
          <Icon name="compose" size={13} /><span>Ask Will to build something</span>
        </button>
      {/if}
      {#if sb.changes.length > 0}
        <button class="hp-link" onclick={folder}>
          <Icon name="folder" size={13} /><span>Open Will’s workshop</span>
        </button>
      {/if}
      <p class="hp-sub pad foot">
        What Will builds lives in your home folder. Wisp’s own parts stay as they are, and Will can’t change them.
      </p>
    {/if}
  {/if}
</div>

<style>
  .master { gap: 8px; }
  .master + .master { margin-top: 8px; }
  .master .top { display: flex; align-items: center; gap: 10px; }
  .master .text { flex: 1; min-width: 0; display: flex; flex-direction: column; }
  .master .hp-name { font-size: 14px; }
  .master.on { box-shadow: 0 0 0 1.5px var(--wisp-accent), 0 4px 14px rgba(var(--wisp-accent-rgb), 0.1); }
  .explain { font-size: 12.5px; line-height: 1.5; color: var(--wisp-text-secondary); }
  .pad { padding: 0 8px; }
  .empty { padding: 4px 8px 2px; }
  .change { border-radius: 10px; }
  .change.open { background: var(--wisp-surface-sunken); }
  .head { width: 100%; padding: 7px 8px 7px 10px; gap: 8px; }
  .head .text { flex: 1; min-width: 0; display: flex; flex-direction: column; text-align: left; }
  .title { font-size: 12.5px; color: var(--wisp-text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .change.open .title { white-space: normal; }
  /* Undone: a lighter gray that still reads (4.5:1 or more), not a fade,
     which took it to about 3.5:1 (A11Y-07, D-7.02-9). */
  .change.gone .title { color: var(--wisp-text-tertiary); }
  .chev { color: var(--wisp-text-tertiary); transition: transform 0.15s ease; }
  .chev.down { transform: rotate(180deg); }
  .details { padding: 0 10px 8px; display: flex; flex-direction: column; gap: 6px; }
  .why { font-size: 12px; line-height: 1.45; color: var(--wisp-text-secondary); }
  .details ul { margin: 0; padding-left: 16px; font-size: 11.5px; color: var(--wisp-text-secondary); }
  .details li { margin: 1px 0; }
  .ask { flex: 1; font-size: 12px; color: var(--wisp-text); }
  .foot { padding-top: 6px; font-size: 11.5px; }
</style>
