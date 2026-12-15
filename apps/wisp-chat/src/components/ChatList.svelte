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
  import { forgetChatName } from "../lib/chatlinks";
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
  let listEl: HTMLElement;
  const uid = $props.id();

  // The dots' states in words, as the taskbar says them (D-2.03-2): screen
  // readers hear them with the chat's name; seen chats have no dot.
  const DOT_WORDS: Record<DotState, string> = {
    working: "working",
    "needs-you": "waiting for your yes",
    ready: "answer ready",
    failed: "didn’t finish",
    seen: "",
  };
  // What a dot means when the pointer rests on it, for sighted mouse users.
  const DOT_TITLES: Record<DotState, string> = {
    working: "Will is working",
    "needs-you": "Will needs you",
    ready: "Answer ready",
    failed: "Didn’t finish",
    seen: "",
  };
  let menu = $state<{ chat: ChatSummary; at: { x: number; y: number } } | null>(null);
  let renaming = $state<string | null>(null);
  let draft = $state("");

  let generation = 0;
  async function load(reset = false) {
    const mine = reset ? ++generation : generation;
    loading = true;
    try {
      if (only) {
        chats = only.length ? await chatsById(only) : [];
        more = false;
      } else {
        const page = await listChats(reset ? 0 : chats.length, PAGE);
        if (mine !== generation) return;
        chats = reset ? page.chats : [...chats, ...page.chats.filter((c) => !chats.some((o) => o.id === c.id))];
        more = page.more;
      }
      error = "";
    } catch (e) {
      error = asEngineError(e).message;
    } finally {
      if (mine === generation) loading = false;
    }
  }

  // Fetch older pages while searching; never call an unloaded history "no matches".
  $effect(() => {
    if (query.trim() && more && !loading && !error) untrack(() => load());
  });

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

  // After the menu or a rename: focus goes back to the chat's own button,
  // or to the row now in its place, or to the search, instead of being
  // dropped on the page (A11Y-14).
  async function refocus(id: string, part: "more" | "open", fallback = -1) {
    await tick();
    if (!listEl) return;
    const rows = [...listEl.querySelectorAll<HTMLElement>(".row")];
    const row = rows.find((r) => r.dataset.chat === id);
    if (row) {
      row.querySelector<HTMLElement>(`.${part}`)?.focus();
      return;
    }
    const near = fallback >= 0 ? rows[Math.min(fallback, rows.length - 1)] : undefined;
    (near?.querySelector<HTMLElement>(".open") ?? search)?.focus();
  }

  function closeMenu() {
    const id = menu?.chat.id;
    menu = null;
    if (id) refocus(id, "more");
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

  function startRename(chat: ChatSummary) {
    menu = null;
    renaming = chat.id;
    draft = chatName(chat);
  }

  // The rename box takes focus with its text selected.
  function grab(input: HTMLInputElement) {
    input.focus();
    input.select();
  }

  // back: Enter or Escape ended it, so focus returns to the chat. A click
  // elsewhere (blur) leaves focus where the click put it.
  async function finishRename(chat: ChatSummary, save: boolean, back = false) {
    if (renaming !== chat.id) return;
    renaming = null;
    if (back) refocus(chat.id, "open");
    const title = draft.replace(/\s+/g, " ").trim();
    if (!save || !title || title === chatName(chat)) return;
    const before = chat.title;
    chat.title = title;
    try {
      await renameChat(chat.id, title);
      forgetChatName(chat.id);
      onChanged();
    } catch (e) {
      chat.title = before;
      onError(`Couldn’t rename the chat. ${asEngineError(e).message}`);
    }
  }

  async function togglePin(chat: ChatSummary) {
    menu = null;
    chat.pinned = !chat.pinned;
    refocus(chat.id, "more"); // the row may have moved to or from Pinned
    try {
      await pinChat(chat.id, chat.pinned);
    } catch (e) {
      chat.pinned = !chat.pinned;
      onError(`Couldn’t pin the chat. ${asEngineError(e).message}`);
    }
  }

  async function move(chat: ChatSummary, project: string | null) {
    menu = null;
    refocus(chat.id, "more");
    try {
      await moveChat(chat.id, project);
      onChanged();
    } catch (e) {
      onError(String(e));
    }
  }

  async function remove(chat: ChatSummary) {
    const at = groups.flatMap((g) => g.chats).findIndex((c) => c.id === chat.id);
    menu = null;
    try {
      await deleteChat(chat.id);
      forgetChatName(chat.id);
      chats = chats.filter((c) => c.id !== chat.id);
      refocus(chat.id, "open", at); // gone: the next chat takes focus
      onDeleted(chat.id);
      onChanged();
    } catch (e) {
      refocus(chat.id, "more");
      onError(`Couldn’t delete the chat. ${asEngineError(e).message}`);
    }
  }
</script>

<div class="list" bind:this={listEl}>
  <div class="top">
    <label class="search">
      <Icon name="search" size={14} />
      <input
        bind:this={search}
        bind:value={query}
        onkeydown={onKey}
        aria-label={only ? "Search this project" : "Search chats"}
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
    <p class="note">{loading || more ? "Searching older chats…" : `No chats match “${query}”.`}</p>
  {/if}

  {#each groups as group, g (group.label)}
    <section>
      <h3 id="{uid}-{g}">{group.label}</h3>
      <!-- A real list, so screen readers count the chats (CHF-30). -->
      <div class="rows" role="list" aria-labelledby="{uid}-{g}">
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
            data-chat={chat.id}
            oncontextmenu={(e) => openMenu(chat, e, false)}
          >
            <!-- The calm plain dots (D-2.04-2) in the taskbar's colours, red
                 for a chat that didn't finish until it is seen (D-2.03-2).
                 Their words are in the chat's button below; the title is
                 for the pointer only, so it isn't read twice. -->
            <span class="dot-slot" aria-hidden="true">
              {#if dot && dot !== "seen"}
                <span class="dot {dot}" title={DOT_TITLES[dot]}></span>
              {/if}
            </span>
            {#if renaming === chat.id}
              <input
                class="rename"
                bind:value={draft}
                use:grab
                aria-label="Chat name"
                maxlength="120"
                spellcheck="false"
                onkeydown={(e) => {
                  if (e.key === "Enter") finishRename(chat, true, true);
                  if (e.key === "Escape") {
                    e.stopPropagation();
                    finishRename(chat, false, true);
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
                {#if dot && DOT_WORDS[dot]}<span class="sr-only">, {DOT_WORDS[dot]}</span>{/if}
                <span class="sub">
                  {#if chat.pinned && group.label !== "Pinned"}<span class="pin"><Icon name="pin" size={11} /></span>{/if}
                  {#if project}<span class="tag project" title="In the project {project.name}"><Icon name="folder" size={10} />{project.name}</span>{/if}
                  {#if source}<span class="tag">{source}</span>{/if}
                  <span class="when">{whenLabel(chat.last_active)}</span>
                </span>
              </button>
              <button class="more" title="Chat options" aria-label="Options for {name}" aria-haspopup="menu"
                aria-expanded={menu?.chat.id === chat.id} onclick={(e) => openMenu(chat, e, true)}>
                <Icon name="more" size={14} />
              </button>
            {/if}
          </div>
        {/each}
      </div>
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
    onClose={closeMenu}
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
    /* A visible 3:1 edge at rest, like the harness fields (D-7.02-9). */
    box-shadow: inset 0 0 0 1px var(--wisp-control-edge);
    color: var(--t3);
  }
  .search:focus-within { box-shadow: 0 0 0 2px var(--wisp-focus-ring); }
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
  section, .rows { display: flex; flex-direction: column; }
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
  .row.active { background: var(--wisp-fill-hover); }
  /* The tertiary gray is just under 4.5:1 on the active row's darker fill. */
  .row.active .when { color: var(--wisp-text-secondary); }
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
  .row:hover .tag, .row.active .tag, .row.menu-open .tag { background: var(--wisp-fill-active); }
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
  .more:hover, .row.menu-open .more { background: var(--wisp-fill-active); color: var(--wisp-text); }
  .rename {
    margin: 7px 6px 7px 0;
    height: 32px;
    min-width: 0;
    padding: 0 10px;
    border: 0;
    border-radius: 9px;
    outline: 2px solid var(--wisp-focus-ring);
    background: var(--wisp-surface);
    font: inherit;
    font-size: 13.5px;
    font-weight: 500;
    color: var(--wisp-text);
  }
  .dot-slot { display: grid; place-items: center start; }
  /* Each dot gets a thin darker ring of its own colour, so it stands out
     from the light panel (3:1, D-7.02-9, A11Y-09, VIS-28). */
  .dot { width: 7px; height: 7px; border-radius: 50%; }
  .dot.working { background: var(--wisp-dot-white); box-shadow: 0 0 0 1px var(--wisp-control-edge); }
  /* On a tinted row the usual edge drops under 3:1 (2.7:1 on the open
     chat's row): the darker gray there (4.2:1 or more). */
  :is(.row:hover, .row.active, .row.menu-open) .dot.working { box-shadow: 0 0 0 1px var(--wisp-text-tertiary); }
  .dot.ready { background: var(--wisp-dot-green); box-shadow: 0 0 0 1px var(--wisp-success-text); }
  .dot.failed { background: var(--wisp-dot-red); box-shadow: 0 0 0 1px var(--wisp-danger-text); }
  /* Needs you blinks for about 5 s, then stays steady; never with Reduce
     animation on (D-2.03-2, A11Y-19). */
  .dot.needs-you {
    background: var(--wisp-dot-yellow);
    box-shadow: 0 0 0 1px var(--wisp-warning-text);
    animation: blink 1.2s ease-in-out 4;
  }
  @keyframes blink { 50% { opacity: 0.25; } }
  @media (prefers-reduced-motion: reduce) { .dot.needs-you { animation: none; } }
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
