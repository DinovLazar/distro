<script lang="ts">
  // Screenshots in a row that scrolls sideways; click one to see it big.
  import { tick } from "svelte";
  import { pop } from "../lib/motion";
  import Icon from "./Icon.svelte";
  let { shots }: { shots: string[] } = $props();
  let big = $state<number | null>(null);
  let opener: HTMLElement | null = null;
  let closeButton: HTMLButtonElement | undefined = $state();

  // The viewer takes focus when it opens and gives it back to the
  // screenshot that opened it when it closes (A11Y-13).
  async function show(i: number, e: MouseEvent) {
    opener = e.currentTarget as HTMLElement;
    big = i;
    await tick();
    closeButton?.focus();
  }
  function close() {
    big = null;
    opener?.focus();
    opener = null;
  }
  function onkey(e: KeyboardEvent) {
    if (e.key === "Escape") {
      // Only the viewer closes: the window's Escape would leave the page.
      e.preventDefault();
      e.stopPropagation();
      close();
    } else if (e.key === "Tab") {
      // Close is the only control, so Tab stays on it while the viewer is up.
      e.preventDefault();
      closeButton?.focus();
    }
  }
</script>

{#if shots.length}
  <div class="shots">
    {#each shots as s, i (s)}
      <button class="shot" onclick={(e) => show(i, e)} aria-label="Screenshot {i + 1}"><img src={s} alt="" loading="lazy" /></button>
    {/each}
  </div>
{/if}
{#if big !== null}
  <!-- A click anywhere closes it, as before; the keys and the Close button
       do the same for the keyboard. -->
  <div class="viewer" role="dialog" aria-modal="true" aria-label="Screenshot {big + 1}" tabindex="-1" onclick={close} onkeydown={onkey}>
    <img src={shots[big]} alt="" transition:pop />
    <button class="close" bind:this={closeButton} aria-label="Close" title="Close (Esc)" onclick={close}><Icon name="close" size={12} /></button>
  </div>
{/if}

<style>
  .shots { display: flex; gap: 12px; overflow-x: auto; padding: 0 12px 10px; margin-bottom: 22px; scroll-snap-type: x proximity; }
  .shot { flex: none; height: 260px; border-radius: 14px; overflow: hidden; background: var(--wisp-surface-sunken); scroll-snap-align: start; padding: 0; }
  .shot img { height: 100%; display: block; }
  .viewer { position: fixed; inset: 0; background: rgba(var(--wisp-tint-rgb), 0.72); display: grid; place-items: center; z-index: 20; padding: 40px; cursor: zoom-out; }
  .viewer img { max-width: 100%; max-height: 100%; border-radius: 12px; box-shadow: var(--wisp-shadow-window); }
  .close {
    position: absolute;
    top: 16px;
    right: 16px;
    width: 32px;
    height: 32px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    background: rgba(255, 255, 255, 0.92);
    color: var(--wisp-text);
  }
  .close:hover { background: #fff; }
  /* The window's blue ring is hard to see on the dark backdrop. */
  .close:focus-visible { outline-color: #fff; }
</style>
