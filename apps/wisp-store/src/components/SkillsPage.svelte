<script lang="ts">
  // Skills (D-5.01-7): ready-made know-how for Will, from the official and
  // community hubs the Wisp app's Skills page uses.
  import { api, errorText, type Card, type Platform } from "../lib/api";
  import Section from "./Section.svelte";
  let { platform, onopen, onsearch }: { platform: Platform; onopen: (c: Card) => void; onsearch: (q: string) => void } = $props();

  let rows: { official: Card[]; trusted: Card[]; community: Card[] } | null = $state(null);
  let error = $state("");
  async function load() {
    error = "";
    try {
      rows = await api.skillsHome();
    } catch (e) {
      error = errorText(e);
    }
  }
  load();
  const topics = ["PDF", "Spreadsheets", "Email", "Coding", "Research", "Design", "Writing", "Linux"];
</script>

<p class="intro">
  {#if platform.wisp}Skills teach Will how to do a job well. Each one is safety-checked before Will gets it.
  {:else if platform.hermes}Skills teach your agent how to do a job well. Each one is safety-checked before it's added.
  {:else}Skills teach an AI agent how to do a job well. Download saves a skill's folder for any agent that reads skills.{/if}
</p>
<div class="topics">
  {#each topics as t (t)}<button class="chip" onclick={() => onsearch(t)}>{t}</button>{/each}
</div>
{#if error}
  <div class="empty"><p>{error}</p><button class="pill" style="margin-top: 12px" onclick={load}>Try again</button></div>
{:else}
  <Section title="Official" note={platform.wisp ? "Made by Nous Research, the team behind Will's engine" : "Made by Nous Research, the team behind Hermes Agent"} cards={rows?.official ?? null} {onopen} />
  <Section title="Trusted" note="From well-known makers" cards={rows?.trusted ?? null} {onopen} />
  <Section title="Community" note="Shared by people on the skill hubs" cards={rows?.community ?? null} {onopen} />
{/if}

<style>
  .intro { margin: 0 12px 12px; color: var(--wisp-text-secondary); font-size: 14px; max-width: 640px; }
  .topics { display: flex; flex-wrap: wrap; gap: 6px; margin: 0 12px 24px; }
  .chip { height: 30px; padding: 0 14px; border-radius: 999px; background: var(--wisp-surface-sunken); font-size: 13px; font-weight: 600; }
  .chip:hover { background: var(--hover); }
</style>
