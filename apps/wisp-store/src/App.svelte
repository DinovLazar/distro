<script lang="ts">
  // The Wisp Store window (Phase 5.02): a sidebar on the left with search
  // and the sections (D-5.02-1), the page on the right.
  import { listen } from "@tauri-apps/api/event";
  import { getCurrentWindow } from "@tauri-apps/api/window";
  import { onMount, tick } from "svelte";
  import { fade } from "svelte/transition";
  import { api, CATEGORIES, errorText, type Card, type Opened, type Platform } from "./lib/api";
  import { dismiss, say, toast } from "./lib/jobs.svelte";
  import { MOTION, pop, wispFly } from "./lib/motion";
  import AddonPage from "./components/AddonPage.svelte";
  import AddonsPage from "./components/AddonsPage.svelte";
  import AppPage from "./components/AppPage.svelte";
  import AppsPage from "./components/AppsPage.svelte";
  import CategoryPage from "./components/CategoryPage.svelte";
  import HomePage from "./components/HomePage.svelte";
  import Icon from "./components/Icon.svelte";
  import InstalledPage from "./components/InstalledPage.svelte";
  import LinkPage from "./components/LinkPage.svelte";
  import SearchPage from "./components/SearchPage.svelte";
  import SkillPage from "./components/SkillPage.svelte";
  import SkillsPage from "./components/SkillsPage.svelte";
  import UpdatesPage from "./components/UpdatesPage.svelte";

  type View =
    | { page: "home" | "apps" | "skills" | "addons" | "installed" | "updates" }
    | { page: "category"; id: string }
    | { page: "search"; q: string }
    | { page: "item"; card: Card }
    | { page: "link"; opened: Extract<Opened, { kind: "elsewhere" }> };

  const SECTIONS = [
    { page: "home", name: "Home", icon: "home" },
    { page: "apps", name: "Apps", icon: "apps" },
    { page: "skills", name: "Skills", icon: "skills" },
    { page: "addons", name: "Add-ons", icon: "addons" },
    { page: "installed", name: "Installed", icon: "installed" },
    { page: "updates", name: "Updates", icon: "updates" },
  ] as const;

  const win = getCurrentWindow();
  let platform = $state<Platform | null>(null);
  let stack: View[] = $state([{ page: "home" }]);
  let query = $state("");
  let searchBox: HTMLInputElement | undefined = $state();
  let scroller: HTMLElement | undefined = $state();
  let mainEl: HTMLElement | undefined = $state();
  let scrolled = $state(false);
  let maximized = $state(false);
  let updateCount = $state(0);
  let nav = $state(0); // bumps on every move, to replay the page's entrance

  const view = $derived(stack[stack.length - 1]);
  const section = $derived(stack[0].page);

  onMount(() => {
    api.platform().then((p) => (platform = p));
    // Updates take a while to check: count them once the window is up.
    setTimeout(() => api.updates().then((u) => (updateCount = u.items.filter((i) => !i.automatic).length)).catch(() => {}), 1500);
    win.isMaximized().then((m) => (maximized = m)).catch(() => {});
    const un = win.onResized(() => win.isMaximized().then((m) => (maximized = m)).catch(() => {}));
    // Store links and install files (Phase 5.03): the ones the store was
    // started with, then any clicked while it is open.
    api.startupLinks().then((links) => links.forEach(openLink)).catch(() => {});
    const unLinks = listen<string[]>("open-links", (e) => e.payload.forEach(openLink));
    return () => {
      un.then((f) => f());
      unLinks.then((f) => f());
    };
  });

  async function openLink(link: string) {
    try {
      const o = await api.openLink(link);
      query = "";
      if (o.kind === "app") go({ page: "item", card: o.card });
      else go({ page: "link", opened: o });
    } catch (e) {
      say(errorText(e), true);
    }
  }

  function go(v: View, replace = false) {
    stack = replace ? [...stack.slice(0, -1), v] : [...stack, v];
    moved();
    scroller?.scrollTo({ top: 0 });
  }
  function goSection(page: View["page"]) {
    query = "";
    stack = [{ page } as View];
    moved();
    scroller?.scrollTo({ top: 0 });
  }
  function back() {
    if (stack.length > 1) {
      const leaving = stack[stack.length - 1];
      stack = stack.slice(0, -1);
      if (leaving.page === "search") query = "";
      moved();
    }
  }

  /**
   * A new page: replay its entrance and put focus on its heading, so
   * keyboard and screen-reader users start on the new page instead of at
   * the top of the window (A11Y-14). Not while you type a search: the
   * results change under the search box. An item page's heading can come
   * a moment later, once its details are in.
   */
  function moved() {
    nav += 1;
    if (document.activeElement === searchBox) return;
    const n = nav;
    const from = document.activeElement;
    tick().then(() => {
      const land = () => {
        if (n !== nav) return true; // moved on again
        const now = document.activeElement;
        if (now && now !== document.body && now !== from) return true; // you went somewhere yourself
        const h = mainEl?.querySelector<HTMLElement>("h1");
        if (!h) return false;
        h.tabIndex = -1;
        h.focus({ preventScroll: true });
        return true;
      };
      if (land() || !scroller) return;
      const watch = new MutationObserver(() => land() && watch.disconnect());
      watch.observe(scroller, { childList: true, subtree: true });
      setTimeout(() => watch.disconnect(), 5000);
    });
  }
  function open(card: Card) {
    go({ page: "item", card });
  }

  let timer: ReturnType<typeof setTimeout> | undefined;
  function search(now = false) {
    clearTimeout(timer);
    const q = query.trim();
    const apply = () => {
      if (!q) {
        if (view.page === "search") back();
        return;
      }
      if (view.page === "search") go({ page: "search", q }, true);
      else go({ page: "search", q });
    };
    if (now) apply();
    else timer = setTimeout(apply, 350);
  }
  function searchFor(q: string) {
    query = q;
    search(true);
  }

  function onkey(e: KeyboardEvent) {
    if ((e.ctrlKey && e.key === "f") || (e.key === "/" && document.activeElement?.tagName !== "INPUT")) {
      e.preventDefault();
      searchBox?.focus();
      searchBox?.select();
    } else if ((e.key === "Escape" && document.activeElement !== searchBox) || (e.altKey && e.key === "ArrowLeft")) {
      back();
    } else if (e.key === "Escape" && document.activeElement === searchBox && query) {
      query = "";
      search(true);
    }
  }

  const title = $derived.by(() => {
    switch (view.page) {
      case "home": return "Home";
      case "apps": return "Apps";
      case "category": return CATEGORIES.find((c) => c.id === view.id)?.name ?? "Apps";
      case "skills": return "Skills";
      case "addons": return "Add-ons";
      case "installed": return "Installed";
      case "updates": return "Updates";
      case "search": return `Results for “${view.q}”`;
      case "item": return "";
      case "link": return "";
    }
  });
</script>

<svelte:window onkeydown={onkey} />

<div class="window" class:maximized>
  <aside>
    <div class="brand" data-tauri-drag-region>
      <svg class="mark" viewBox="0 0 64 64" aria-hidden="true"><path d="M14 18 30 32 14 46" fill="none" style="stroke: var(--wisp-ink)" stroke-width="7" stroke-linecap="round" stroke-linejoin="round" /><circle cx="45" cy="42" r="6.5" fill="#4F6BFF" /></svg>
      <span data-tauri-drag-region>Wisp Store</span>
    </div>
    <label class="search">
      <Icon name="search" size={15} />
      <input
        bind:this={searchBox}
        bind:value={query}
        oninput={() => search()}
        onkeydown={(e) => e.key === "Enter" && search(true)}
        placeholder="Search the store"
        aria-label="Search"
        spellcheck="false"
      />
      {#if query}
        <button class="clear" aria-label="Clear the search" onclick={() => { query = ""; search(true); searchBox?.focus(); }}><Icon name="close" size={10} /></button>
      {/if}
    </label>
    <nav>
      {#each SECTIONS as s (s.page)}
        <button class="item" class:on={section === s.page && view.page !== "search"} aria-current={section === s.page ? "page" : undefined} onclick={() => goSection(s.page)}>
          <Icon name={s.icon} size={17} />
          <span>{s.name}</span>
          {#if s.page === "updates" && updateCount}<span class="badge">{updateCount}</span>{/if}
        </button>
        {#if s.page === "addons"}<div class="gap"></div>{/if}
      {/each}
    </nav>
    {#if platform}
      <p class="where" title={platform.wisp ? "Send to agent gives the job to Will" : "Send to agent copies a prompt for any AI chat"}>
        {platform.wisp ? "Wisp" : platform.distro}{platform.wisp ? " · Will is here" : ""}
      </p>
    {/if}
  </aside>

  <main bind:this={mainEl}>
    <!-- Double-clicking the bare title bar maximises, as on any GNOME window;
         a pointer gesture, so the Maximise button is the keyboard way. The
         header is no toolbar, so it gets no made-up role (A11Y-21). -->
    <!-- svelte-ignore a11y_no_static_element_interactions -->
    <header data-tauri-drag-region class:scrolled ondblclick={(e) => e.target === e.currentTarget && win.toggleMaximize()}>
      {#if stack.length > 1}
        <button class="ib" title="Back (Esc)" aria-label="Back" onclick={back}><Icon name="back" /></button>
      {:else}
        <span class="spacer"></span>
      {/if}
      <!-- An item page has its own h1 (DetailHeader): no empty one here (A11Y-21). -->
      {#if title}
        <h1 class="title" data-tauri-drag-region>{title}</h1>
      {:else}
        <span class="title" data-tauri-drag-region></span>
      {/if}
      <div class="wc">
        <button class="ib" title="Minimise" aria-label="Minimise" onclick={() => win.minimize()}><Icon name="minimize" size={14} /></button>
        <button class="ib" title={maximized ? "Restore" : "Maximise"} aria-label={maximized ? "Restore" : "Maximise"} onclick={() => win.toggleMaximize()}><Icon name="maximize" size={12} /></button>
        <button class="ib close" title="Close" aria-label="Close" onclick={() => win.close()}><Icon name="close" size={11} /></button>
      </div>
    </header>
    <div class="scroll" bind:this={scroller} onscroll={() => (scrolled = (scroller?.scrollTop ?? 0) > 4)}>
      {#if platform}
        {#key nav}
          <div class="page" in:wispFly={{ y: 8, duration: MOTION.base }}>
            {#if view.page === "home"}
              <HomePage {platform} onopen={open} oncategory={(id) => go({ page: "category", id })} />
            {:else if view.page === "apps"}
              <AppsPage oncategory={(id) => go({ page: "category", id })} />
            {:else if view.page === "category"}
              <CategoryPage category={view.id} {platform} onopen={open} />
            {:else if view.page === "skills"}
              <SkillsPage {platform} onopen={open} onsearch={searchFor} />
            {:else if view.page === "addons"}
              <AddonsPage {platform} onopen={open} />
            {:else if view.page === "installed"}
              <InstalledPage {platform} onopen={open} />
            {:else if view.page === "updates"}
              <UpdatesPage onopen={open} oncount={(n) => (updateCount = n)} />
            {:else if view.page === "search"}
              <SearchPage query={view.q} {platform} onopen={open} />
            {:else if view.page === "item"}
              {#if view.card.kind === "app"}
                <AppPage card={view.card} {platform} />
              {:else if view.card.kind === "skill"}
                <SkillPage card={view.card} {platform} />
              {:else}
                <AddonPage card={view.card} {platform} />
              {/if}
            {:else if view.page === "link"}
              <LinkPage opened={view.opened} />
            {/if}
          </div>
        {/key}
      {/if}
    </div>
    <!-- One region that stays in the page; only its words change, so every
         message is read, the same words twice too (A11Y-15). The toast
         below is what you see; its words are here for screen readers. -->
    <p class="sr-only" role="status">{#key toast.id}<span>{toast.text}</span>{/key}</p>
    {#if toast.text}
      {#key toast.id}
        <div class="toast" class:error={toast.error} in:pop out:fade={{ duration: 120 }}>
          <span aria-hidden="true">{toast.text}</span>
          {#if toast.error}
            <button class="x" aria-label="Dismiss" title="Dismiss" onclick={dismiss}><Icon name="close" size={10} /></button>
          {/if}
        </div>
      {/key}
    {/if}
  </main>
</div>

<style>
  .window {
    position: relative;
    height: 100%;
    display: flex;
    background: var(--wisp-surface);
    border-radius: var(--wisp-radius-window);
    overflow: hidden;
  }
  .window::after {
    content: "";
    position: absolute;
    inset: 0;
    border-radius: inherit;
    box-shadow: inset 0 0 0 1px rgba(var(--wisp-shadow-rgb), 0.08);
    pointer-events: none;
    z-index: 8;
  }
  .window.maximized { border-radius: 0; }
  .window.maximized::after { content: none; }

  aside {
    width: 236px;
    flex: none;
    background: var(--wisp-canvas);
    border-right: 1px solid var(--wisp-border);
    display: flex;
    flex-direction: column;
    padding: 0 12px 14px;
  }
  .brand { height: 52px; display: flex; align-items: center; gap: 8px; padding: 0 6px; font-weight: 700; font-size: 15px; user-select: none; }
  .mark { width: 22px; height: 22px; }
  .search {
    display: flex;
    align-items: center;
    gap: 8px;
    height: 38px;
    padding: 0 10px 0 12px;
    border-radius: var(--wisp-radius-field);
    background: var(--wisp-surface-sunken);
    /* A visible 3:1 edge at rest (D-7.02-9); focus swaps it for the ring. */
    box-shadow: inset 0 0 0 1px var(--wisp-control-edge);
    color: var(--wisp-text-secondary);
    margin-bottom: 14px;
    transition: box-shadow 0.14s ease-out, background-color 0.14s ease-out;
  }
  /* The field's own ring, 5.8:1 on white: the input inside has none (A11Y-06). */
  .search:focus-within { background: var(--wisp-surface); box-shadow: 0 0 0 2px var(--wisp-focus-ring); }
  @media (prefers-contrast: more) { .search:focus-within { box-shadow: 0 0 0 3px var(--wisp-focus-ring); } }
  .search input { flex: 1; min-width: 0; border: 0; background: none; outline: none; font-size: 14px; color: var(--wisp-text); }
  .search input::placeholder { color: var(--t3); }
  .search input:focus-visible { outline: none; }
  .clear { width: 20px; height: 20px; border-radius: 50%; display: grid; place-items: center; background: var(--wisp-fill-active); color: var(--wisp-text-secondary); }
  nav { display: flex; flex-direction: column; gap: 2px; }
  .item {
    display: flex;
    align-items: center;
    gap: 11px;
    height: 38px;
    padding: 0 10px;
    border-radius: 11px;
    font-size: 14px;
    font-weight: 500;
    color: var(--wisp-text-secondary);
    text-align: left;
  }
  .item:hover { background: var(--wisp-surface-sunken); color: var(--wisp-text); }
  .item.on { background: var(--wisp-surface); color: var(--wisp-text); font-weight: 600; box-shadow: 0 1px 2px rgba(var(--wisp-shadow-rgb), 0.06), 0 2px 8px rgba(var(--wisp-shadow-rgb), 0.05); }
  .item.on :global(svg) { color: var(--wisp-accent); }
  .item span:first-of-type { flex: 1; }
  .badge { min-width: 20px; height: 20px; padding: 0 6px; border-radius: 999px; background: var(--wisp-accent-strong); color: var(--wisp-on-accent); font-size: 11.5px; font-weight: 700; display: grid; place-items: center; }
  .gap { height: 1px; background: var(--wisp-border); margin: 8px 10px; }
  .where { margin-top: auto; padding: 0 10px; font-size: 12px; color: var(--t3); }

  main { flex: 1; min-width: 0; display: flex; flex-direction: column; position: relative; }
  header {
    height: 52px;
    flex: none;
    display: grid;
    grid-template-columns: 40px 1fr auto;
    align-items: center;
    padding: 0 10px 0 16px;
    gap: 8px;
    border-bottom: 1px solid transparent;
    user-select: none;
    transition: border-color 0.18s ease-out, box-shadow 0.18s ease-out;
    z-index: 2;
  }
  header.scrolled { border-bottom-color: var(--wisp-border); box-shadow: 0 6px 16px -12px rgba(var(--wisp-shadow-rgb), 0.25); }
  .title { font-size: 15px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .wc { display: flex; gap: 2px; }
  .wc .ib { width: 28px; height: 28px; border-radius: 50%; }
  .wc .close { background: var(--wisp-surface-sunken); }
  .wc .close:hover { background: var(--hover); }
  .scroll { flex: 1; overflow-y: auto; padding: 6px 20px 28px; }
  .page { max-width: 1180px; margin: 0 auto; }
  .toast {
    position: absolute;
    left: 50%;
    bottom: 22px;
    transform: translateX(-50%);
    display: flex;
    align-items: center;
    gap: 12px;
    width: max-content;
    max-width: calc(100% - 40px);
    background: var(--wisp-primary-button);
    color: var(--wisp-on-primary);
    font-size: 14px;
    padding: 10px 18px;
    border-radius: 999px;
    box-shadow: var(--wisp-shadow-raised);
    z-index: 10;
  }
  /* An error stays until closed, and may be longer than one line. */
  .toast.error { padding-right: 8px; border-radius: 20px; }
  .toast .x { flex: none; width: 24px; height: 24px; border-radius: 50%; display: grid; place-items: center; background: color-mix(in srgb, var(--wisp-on-primary) 16%, transparent); color: var(--wisp-on-primary); }
  .toast .x:hover { background: color-mix(in srgb, var(--wisp-on-primary) 28%, transparent); }
  .toast .x:focus-visible { outline-color: var(--wisp-on-primary); }
</style>
