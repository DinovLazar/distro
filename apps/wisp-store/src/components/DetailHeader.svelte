<script lang="ts">
  // The top of every app, skill and add-on page: big icon, name, who made
  // it, one line about it, and the two buttons.
  import type { Snippet } from "svelte";
  import Icon from "./Icon.svelte";
  import ItemIcon from "./ItemIcon.svelte";
  let {
    icon = "",
    kind,
    name,
    by = "",
    verified = false,
    verifiedText = "",
    summary = "",
    children,
  }: { icon?: string; kind: string; name: string; by?: string; verified?: boolean; verifiedText?: string; summary?: string; children: Snippet } = $props();
</script>

<header>
  <ItemIcon {icon} {kind} {name} size={96} />
  <div class="text">
    <h1>{name}</h1>
    {#if by}
      <p class="by">
        {by}
        {#if verified}<span class="v" title={verifiedText}><Icon name="verified" size={14} />{verifiedText}</span>{/if}
      </p>
    {/if}
    {#if summary}<p class="summary">{summary}</p>{/if}
    <div class="buttons">{@render children()}</div>
  </div>
</header>

<style>
  header { display: flex; gap: 24px; align-items: flex-start; margin: 4px 12px 28px; }
  .text { min-width: 0; display: flex; flex-direction: column; gap: 2px; }
  h1 { font-size: 28px; font-weight: 700; letter-spacing: -0.02em; line-height: 1.2; }
  .by { color: var(--wisp-text-secondary); font-size: 14px; display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }
  .v { display: inline-flex; gap: 4px; align-items: center; color: var(--accent-text); font-size: 13px; font-weight: 600; }
  .summary { font-size: 15px; margin-top: 4px; }
  .buttons { margin-top: 14px; }
</style>
