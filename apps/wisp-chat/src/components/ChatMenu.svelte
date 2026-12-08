<script lang="ts">
  // A chat's menu (Phase 4.02): rename, pin, move to a project (D-4.02-2)
  // and delete, which asks once more because it can't be undone. Opened
  // from the "…" button on a chat row or by right-clicking it.
  // Keys (lib/a11y, A11Y-13): focus starts on the first item, the arrow
  // keys, Home and End move, Escape goes back a step or closes. The chat
  // list puts focus back on its row when the menu closes.
  import { onMount, tick } from "svelte";
  import type { ChatSummary } from "../lib/engine";
  import type { Project } from "../lib/projects";
  import Icon from "./Icon.svelte";
  import { pop } from "../lib/motion";
  import { menu as menuKeys } from "../lib/a11y.svelte";

  let {
    chat,
    at,
    projects,
    inProject,
    onRename,
    onPin,
    onMove,
    onDelete,
    onClose,
  }: {
    chat: ChatSummary;
    /** Where to open: the bottom-left of the button, or the pointer. */
    at: { x: number; y: number };
    projects: Project[];
    /** The project the chat is in now. */
    inProject: Project | null;
    onRename: () => void;
    onPin: () => void;
    onMove: (project: string | null) => void;
    onDelete: () => void;
    onClose: () => void;
  } = $props();

  const WIDTH = 224;
  let view = $state<"main" | "move" | "delete">("main");
  let menu: HTMLElement;
  let left = $state(0);
  let top = $state(0);

  // Keep the menu inside the window.
  async function place() {
    await tick();
    const h = menu?.offsetHeight ?? 0;
    left = Math.max(8, Math.min(at.x, window.innerWidth - WIDTH - 8));
    top = at.y + h + 8 > window.innerHeight ? Math.max(8, at.y - h - 36) : at.y;
  }

  // A new step (Move to, Delete?) gets its first item focused by menuKeys.
  async function show(v: typeof view) {
    view = v;
    await place();
  }

  onMount(() => {
    show("main");
  });

  // Escape: a step back to the main items, or close.
  function escape() {
    if (view === "main") onClose();
    else show("main");
  }

  const id = $props.id();
</script>

<!-- A click outside closes the menu; keyboard users have Escape. -->
<div class="scrim" aria-hidden="true" onclick={onClose} oncontextmenu={(e) => { e.preventDefault(); onClose(); }}></div>
<!-- "Delete this chat?" is a question, not menu items: an alert dialog
     that reads it (A11Y-13). -->
<div
  class="menu"
  in:pop|global
  role={view === "delete" ? "alertdialog" : "menu"}
  tabindex="-1"
  aria-label={view === "delete" ? "Delete chat" : view === "move" ? "Move to a project" : "Chat options"}
  aria-describedby={view === "delete" ? `${id}-ask` : undefined}
  bind:this={menu}
  style:left="{left}px"
  style:top="{top}px"
  style:width="{WIDTH}px"
  use:menuKeys={{ onClose: escape, returnTo: null, view }}
>
  {#if view === "main"}
    <button role="menuitem" onclick={onRename}>
      <Icon name="compose" size={14} /><span>Rename</span>
    </button>
    <button role="menuitem" onclick={onPin}>
      <Icon name="pin" size={14} /><span>{chat.pinned ? "Unpin" : "Pin to the top"}</span>
    </button>
    <button role="menuitem" onclick={() => show("move")}>
      <Icon name="folder" size={14} /><span>{inProject ? "Move to another project" : "Move to a project"}</span>
      <span class="end"><Icon name="next" size={12} /></span>
    </button>
    <div class="rule" role="separator"></div>
    <button role="menuitem" class="danger" onclick={() => show("delete")}>
      <Icon name="trash" size={14} /><span>Delete</span>
    </button>
  {:else if view === "move"}
    <div class="head" role="none">
      <button class="back" role="menuitem" aria-label="Back" onclick={() => show("main")}><Icon name="back" size={13} /></button>
      <span aria-hidden="true">Move to</span>
    </div>
    {#each projects as p (p.id)}
      <button role="menuitemradio" aria-checked={p.id === inProject?.id} onclick={() => onMove(p.id)}>
        <Icon name="folder" size={14} /><span class="name">{p.name}</span>
        {#if p.id === inProject?.id}<span class="end"><Icon name="check" size={13} /></span>{/if}
      </button>
    {:else}
      <p class="note" role="none">No projects yet. Make one with “New project” above the chats.</p>
    {/each}
    {#if inProject}
      <div class="rule" role="separator"></div>
      <button role="menuitem" onclick={() => onMove(null)}>
        <Icon name="close" size={12} /><span>Take out of {inProject.name}</span>
      </button>
    {/if}
  {:else}
    <p class="ask" id="{id}-ask">Delete this chat? It can’t be undone.</p>
    <div class="choices">
      <button class="cancel" onclick={() => show("main")}>Cancel</button>
      <button class="confirm" onclick={onDelete}>Delete</button>
    </div>
  {/if}
</div>

<style>
  .scrim { position: fixed; inset: 0; z-index: 20; }
  .menu {
    position: fixed;
    transform-origin: top left;
    z-index: 21;
    display: flex;
    flex-direction: column;
    padding: 6px;
    border-radius: 14px;
    background: var(--wisp-surface);
    box-shadow: var(--wisp-shadow-raised), 0 0 0 1px rgba(var(--wisp-shadow-rgb), 0.05);
    outline: none;
  }
  button[role^="menuitem"] {
    display: flex;
    align-items: center;
    gap: 10px;
    height: 34px;
    padding: 0 10px;
    border-radius: 9px;
    font-size: 13.5px;
    text-align: left;
    color: var(--wisp-text);
  }
  button[role^="menuitem"] :global(svg) { flex: none; color: var(--wisp-text-secondary); }
  button[role^="menuitem"]:hover, button[role^="menuitem"]:focus-visible { background: var(--wisp-surface-sunken); }
  /* A clear 2 px ring inside the item, not just its gray fill (A11Y-06). */
  button[role^="menuitem"]:focus-visible { outline: none; box-shadow: inset 0 0 0 2px var(--wisp-focus-ring); }
  .name { flex: 1; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .end { margin-left: auto; display: grid; place-items: center; color: var(--t3); }
  .danger, .danger :global(svg) { color: var(--wisp-danger-text) !important; }
  .rule { height: 1px; background: var(--wisp-border); margin: 4px 6px; }
  .head { display: flex; align-items: center; gap: 6px; padding: 2px 4px 4px; font-size: 12px; font-weight: 600; color: var(--wisp-text-secondary); }
  /* An item too since A11Y-13, but it keeps its small square look. */
  .head .back { width: 26px; height: 26px; padding: 0; border-radius: 8px; display: grid; place-items: center; }
  .back:hover { background: var(--wisp-surface-sunken); }
  .note, .ask { font-size: 13px; color: var(--wisp-text-secondary); padding: 6px 10px 8px; line-height: 1.45; }
  .ask { color: var(--wisp-text); }
  .choices { display: flex; gap: 6px; justify-content: flex-end; padding: 2px 4px 4px; }
  .choices button {
    height: 30px;
    padding: 0 14px;
    border-radius: var(--wisp-radius-pill);
    font-size: 13px;
    font-weight: 600;
  }
  .cancel { background: var(--wisp-surface-sunken); }
  .confirm { background: var(--danger); color: #fff; }
</style>
