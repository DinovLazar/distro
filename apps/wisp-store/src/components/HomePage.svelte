<script lang="ts">
  // The first page (D-5.02-2): Flathub's own popular, trending and new
  // open-source apps, then the categories. Nobody hand-picks apps.
  import { api, CATEGORIES, errorText, type Card, type Platform } from "../lib/api";
  import Icon from "./Icon.svelte";
  import Section from "./Section.svelte";
  let { platform, onopen, oncategory }: { platform: Platform; onopen: (c: Card) => void; oncategory: (id: string) => void } = $props();

  let rows: { popular: Card[]; trending: Card[]; new: Card[] } | null = $state(null);
  let error = $state("");
  async function load() {
    error = "";
    try {
      rows = await api.home();
    } catch (e) {
      error = errorText(e);
    }
  }
  load();
</script>

{#if error}
  <div class="empty">
    <p>{error}</p>
    <button class="pill" style="margin-top: 12px" onclick={load}>Try again</button>
  </div>
{:else}
  <Section title="Popular" note="Installed most on Flathub this month" cards={rows?.popular ?? null} {onopen} />
  <Section title="Trending" note="Getting more popular this week" cards={rows?.trending ?? null} {onopen} />
  <Section title="New" note="Just added to Flathub" cards={rows?.new ?? null} {onopen} />
  <section class="cats">
    <h2>Categories</h2>
    <div class="cat-grid">
      {#each CATEGORIES as c (c.id)}
        <button class="cat" onclick={() => oncategory(c.id)}>
          <span class="ic"><Icon name={c.icon} size={18} /></span>{c.name}
        </button>
      {/each}
    </div>
  </section>
  <p class="foot">Open-source apps only{platform.packages ? `, from Flathub and ${platform.distro}` : ", from Flathub"}.</p>
{/if}

<style>
  .cats { margin: 0 12px 24px; }
  h2 { font-size: 18px; font-weight: 600; margin-bottom: 10px; }
  .cat-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 8px; }
  .cat {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 12px 14px;
    border-radius: 14px;
    background: var(--wisp-surface-sunken);
    font-weight: 600;
    font-size: 14px;
    text-align: left;
  }
  .cat:hover { background: var(--hover); }
  .ic { width: 32px; height: 32px; border-radius: 10px; background: var(--wisp-surface); display: grid; place-items: center; color: var(--wisp-accent); flex: none; }
  .foot { margin: 0 12px 12px; font-size: 12px; color: var(--t3); }
</style>
