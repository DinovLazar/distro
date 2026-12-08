<script lang="ts">
  // A project's page, inside extended-view's left panel (Phase 4.02), the
  // way a harness part opens inside the right one (D-4.01-1): back arrow
  // and Esc go back to all projects and chats. A project is a folder with
  // its chats (D-4.02-1): New chat starts one inside it, and chats move in
  // and out from their menus (D-4.02-2). Will reads the notes in every chat
  // of the project.
  import { onDestroy, onMount, tick, untrack } from "svelte";
  import { wispFly } from "../lib/motion";
  import { menu as menuKeys } from "../lib/a11y.svelte";
  import {
    chatCount,
    deleteProject,
    openProjectFolder,
    renameProject,
    setProjectNotes,
    shortPath,
    type Project,
  } from "../lib/projects";
  import ChatList from "./ChatList.svelte";
  import Icon from "./Icon.svelte";

  let {
    project,
    projects,
    active,
    stamp,
    onBack,
    onNewChat,
    onOpen,
    onChanged,
    onDeleted,
    onError,
  }: {
    project: Project;
    projects: Project[];
    active: string | null;
    stamp: number;
    onBack: () => void;
    onNewChat: () => void;
    onOpen: (id: string) => void;
    onChanged: () => void;
    onDeleted: (chat: string) => void;
    onError: (message: string) => void;
  } = $props();

  let notes = $state("");
  let saved = $state(""); // what the project on screen has saved
  let savedCue = $state(false); // "Saved" by the label, for a moment
  let renaming = $state(false);
  let name = $state("");
  let menu = $state<"closed" | "open" | "remove">("closed");
  let back = $state<HTMLButtonElement>();
  let nameInput = $state<HTMLInputElement>();
  let options = $state<HTMLButtonElement>();
  const uid = $props.id();

  // A different project (or the same one after a reload): fresh notes,
  // unless the user is typing in them. Notes not saved yet go to the
  // project they were written for first. Only a change to the project's
  // notes counts, never our own save on its way back: that would put the
  // old text in the box while the user types (CHF-09).
  let shown = "";
  let seen = ""; // the project's notes as last loaded
  $effect(() => {
    const id = project.id;
    const fresh = project.notes;
    untrack(() => {
      if (id !== shown) {
        if (shown) flush(shown);
        shown = id;
        seen = fresh;
        notes = saved = fresh;
      } else if (fresh !== seen) {
        seen = fresh;
        // Our save comes back with its trailing spaces and newlines
        // trimmed: keep the box as typed, or the newline just typed
        // would vanish under the caret (CHF-09).
        if (notes === saved && fresh !== saved.trimEnd()) notes = saved = fresh;
      }
    });
  });

  onMount(() => {
    back?.focus();
  });

  // Notes save a moment after the last key, and whenever the page is left:
  // Escape, Ctrl+B or closing the panel remove it without a blur (CHF-09).
  const SAVE_AFTER = 600;
  let saveTimer: ReturnType<typeof setTimeout> | undefined;
  let cueTimer: ReturnType<typeof setTimeout> | undefined;
  // One project's saves run one after another, so an older text never
  // lands after a newer one; a queued save a newer one has overtaken is
  // skipped, and the same text isn't saved twice (CHF-09).
  const pending = new Map<string, { text: string; run: Promise<void> }>();

  function typed() {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => flush(), SAVE_AFTER);
  }

  /** Save what isn't saved yet, now. */
  function flush(id = shown) {
    clearTimeout(saveTimer);
    if (id && notes !== saved) saveNotes(id, notes);
  }

  function saveNotes(id: string, text: string) {
    const before = pending.get(id);
    if (before?.text === text) return;
    const mine = { text, run: Promise.resolve() };
    mine.run = (before?.run ?? Promise.resolve()).then(async () => {
      if (pending.get(id) !== mine) return;
      try {
        await setProjectNotes(id, text);
        // Only the project still on screen shows it, and only once its
        // newest text is in; an earlier one just saves.
        if (id === shown && pending.get(id) === mine) {
          saved = text;
          savedCue = true;
          clearTimeout(cueTimer);
          cueTimer = setTimeout(() => (savedCue = false), 1500);
        }
        onChanged();
      } catch (e) {
        onError(String(e));
      } finally {
        if (pending.get(id) === mine) pending.delete(id);
      }
    });
    pending.set(id, mine);
  }

  onDestroy(() => {
    clearTimeout(cueTimer);
    flush();
  });

  async function startRename() {
    menu = "closed";
    renaming = true;
    name = project.name;
    await tick();
    nameInput?.focus();
    nameInput?.select();
  }

  // back: Enter or Escape ended it, so focus returns to the options
  // button it came from (A11Y-14); a click elsewhere keeps its focus.
  async function finishRename(save: boolean, back = false) {
    if (!renaming) return;
    renaming = false;
    if (back) tick().then(() => options?.focus());
    if (!save || !name.trim() || name.trim() === project.name) return;
    try {
      await renameProject(project.id, name);
      onChanged();
    } catch (e) {
      onError(String(e));
    }
  }

  async function openFolder() {
    menu = "closed";
    try {
      await openProjectFolder(project.id);
    } catch (e) {
      onError(String(e));
    }
  }

  async function remove() {
    menu = "closed";
    try {
      await deleteProject(project.id);
      onChanged();
      onBack();
    } catch (e) {
      onError(String(e));
    }
  }

  // Escape anywhere on the page goes back (the menu handles its own).
  function onKey(e: KeyboardEvent) {
    if (e.key !== "Escape") return;
    e.stopPropagation();
    if (menu !== "closed") menu = "closed";
    else {
      flush();
      onBack();
    }
  }

  // Escape in the menu: from "Remove?" back to the items, else close.
  function menuEscape() {
    menu = menu === "remove" ? "open" : "closed";
  }
</script>

<!-- Listens for Escape coming up from the page's own controls; the
     controls themselves are buttons and fields. -->
<!-- svelte-ignore a11y_no_static_element_interactions -->
<div class="page" onkeydown={onKey} in:wispFly={{ x: 18 }}>
  <div class="panel-head" data-tauri-drag-region>
    <button bind:this={back} class="icon-btn" title="Back" aria-label="Back to all chats" onclick={onBack}>
      <Icon name="back" size={15} />
    </button>
    {#if renaming}
      <input
        bind:this={nameInput}
        bind:value={name}
        class="name-input"
        aria-label="Project name"
        maxlength="80"
        spellcheck="false"
        onkeydown={(e) => {
          if (e.key === "Enter") finishRename(true, true);
          if (e.key === "Escape") {
            e.stopPropagation();
            finishRename(false, true);
          }
        }}
        onblur={() => finishRename(true)}
      />
    {:else}
      <h2 data-tauri-drag-region title={project.name}>{project.name}</h2>
    {/if}
    <button
      bind:this={options}
      class="icon-btn"
      class:on={menu !== "closed"}
      title="Project options"
      aria-label="Project options"
      aria-haspopup="menu"
      aria-expanded={menu !== "closed"}
      onclick={() => (menu = menu === "closed" ? "open" : "closed")}
    >
      <Icon name="more" size={15} />
    </button>
    {#if menu !== "closed"}
      <!-- A click outside closes the menu; keyboard users have Escape. The
           menu takes focus, moves with the arrow keys and gives focus back
           to its button (A11Y-13, CHF-14). "Remove?" is a question: an
           alert dialog that reads it. -->
      <div class="scrim" aria-hidden="true" onclick={() => (menu = "closed")}></div>
      <div
        class="menu"
        role={menu === "remove" ? "alertdialog" : "menu"}
        aria-label={menu === "remove" ? "Remove project" : "Project options"}
        aria-describedby={menu === "remove" ? `${uid}-ask` : undefined}
        use:menuKeys={{ onClose: menuEscape, returnTo: options, view: menu }}
      >
        {#if menu === "open"}
          <button role="menuitem" onclick={startRename}><Icon name="compose" size={14} /><span>Rename project</span></button>
          <button role="menuitem" onclick={openFolder}><Icon name="open" size={14} /><span>Open its folder</span></button>
          <div class="rule" role="separator"></div>
          <button role="menuitem" class="danger" onclick={() => (menu = "remove")}>
            <Icon name="trash" size={14} /><span>Remove project</span>
          </button>
        {:else}
          <p class="ask" id="{uid}-ask">Remove “{project.name}”? Its chats stay in your chat list, and its folder stays with everything in it.</p>
          <div class="choices">
            <button class="cancel" onclick={() => (menu = "open")}>Cancel</button>
            <button class="confirm" onclick={remove}>Remove</button>
          </div>
        {/if}
      </div>
    {/if}
  </div>

  <div class="panel-body">
    <div class="intro">
      <button class="new-chat" onclick={onNewChat}>
        <Icon name="compose" size={15} />
        <span>New chat in this project</span>
      </button>

      <button class="folder" title="Open {project.folder} in Files" onclick={openFolder}>
        <Icon name="folder" size={14} />
        <span class="path">{shortPath(project.folder)}</span>
        <span class="go"><Icon name="open" size={12} /></span>
      </button>

      <label class="notes">
        <span class="label">
          Notes for Will
          <span class="saved" class:on={savedCue} aria-hidden="true">Saved</span>
        </span>
        <textarea
          bind:value={notes}
          rows="3"
          placeholder="What Will should know in every chat here: goals, rules, who it’s for…"
          oninput={typed}
          onblur={() => flush()}
        ></textarea>
      </label>
    </div>

    <h3 class="section">Chats <span class="count">{chatCount(project.chats.length)}</span></h3>
    <ChatList
      {onOpen}
      {active}
      {stamp}
      {projects}
      only={project.chats}
      {onChanged}
      {onDeleted}
      {onError}
    />
  </div>
</div>

<style>
  .page { height: 100%; display: flex; flex-direction: column; }
  .panel-head {
    position: relative;
    height: 52px;
    flex: none;
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 0 10px;
    user-select: none;
  }
  h2 {
    flex: 1;
    min-width: 0;
    font-size: 14px;
    font-weight: 600;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .name-input {
    flex: 1;
    min-width: 0;
    height: 30px;
    padding: 0 8px;
    border: 0;
    border-radius: 8px;
    outline: 2px solid var(--wisp-focus-ring);
    background: var(--wisp-surface);
    font: inherit;
    font-size: 14px;
    font-weight: 600;
    color: var(--wisp-text);
  }
  .icon-btn {
    flex: none;
    width: 32px;
    height: 32px;
    border-radius: var(--wisp-radius-control);
    display: grid;
    place-items: center;
    color: var(--wisp-text-secondary);
  }
  .icon-btn:hover, .icon-btn.on { background: var(--wisp-surface-sunken); color: var(--wisp-text); }
  .scrim { position: fixed; inset: 0; z-index: 20; }
  .menu {
    position: absolute;
    right: 10px;
    top: 46px;
    z-index: 21;
    width: 232px;
    display: flex;
    flex-direction: column;
    padding: 6px;
    border-radius: 14px;
    background: var(--wisp-surface);
    box-shadow: var(--wisp-shadow-raised), 0 0 0 1px rgba(var(--wisp-shadow-rgb), 0.05);
  }
  .menu button[role="menuitem"] {
    display: flex;
    align-items: center;
    gap: 10px;
    height: 34px;
    padding: 0 10px;
    border-radius: 9px;
    font-size: 13.5px;
    text-align: left;
  }
  .menu button[role="menuitem"] :global(svg) { color: var(--wisp-text-secondary); }
  .menu button[role="menuitem"]:hover, .menu button[role="menuitem"]:focus-visible { background: var(--wisp-surface-sunken); }
  /* A clear 2 px ring inside the item (A11Y-06). */
  .menu button[role="menuitem"]:focus-visible { outline: none; box-shadow: inset 0 0 0 2px var(--wisp-focus-ring); }
  .danger, .danger :global(svg) { color: var(--wisp-danger-text) !important; }
  .rule { height: 1px; background: var(--wisp-border); margin: 4px 6px; }
  .ask { font-size: 13px; padding: 6px 10px 8px; line-height: 1.45; }
  .choices { display: flex; gap: 6px; justify-content: flex-end; padding: 2px 4px 4px; }
  .choices button { height: 30px; padding: 0 14px; border-radius: var(--wisp-radius-pill); font-size: 13px; font-weight: 600; }
  .cancel { background: var(--wisp-surface-sunken); }
  .confirm { background: var(--danger); color: #fff; }

  .panel-body { flex: 1; min-height: 0; overflow-y: auto; }
  .intro { display: flex; flex-direction: column; gap: 8px; padding: 0 12px 6px; }
  .new-chat {
    height: 36px;
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 0 12px;
    border-radius: var(--wisp-radius-control);
    background: var(--wisp-surface);
    box-shadow: 0 0 0 1px var(--wisp-border), 0 1px 2px rgba(var(--wisp-shadow-rgb), 0.04);
    font-size: 13.5px;
    font-weight: 600;
  }
  .new-chat :global(svg) { color: var(--wisp-text-secondary); }
  .new-chat:hover { background: var(--wisp-surface-hover); }
  .folder {
    display: flex;
    align-items: center;
    gap: 8px;
    height: 30px;
    padding: 0 10px;
    border-radius: var(--wisp-radius-control);
    color: var(--wisp-text-secondary);
    font-size: 12.5px;
    text-align: left;
  }
  .folder :global(svg) { flex: none; }
  .folder:hover { background: var(--wisp-surface-sunken); color: var(--wisp-text); }
  .path { flex: 1; min-width: 0; font-family: "JetBrains Mono Variable", var(--wisp-font-mono); font-size: 12px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .go { opacity: 0; display: grid; place-items: center; }
  .folder:hover .go { opacity: 1; }
  .notes { display: flex; flex-direction: column; gap: 4px; padding: 4px 0 0; }
  .label { display: flex; align-items: baseline; gap: 8px; font-size: 12px; font-weight: 600; color: var(--wisp-text-secondary); padding: 0 10px; }
  .saved { font-weight: 500; color: var(--t3); opacity: 0; transition: opacity 0.2s ease; }
  .saved.on { opacity: 1; }
  @media (prefers-reduced-motion: reduce) { .saved { transition: none; } }
  textarea {
    resize: vertical;
    min-height: 64px;
    max-height: 240px;
    padding: 8px 10px;
    border: 0;
    border-radius: var(--wisp-radius-control);
    background: var(--wisp-surface-sunken);
    box-shadow: inset 0 0 0 1px var(--wisp-control-edge); /* a 3:1 edge (D-7.02-9) */
    font: inherit;
    font-size: 13px;
    line-height: 1.45;
    color: var(--wisp-text);
  }
  textarea::placeholder { color: var(--t3); }
  textarea:focus { outline: 2px solid var(--wisp-focus-ring); background: var(--wisp-surface); }
  .section {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.01em;
    color: var(--wisp-text-secondary);
    padding: 12px 22px 6px 20px;
  }
  .count { font-weight: 500; color: var(--t3); }
</style>
