<script lang="ts">
  import type { UserTurn } from "../lib/turns";
  import { rise } from "../lib/motion";
  import Chips from "./Chips.svelte";
  import Icon from "./Icon.svelte";


  let {
    turn,
    fresh = false,
    onEdit,
  }: {
    turn: UserTurn;
    fresh?: boolean;
    /** Edit (D-3.01-8): only on your last message, once Will has finished */
    onEdit?: () => void;
  } = $props();
</script>

<div class="me" in:rise|global={{ enabled: fresh }}>
  <Chips items={turn.items} previews={turn.previews} align="end" />
  {#if turn.text}<p class="bubble">{turn.text}</p>{/if}
  {#if onEdit}
    <!-- The message and Will's answer leave the chat; the words go back
         into the message box with their files, to change and send again. -->
    <button class="edit" onclick={onEdit} aria-label="Edit your last message">
      <Icon name="edit" size={13} />
      <span>Edit</span>
    </button>
  {/if}
</div>

<style>
  .me { align-self: flex-end; max-width: 78%; display: flex; flex-direction: column; align-items: flex-end; gap: 8px; }
  .bubble {
    background: var(--wisp-text);
    color: var(--wisp-on-primary);
    padding: 11px 16px;
    border-radius: 18px 18px 6px 18px;
    line-height: 1.5;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
    user-select: text;
  }
  .edit {
    height: 26px;
    margin: -4px -6px -6px 0;
    padding: 0 9px 0 8px;
    border-radius: var(--wisp-radius-pill);
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 12.5px;
    font-weight: 500;
    color: var(--t3);
    opacity: 0;
  }
  .me:hover .edit, .edit:focus-visible { opacity: 1; }
  .edit:hover { background: var(--wisp-surface-sunken); color: var(--wisp-text); }
</style>
