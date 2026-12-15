<script lang="ts">
  // A skill's page: what it teaches (its SKILL.md), which hub it is from and
  // how far that hub is trusted.
  import { marked } from "marked";
  import DOMPurify from "dompurify";
  import { api, errorText, type Card, type Platform, type SkillDetails } from "../lib/api";
  import Actions from "./Actions.svelte";
  import DetailHeader from "./DetailHeader.svelte";
  import Info from "./Info.svelte";
  let { card, platform }: { card: Card; platform: Platform } = $props();

  let skill = $state<SkillDetails | null>(null);
  let error = $state("");
  let generation = 0;
  async function load() {
    const mine = ++generation;
    error = "";
    try {
      { const result = await api.skillDetails(card.id); if (mine !== generation) return; skill = result; }
    } catch (e) {
      if (mine !== generation) return;
      error = errorText(e);
    }
  }
  $effect(() => {
    card;
    skill = null;
    load();
  });
  const trustText: Record<string, string> = { builtin: "Made by Nous Research", trusted: "Trusted maker", community: "Community" };
  const body = $derived(skill?.text ? DOMPurify.sanitize(marked.parse(skill.text, { async: false }) as string) : "");
</script>

{#if error}
  <div class="empty"><p>{error}</p><button class="pill" style="margin-top: 12px" onclick={load}>Try again</button></div>
{:else}
  <DetailHeader kind="skill" name={skill?.name ?? card.name} by={skill?.hub ?? card.by} verified={card.verified} verifiedText={trustText[skill?.trust ?? ""] ?? ""} summary={skill?.description ?? card.summary}>
    <Actions kind="skill" id={card.id} name={card.name} source="hub" trust={skill?.trust ?? (card.verified ? "trusted" : "community")} {platform} />
  </DetailHeader>
  {#if skill}
    <Info
      rows={[
        { label: "Hub", value: skill.hub },
        { label: "Trust", value: trustText[skill.trust] ?? skill.trust },
        { label: "Licence", value: skill.license },
        { label: "Topics", value: skill.tags.slice(0, 4).join(", ") },
        { label: "Files", value: skill.link ? "See on GitHub" : "", link: skill.link },
      ]}
    />
    {#if body}
      <h2 class="h">What it teaches</h2>
      <!-- A scroll box the keyboard can reach and scroll (A11Y-21, A11Y-V02).
           Svelte flags tabindex on a region, but a scrollable region is
           the case where it belongs. -->
      <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
      <div class="md" tabindex="0" role="region" aria-label="Skill instructions">{@html body}</div>
    {/if}
  {:else}
    <div class="ghost" style="height: 160px; margin: 0 12px"></div>
  {/if}
{/if}

<style>
  .h { font-size: 18px; font-weight: 600; margin: 0 12px 8px; }
  .md {
    margin: 0 12px 28px;
    padding: 18px 22px;
    border-radius: var(--wisp-radius-card);
    background: var(--wisp-canvas);
    border: 1px solid var(--wisp-border);
    font-size: 14px;
    max-width: 820px;
    max-height: 520px;
    overflow: auto;
  }
  .md :global(h1) { font-size: 18px; margin: 4px 0 8px; }
  .md :global(h2) { font-size: 16px; margin: 14px 0 6px; }
  .md :global(h3) { font-size: 15px; margin: 12px 0 4px; }
  .md :global(p), .md :global(ul), .md :global(ol) { margin-bottom: 8px; }
  .md :global(ul), .md :global(ol) { padding-left: 20px; }
  .md :global(pre) { background: var(--wisp-surface-sunken); padding: 10px 12px; border-radius: 10px; overflow: auto; font-size: 12.5px; margin-bottom: 8px; }
  .md :global(code) { font-size: 12.5px; }
</style>
