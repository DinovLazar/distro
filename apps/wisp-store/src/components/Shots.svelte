<script lang="ts">
  // Screenshots in a row that scrolls sideways; click one to see it big.
  import { pop } from "../lib/motion";
  let { shots }: { shots: string[] } = $props();
  let big = $state<string | null>(null);
</script>

{#if shots.length}
  <div class="shots">
    {#each shots as s, i (s)}
      <button class="shot" onclick={() => (big = s)} aria-label="Screenshot {i + 1}"><img src={s} alt="" loading="lazy" /></button>
    {/each}
  </div>
{/if}
{#if big}
  <!-- svelte-ignore a11y_click_events_have_key_events -->
  <div class="viewer" role="dialog" tabindex="-1" aria-label="Screenshot" onclick={() => (big = null)} onkeydown={(e) => e.key === "Escape" && (big = null)}>
    <img src={big} alt="" transition:pop />
  </div>
{/if}

<style>
  .shots { display: flex; gap: 12px; overflow-x: auto; padding: 0 12px 10px; margin-bottom: 22px; scroll-snap-type: x proximity; }
  .shot { flex: none; height: 260px; border-radius: 14px; overflow: hidden; background: var(--wisp-surface-sunken); scroll-snap-align: start; padding: 0; }
  .shot img { height: 100%; display: block; }
  .viewer { position: fixed; inset: 0; background: rgba(17, 18, 20, 0.72); display: grid; place-items: center; z-index: 20; padding: 40px; cursor: zoom-out; }
  .viewer img { max-width: 100%; max-height: 100%; border-radius: 12px; box-shadow: var(--wisp-shadow-window); }
</style>
