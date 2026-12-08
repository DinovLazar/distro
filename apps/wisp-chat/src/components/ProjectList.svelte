<script lang="ts">
  // Projects, at the top of extended-view's left panel, above the chats
  // (Phase 4.01, D-4.01-3). Phase 4.02: a project is a folder with its
  // chats (D-4.02-1). "New project" asks for a name and makes its folder;
  // clicking a project opens its page inside the panel.
  // Phase 6.02: the folder is a new one in the projects folder (~/Projects)
  // unless you pick another, such as code you already have.
  import { tick } from "svelte";
  import { open } from "@tauri-apps/plugin-dialog";
  import { chatCount, createProject, projectsFolder, shortPath, type Project } from "../lib/projects";
  import Icon from "./Icon.svelte";

  let {
    projects,
    current = null,
    onOpen,
    onCreated,
    onError,
  }: {
    projects: Project[];
    /** The project of the chat on screen, highlighted. */
    current?: string | null;
    onOpen: (p: Project) => void;
    onCreated: (p: Project) => void;
    onError: (message: string) => void;
  } = $props();

  let naming = $state(false);
  let name = $state("");
  let busy = $state(false);
  let input = $state<HTMLInputElement>();
  let root = $state("~/Projects");
  let folder = $state<string | null>(null); // a folder the user picked
  let picking = false; // the folder dialog has the focus, so blur is not "done"
  let row = $state<HTMLDivElement>();

  async function startNew() {
    naming = true;
    name = "";
    folder = null;
    projectsFolder().then((r) => (root = r)).catch(() => {});
    await tick();
    input?.focus();
  }

  async function pickFolder() {
    picking = true;
    try {
      const picked = await open({ directory: true, multiple: false, title: "Pick the project’s folder" });
      if (typeof picked === "string") folder = picked;
    } catch (e) {
      onError(String(e));
    } finally {
      picking = false;
      await tick();
      input?.focus();
    }
  }

  async function create() {
    if (busy) return;
    if (!name.trim()) {
      naming = false;
      return;
    }
    busy = true;
    try {
      const p = await createProject(name, folder);
      naming = false;
      onCreated(p);
    } catch (e) {
      onError(String(e));
    } finally {
      busy = false;
    }
  }
</script>

<section aria-label="Projects">
  <h3>Projects</h3>
  {#if naming}
    <!-- Leaving the row is "done"; moving to "Other folder…" or its dialog is not. -->
    <div
      class="row naming"
      role="group"
      aria-label="New project"
      bind:this={row}
      onfocusout={(e) => {
        if (busy || picking || row?.contains(e.relatedTarget as Node | null)) return;
        name.trim() ? create() : (naming = false);
      }}
    >
      <span class="icon new"><Icon name="folder" size={14} /></span>
      <span class="text">
        <input
          bind:this={input}
          bind:value={name}
          placeholder="Name the project"
          aria-label="Project name"
          maxlength="80"
          spellcheck="false"
          disabled={busy}
          onkeydown={(e) => {
            if (e.key === "Enter") create();
            if (e.key === "Escape") {
              e.stopPropagation();
              naming = false;
            }
          }}
        />
        <span class="about where" class:picked={folder}>
          <span class="path" title={folder ?? undefined}>
            {folder ? shortPath(folder) : `Gets its own folder in ${root}`}
          </span>
          <button
            class="link"
            disabled={busy}
            onmousedown={(e) => e.preventDefault()}
            onclick={pickFolder}
          >{folder ? "Change" : "Other folder…"}</button>
          {#if folder}
            <button class="link" disabled={busy} onmousedown={(e) => e.preventDefault()}
              onclick={() => { folder = null; input?.focus(); }}>Use {root}</button>
          {/if}
        </span>
      </span>
    </div>
  {:else}
    <button class="row" onclick={startNew}>
      <span class="icon new"><Icon name="plus" size={14} /></span>
      <span class="text">
        <span class="name">New project</span>
        <span class="about">A folder with its own chats</span>
      </span>
    </button>
  {/if}
  {#each projects as p (p.id)}
    <button class="row" class:current={p.id === current} aria-current={p.id === current ? "page" : undefined}
      data-project={p.id} title={p.name} onclick={() => onOpen(p)}>
      <span class="icon"><Icon name="folder" size={14} /></span>
      <span class="text">
        <span class="name">{p.name}</span>
        <span class="about">{chatCount(p.chats.length)}</span>
      </span>
      <span class="go"><Icon name="next" size={12} /></span>
    </button>
  {/each}
</section>

<style>
  section { display: flex; flex-direction: column; padding: 0 10px 6px; }
  h3 {
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.01em;
    color: var(--wisp-text-secondary);
    padding: 4px 10px 6px;
  }
  .row {
    display: grid;
    grid-template-columns: 28px 1fr auto;
    align-items: center;
    gap: 10px;
    padding: 6px 10px;
    border-radius: var(--wisp-radius-control);
    text-align: left;
  }
  button.row:hover { background: var(--wisp-surface-sunken); }
  .row.current { background: var(--wisp-fill-hover); }
  /* The tertiary gray is just under 4.5:1 on the current row's darker fill. */
  .row.current .about { color: var(--wisp-text-secondary); }
  .icon {
    width: 28px;
    height: 28px;
    border-radius: 9px;
    display: grid;
    place-items: center;
    background: var(--wisp-surface);
    box-shadow: 0 0 0 1px var(--wisp-border);
    color: var(--accent-text);
  }
  .icon.new { background: none; box-shadow: none; border: 1px dashed var(--wisp-border-strong); color: var(--wisp-text-secondary); }
  .text { display: flex; flex-direction: column; min-width: 0; }
  .name { font-size: 13.5px; font-weight: 500; line-height: 1.4; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .about { font-size: 12px; line-height: 1.4; color: var(--t3); }
  .go { color: var(--t3); opacity: 0; display: grid; place-items: center; }
  button.row:hover .go, button.row:focus-visible .go { opacity: 1; }
  input {
    min-width: 0;
    height: 24px;
    padding: 0 8px;
    margin-left: -8px;
    border: 0;
    border-radius: 7px;
    outline: 2px solid var(--wisp-focus-ring);
    background: var(--wisp-surface);
    font: inherit;
    font-size: 13.5px;
    font-weight: 500;
    color: var(--wisp-text);
  }
  input::placeholder { color: var(--t3); font-weight: 400; }
  .naming .about { margin-top: 2px; }
  .where { display: flex; flex-wrap: wrap; column-gap: 8px; align-items: baseline; min-width: 0; }
  .where.picked .path { flex-basis: 100%; }
  .where .path { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .link {
    flex: none;
    font-size: 12px;
    color: var(--accent-text);
    padding: 0;
    background: none;
    border: 0;
  }
  .link:hover { text-decoration: underline; }
</style>
