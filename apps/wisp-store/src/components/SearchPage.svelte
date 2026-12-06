<script lang="ts">
  // Search across everything: apps first, then skills, then add-ons.
  import { api, errorText, type Card, type Platform } from "../lib/api";
  import Section from "./Section.svelte";
  let { query, platform, onopen }: { query: string; platform: Platform; onopen: (c: Card) => void } = $props();

  let apps = $state<Card[] | null>(null);
  let skills = $state<Card[] | null>(null);
  let addons = $state<Card[] | null>(null);
  let errors: string[] = $state([]);

  $effect(() => {
    const q = query;
    apps = skills = addons = null;
    errors = [];
    const fail = (e: unknown) => (errors = [...errors, errorText(e)]);
    api.searchApps(q).then((r) => q === query && (apps = r)).catch((e) => { apps = []; fail(e); });
    api.searchSkills(q).then((r) => q === query && (skills = r)).catch((e) => { skills = []; fail(e); });
    if (platform.gnome_shell || platform.wisp)
      api.searchAddons(q).then((r) => q === query && (addons = [...r.desktop, ...r.plugins])).catch((e) => { addons = []; fail(e); });
    else addons = [];
  });
  const nothing = $derived(apps?.length === 0 && skills?.length === 0 && addons?.length === 0);
</script>

{#if nothing}
  <div class="empty">
    <p>Nothing found for “{query}”.</p>
    {#if errors.length}<p class="muted" style="font-size: 13px; margin-top: 6px">{errors[0]}</p>{/if}
  </div>
{:else}
  {#if apps === null || apps.length}<Section title="Apps" cards={apps} limit={50} distro={platform.distro.split(" ")[0]} {onopen} />{/if}
  {#if skills === null || skills.length}<Section title="Skills" cards={skills} limit={50} {onopen} />{/if}
  {#if addons === null || addons.length}<Section title="Add-ons" cards={addons} limit={50} {onopen} />{/if}
{/if}
