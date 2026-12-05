<script lang="ts">
  import { getCurrentWindow } from "@tauri-apps/api/window";
  import Icon from "./Icon.svelte";

  // Top-left: the chat list until extended-view exists (Part 4, D-3.02-1),
  // or back to the chat from the list.
  let { title, mode, onLeft }: { title: string; mode: "list" | "back"; onLeft: () => void } = $props();
  const win = getCurrentWindow();
</script>

<!-- 52 px header: chats button top-left, chat title in the centre (section 7).
     The empty parts drag the window; a double click maximises it. -->
<header data-tauri-drag-region>
  {#if mode === "list"}
    <button class="harness" title="All chats" aria-label="All chats" onclick={onLeft}>
      <Icon name="harness" />
    </button>
  {:else}
    <button class="harness" title="Back" aria-label="Back" onclick={onLeft}>
      <Icon name="back" />
    </button>
  {/if}
  <h1 data-tauri-drag-region title={title}>{title}</h1>
  <button class="close" title="Close" aria-label="Close" onclick={() => win.close()}>
    <Icon name="close" size={10} />
  </button>
</header>

<style>
  header {
    height: 52px;
    flex: none;
    display: grid;
    grid-template-columns: 44px 1fr 44px;
    align-items: center;
    padding: 0 10px;
    border-bottom: 1px solid var(--wisp-border);
    user-select: none;
  }
  h1 {
    font-size: 15px;
    font-weight: 600;
    text-align: center;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    padding: 0 8px;
    cursor: default;
  }
  .harness {
    width: 32px;
    height: 32px;
    border-radius: var(--wisp-radius-control);
    background: var(--wisp-surface-sunken);
    display: grid;
    place-items: center;
    color: var(--wisp-text-secondary);
    transition: background 0.15s;
  }
  .harness:hover { background: #E9E8E3; color: var(--wisp-text); }
  .close {
    justify-self: end;
    width: 24px;
    height: 24px;
    border-radius: 50%;
    background: var(--wisp-surface-sunken);
    display: grid;
    place-items: center;
    color: var(--wisp-text-secondary);
  }
  .close:hover { background: #E9E8E3; color: var(--wisp-text); }
</style>
