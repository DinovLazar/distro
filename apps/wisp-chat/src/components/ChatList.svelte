<script lang="ts">
  // All chats (Phase 3.02, D-3.02-1): every saved chat, however it was
  // started (Super, this app, or Hermes's own doors), newest first, with a
  // search. Since Phase 3.03 it is extended-view's left panel (D-3.03-1),
  // which the taskbar widget's "Show all chats" opens.
  // Old chats (Phase 4.02): each chat has a menu (the "…" button or a right
  // click) to rename, pin, move to a project (D-4.02-2) or delete it; pinned
  // chats stay on top, and a chat in a project shows the project's name.
  // With `only`, the list is one project's chats (its page in the panel).
  import { onMount, tick, untrack } from "svelte";
  import { asEngineError, chatsById, deleteChat, listChats, pinChat, renameChat, type ChatSummary } from "../lib/engine";
  import { shellStates, type DotState } from "../lib/link";
  import { chatName, chatPreview, sourceLabel, whenLabel } from "../lib/chats";
  import { moveChat, projectOf, type Project } from "../lib/projects";
  import ChatMenu from "./ChatMenu.svelte";
  import Icon from "./Icon.svelte";

  let {
    onOpen,
    active = null,
    stamp = 0,
    autofocus = false,
    projects = [],
    only = null,
    onChanged = () => {},
    onDeleted = () => {},
    onError = () => {},
  }: {
    onOpen: (id: string) => void;
    /** The chat open next to the list, highlighted. */
    active?: string | null;
    /** Changes when this window starts, names or finishes a chat: reload. */
    stamp?: number;
    autofocus?: boolean;
    projects?: Project[];
    /** Just these chats: a project's page. */
    only?: string[] | null;
    /** A chat was renamed, pinned or moved: projects and titles may differ. */
    onChanged?: () => void;
    onDeleted?: (id: string) => void;
    onError?: (message: string) => void;
  } = $props();

  const PAGE = 100;

  let chats = $state<ChatSummary[]>([]);
  let more = $state(false);
  let loading = $state(true);
  let error = $state("");
  let query = $state("");
  let dots = $state(new Map<string, DotState>());
  let search: HTMLInputElement;
  let menu = $state<{ chat: ChatSummary; at: { x: number; y: number } } | null>(null);
  let renaming = $state<string | null>(null);
  let draft = $state("");

  async function load(reset = false) {
    loading = true;
    try {
      if (only) {
        chats = only.length ? await chatsById(only) : [];
        more = false;
      } else {
        const page = await listChats(reset ? 0 : chats.length, PAGE);
        chats = reset ? page.chats : [...chats, ...page.chats.filter((c) => !chats.some((o) => o.id === c.id))];
        more = page.more;
      }
      error = "";
    } catch (e) {
      error = asEngineError(e).message;
    } finally {
      loading = false;
    }
  }

  const found = $derived.by(() => {
    const q = query.trim().toLowerCase();
    if (!q) return chats;
    return chats.filter((c) => `${c.title ?? ""}\n${c.preview}`.toLowerCase().includes(q));
  });

  // Pinned on top, then Today, Yesterday, Previous 7 days, then by month.
  const groups = $derived.by(() => {
    const out: { label: string; chats: ChatSummary[] }[] = [];
    const pinned = found.filter((c) => c.pinned);
    if (pinned.length) out.push({ label: "Pinned", chats: pinned });
    const now = new Date();
    const today = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
    const day = 86_400_000;
    for (const c of found) {
      if (c.pinned) continue;
      const t = c.last_active * 1000;
      const label =
        t >= today
          ? "Today"
          : t >= today - day
            ? "Yesterday"
            : t >= today - 7 * day
              ? "Previous 7 days"
              : new Date(t).toLocaleDateString(undefined, {
                  month: "long",
                  year: new Date(t).getFullYear() === now.getFullYear() ? undefined : "numeric",
                });
      const last = out[out.length - 1];
      if (last?.label === label) last.chats.push(c);
      else out.push({ label, chats: [c] });
    }
    return out;
  });

  $effect(() => {
    stamp;
    only?.join();
    untrack(() => load(true));
  });

  onMount(() => {
    if (autofocus) search?.focus();
    // Live dots next to chats Will is on (D-2.03-1 colours).
    const poll = async () => (dots = await shellStates());
    poll();
    const id = setInterval(poll, 2000);
    // Chats move up as they change: refresh when the window comes back.
    const onFocus = () => load(true);
    window.addEventListener("focus", onFocus);
    return () => {
      clearInterval(id);
      window.removeEventListener("focus", onFocus);
    };
  });

  function onKey(e: KeyboardEvent) {
    if (e.key === "Enter" && found.length) onOpen(found[0].id);
    if (e.key === "Escape" && query) {
      e.stopPropagation();
      query = "";
    }
  }

  function openMenu(chat: ChatSummary, e: MouseEvent, fromButton: boolean) {
    e.preventDefault();
    if (fromButton) {
      const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
      menu = { chat, at: { x: r.right - 224, y: r.bottom + 4 } };
    } else {
      menu = { chat, at: { x: e.clientX, y: e.clientY } };
    }
  }

  async function startRename(chat: ChatSummary) {
    menu = null;
    renaming = chat.id;
    draft = chatName(chat);
    await tick();
    const input = document.querySelector<HTMLInputElement>(".rename");
    input?.focus();
    input?.select();
  }

  async function finishRename(chat: ChatSummary, save: boolean) {
    if (renaming !== chat.id) return;
    renaming = null;
    const title = draft.replace(/\s+/g, " ").trim();
    if (!save || !title || title === chatName(chat)) return;
    const before = chat.title;
    chat.title = title;
    try {
      await renameChat(chat.id, title);
      onChanged();
    } catch (e) {
      chat.title = before;
      onError(`Couldn’t rename the chat. ${asEngineError(e).message}`);
    }
  }

  async function togglePin(chat: ChatSummary) {
    menu = null;
    chat.pinned = !chat.pinned;
    try {
      await pinChat(chat.id, chat.pinned);
    } catch (e) {
      chat.pinned = !chat.pinned;
      onError(`Couldn’t pin the chat. ${asEngineError(e).message}`);
    }
  }

  async function move(chat: ChatSummary, project: string | null) {
    menu = null;
    try {
      await moveChat(chat.id, project);
      onChanged();
    } catch (e) {
      onError(String(e));
    }
  }

  async function remove(chat: ChatSummary) {
    menu = null;
    try {
      await deleteChat(chat.id);
      chats = chats.filter((c) => c.id !== chat.id);
      onDeleted(chat.id);
      onChanged();
    } catch (e) {
      onError(`Couldn’t delete the chat. ${asEngineError(e).message}`);
    }
  }
</script>

<div class="list">
  <div class="top">
    <label class="search">
      <Icon name="search" size={14} />
      <input
        bind:this={search}
        bind:value={query}
        onkeydown={onKey}
        placeholder={only ? "Search this project" : "Search chats"}
        spellcheck="false"
      />
    </label>
  </div>

  {#if error && chats.length === 0}
    <p class="note">Couldn’t load your chats. {error}</p>
  {:else if !loading && chats.length === 0}
    <p class="note">
      {only ? "No chats here yet. Start one with New chat above." : "No chats yet. Tap Super and ask Will something, or start one here."}
    </p>
  {:else if query && found.length === 0 && !more}
    <p class="note">No chats match “{query}”.</p>
  {/if}

  {#each groups as group (group.label)}
    <section>
      <h3>{group.label}</h3>
      {#each group.chats as chat (chat.id)}
        {@const name = chatName(chat)}
        {@const preview = chatPreview(chat)}
        {@const source = sourceLabel(chat.source)}
        {@const project = only ? null : projectOf(projects, chat.id)}
        {@const dot = dots.get(chat.id)}
        <div
          class="row"
          class:active={chat.id === active}
          class:menu-open={menu?.chat.id === chat.id}
          role="listitem"
          oncontextmenu={(e) => openMenu(chat, e, false)}
        >
          <span class="dot-slot">
            {#if dot && dot !== "seen" && dot !== "failed"}
              <span class="dot {dot}" title={dot === "working" ? "Will is working" : dot === "ready" ? "Answer ready" : "Will needs you"}></span>
            {/if}
          </span>
          {#if renaming === chat.id}
            <!-- svelte-ignore a11y_autofocus -->
            <input
              class="rename"
              bind:value={draft}
              aria-label="Chat name"
              maxlength="120"
              spellcheck="false"
              onkeydown={(e) => {
                if (e.key === "Enter") finishRename(chat, true);
                if (e.key === "Escape") {
                  e.stopPropagation();
                  finishRename(chat, false);
                }
              }}
              onblur={() => finishRename(chat, true)}
            />
          {:else}
            <button
              class="open"
              aria-current={chat.id === active ? "page" : undefined}
              title={preview && preview !== name ? `${name}\n${preview}` : name}
              onclick={() => onOpen(chat.id)}
            >
              <span class="name">{name}</span>
              <span class="sub">
                {#if chat.pinned && group.label !== "Pinned"}<span class="pin"><Icon name="pin" size={11} /></span>{/if}
                {#if project}<span class="tag project" title="In the project {project.name}"><Icon name="folder" size={10} />{project.name}</span>{/if}
                {#if source}<span class="tag">{source}</span>{/if}
                <span class="when">{whenLabel(chat.last_active)}</span>
              </span>
            </button>
            <button class="more" title="Chat options" aria-label="Options for {name}" aria-haspopup="menu" onclick={(e) => openMenu(chat, e, true)}>
              <Icon name="more" size={14} />
            </button>
          {/if}
        </div>
      {/each}
    </section>
  {/each}

  {#if more}
    <button class="more-chats" disabled={loading} onclick={() => load()}>
      {query ? "Search older chats" : "Show older chats"}
    </button>
  {/if}
</div>

{#if menu}
  {@const chat = menu.chat}
  <ChatMenu
    {chat}
    at={menu.at}
    {projects}
    inProject={projectOf(projects, chat.id)}
    onRename={() => startRename(chat)}
    onPin={() => togglePin(chat)}
    onMove={(p) => move(chat, p)}
    onDelete={() => remove(chat)}
    onClose={() => (menu = null)}
  />
{/if}

<style>
  /* Sized for extended-view's 280 px left panel. */
  .list { display: flex; flex-direction: column; gap: 2px; padding: 0 10px 20px; }
  .top {
    position: sticky;
    top: 0;
    z-index: 2;
    padding: 0 2px 10px;
    background: var(--wisp-canvas);
  }
  .search {
    height: 36px;
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 0 12px;
    border-radius: var(--wisp-radius-pill);
    background: var(--wisp-surface-sunken);
    color: var(--t3);
  }
  .search:focus-within { box-shadow: 0 0 0 2px var(--wisp-accent); }
  .search input {
    flex: 1;
    min-width: 0;
    border: 0;
    outline: 0;
    background: none;
    font: inherit;
    font-size: 13.5px;
    color: var(--wisp-text);
  }
  .search input::placeholder { color: var(--t3); }
  section { display: flex; flex-direction: column; }
  h3 {
    font-size: 11.5px;
    font-weight: 600;
    letter-spacing: 0.02em;
    color: var(--t3);
    padding: 12px 10px 4px 26px;
  }
  .row {
    position: relative;
    display: grid;
    grid-template-columns: 16px 1fr;
    align-items: center;
    padding: 0 0 0 10px;
    min-height: 48px;
    border-radius: var(--wisp-radius-control);
  }
  .row:hover, .row.menu-open { background: var(--wisp-surface-sunken); }
  .row.active { background: #E9E8E3; }
  .open {
    display: flex;
    flex-direction: column;
    min-width: 0;
    padding: 7px 34px 7px 0;
    text-align: left;
    border-radius: inherit;
  }
  .open:focus-visible { outline-offset: -2px; }
  .name { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; font-size: 13.5px; font-weight: 500; line-height: 1.4; }
  .row.active .name { font-weight: 600; }
  .sub { display: flex; align-items: center; gap: 6px; min-width: 0; }
  .when { font-size: 12px; color: var(--t3); font-variant-numeric: tabular-nums; white-space: nowrap; }
  .pin { display: grid; place-items: center; color: var(--t3); }
  .tag {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    min-width: 0;
    max-width: 130px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    font-size: 11px;
    font-weight: 600;
    color: var(--wisp-text-secondary);
    background: var(--wisp-surface-sunken);
    border-radius: var(--wisp-radius-pill);
    padding: 0 7px;
  }
  .tag :global(svg) { flex: none; }
  .row:hover .tag, .row.active .tag, .row.menu-open .tag { background: #DEDDD7; }
  .more {
    position: absolute;
    right: 6px;
    top: 50%;
    transform: translateY(-50%);
    width: 26px;
    height: 26px;
    border-radius: 8px;
    display: grid;
    place-items: center;
    color: var(--wisp-text-secondary);
    opacity: 0;
  }
  .row:hover .more, .row.menu-open .more, .more:focus-visible { opacity: 1; }
  .more:hover, .row.menu-open .more { background: #DEDDD7; color: var(--wisp-text); }
  .rename {
    margin: 7px 6px 7px 0;
    height: 32px;
    min-width: 0;
    padding: 0 10px;
    border: 0;
    border-radius: 9px;
    outline: 2px solid var(--wisp-accent);
    background: var(--wisp-surface);
    font: inherit;
    font-size: 13.5px;
    font-weight: 500;
    color: var(--wisp-text);
  }
  .dot-slot { display: grid; place-items: center start; }
  .dot { width: 7px; height: 7px; border-radius: 50%; }
  .dot.working { background: var(--wisp-dot-white); box-shadow: 0 0 0 1.5px var(--wisp-dot-gray); }
  .dot.ready { background: var(--wisp-dot-green); }
  .dot.needs-you { background: var(--wisp-dot-yellow); animation: blink 1.2s ease-in-out infinite; }
  @keyframes blink { 50% { opacity: 0.25; } }
  .note { color: var(--wisp-text-secondary); font-size: 13px; text-align: center; padding: 32px 12px; }
  .more-chats {
    align-self: center;
    margin-top: 10px;
    height: 32px;
    padding: 0 14px;
    border-radius: var(--wisp-radius-pill);
    background: var(--wisp-surface-sunken);
    font-size: 12.5px;
    font-weight: 600;
    color: var(--wisp-text-secondary);
  }
  .more-chats:hover { color: var(--wisp-text); }
</style>
