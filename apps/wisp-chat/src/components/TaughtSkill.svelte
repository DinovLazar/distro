<script lang="ts">
  // The skill Will saved when taught a recording (D-4.07-5): its name and
  // what it does, with View and Undo, under the chat that taught him.
  // Skills still save at once (D-4.07-2); this is the way back. The card
  // shows once Will has finished and the skill is new or changed.
  import { asEngineError } from "../lib/engine";
  import { rise } from "../lib/motion";
  import { openTaughtSkill, taughtSkill, undoTaughtSkill, type TaughtSkill } from "../lib/taught";
  import Icon from "./Icon.svelte";

  let { chat, stamp, busy }: { chat: string | null; stamp: number; busy: boolean } = $props();

  let skill = $state<TaughtSkill | null>(null);
  let skillChat = $state<string | null>(null); // the chat `skill` belongs to
  let working = $state(false);
  let error = $state("");

  // Look again when the chat changes, or reloads (stamp), once Will is done.
  $effect(() => {
    const id = chat;
    void stamp;
    if (!id || busy) return;
    let live = true;
    taughtSkill(id)
      .then((s) => {
        if (!live) return;
        if (skillChat !== id) error = "";
        skill = s;
        skillChat = id;
      })
      .catch(() => {});
    return () => (live = false);
  });

  const shown = $derived(skill && skillChat === chat && (skill.saved || skill.undone) ? skill : null);

  async function undo() {
    const id = chat;
    if (!id || working) return;
    working = true;
    error = "";
    try {
      const s = await undoTaughtSkill(id);
      if (id === chat) skill = s;
    } catch (e) {
      error = asEngineError(e).message;
    }
    working = false;
  }

  async function view() {
    if (!chat) return;
    error = "";
    try {
      await openTaughtSkill(chat);
    } catch (e) {
      error = asEngineError(e).message;
    }
  }
</script>

{#if shown}
  <section class="card" class:done={shown.undone} aria-live="polite" in:rise>
    {#if shown.undone}
      <p class="outcome">
        <Icon name="check" size={12} />
        {shown.updated ? "Undone. The skill is back to how it was." : "Undone. Will won’t use this skill."}
      </p>
    {:else}
      <div class="head">
        <span class="badge"><Icon name="skills" size={15} /></span>
        <p class="title">Will saved a skill: {shown.name}</p>
      </div>
      {#if shown.description}<p class="desc">{shown.description}</p>{/if}
      <div class="buttons">
        <button class="pill" disabled={working} onclick={view}>View</button>
        <button class="pill" disabled={working} onclick={undo}>Undo</button>
      </div>
    {/if}
    {#if error}<p class="error">{error}</p>{/if}
  </section>
{/if}

<style>
  .card {
    border-radius: var(--wisp-radius-card);
    background: var(--wisp-surface);
    box-shadow: var(--wisp-shadow-raised);
    padding: 16px 18px;
  }
  .card.done { box-shadow: 0 0 0 1px var(--wisp-border); padding: 12px 16px; }
  .head { display: flex; align-items: center; gap: 10px; }
  .badge {
    width: 28px;
    height: 28px;
    flex: none;
    border-radius: 50%;
    display: grid;
    place-items: center;
    background: var(--wisp-surface-sunken);
    color: var(--accent-text);
  }
  .title { font-weight: 600; font-size: 15px; overflow-wrap: anywhere; }
  .desc { margin-top: 8px; font-size: 14px; color: var(--wisp-text-secondary); }
  .buttons { display: flex; gap: 8px; margin-top: 14px; }
  .pill {
    height: 34px;
    padding: 0 16px;
    border-radius: var(--wisp-radius-pill);
    background: var(--wisp-surface-sunken);
    font-size: 13px;
    font-weight: 600;
  }
  .pill:hover:not(:disabled) { background: var(--wisp-fill-hover); }
  .pill:disabled { opacity: 0.55; cursor: default; }
  .outcome { font-size: 13px; color: var(--wisp-text-secondary); display: flex; gap: 6px; align-items: center; }
  .error { margin-top: 10px; font-size: 13px; color: var(--danger); }
</style>
