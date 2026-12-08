<script lang="ts">
  // A heading with a grid of cards under it and an optional "See all".
  import type { Snippet } from "svelte";
  import type { Card } from "../lib/api";
  import CardTile from "./CardTile.svelte";
  let {
    title,
    note = "",
    cards = null,
    limit = 8,
    distro = "",
    onopen = () => {},
    onall = null,
    children,
  }: {
    title: string;
    note?: string;
    cards?: Card[] | null;
    limit?: number;
    distro?: string;
    onopen?: (c: Card) => void;
    onall?: (() => void) | null;
    children?: Snippet;
  } = $props();
</script>

<section>
  <header>
    <div>
      <h2>{title}</h2>
      {#if note}<p class="note">{note}</p>{/if}
    </div>
    {#if onall && cards && cards.length > limit}
      <button class="all" onclick={onall}>See all</button>
    {/if}
  </header>
  {#if children}
    {@render children()}
  {:else if cards === null}
    <div class="grid">
      {#each Array(6) as _, i (i)}<div class="ghost" style="height: 76px"></div>{/each}
    </div>
  {:else if cards.length === 0}
    <p class="muted none">Nothing here right now.</p>
  {:else}
    <div class="grid">
      {#each cards.slice(0, limit) as card (card.kind + card.id)}
        <CardTile {card} {distro} {onopen} />
      {/each}
    </div>
  {/if}
</section>

<style>
  section { margin-bottom: 28px; }
  header { display: flex; align-items: flex-end; justify-content: space-between; margin: 0 12px 8px; gap: 12px; }
  h2 { font-size: 18px; font-weight: 600; }
  .note { font-size: 13px; color: var(--wisp-text-secondary); }
  .all { font-size: 13px; font-weight: 600; color: var(--accent-text); padding: 4px 8px; border-radius: 8px; }
  .all:hover { background: color-mix(in srgb, var(--wisp-accent) 10%, var(--wisp-surface)); }
  .none { margin: 0 12px; font-size: 14px; }
</style>
