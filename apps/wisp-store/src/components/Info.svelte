<script lang="ts">
  // A small grid of facts: version, licence, source, size, website.
  let { rows }: { rows: { label: string; value: string; link?: string }[] } = $props();
  const shown = $derived(rows.filter((r) => r.value));
</script>

{#if shown.length}
  <dl>
    {#each shown as r (r.label)}
      <div>
        <dt class="caption">{r.label}</dt>
        <dd>{#if r.link}<a href={r.link} target="_blank" rel="noreferrer">{r.value}</a>{:else}{r.value}{/if}</dd>
      </div>
    {/each}
  </dl>
{/if}

<style>
  dl {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
    gap: 1px;
    margin: 0 12px 28px;
    background: var(--wisp-border);
    border-radius: var(--wisp-radius-card);
    overflow: hidden;
    border: 1px solid var(--wisp-border);
  }
  div { background: var(--wisp-surface); padding: 12px 16px; min-width: 0; }
  dd { font-size: 14px; margin-top: 2px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
</style>
