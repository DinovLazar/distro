<script lang="ts">
  // An app's icon, or for skills, add-ons and apps without one a soft tile
  // with the kind's mark, in Wisp's colours.
  import Icon from "./Icon.svelte";
  let { icon = "", kind = "app", name = "", size = 56 }: { icon?: string; kind?: string; name?: string; size?: number } = $props();
  let broken = $state(false);
  $effect(() => {
    icon;
    broken = false;
  });
  const glyph = $derived(kind === "skill" ? "skills" : kind === "plugin" ? "plugin" : kind === "extension" ? "addons" : "");
</script>

{#if icon && !broken}
  <img src={icon} alt="" width={size} height={size} style:width="{size}px" style:height="{size}px" loading="lazy" onerror={() => (broken = true)} />
{:else}
  <span class="tile {kind}" style:width="{size}px" style:height="{size}px" style:border-radius="{Math.round(size * 0.26)}px" aria-hidden="true">
    {#if glyph}
      <Icon name={glyph} size={Math.round(size * 0.46)} />
    {:else}
      <span class="letter" style:font-size="{Math.round(size * 0.42)}px">{(name || "?").trim().charAt(0).toUpperCase()}</span>
    {/if}
  </span>
{/if}

<style>
  img { object-fit: contain; flex: none; display: block; }
  .tile {
    flex: none;
    display: grid;
    place-items: center;
    background: linear-gradient(160deg, color-mix(in srgb, var(--wisp-accent) 10%, var(--wisp-surface)), color-mix(in srgb, var(--wisp-accent) 20%, var(--wisp-surface)));
    color: var(--wisp-accent);
  }
  .tile.plugin { background: linear-gradient(160deg, color-mix(in srgb, #C2560F 10%, var(--wisp-surface)), color-mix(in srgb, #C2560F 20%, var(--wisp-surface))); color: #C2560F; }
  .tile.extension { background: linear-gradient(160deg, color-mix(in srgb, #1E8E57 10%, var(--wisp-surface)), color-mix(in srgb, #1E8E57 20%, var(--wisp-surface))); color: #1E8E57; }
  .tile.app { background: linear-gradient(160deg, var(--wisp-surface-sunken), var(--wisp-fill-active)); color: var(--wisp-text-secondary); }
  .letter { font-weight: 700; }
</style>
