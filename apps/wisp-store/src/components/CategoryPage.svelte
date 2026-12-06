<script lang="ts">
  // One category: Flathub's apps, most installed first, then the distro's
  // own apps in it that Flathub doesn't have (D-5.01-4).
  import { api, errorText, type Card, type Platform } from "../lib/api";
  import CardTile from "./CardTile.svelte";
  import Section from "./Section.svelte";
  let { category, platform, onopen }: { category: string; platform: Platform; onopen: (c: Card) => void } = $props();

  let apps = $state<Card[] | null>(null);
  let distro: Card[] = $state([]);
  let page = $state(1);
  let pages = $state(1);
  let more = $state(false);
  let error = $state("");

  async function load(next = 1) {
    error = "";
    more = next > 1;
    try {
      const res = await api.categoryApps(category, next);
      apps = next === 1 ? res.apps : [...(apps ?? []), ...res.apps];
      if (next === 1) distro = res.distro;
      page = next;
      pages = res.pages;
    } catch (e) {
      error = errorText(e);
    } finally {
      more = false;
    }
  }
  $effect(() => {
    category;
    apps = null;
    load(1);
  });
</script>

{#if error && !apps}
  <div class="empty"><p>{error}</p><button class="pill" style="margin-top: 12px" onclick={() => load(1)}>Try again</button></div>
{:else}
  <Section title="From Flathub" cards={apps} limit={10000} {onopen} />
  {#if apps && page < pages}
    <div class="more"><button class="pill" disabled={more} onclick={() => load(page + 1)}>{more ? "Loading…" : "Show more"}</button></div>
  {/if}
  {#if distro.length}
    <Section title="From {platform.distro}" note="The distro's own apps that Flathub doesn't have">
      <div class="grid">
        {#each distro as card (card.id)}<CardTile {card} distro={platform.distro.split(" ")[0]} {onopen} />{/each}
      </div>
    </Section>
  {/if}
{/if}

<style>
  .more { display: flex; justify-content: center; margin: -12px 0 28px; }
</style>
