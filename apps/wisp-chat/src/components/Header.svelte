<script lang="ts">
  import { getCurrentWindow } from "@tauri-apps/api/window";
  import Icon from "./Icon.svelte";

  // Top-left: the switch button (Phase 3.03) between chat-view and
  // extended-view. It stays on the chat's own header, so it doesn't move
  // on screen when the panels pop out around the chat (D-3.03-2).
  // A chat in a project shows the project's name before its own (Phase
  // 4.02); clicking it opens the project's page in extended-view.
  let {
    title,
    project = null,
    extended,
    onSwitch,
    onProject = () => {},
    showClose = true,
    scrolled = true,
    intro = false,
    onSkipIntro = () => {},
  }: {
    title: string;
    project?: string | null;
    extended: boolean;
    onSwitch: () => void;
    onProject?: () => void;
    showClose?: boolean;
    /** the chat runs under the header: show its edge */
    scrolled?: boolean;
    /** Meet Will (Phase 7.06): "Part 2 of 2" and Skip intro. */
    intro?: boolean;
    onSkipIntro?: () => void;
  } = $props();
  const win = getCurrentWindow();
  const label = $derived(extended ? "Back to chat view (Ctrl+B)" : "Extended view (Ctrl+B)");
</script>

<!-- 52 px header: switch button top-left, chat title in the centre
     (section 7). The empty parts drag the window; a double click maximises it. -->
<header data-tauri-drag-region class:scrolled>
  <button class="harness" class:on={extended} title={label} aria-label={label} aria-pressed={extended} onclick={onSwitch}>
    <Icon name="harness" />
  </button>
  <h1 data-tauri-drag-region title={project ? `${project} / ${title}` : title}>
    {#if project}
      <button class="crumb" title="Open the project {project}" onclick={onProject}>{project}</button><span class="sep" data-tauri-drag-region>/</span>
    {/if}{title}{#if intro}<span class="part">Part 2 of 2</span>{/if}
  </h1>
  {#if intro}
    <button class="skip" onclick={onSkipIntro}>Skip intro</button>
  {/if}
  {#if showClose}
    <button class="close" title="Close" aria-label="Close" onclick={() => win.close()}>
      <Icon name="close" size={10} />
    </button>
  {/if}
</header>

<style>
  .part { margin-left: 8px; font-size: 11px; font-weight: 600; color: var(--wisp-accent-strong); background: rgba(79, 107, 255, 0.1); padding: 3px 8px; border-radius: 999px; letter-spacing: 0.02em; vertical-align: 1px; }
  .skip { position: absolute; right: 52px; top: 11px; height: 30px; padding: 0 14px; border-radius: 999px; background: var(--wisp-surface-sunken); font-size: 13px; font-weight: 600; color: var(--wisp-text-secondary); }
  .skip:hover { color: var(--wisp-text); }
  header {
    height: 52px;
    flex: none;
    display: grid;
    grid-template-columns: 44px 1fr 44px;
    align-items: center;
    padding: 0 10px;
    border-bottom: 1px solid transparent;
    user-select: none;
    position: relative;
    z-index: 2;
    transition: border-color 0.18s ease-out, box-shadow 0.18s ease-out;
  }
  /* The edge shows only once the chat scrolls under it, like GNOME's own apps. */
  header.scrolled { border-bottom-color: var(--wisp-border); box-shadow: 0 6px 16px -12px rgba(var(--wisp-shadow-rgb), 0.25); }
  h1 {
    grid-column: 2;
    font-size: 15px;
    font-weight: 600;
    text-align: center;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    padding: 0 8px;
    cursor: default;
  }
  .crumb {
    font-weight: 500;
    color: var(--wisp-text-secondary);
    border-radius: 6px;
    padding: 1px 4px;
    margin: 0 -2px;
  }
  .crumb:hover { color: var(--wisp-text); background: var(--wisp-surface-sunken); }
  .sep { color: var(--t3); font-weight: 400; margin: 0 6px; }
  .harness {
    width: 32px;
    height: 32px;
    border-radius: var(--wisp-radius-control);
    background: var(--wisp-surface-sunken);
    display: grid;
    place-items: center;
    color: var(--wisp-text-secondary);
    transition: background 0.15s, color 0.15s;
  }
  .harness:hover { background: var(--wisp-fill-hover); color: var(--wisp-text); }
  .harness :global(svg) { transition: transform 0.22s cubic-bezier(0.2, 0.8, 0.2, 1); }
  .harness.on { background: var(--wisp-primary-button); color: var(--wisp-on-primary); }
  .harness.on :global(svg) { transform: scaleX(-1); }
  .harness.on:hover { background: var(--wisp-primary-button-hover); }
  .close {
    justify-self: end;
    width: 24px;
    height: 24px;
    border-radius: 50%;
    background: var(--wisp-surface-sunken);
    display: grid;
    place-items: center;
    color: var(--wisp-text-secondary);
  }
  .close:hover { background: var(--wisp-fill-hover); color: var(--wisp-text); }
</style>
