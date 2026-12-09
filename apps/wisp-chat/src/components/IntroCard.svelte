<script lang="ts">
  // Meet Will's answer buttons (D-7.06-6): Will asks in his own words, and
  // Wisp shows the choices for each question here, under his message, so
  // every answer lands in the right place in ~/Will whatever model he runs on.
  import { tick } from "svelte";
  import { LEVELS, STYLES, USES, type IntroStep } from "../lib/onboarding";
  import Icon from "./Icon.svelte";

  let {
    step,
    name = "",
    jobs = [],
    saved = null,
    onStyle,
    onAbout,
    onUses,
    onLevel,
    onMemory,
    onJob,
  }: {
    step: IntroStep | "jobs";
    name?: string;
    jobs?: string[];
    saved?: { level: string; memory: boolean } | null;
    onStyle: (id: string, label: string) => void;
    onAbout: (name: string, about: string) => void;
    onUses: (uses: string[], own: string) => void;
    onLevel: (id: string, label: string) => void;
    onMemory: (on: boolean) => void;
    onJob: (text: string | null) => void;
  } = $props();

  // svelte-ignore state_referenced_locally
  let callMe = $state(name);
  let about = $state("");
  let picked = $state<string[]>([]);
  let own = $state("");
  let ownOpen = $state(false);
  let ownBox = $state<HTMLTextAreaElement>();

  function toggle(u: string) {
    picked = picked.includes(u) ? picked.filter((x) => x !== u) : [...picked, u];
  }
  async function openOwn() {
    ownOpen = true;
    await tick();
    ownBox?.focus();
  }
</script>

<div class="intro-card" role="group" aria-label="Your answer">
  {#if step === "style"}
    <div class="opts">
      {#each STYLES as s (s.id)}
        <button class="opt" onclick={() => onStyle(s.id, `${s.name}, please.`)}>
          <b>{s.name}</b><span>{s.sub}</span>
        </button>
      {/each}
    </div>
    {#if ownOpen}
      <form class="own" onsubmit={(e) => { e.preventDefault(); if (own.trim()) onStyle("own", own.trim()); }}>
        <label class="sr-only" for="own-style">How Will should talk, in your words</label>
        <textarea id="own-style" bind:this={ownBox} bind:value={own} rows="2" placeholder="Short and dry, like a British butler…"></textarea>
        <button class="pill dark" disabled={!own.trim()}>Send</button>
      </form>
    {:else}
      <button class="pill" onclick={openOwn}>Describe your own style</button>
    {/if}
  {:else if step === "about"}
    <form class="form" onsubmit={(e) => { e.preventDefault(); onAbout(callMe, about); }}>
      <label for="call-me">Call me</label>
      <input id="call-me" bind:value={callMe} autocomplete="given-name" />
      <label for="about-me">A bit about you <span>(optional)</span></label>
      <textarea id="about-me" bind:value={about} rows="2" placeholder="I'm a student and I like building things."></textarea>
      <div class="actions"><button class="pill dark">Send</button></div>
    </form>
  {:else if step === "uses"}
    <div class="chips" role="group" aria-label="What you will use Wisp for">
      {#each USES as u (u)}
        <button class="chip" class:sel={picked.includes(u)} aria-pressed={picked.includes(u)} onclick={() => toggle(u)}>
          {#if picked.includes(u)}<Icon name="check" size={10} />{/if}{u}
        </button>
      {/each}
    </div>
    <div class="row-actions">
      <label class="sr-only" for="uses-own">Something else</label>
      <input id="uses-own" bind:value={own} placeholder="Something else…" />
      <button class="pill dark" disabled={!picked.length && !own.trim()} onclick={() => onUses(picked, own)}>Send</button>
    </div>
  {:else if step === "careful"}
    <div class="opts three">
      {#each LEVELS as l (l.id)}
        <button class="opt" class:rec={l.id === "balanced"} onclick={() => onLevel(l.id, `${l.name}, please.`)}>
          <b>{l.name}{#if l.id === "balanced"}<em>Recommended</em>{/if}</b><span>{l.sub}</span>
        </button>
      {/each}
    </div>
    <p class="small">Whatever you pick, I always ask before deleting things, admin steps and payments.</p>
  {:else if step === "memory"}
    <div class="opts">
      <button class="opt" onclick={() => onMemory(true)}><b>Yes, remember things</b><span>About you and what we did lately, saved in ~/Will, where you can read and change it.</span></button>
      <button class="opt" onclick={() => onMemory(false)}><b>No, start fresh each chat</b><span>You can turn memory on later in Wisp’s Memory page.</span></button>
    </div>
  {:else}
    <div class="saved">
      <div class="saved-head"><Icon name="folder" size={14} />Saved in <b>~/Will</b></div>
      <div class="file"><span class="fi">MD</span><span><b>Personality.md</b><span>How I talk to you</span></span></div>
      <div class="file"><span class="fi">MD</span><span><b>How I use Wisp.md</b><span>Your name, a bit about you, and what you use Wisp for</span></span></div>
      {#if saved}
        <div class="file"><span class="fi"><Icon name="settings" size={13} /></span><span><b>How careful I am: {saved.level}</b><span>Change it in Settings</span></span></div>
        <div class="file"><span class="fi"><Icon name="memory" size={13} /></span><span><b>Memory: {saved.memory ? "on" : "off"}</b><span>Change it on the Memory page</span></span></div>
      {/if}
    </div>
    <div class="chips jobs">
      {#each jobs as j (j)}
        <button class="chip job" onclick={() => onJob(j)}>{j}</button>
      {/each}
      <button class="chip add" onclick={() => onJob(null)}>Not now</button>
    </div>
  {/if}
</div>

<style>
  .intro-card { margin: 4px 0 8px 50px; display: flex; flex-direction: column; gap: 10px; }
  .opts { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  .opts.three { grid-template-columns: 1fr 1fr 1fr; }
  .opt {
    text-align: left;
    border-radius: 16px;
    background: var(--wisp-canvas);
    box-shadow: 0 0 0 1px var(--wisp-border);
    padding: 14px 16px;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .opt:hover { background: var(--wisp-surface); box-shadow: 0 0 0 2px var(--wisp-accent-strong); }
  .opt b { font-size: 14px; font-weight: 600; display: flex; align-items: center; gap: 8px; }
  .opt span { font-size: 13px; color: var(--wisp-text-secondary); line-height: 1.45; }
  .opt em { font-style: normal; font-size: 11px; font-weight: 600; color: var(--wisp-success-text); background: rgba(60, 203, 127, 0.14); padding: 2px 8px; border-radius: 999px; }
  .opt.rec { box-shadow: 0 0 0 1px var(--wisp-accent-strong); }
  .pill { align-self: flex-start; height: 36px; padding: 0 15px; border-radius: 999px; background: var(--wisp-surface); box-shadow: 0 0 0 1px var(--wisp-border); font-size: 14px; font-weight: 500; color: var(--wisp-text-secondary); }
  .pill.dark { background: var(--wisp-primary-button); color: var(--wisp-on-primary, #fff); box-shadow: none; font-weight: 600; }
  .pill:disabled { opacity: 0.45; cursor: default; }
  .chips { display: flex; flex-wrap: wrap; gap: 8px; }
  .chip { height: 36px; padding: 0 15px; border-radius: 999px; background: var(--wisp-surface-sunken); font-size: 14px; font-weight: 500; display: inline-flex; align-items: center; gap: 7px; }
  .chip.sel { background: var(--wisp-primary-button); color: var(--wisp-on-primary, #fff); }
  .chip.add { background: var(--wisp-surface); box-shadow: 0 0 0 1px var(--wisp-border); color: var(--wisp-text-secondary); }
  .chip.job { background: var(--wisp-surface); box-shadow: 0 0 0 1px var(--wisp-border); }
  .chip.job:hover { box-shadow: 0 0 0 2px var(--wisp-accent-strong); }
  .form { display: flex; flex-direction: column; gap: 6px; background: var(--wisp-canvas); box-shadow: 0 0 0 1px var(--wisp-border); border-radius: 16px; padding: 14px 16px; }
  label { font-size: 12px; font-weight: 600; letter-spacing: 0.04em; text-transform: uppercase; color: var(--wisp-text-secondary); }
  label span { text-transform: none; letter-spacing: 0; font-weight: 500; color: var(--wisp-text-tertiary); }
  label + input, label + textarea { margin-bottom: 6px; }
  input, textarea { font: inherit; font-size: 14.5px; background: var(--wisp-surface-sunken); color: var(--wisp-text); border: 0; border-radius: 12px; padding: 10px 14px; resize: none; }
  input:focus, textarea:focus { outline: none; background: var(--wisp-surface); box-shadow: 0 0 0 2px var(--wisp-accent-strong); }
  .actions { display: flex; justify-content: flex-end; }
  .own { display: flex; gap: 8px; align-items: flex-end; }
  .own textarea { flex: 1; }
  .row-actions { display: flex; gap: 8px; }
  .row-actions input { flex: 1; }
  .small { font-size: 13px; color: var(--wisp-text-tertiary); }
  .saved { border-radius: 16px; box-shadow: 0 0 0 1px var(--wisp-border); overflow: hidden; background: var(--wisp-surface); }
  .saved-head { display: flex; align-items: center; gap: 8px; padding: 12px 16px; font-size: 14px; background: var(--wisp-canvas); }
  .file { display: flex; gap: 12px; padding: 10px 16px; border-top: 1px solid var(--wisp-border); align-items: flex-start; }
  .fi { width: 32px; height: 36px; border-radius: 7px; background: var(--wisp-surface-sunken); display: grid; place-items: center; font-size: 10px; font-weight: 700; color: var(--wisp-text-secondary); flex: none; }
  .file b { font-size: 14px; font-weight: 600; display: block; }
  .file span span { font-size: 13px; color: var(--wisp-text-secondary); }
  @media (max-width: 640px) {
    .intro-card { margin-left: 0; }
    .opts, .opts.three { grid-template-columns: 1fr; }
  }
</style>
