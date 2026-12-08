<script lang="ts">
  import type { UserTurn } from "../lib/turns";
  import { rise } from "../lib/motion";
  import Chips from "./Chips.svelte";


  let { turn, fresh = false }: { turn: UserTurn; fresh?: boolean } = $props();
</script>

<div class="me" in:rise|global={{ enabled: fresh }}>
  <Chips items={turn.items} previews={turn.previews} align="end" />
  {#if turn.text}<p class="bubble">{turn.text}</p>{/if}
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
</style>
