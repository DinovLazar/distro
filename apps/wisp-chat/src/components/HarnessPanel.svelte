<script lang="ts">
  // Extended-view's right panel (Phase 4.01): the parts of the harness,
  // under three headings (D-4.01-2). A part opens as a page inside this
  // panel, with a back arrow, while the chat stays in the middle
  // (D-4.01-1). Crons, Skills and Plugins are built (Phase 4.03), Usage,
  // Activity, Phone chat and Settings too (Phase 4.04), Memory (Phase 4.05)
  // and Self-building (Phase 4.06). Skill recordings open on the Skills page
  // (Phase 4.07).
  import { onMount, tick, untrack } from "svelte";
  import { getMemoryOn, getSelfBuilding, type Lesson } from "../lib/harness";
  import { wispFly } from "../lib/motion";
  import { GROUPS, PARTS, type Part } from "../lib/parts";
  import ActivityPage from "./ActivityPage.svelte";
  import CronsPage from "./CronsPage.svelte";
  import Icon from "./Icon.svelte";
  import MemoryPage from "./MemoryPage.svelte";
  import PhonePage from "./PhonePage.svelte";
  import PluginsPage from "./PluginsPage.svelte";
  import SelfBuildingPage from "./SelfBuildingPage.svelte";
  import SettingsPage from "./SettingsPage.svelte";
  import SkillsPage from "./SkillsPage.svelte";
  import UsagePage from "./UsagePage.svelte";

  let {
    onClose,
    onAsk,
    onOpenChat,
    onTeach,
    openRecording = null,
    onRecordingShown,
  }: {
    onClose: () => void;
    /** Start a new chat with this text waiting in the message box. */
    onAsk: (text: string) => void;
    onOpenChat: (id: string) => void;
    /** Teach Will a checked skill recording in a new chat (Phase 4.07). */
    onTeach: (lesson: Lesson, recording: string) => Promise<string | null>;
    /** A recording that just stopped: open Skills on its check page. */
    openRecording?: string | null;
    /** The recording above is on screen: it needn't open again. */
    onRecordingShown?: () => void;
  } = $props();

  // The stopped recording opens once. Back in the list, or on a later visit
  // to Skills, the panel no longer jumps to it (CHF-04).
  let recording = $state(untrack(() => openRecording));

  let open = $state<Part | null>(null);
  let sub = $state<string | null>(null); // a page's own sub-page ("Add skills")
  let page = $state<{ back: () => boolean }>();
  let back = $state<HTMLButtonElement>();
  let list = $state<HTMLElement>();

  // Memory's and Self-building's On/Off tags in the list. Both are privacy
  // and safety switches, so the panel asks the real state each time it
  // opens, with two cheap reads that never wake the settings backend. What
  // was seen last is only a cache, shown meanwhile; null is not known yet,
  // and never reads as Off (GAP1-11).
  const MEMORY_KEY = "wisp.memory-on";
  const BUILD_KEY = "wisp.self-building-on";
  function cached(key: string): boolean | null {
    const v = localStorage.getItem(key);
    return v === "1" ? true : v === "0" ? false : null;
  }
  let memoryOn = $state(cached(MEMORY_KEY));
  let buildOn = $state(cached(BUILD_KEY));
  let checking = $state(true);
  function memoryState(on: boolean) {
    memoryOn = on;
    localStorage.setItem(MEMORY_KEY, on ? "1" : "0");
  }
  function buildState(on: boolean) {
    buildOn = on;
    localStorage.setItem(BUILD_KEY, on ? "1" : "0");
  }
  // What a page reports wins over a check that started before it.
  let memoryTold = false;
  let buildTold = false;
  function memoryFromPage(on: boolean) {
    memoryTold = true;
    memoryState(on);
  }
  function buildFromPage(on: boolean) {
    buildTold = true;
    buildState(on);
  }
  const isOff = (p: Part) =>
    p.id === "memory" ? memoryOn === false : p.id === "self-building" ? buildOn === false : !!p.off;
  const isUnknown = (p: Part) =>
    checking && ((p.id === "memory" && memoryOn === null) || (p.id === "self-building" && buildOn === null));

  onMount(() => {
    const skills = PARTS.find((p) => p.id === "skills");
    if (recording && skills) {
      open = skills;
      onRecordingShown?.();
    }
    // On a failed read the cached value stays, or no tag shows.
    Promise.allSettled([
      getMemoryOn().then((on) => {
        if (!memoryTold) memoryState(on);
      }),
      getSelfBuilding().then((sb) => {
        if (!buildTold) buildState(sb.on || sb.learning !== false);
      }),
    ]).then(() => (checking = false));
  });

  async function show(part: Part) {
    recording = null;
    open = part;
    sub = null;
    await tick();
    back?.focus();
  }

  async function goBack() {
    recording = null;
    if (page?.back()) return;
    const was = open;
    open = null;
    await tick();
    list?.querySelector<HTMLElement>(`[data-part="${was?.id}"]`)?.focus();
  }

  function onKey(e: KeyboardEvent) {
    if (e.key === "Escape" && open) {
      e.stopPropagation();
      goBack();
    }
  }
</script>

<!-- Not a click-only element: it only hears Escape bubbling up from the
     real controls inside it, to go back a page. -->
<!-- svelte-ignore a11y_no_static_element_interactions -->
<div class="harness" onkeydown={onKey}>
  <div class="panel-head" data-tauri-drag-region>
    {#if open}
      <button bind:this={back} class="icon-btn" title="Back" aria-label="Back to the harness" onclick={goBack}>
        <Icon name="back" size={15} />
      </button>
      <h2 class="page-title" data-tauri-drag-region>{sub ?? open.name}</h2>
    {:else}
      <h2 data-tauri-drag-region>Harness</h2>
    {/if}
    <!-- It closes the whole window, so it says so (A11Y-21). -->
    <button class="close" title="Close Wisp" aria-label="Close Wisp" onclick={onClose}>
      <Icon name="close" size={10} />
    </button>
  </div>

  <div class="panel-body">
    {#if open}
      {@const part = open}
      {#if part.id === "crons"}
        <div in:wispFly={{ x: 18 }}><CronsPage {onAsk} {onOpenChat} /></div>
      {:else if part.id === "skills"}
        <div in:wispFly={{ x: 18 }}>
          <SkillsPage bind:this={page} {onAsk} {onTeach} {onOpenChat} openRecording={recording} onSub={(t) => (sub = t)} />
        </div>
      {:else if part.id === "plugins"}
        <div in:wispFly={{ x: 18 }}>
          <PluginsPage bind:this={page} onSub={(t) => (sub = t)} />
        </div>
      {:else if part.id === "usage"}
        <div in:wispFly={{ x: 18 }}><UsagePage /></div>
      {:else if part.id === "activity"}
        <div in:wispFly={{ x: 18 }}><ActivityPage {onOpenChat} /></div>
      {:else if part.id === "phone"}
        <div in:wispFly={{ x: 18 }}>
          <PhonePage bind:this={page} onSub={(t) => (sub = t)} />
        </div>
      {:else if part.id === "memory"}
        <div in:wispFly={{ x: 18 }}><MemoryPage onState={memoryFromPage} /></div>
      {:else if part.id === "self-building"}
        <div in:wispFly={{ x: 18 }}><SelfBuildingPage onState={buildFromPage} {onAsk} /></div>
      {:else if part.id === "settings"}
        <div in:wispFly={{ x: 18 }}>
          <SettingsPage bind:this={page} onSub={(t) => (sub = t)} />
        </div>
      {:else}
      <article class="page" in:wispFly={{ x: 18 }}>
        <div class="page-top">
          <span class="tile"><Icon name={part.icon} size={18} /></span>
          {#if part.off}<span class="state">Off by default</span>{/if}
        </div>
        <p class="intro">{part.intro}</p>
        <h3>Here you will</h3>
        <ul>
          {#each part.will as line (line)}
            <li>{line}</li>
          {/each}
        </ul>
        <p class="soon">Coming in phase {part.phase}</p>
      </article>
      {/if}
    {:else}
      <nav bind:this={list} aria-label="Harness" in:wispFly={{ x: -18 }}>
        {#each GROUPS as group (group)}
          <h3>{group}</h3>
          {#each PARTS.filter((p) => p.group === group) as part (part.id)}
            <button class="part" data-part={part.id} onclick={() => show(part)}>
              <span class="icon"><Icon name={part.icon} size={15} /></span>
              <span class="text">
                <span class="name">{part.name}</span>
                <span class="about">{part.about}</span>
              </span>
              <span>
                {#if isOff(part)}<span class="off">Off</span>
                {:else if isUnknown(part)}<span class="wait" aria-label="Checking">…</span>{/if}
              </span>
              <span class="next"><Icon name="next" size={12} /></span>
            </button>
          {/each}
        {/each}
      </nav>
    {/if}
  </div>
</div>

<style>
  .harness { height: 100%; display: flex; flex-direction: column; }
  .panel-head {
    height: 52px;
    flex: none;
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 0 12px 0 22px;
    user-select: none;
  }
  .panel-head:has(.icon-btn) { padding-left: 12px; }
  .panel-head h2 { flex: 1; min-width: 0; font-size: 13px; font-weight: 600; letter-spacing: 0.01em; color: var(--wisp-text-secondary); cursor: default; }
  .panel-head h2.page-title { font-size: 14px; color: var(--wisp-text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .icon-btn {
    width: 32px;
    height: 32px;
    flex: none;
    border-radius: var(--wisp-radius-control);
    display: grid;
    place-items: center;
    color: var(--wisp-text-secondary);
  }
  .icon-btn:hover { background: var(--wisp-surface-sunken); color: var(--wisp-text); }
  .close {
    width: 24px;
    height: 24px;
    flex: none;
    margin-right: 10px;
    border-radius: 50%;
    background: var(--wisp-surface-sunken);
    display: grid;
    place-items: center;
    color: var(--wisp-text-secondary);
  }
  .close:hover { background: var(--wisp-fill-hover); color: var(--wisp-text); }
  .panel-body { flex: 1; min-height: 0; overflow-y: auto; overflow-x: hidden; }

  /* The list */
  nav { display: flex; flex-direction: column; gap: 2px; padding: 0 10px 20px; }
  nav h3 {
    font-size: 11.5px;
    font-weight: 600;
    letter-spacing: 0.02em;
    color: var(--t3);
    padding: 12px 10px 4px;
  }
  nav h3:first-child { padding-top: 0; }
  .part {
    display: grid;
    grid-template-columns: 30px 1fr auto auto;
    align-items: center;
    gap: 10px;
    padding: 7px 8px 7px 10px;
    border-radius: var(--wisp-radius-control);
    text-align: left;
  }
  .part:hover { background: var(--wisp-surface-sunken); }
  .part:hover .icon { background: var(--wisp-fill-hover); color: var(--wisp-text); }
  .icon {
    width: 30px;
    height: 30px;
    border-radius: var(--wisp-radius-control);
    background: var(--wisp-surface-sunken);
    display: grid;
    place-items: center;
    color: var(--wisp-text-secondary);
  }
  .text { display: flex; flex-direction: column; min-width: 0; }
  .name { font-size: 13.5px; font-weight: 600; line-height: 1.4; }
  .about { font-size: 12px; color: var(--t3); line-height: 1.4; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .off {
    font-size: 10.5px;
    font-weight: 600;
    letter-spacing: 0.02em;
    color: var(--t3);
    border: 1px solid var(--wisp-border);
    border-radius: var(--wisp-radius-pill);
    padding: 0 7px;
    line-height: 18px;
  }
  .wait { font-size: 12px; font-weight: 600; color: var(--t3); padding: 0 4px; }
  .next { color: var(--t3); display: grid; place-items: center; }
  .part:hover .next { color: var(--wisp-text-secondary); }

  /* A part's page */
  .page { padding: 6px 22px 24px; display: flex; flex-direction: column; }
  .page-top { display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px; }
  .tile {
    width: 44px;
    height: 44px;
    border-radius: 14px;
    background: var(--wisp-surface);
    box-shadow: 0 0 0 1px var(--wisp-border), 0 4px 12px rgba(var(--wisp-shadow-rgb), 0.06);
    display: grid;
    place-items: center;
    color: var(--wisp-text);
  }
  .state {
    font-size: 11.5px;
    font-weight: 600;
    color: var(--wisp-text-secondary);
    background: var(--wisp-surface-sunken);
    border-radius: var(--wisp-radius-pill);
    padding: 2px 10px;
  }
  .intro { font-size: 14px; line-height: 1.55; color: var(--wisp-text); }
  .page h3 {
    margin-top: 20px;
    font-size: 11.5px;
    font-weight: 600;
    letter-spacing: 0.02em;
    color: var(--t3);
  }
  ul { list-style: none; padding: 0; margin-top: 6px; display: flex; flex-direction: column; gap: 7px; }
  li {
    position: relative;
    padding-left: 16px;
    font-size: 13px;
    line-height: 1.5;
    color: var(--wisp-text-secondary);
  }
  li::before {
    content: "";
    position: absolute;
    left: 2px;
    top: 0.6em;
    width: 5px;
    height: 5px;
    border-radius: 50%;
    background: var(--wisp-dot-gray);
  }
  .soon {
    margin-top: 22px;
    align-self: flex-start;
    font-size: 12px;
    font-weight: 600;
    color: var(--t3);
    border: 1px solid var(--wisp-border);
    border-radius: var(--wisp-radius-pill);
    padding: 3px 11px;
  }
</style>
