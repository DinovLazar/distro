<script lang="ts">
  import type { UserTurn } from "../lib/turns";
  import Chips from "./Chips.svelte";


  let { turn }: { turn: UserTurn } = $props();
</script>

<div class="me">
  <Chips items={turn.items} previews={turn.previews} align="end" />
  {#if turn.text}<p class="bubble">{turn.text}</p>{/if}
</div>

<style>
  .me { align-self: flex-end; max-width: 78%; display: flex; flex-direction: column; align-items: flex-end; gap: 8px; }
  .bubble {
    background: var(--wisp-text);
    color: #fff;
    padding: 11px 16px;
    border-radius: 18px 18px 6px 18px;
    line-height: 1.5;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
    user-select: text;
  }
</style>
