<script lang="ts">
  // One app, skill or add-on in a grid: icon, name, one line about it, who
  // made it. A small tag says when it comes from the distro's own packages.
  import type { Card } from "../lib/api";
  import { jobs, key } from "../lib/jobs.svelte";
  import Icon from "./Icon.svelte";
  import ItemIcon from "./ItemIcon.svelte";
  let { card, distro = "", onopen }: { card: Card; distro?: string; onopen: (c: Card) => void } = $props();
  const job = $derived(jobs[key(card.kind, card.id)]);
</script>

<button class="tile" onclick={() => onopen(card)} title={card.summary}>
  <ItemIcon icon={card.icon} kind={card.kind} name={card.name} size={52} />
  <span class="text">
    <span class="name">{card.name}</span>
    <span class="summary">{card.summary}</span>
    <span class="by">
      {#if job}
        <span class="busy">{job.action === "remove" ? "Removing…" : job.action === "update" ? "Updating…" : "Installing…"}</span>
      {:else}
        <!-- The word is there for screen readers; the icon alone said nothing (A11Y-21). -->
        {#if card.verified}<span class="verified" title={card.kind === "app" ? "Verified by Flathub" : "From an official or trusted source"}><Icon name="verified" size={12} /><span class="sr-only">Verified</span></span>{/if}
        <span class="who">{card.by}</span>
        {#if card.source === "distro"}<span class="tag">{distro || "Distro"}</span>{/if}
      {/if}
    </span>
  </span>
</button>

<style>
  .tile {
    display: flex;
    gap: 14px;
    align-items: center;
    text-align: left;
    padding: 12px;
    border-radius: var(--wisp-radius-card);
    min-width: 0;
  }
  .tile:hover { background: var(--wisp-surface-sunken); }
  .text { display: flex; flex-direction: column; min-width: 0; gap: 1px; }
  .name { font-weight: 600; font-size: 15px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .summary {
    font-size: 13px;
    color: var(--wisp-text-secondary);
    line-height: 1.35;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }
  .by { display: flex; align-items: center; gap: 5px; font-size: 12px; color: var(--t3); min-width: 0; margin-top: 2px; }
  .who { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .verified { color: var(--wisp-accent); display: inline-flex; }
  .tag {
    flex: none;
    font-size: 11px;
    font-weight: 600;
    padding: 0 7px;
    border-radius: 999px;
    background: color-mix(in srgb, var(--wisp-accent) 10%, var(--wisp-surface));
    color: var(--accent-text);
  }
  .busy { color: var(--accent-text); font-weight: 600; }
</style>
