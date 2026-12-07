<script lang="ts">
  // One skill recording (Phase 4.07), step by step, so the user checks
  // everything before Will sees anything (D-4.07-3): a name for the job,
  // every step with its screenshot (a ring where the click was) and what was
  // said, each one can be left out. "Teach Will" sends what is left as a new
  // chat; Will saves it as a skill at once (D-4.07-2), and the chat can undo
  // it (D-4.07-5). At most `picture_limit` pictures go, spread over the job
  // (CHB-30). The recording stays on this PC until it is deleted here, also
  // when it can't be opened.
  import { onMount, tick } from "svelte";
  import { asEngineError, imagePreview } from "../lib/engine";
  import {
    deleteRecording,
    duration,
    getRecording,
    renameRecording,
    setStepLeftOut,
    skillTitle,
    teachRecording,
    transcribeRecording,
    whenRecorded,
    type Lesson,
    type Recording,
    type RecordingStep,
  } from "../lib/harness";
  import Icon from "./Icon.svelte";

  let {
    id,
    onTeach,
    onOpenChat,
    onDeleted,
  }: {
    id: string;
    /** Start a chat that teaches Will this lesson; resolves to the chat's id. */
    onTeach: (lesson: Lesson, recording: string) => Promise<string | null>;
    onOpenChat: (id: string) => void;
    onDeleted: () => void;
  } = $props();

  let rec = $state<Recording | null>(null);
  let problem = $state("");
  let name = $state("");
  let pictures = $state<Record<number, string>>({});
  let hearing = $state(false);
  let hearError = $state("");
  let teaching = $state(false);
  let confirmDelete = $state(false);
  let big = $state<RecordingStep | null>(null);
  let bigPicture = $state("");
  // The bigger picture is a dialog: focus goes into it and comes back to
  // the picture that opened it (A11Y-13).
  let opener: HTMLElement | null = null;
  let bigClose = $state<HTMLButtonElement>();

  const kept = $derived((rec?.steps ?? []).filter((s) => !s.left_out));
  const keptShots = $derived(kept.filter((s) => s.shot).length);
  const sentShots = $derived(Math.min(keptShots, rec?.picture_limit ?? keptShots));
  const lastTaught = $derived(rec?.taught.at(-1) ?? null);

  async function load() {
    try {
      rec = await getRecording(id);
      name = rec.name;
      problem = "";
      loadPictures(rec);
      if (!rec.transcribed) hear();
    } catch (e) {
      problem = asEngineError(e).message;
    }
  }

  async function loadPictures(r: Recording) {
    for (const s of r.steps) {
      const path = s.thumb ?? s.shot;
      if (!path || pictures[s.n]) continue;
      try {
        pictures[s.n] = await imagePreview(path);
      } catch {
        // no picture: the step shows its words only
      }
    }
  }

  // What was said, written down on this PC (Hermes's speech-to-text).
  async function hear() {
    if (hearing) return;
    hearing = true;
    hearError = "";
    try {
      const r = await transcribeRecording(id);
      if (rec) {
        for (const s of rec.steps) s.said = r.steps.find((x) => x.n === s.n)?.said ?? null;
        rec.said_end = r.said_end;
        rec.transcribed = true;
      }
    } catch (e) {
      hearError = asEngineError(e).message;
    } finally {
      hearing = false;
    }
  }

  onMount(load);

  async function saveName() {
    if (!rec || name.trim() === rec.name) return;
    try {
      await renameRecording(id, name);
      rec.name = name.trim();
    } catch (e) {
      problem = asEngineError(e).message;
    }
  }

  async function toggle(step: RecordingStep) {
    const out = !step.left_out;
    step.left_out = out;
    try {
      await setStepLeftOut(id, step.n, out);
    } catch (e) {
      step.left_out = !out;
      problem = asEngineError(e).message;
    }
  }

  async function teach() {
    if (!rec || teaching) return;
    await saveName();
    teaching = true;
    problem = "";
    try {
      const lesson = await teachRecording(id);
      const chat = await onTeach(lesson, id);
      if (chat) rec = await getRecording(id);
    } catch (e) {
      problem = asEngineError(e).message;
    } finally {
      teaching = false;
    }
  }

  async function remove() {
    try {
      await deleteRecording(id);
      onDeleted();
    } catch (e) {
      problem = asEngineError(e).message;
      confirmDelete = false;
    }
  }

  async function openBig(step: RecordingStep, from: HTMLElement) {
    if (!step.shot) return;
    opener = from;
    big = step;
    bigPicture = pictures[step.n] ?? "";
    await tick();
    bigClose?.focus();
    try {
      bigPicture = await imagePreview(step.shot);
    } catch {
      // keep the small one
    }
  }

  async function closeBig(e?: Event) {
    e?.stopPropagation();
    big = null;
    bigPicture = "";
    await tick();
    opener?.focus();
    opener = null;
  }

  // Escape closes it here, before the panel's own Escape goes back a page;
  // Tab stays on its one button, as in any dialog that holds the focus.
  function bigKeys(e: KeyboardEvent) {
    if (e.key === "Escape") {
      closeBig(e);
    } else if (e.key === "Tab") {
      e.preventDefault();
      bigClose?.focus();
    }
  }

  /** Called by the panel's back arrow and Esc: true if handled here. */
  export function back(): boolean {
    if (big) {
      closeBig();
      return true;
    }
    return false;
  }
</script>

{#snippet deleteRow()}
  <div class="delete">
    {#if confirmDelete}
      <span>Delete this recording for good?</span>
      <span class="hp-actions">
        <button class="hp-btn small" onclick={() => (confirmDelete = false)}>Keep</button>
        <button class="hp-btn small red" onclick={remove}>Delete</button>
      </span>
    {:else}
      <button class="hp-link danger" onclick={() => (confirmDelete = true)}>
        <Icon name="trash" size={13} /><span>Delete recording</span>
      </button>
    {/if}
  </div>
{/snippet}

{#if problem && !rec}
  <!-- It can't be opened (its notes can't be read, say): it can still go. -->
  <div class="hp">
    <p class="hp-note bad">{problem}</p>
    {@render deleteRow()}
  </div>
{:else if !rec}
  <div class="hp"><div class="hp-loading"><span class="hp-spin"></span>Opening the recording…</div></div>
{:else}
  <div class="hp">
    {#if lastTaught}
      <p class="hp-note good">
        Will learned this as <strong>{skillTitle(lastTaught.skill)}</strong>.
        <button class="inline" onclick={() => onOpenChat(lastTaught.chat)}>Open that chat</button>
      </p>
    {:else}
      <p class="hp-intro">Nothing has gone to Will yet. Leave out any step you don’t want him to see, then press Teach Will.</p>
    {/if}
    {#if rec.cut_off}
      <p class="hp-note warn">This recording was cut off before it was stopped. What was saved before that is below.</p>
    {/if}

    <label class="hp-field">
      <span class="hp-label">What is this job?</span>
      <input
        class="hp-input"
        bind:value={name}
        placeholder="Send the weekly report"
        maxlength="80"
        onblur={saveName}
        onkeydown={(e) => e.key === "Enter" && (e.currentTarget as HTMLInputElement).blur()}
      />
    </label>
    <p class="meta">{whenRecorded(rec.started)} · {duration(rec.seconds)} · {kept.length} of {rec.steps.length} steps</p>
    <!-- What a recording can't see, said where the steps are checked (A11Y-16). -->
    <p class="meta">The steps show your clicks and what you typed. Enter, Tab and keyboard shortcuts in apps aren’t recorded, so tell Will about those in the chat after you press Teach Will.</p>

    {#if hearing}
      <div class="hp-loading"><span class="hp-spin"></span>Writing down what you said, on this PC…</div>
    {:else if hearError}
      <p class="hp-note warn">
        {hearError}
        <button class="inline" onclick={hear}>Try again</button>
      </p>
    {/if}
    <div class="hp-live" role="alert">{#if problem}<p class="hp-note bad">{problem}</p>{/if}</div>

    {#if rec.steps.length === 0}
      <p class="hp-empty">No steps were recorded. Start a new recording from the Skills page.</p>
    {/if}
    <ol class="steps">
      {#each rec.steps as step (step.n)}
        <li class="step" class:out={step.left_out}>
          <div class="step-head">
            <span class="num">{step.n}</span>
            <span class="what">
              <span class="text">{step.text}</span>
              <span class="at">{step.at}</span>
            </span>
            <button
              class="leave"
              title={step.left_out ? "Put this step back" : "Leave this step out"}
              aria-label={step.left_out ? `Put back step ${step.n}` : `Leave out step ${step.n}`}
              onclick={() => toggle(step)}>{step.left_out ? "Put back" : "Leave out"}</button
            >
          </div>
          {#if !step.left_out && pictures[step.n]}
            <button class="shot" title="See it bigger" onclick={(e) => openBig(step, e.currentTarget)}>
              <img src={pictures[step.n]} alt="Screenshot of step {step.n}" />
              {#if step.mark}
                <span class="ring" style:left="{step.mark[0] * 100}%" style:top="{step.mark[1] * 100}%"></span>
              {/if}
            </button>
          {/if}
          {#if step.said && !step.left_out}
            <p class="said"><Icon name="mic" size={12} /><span>“{step.said}”</span></p>
          {/if}
        </li>
      {/each}
    </ol>
    {#if rec.said_end}
      <p class="said end"><Icon name="mic" size={12} /><span>At the end: “{rec.said_end}”</span></p>
    {/if}

    <div class="teach">
      <button class="hp-btn blue wide" disabled={teaching || hearing || kept.length === 0} onclick={teach}>
        {#if teaching}<span class="hp-spin light"></span>Getting it ready…{:else}{lastTaught ? "Teach Will again" : "Teach Will"}{/if}
      </button>
      {#if keptShots > rec.picture_limit}
        <p class="fine">
          Will gets {rec.picture_limit} of the {keptShots} pictures, spread over the job. Leave out steps to choose which.
        </p>
      {/if}
      <p class="fine">
        Sends {kept.length} {kept.length === 1 ? "step" : "steps"}{sentShots ? ` and ${sentShots} ${sentShots === 1 ? "picture" : "pictures"}` : ""}
        to Will through your AI provider, in a new chat. He saves it as a skill straight away. You can undo it in the chat.
      </p>
    </div>

    {@render deleteRow()}
  </div>
{/if}

{#if big}
  <!-- The dark backdrop closes it on a click, like before; the keyboard
       has Escape and the Close button. -->
  <div class="lightbox" role="presentation" onclick={closeBig} onkeydown={bigKeys}>
    <div class="big" role="dialog" aria-modal="true" aria-label="Screenshot of step {big.n}">
      <figure>
        <span class="frame">
          <img src={bigPicture} alt="Screenshot of step {big.n}" />
          {#if big.mark}
            <span class="ring big-ring" style:left="{big.mark[0] * 100}%" style:top="{big.mark[1] * 100}%"></span>
          {/if}
        </span>
        <figcaption>{big.n}. {big.text}</figcaption>
      </figure>
      <button bind:this={bigClose} class="big-close" title="Close" aria-label="Close" onclick={closeBig}>
        <Icon name="close" size={12} />
      </button>
    </div>
  </div>
{/if}

<style>
  .meta { font-size: 12px; color: var(--t3); padding: 0 2px; margin-top: -2px; }
  .inline { font: inherit; font-weight: 600; color: var(--accent-text); padding: 0; margin-left: 4px; }
  .inline:hover { text-decoration: underline; }

  .steps { list-style: none; margin: 4px 0 0; padding: 0; display: flex; flex-direction: column; gap: 6px; }
  .step {
    display: flex;
    flex-direction: column;
    gap: 7px;
    padding: 9px 9px 10px;
    border-radius: 12px;
    background: var(--wisp-surface);
    box-shadow: 0 0 0 1px var(--wisp-border);
  }
  .step.out { background: transparent; box-shadow: 0 0 0 1px var(--wisp-border) inset; }
  .step.out .text { text-decoration: line-through; color: var(--t3); }
  .step-head { display: flex; align-items: flex-start; gap: 8px; }
  .num {
    flex: none;
    min-width: 20px;
    height: 20px;
    border-radius: 10px;
    display: grid;
    place-items: center;
    font-size: 11px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    color: var(--wisp-text-secondary);
    background: var(--wisp-surface-sunken);
  }
  .what { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 1px; }
  .text { font-size: 12.5px; line-height: 1.4; font-weight: 500; overflow-wrap: anywhere; }
  .at { font-size: 11px; color: var(--t3); font-variant-numeric: tabular-nums; }
  .leave {
    flex: none;
    font-size: 11.5px;
    font-weight: 600;
    color: var(--wisp-text-secondary);
    padding: 2px 7px;
    border-radius: 7px;
  }
  .leave:hover { background: var(--wisp-surface-sunken); color: var(--wisp-text); }

  .shot {
    position: relative;
    display: block;
    width: 100%;
    padding: 0;
    border-radius: 8px;
    overflow: hidden;
    box-shadow: 0 0 0 1px var(--wisp-border);
    cursor: zoom-in;
  }
  .shot img { display: block; width: 100%; height: auto; }
  .ring {
    position: absolute;
    width: 18px;
    height: 18px;
    margin: -9px 0 0 -9px;
    border-radius: 50%;
    border: 2.5px solid #E5484D;
    box-shadow: 0 0 0 1.5px #fff;
    pointer-events: none;
  }
  .said {
    display: flex;
    gap: 6px;
    align-items: flex-start;
    font-size: 12px;
    line-height: 1.45;
    color: var(--wisp-text-secondary);
    font-style: italic;
    padding: 0 2px;
  }
  .said :global(svg) { flex: none; margin-top: 2px; color: var(--t3); }
  .said.end { padding: 2px 6px; }

  .teach {
    position: sticky;
    bottom: 0;
    margin: 6px -12px 0;
    padding: 10px 12px 12px;
    background: linear-gradient(to bottom, rgba(250, 250, 248, 0), var(--wisp-canvas) 14px);
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .wide { width: 100%; height: 36px; display: inline-flex; align-items: center; justify-content: center; gap: 8px; }
  .hp-spin.light { border-color: rgba(255, 255, 255, 0.35); border-top-color: #fff; }
  .fine { font-size: 11.5px; line-height: 1.45; color: var(--t3); padding: 0 2px; }

  .delete { display: flex; align-items: center; justify-content: space-between; gap: 6px; font-size: 12.5px; padding: 2px 0; }
  .danger { color: var(--wisp-danger-text); } /* A11Y-V01 */
  .danger:hover { background: rgba(194, 65, 45, 0.08); }

  .lightbox {
    position: fixed;
    inset: 0;
    z-index: 50;
    display: grid;
    place-items: center;
    padding: 32px;
    background: rgba(17, 18, 20, 0.55);
    cursor: zoom-out;
  }
  .big { max-width: 100%; max-height: 100%; display: flex; }
  .lightbox figure { margin: 0; display: flex; flex-direction: column; gap: 10px; max-width: 100%; max-height: 100%; }
  .big-close {
    position: fixed;
    top: 14px;
    right: 14px;
    width: 30px;
    height: 30px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    color: #fff;
    background: rgba(17, 18, 20, 0.55);
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.35);
    cursor: pointer;
  }
  .big-close:hover { background: rgba(17, 18, 20, 0.8); }
  .big-close:focus-visible { outline-color: #fff; }
  .frame { position: relative; display: inline-block; line-height: 0; align-self: center; }
  .frame img {
    display: block;
    max-width: calc(100vw - 64px);
    max-height: calc(100vh - 110px);
    border-radius: 10px;
    box-shadow: var(--wisp-shadow-window);
  }
  .big-ring { width: 30px; height: 30px; margin: -15px 0 0 -15px; border-width: 3px; }
  .lightbox figcaption { color: #fff; font-size: 13px; text-align: center; }
</style>
