<script lang="ts">
  // Attached files, folders and pictures: in the composer (removable) and
  // over the user's sent message.
  import type { Attachment } from "../lib/engine";
  import Icon from "./Icon.svelte";

  let {
    items,
    previews = {},
    onRemove,
    align = "start",
  }: {
    items: Attachment[];
    previews?: Record<string, string>;
    onRemove?: (a: Attachment) => void;
    align?: "start" | "end";
  } = $props();
</script>

{#if items.length}
  <ul class="chips" class:end={align === "end"}>
    {#each items as a (a.path)}
      <li class:pic={a.kind === "image" && previews[a.path]} title={a.path}>
        {#if a.kind === "image" && previews[a.path]}
          <img src={previews[a.path]} alt={a.name} />
        {:else}
          <span class="ic"><Icon name={a.kind} size={14} /></span>
          <span class="name">{a.name}</span>
        {/if}
        {#if onRemove}
          <button class="rm" aria-label={`Remove ${a.name}`} onclick={() => onRemove(a)}>
            <Icon name="close" size={8} />
          </button>
        {/if}
      </li>
    {/each}
  </ul>
{/if}

<style>
  .chips { list-style: none; padding: 0; display: flex; flex-wrap: wrap; gap: 8px; }
  .chips.end { justify-content: flex-end; }
  li {
    position: relative;
    height: 36px;
    max-width: 260px;
    padding: 0 14px 0 10px;
    border-radius: var(--wisp-radius-pill);
    background: var(--wisp-surface);
    box-shadow: 0 0 0 1px var(--wisp-border);
    display: inline-flex;
    align-items: center;
    gap: 7px;
    font-size: 13px;
    font-weight: 500;
  }
  li.pic { padding: 0; height: 64px; width: 64px; border-radius: 12px; overflow: visible; }
  img { width: 64px; height: 64px; object-fit: cover; border-radius: 12px; display: block; }
  .ic { color: var(--wisp-text-secondary); display: grid; }
  .name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .rm {
    position: absolute;
    top: -5px;
    right: -5px;
    width: 18px;
    height: 18px;
    border-radius: 50%;
    background: var(--wisp-text);
    color: var(--wisp-on-primary);
    display: grid;
    place-items: center;
    opacity: 0;
    transition: opacity 0.15s;
  }
  li:hover .rm, .rm:focus-visible { opacity: 1; }
</style>
