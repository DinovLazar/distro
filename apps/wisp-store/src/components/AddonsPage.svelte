<script lang="ts">
  // Add-ons (D-5.01-8): desktop add-ons on GNOME, Will's plugins on Wisp.
  import { api, errorText, type Card, type Platform } from "../lib/api";
  import Section from "./Section.svelte";
  let { platform, onopen }: { platform: Platform; onopen: (c: Card) => void } = $props();

  let rows: { desktop: Card[] | null; plugins: Card[] | null; errors?: string[] } | null = $state(null);
  let error = $state("");
  async function load() {
    error = "";
    try {
      rows = await api.addonsHome();
    } catch (e) {
      error = errorText(e);
    }
  }
  load();
</script>

{#if error}
  <div class="empty"><p>{error}</p><button class="pill" style="margin-top: 12px" onclick={load}>Try again</button></div>
{:else}
  {#each rows?.errors ?? [] as message}<p role="status">{message}</p>{/each}
  {#if rows?.errors?.length}<button class="pill" onclick={load}>Try again</button>{/if}
  {#if platform.gnome_shell}
    <Section title="Desktop add-ons" note="Extensions for GNOME {platform.gnome_shell.split('.')[0]} from extensions.gnome.org" cards={rows ? rows.desktop ?? [] : null} limit={24} {onopen} />
  {/if}
  {#if platform.wisp}
    <Section title="Will's plugins" note="New tools and abilities for Will, from Hermes's plugin catalog" cards={rows ? rows.plugins ?? [] : null} limit={24} {onopen} />
  {/if}
  {#if !platform.gnome_shell && !platform.wisp}
    <p class="empty">Add-ons are for GNOME and Wisp, and this computer has neither.</p>
  {/if}
{/if}
