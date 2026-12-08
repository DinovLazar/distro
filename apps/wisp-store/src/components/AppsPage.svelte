<script lang="ts">
  // Apps: every category as a big tile.
  import { CATEGORIES } from "../lib/api";
  import Icon from "./Icon.svelte";
  let { oncategory }: { oncategory: (id: string) => void } = $props();
</script>

<div class="cats">
  {#each CATEGORIES as c (c.id)}
    <button class="cat" onclick={() => oncategory(c.id)}>
      <span class="ic"><Icon name={c.icon} size={24} /></span>
      <span class="name">{c.name}</span>
    </button>
  {/each}
</div>

<style>
  .cats { display: grid; grid-template-columns: repeat(auto-fill, minmax(210px, 1fr)); gap: 12px; margin: 0 12px; }
  .cat {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 22px;
    padding: 18px;
    border-radius: var(--wisp-radius-card);
    background: var(--wisp-surface-sunken);
    text-align: left;
  }
  .cat:hover { background: var(--hover); }
  .ic { width: 44px; height: 44px; border-radius: 13px; background: var(--wisp-surface); color: var(--wisp-accent); display: grid; place-items: center; box-shadow: 0 1px 2px rgba(var(--wisp-shadow-rgb),.06); }
  .name { font-weight: 600; font-size: 15px; }
</style>
