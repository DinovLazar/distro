<script lang="ts">
  // All chats (Phase 3.02, D-3.02-1): every saved chat, however it was
  // started (Super, this app, or Hermes's own doors), newest first, with a
  // search. Since Phase 3.03 it is extended-view's left panel (D-3.03-1),
  // which the taskbar widget's "Show all chats" opens.
  import { onMount, untrack } from "svelte";
  import { asEngineError, listChats, type ChatSummary } from "../lib/engine";
  import { shellStates, type DotState } from "../lib/link";
  import { chatName, chatPreview, sourceLabel, whenLabel } from "../lib/chats";
  import Icon from "./Icon.svelte";

  let {
    onOpen,
    active = null,
    stamp = 0,
    autofocus = false,
  }: {
    onOpen: (id: string) => void;
    /** The chat open next to the list, highlighted. */
    active?: string | null;
    /** Changes when this window starts, names or finishes a chat: reload. */
    stamp?: number;
    autofocus?: boolean;
  } = $props();

  const PAGE = 100;

  let chats = $state<ChatSummary[]>([]);
  let more = $state(false);
  let loading = $state(true);
  let error = $state("");
  let query = $state("");
  let dots = $state(new Map<string, DotState>());
  let search: HTMLInputElement;

  async function load(reset = false) {
    loading = true;
    try {
      const page = await listChats(reset ? 0 : chats.length, PAGE);
      chats = reset ? page.chats : [...chats, ...page.chats.filter((c) => !chats.some((o) => o.id === c.id))];
      more = page.more;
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

  // Today, Yesterday, Previous 7 days, then by month.
  const groups = $derived.by(() => {
    const out: { label: string; chats: ChatSummary[] }[] = [];
    const now = new Date();
    const today = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
    const day = 86_400_000;
    for (const c of found) {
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
    if (e.key === "Escape") query = "";
  }
</script>

<div class="list">
  <div class="top">
    <label class="search">
      <Icon name="search" size={14} />
      <input bind:this={search} bind:value={query} onkeydown={onKey} placeholder="Search chats" spellcheck="false" />
    </label>
  </div>

  {#if error && chats.length === 0}
    <p class="note">Couldn’t load your chats. {error}</p>
  {:else if !loading && chats.length === 0}
    <p class="note">No chats yet. Tap Super and ask Will something, or start one here.</p>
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
        {@const dot = dots.get(chat.id)}
        <button
          class="row"
          class:active={chat.id === active}
          aria-current={chat.id === active ? "page" : undefined}
          title={preview && preview !== name ? `${name}\n${preview}` : name}
          onclick={() => onOpen(chat.id)}
        >
          <span class="dot-slot">
            {#if dot && dot !== "seen" && dot !== "failed"}
              <span class="dot {dot}" title={dot === "working" ? "Will is working" : dot === "ready" ? "Answer ready" : "Will needs you"}></span>
            {/if}
          </span>
          <span class="text">
            <span class="name">{name}</span>
            <span class="sub">
              {#if source}<span class="source">{source}</span>{/if}
              <span class="when">{whenLabel(chat.last_active)}</span>
            </span>
          </span>
        </button>
      {/each}
    </section>
  {/each}

  {#if more}
    <button class="more" disabled={loading} onclick={() => load()}>
      {query ? "Search older chats" : "Show older chats"}
    </button>
  {/if}
</div>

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
    display: grid;
    grid-template-columns: 16px 1fr;
    align-items: center;
    padding: 7px 10px;
    border-radius: var(--wisp-radius-control);
    text-align: left;
  }
  .row:hover { background: var(--wisp-surface-sunken); }
  .row.active { background: #E9E8E3; }
  .text { display: flex; flex-direction: column; min-width: 0; }
  .name { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; font-size: 13.5px; font-weight: 500; line-height: 1.4; }
  .row.active .name { font-weight: 600; }
  .sub { display: flex; align-items: center; gap: 6px; min-width: 0; }
  .when { font-size: 12px; color: var(--t3); font-variant-numeric: tabular-nums; white-space: nowrap; }
  .source {
    font-size: 11px;
    font-weight: 600;
    color: var(--wisp-text-secondary);
    background: var(--wisp-surface-sunken);
    border-radius: var(--wisp-radius-pill);
    padding: 0 7px;
  }
  .row:hover .source, .row.active .source { background: #DEDDD7; }
  .dot-slot { display: grid; place-items: center start; }
  .dot { width: 7px; height: 7px; border-radius: 50%; }
  .dot.working { background: var(--wisp-dot-white); box-shadow: 0 0 0 1.5px var(--wisp-dot-gray); }
  .dot.ready { background: var(--wisp-dot-green); }
  .dot.needs-you { background: var(--wisp-dot-yellow); animation: blink 1.2s ease-in-out infinite; }
  @keyframes blink { 50% { opacity: 0.25; } }
  .note { color: var(--wisp-text-secondary); font-size: 13px; text-align: center; padding: 32px 12px; }
  .more {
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
  .more:hover { color: var(--wisp-text); }
</style>
