<script lang="ts">
  // Settings (Phase 4.04): how Will thinks and what it may do. The page
  // holds Will's default model and effort and how careful Will is
  // (D-2.01-4); "AI providers" and "Apps and services" open as sub-pages.
  // "Web search" (Phase 2.06) opens as a sub-page too: free with no
  // sign-up (D-2.06-1), or a key for one search service.
  // Providers are every way D-2.01-1 allows: an API key for Claude,
  // OpenAI, Gemini or OpenRouter, Sign in with ChatGPT, a local model, and
  // Claude Pro or Max only through the official Claude Code program.
  import { onDestroy, onMount, tick } from "svelte";
  import { wispSlide } from "../lib/motion";
  import { openUrl } from "@tauri-apps/plugin-opener";
  import { asEngineError } from "../lib/engine";
  import {
    LEVELS,
    addLocalModel,
    addMcp,
    addMcpFromCatalog,
    autonomyLevel,
    chatgptSignIn,
    chatgptSignInStatus,
    chatgptSignOut,
    getDefaultModel,
    getProviders,
    getWebSearch,
    mcpCatalog,
    mcpServers,
    mcpSignIn,
    removeKey,
    removeLocalModel,
    removeMcp,
    removeSearchKey,
    saveKey,
    saveSearchKey,
    setAutonomyLevel,
    setDefaultEffort,
    setDefaultModel,
    setMcpEnabled,
    type CatalogMcp,
    type DefaultModel,
    type Level,
    type McpServer,
    type Providers,
    type WebSearch,
  } from "../lib/harness";
  import { EFFORTS, modelOptions, prettyModel, type ModelOptions } from "../lib/models";
  import Icon from "./Icon.svelte";
  import Switch from "./Switch.svelte";
  import { projectsFolder, setWillMakesProjects, willMakesProjects } from "../lib/projects";

  let { onSub }: { onSub: (title: string | null) => void } = $props();

  type Sub = null | "providers" | "apps" | "add-app" | "search";
  let sub = $state<Sub>(null);
  let problem = $state("");
  let note = $state<{ tone: string; text: string } | null>(null);

  // Main page
  let providers = $state<Providers | null>(null);
  let options = $state<ModelOptions | null>(null);
  let current = $state<DefaultModel | null>(null);
  let level = $state<Level | null>(null);
  // Projects (Phase 6.02): Will makes a project for new work on his own.
  let makesProjects = $state(true);
  let projectsBusy = $state(false);
  let projectsRoot = $state("~/Projects");
  let servers = $state<McpServer[] | null>(null);
  let search = $state<WebSearch | null>(null);
  let savingModel = $state(false);
  let expensive = $state<{ provider: string; model: string; message: string } | null>(null);

  // Providers sub-page
  let openKey = $state<string | null>(null);
  let keyValue = $state("");
  let busy = $state<string | null>(null);
  let signIn = $state<{ session_id: string; code: string; url: string } | null>(null);
  let localOpen = $state(false);
  let localAddress = $state("http://localhost:11434/v1");
  let localModel = $state("");
  let claudeOpen = $state(false);

  // Apps sub-pages
  let appBusy = $state<Record<string, boolean>>({});
  let query = $state("");
  let catalog = $state<CatalogMcp[] | null>(null);
  let needs = $state<Record<string, Record<string, string>>>({});
  let customName = $state("");
  let customAddress = $state("");
  let searchField = $state<HTMLInputElement>();
  let stopped = false;

  const connected = $derived.by(() => {
    if (!providers) return [] as string[];
    const out = providers.keys.filter((k) => k.set).map((k) => `${k.name} key`);
    if (providers.chatgpt.signed_in) out.push("ChatGPT");
    if (providers.claude_code.signed_in) out.push("Claude Code");
    for (const l of providers.local) out.push(l.name);
    return out;
  });
  const modelValue = $derived(current ? `${current.provider}\u0000${current.model}` : "");

  async function loadMain() {
    const [p, o, c, l, s, w] = await Promise.allSettled([getProviders(), modelOptions(), getDefaultModel(), autonomyLevel(), mcpServers(), getWebSearch()]);
    if (p.status === "fulfilled") providers = p.value;
    else problem = asEngineError(p.reason).message;
    if (o.status === "fulfilled") options = o.value;
    if (c.status === "fulfilled") current = c.value;
    if (l.status === "fulfilled") level = l.value;
    if (s.status === "fulfilled") servers = s.value;
    if (w.status === "fulfilled") search = w.value;
  }

  onMount(() => {
    willMakesProjects().then((on) => (makesProjects = on)).catch(() => {});
    projectsFolder().then((r) => (projectsRoot = r)).catch(() => {});
    loadMain();
  });

  async function flipProjects(on: boolean) {
    projectsBusy = true;
    try {
      await setWillMakesProjects(on);
      makesProjects = on;
    } catch (e) {
      problem = String(e);
    } finally {
      projectsBusy = false;
    }
  }
  onDestroy(() => (stopped = true));

  async function go(to: Sub, title: string) {
    sub = to;
    note = null;
    onSub(title);
    if (to === "add-app") {
      catalog = null;
      searchCatalog();
      await tick();
      searchField?.focus();
    }
  }

  /** Called by the panel's back arrow and Esc: true if handled here. */
  export function back(): boolean {
    if (sub === "add-app") {
      go("apps", "Apps and services");
      mcpServers().then((s) => (servers = s)).catch(() => {});
      return true;
    }
    if (sub) {
      sub = null;
      signIn = null;
      note = null;
      onSub(null);
      loadMain();
      return true;
    }
    return false;
  }

  // --- Model ---
  async function pickModel(value: string, sure = false) {
    const [provider, model] = value.split("\u0000");
    if (!provider || !model) return;
    savingModel = true;
    try {
      const warning = await setDefaultModel(provider, model, sure);
      if (warning) {
        expensive = { provider, model, message: warning };
      } else {
        expensive = null;
        current = { ...(current ?? { effort: "" }), provider, model };
      }
    } catch (e) {
      problem = asEngineError(e).message;
    } finally {
      savingModel = false;
    }
  }

  async function pickEffort(effort: string) {
    try {
      await setDefaultEffort(effort);
      if (current) current.effort = effort;
    } catch (e) {
      problem = asEngineError(e).message;
    }
  }

  async function pickLevel(l: Level) {
    const was = level;
    level = l;
    try {
      await setAutonomyLevel(l);
    } catch (e) {
      level = was;
      problem = asEngineError(e).message;
    }
  }

  // --- Providers ---
  async function reloadProviders() {
    providers = await getProviders();
    options = await modelOptions().catch(() => options);
  }

  async function saveTheKey(id: string) {
    busy = id;
    note = null;
    try {
      const warning = await saveKey(id, keyValue);
      keyValue = "";
      openKey = null;
      note = warning ? { tone: "warn", text: warning } : { tone: "good", text: "Saved. Will can use it now." };
      await reloadProviders();
    } catch (e) {
      note = { tone: "bad", text: asEngineError(e).message };
    } finally {
      busy = null;
    }
  }

  async function dropKey(id: string) {
    busy = id;
    try {
      await removeKey(id);
      await reloadProviders();
    } catch (e) {
      note = { tone: "bad", text: asEngineError(e).message };
    } finally {
      busy = null;
    }
  }

  // --- Web search ---
  async function saveTheSearchKey(id: string) {
    busy = id;
    note = null;
    try {
      await saveSearchKey(id, keyValue);
      keyValue = "";
      openKey = null;
      search = await getWebSearch();
      note = { tone: "good", text: `Saved. Will searches with ${search.using} now.` };
    } catch (e) {
      note = { tone: "bad", text: asEngineError(e).message };
    } finally {
      busy = null;
    }
  }

  async function dropSearchKey(id: string) {
    busy = id;
    note = null;
    try {
      await removeSearchKey(id);
      search = await getWebSearch();
    } catch (e) {
      note = { tone: "bad", text: asEngineError(e).message };
    } finally {
      busy = null;
    }
  }

  async function startChatGpt() {
    busy = "chatgpt";
    note = null;
    try {
      signIn = await chatgptSignIn();
      openUrl(signIn.url).catch(() => {});
      while (signIn && !stopped) {
        const [status, why] = await chatgptSignInStatus(signIn.session_id);
        if (status === "pending") continue;
        signIn = null;
        if (status === "approved" || status === "success" || status === "done") {
          note = { tone: "good", text: "Signed in with ChatGPT." };
          await reloadProviders();
        } else {
          note = { tone: "bad", text: why ?? "The sign-in didn’t finish. Try again." };
        }
      }
    } catch (e) {
      signIn = null;
      note = { tone: "bad", text: asEngineError(e).message };
    } finally {
      busy = null;
    }
  }

  async function stopChatGpt() {
    busy = "chatgpt";
    try {
      await chatgptSignOut();
      await reloadProviders();
    } catch (e) {
      note = { tone: "bad", text: asEngineError(e).message };
    } finally {
      busy = null;
    }
  }

  async function addLocal() {
    busy = "local";
    note = null;
    try {
      await addLocalModel(localAddress, localModel);
      localOpen = false;
      localModel = "";
      note = { tone: "good", text: "Added. Pick it as Will’s model on the Settings page." };
      await reloadProviders();
    } catch (e) {
      note = { tone: "bad", text: asEngineError(e).message };
    } finally {
      busy = null;
    }
  }

  async function dropLocal(id: string) {
    busy = id;
    try {
      await removeLocalModel(id);
      await reloadProviders();
    } catch (e) {
      note = { tone: "bad", text: asEngineError(e).message };
    } finally {
      busy = null;
    }
  }

  // --- Apps and services (MCP) ---
  async function flipServer(s: McpServer, on: boolean) {
    appBusy[s.name] = true;
    try {
      await setMcpEnabled(s.name, on);
      s.enabled = on;
    } catch (e) {
      note = { tone: "bad", text: asEngineError(e).message };
    } finally {
      appBusy[s.name] = false;
    }
  }

  async function dropServer(s: McpServer) {
    appBusy[s.name] = true;
    try {
      await removeMcp(s.name);
      servers = await mcpServers();
    } catch (e) {
      note = { tone: "bad", text: asEngineError(e).message };
    } finally {
      appBusy[s.name] = false;
    }
  }

  async function signInServer(name: string) {
    appBusy[name] = true;
    try {
      await openUrl(await mcpSignIn(name));
      note = { tone: "", text: `Finish signing in to ${name} in your browser. New chats can use it after that.` };
    } catch (e) {
      note = { tone: "bad", text: asEngineError(e).message };
    } finally {
      appBusy[name] = false;
    }
  }

  async function searchCatalog() {
    try {
      catalog = await mcpCatalog(query);
    } catch (e) {
      note = { tone: "bad", text: asEngineError(e).message };
      catalog = [];
    }
  }

  async function addFromCatalog(c: CatalogMcp) {
    appBusy[c.name] = true;
    note = null;
    try {
      await addMcpFromCatalog(c.name, needs[c.name] ?? {});
      c.installed = true;
      if (c.oauth) await signInServer(c.name);
      else note = { tone: "good", text: `Added ${c.name}. New chats can use it.` };
    } catch (e) {
      note = { tone: "bad", text: asEngineError(e).message };
    } finally {
      appBusy[c.name] = false;
    }
  }

  async function addCustom() {
    appBusy["custom"] = true;
    note = null;
    try {
      await addMcp(customName, customAddress);
      note = { tone: "good", text: `Added ${customName}. New chats can use it.` };
      customName = customAddress = "";
    } catch (e) {
      note = { tone: "bad", text: asEngineError(e).message };
    } finally {
      appBusy["custom"] = false;
    }
  }
</script>

{#if sub === "search"}
  <div class="hp">
    <p class="hp-intro">Will searches the web and reads pages for free, with no sign-up, through the free plans of Exa, Parallel, Firecrawl and Keenable. For steadier searching, add a key for one of these services.</p>
    {#if note}<p class="hp-note {note.tone}">{note.text}</p>{/if}
    <div class="hp-row prov using">
      <span class="hp-row-text">
        <span class="hp-sub">Will searches with</span>
        <span class="hp-name">{search?.using ?? "…"}</span>
      </span>
    </div>

    <h3 class="hp-section">Search services</h3>
    <div class="hp-list">
      {#each search?.keys ?? [] as k (k.id)}
        <div class="hp-row prov" class:open={openKey === k.id}>
          <span class="hp-row-text">
            <span class="hp-name">{k.name}</span>
            <span class="hp-sub">{k.set ? `Key saved${k.preview ? ` · ${k.preview}` : ""}` : "No key"}</span>
          </span>
          {#if k.set}
            <button class="hp-icon-btn" title="Remove key" aria-label="Remove {k.name} key" disabled={busy === k.id} onclick={() => dropSearchKey(k.id)}>
              <Icon name="trash" size={13} />
            </button>
          {/if}
          <button class="hp-btn small" onclick={() => { openKey = openKey === k.id ? null : k.id; keyValue = ""; }}>{k.set ? "Change" : "Add"}</button>
        </div>
        {#if openKey === k.id}
          <form
            class="hp-card"
            transition:wispSlide
            onsubmit={(e) => {
              e.preventDefault();
              saveTheSearchKey(k.id);
            }}
          >
            <input class="hp-input" type="password" bind:value={keyValue} placeholder="Paste your {k.name} API key" autocomplete="off" spellcheck="false" />
            <div class="hp-actions">
              <button type="button" class="hp-link get" onclick={() => openUrl(k.url)}>Get a key</button>
              <button type="submit" class="hp-btn small blue" disabled={busy === k.id || !keyValue.trim()}>{busy === k.id ? "Saving…" : "Save"}</button>
            </div>
          </form>
        {/if}
      {/each}
    </div>
    <p class="hp-sub pad">With more than one key, Will uses the first in this list. Remove every key to go back to free searching.</p>
  </div>
{:else if sub === "providers"}
  <div class="hp">
    <p class="hp-intro">How Will reaches an AI model. Add one or more; then pick Will’s model on the Settings page.</p>
    {#if note}<p class="hp-note {note.tone}">{note.text}</p>{/if}

    <h3 class="hp-section">Sign in</h3>
    <div class="hp-list">
      <div class="hp-row prov">
        <span class="hp-row-text">
          <span class="hp-name">ChatGPT</span>
          <span class="hp-sub">{providers?.chatgpt.signed_in ? `Signed in${providers.chatgpt.who ? ` as ${providers.chatgpt.who}` : ""}` : "Use your ChatGPT Plus or Pro plan"}</span>
        </span>
        {#if providers?.chatgpt.signed_in}
          <button class="hp-btn small" disabled={busy === "chatgpt"} onclick={stopChatGpt}>Sign out</button>
        {:else if !signIn}
          <button class="hp-btn small blue" disabled={busy === "chatgpt"} onclick={startChatGpt}>Sign in</button>
        {/if}
      </div>
      {#if signIn}
        <div class="hp-card code-card" transition:wispSlide>
          <span class="hp-sub">On OpenAI’s page, type this code:</span>
          <span class="code">{signIn.code}</span>
          <div class="hp-actions">
            <button class="hp-btn small" onclick={() => (signIn = null)}>Cancel</button>
            <button class="hp-btn small blue" onclick={() => openUrl(signIn!.url)}>Open the page</button>
          </div>
          <div class="hp-loading"><span class="hp-spin"></span>Waiting for you to sign in…</div>
        </div>
      {/if}
      <div class="hp-row prov">
        <span class="hp-row-text">
          <span class="hp-name">Claude Pro or Max</span>
          <span class="hp-sub">{providers?.claude_code.signed_in ? "Connected through Claude Code" : "Only through the official Claude Code program"}</span>
        </span>
        {#if !providers?.claude_code.signed_in}
          <button class="hp-btn small" onclick={() => (claudeOpen = !claudeOpen)}>How</button>
        {/if}
      </div>
      {#if claudeOpen && !providers?.claude_code.signed_in}
        <div class="hp-note" transition:wispSlide>
          Install Claude Code, then run <code>claude setup-token</code> in a terminal and sign in there. Wisp never asks for your Claude password. Anthropic counts this as extra usage on your plan.
          <div class="hp-actions start" style="margin-top: 8px">
            <button class="hp-btn small" onclick={() => openUrl("https://docs.claude.com/en/docs/claude-code")}>Get Claude Code</button>
            <button class="hp-btn small" onclick={reloadProviders}>Check again</button>
          </div>
        </div>
      {/if}
    </div>

    <h3 class="hp-section">API keys</h3>
    <div class="hp-list">
      {#each providers?.keys ?? [] as k (k.id)}
        <div class="hp-row prov" class:open={openKey === k.id}>
          <span class="hp-row-text">
            <span class="hp-name">{k.name}</span>
            <span class="hp-sub">{k.set ? `Key saved${k.preview ? ` · ${k.preview}` : ""}` : "No key"}</span>
          </span>
          {#if k.set}
            <button class="hp-icon-btn" title="Remove key" aria-label="Remove {k.name} key" disabled={busy === k.id} onclick={() => dropKey(k.id)}>
              <Icon name="trash" size={13} />
            </button>
          {/if}
          <button class="hp-btn small" onclick={() => { openKey = openKey === k.id ? null : k.id; keyValue = ""; }}>{k.set ? "Change" : "Add"}</button>
        </div>
        {#if openKey === k.id}
          <form
            class="hp-card"
            transition:wispSlide
            onsubmit={(e) => {
              e.preventDefault();
              saveTheKey(k.id);
            }}
          >
            <input class="hp-input" type="password" bind:value={keyValue} placeholder="Paste your {k.name} API key" autocomplete="off" spellcheck="false" />
            <div class="hp-actions">
              <button type="button" class="hp-link get" onclick={() => openUrl(k.url)}>Get a key</button>
              <button type="submit" class="hp-btn small blue" disabled={busy === k.id || !keyValue.trim()}>{busy === k.id ? "Checking…" : "Save"}</button>
            </div>
          </form>
        {/if}
      {/each}
    </div>

    <h3 class="hp-section">On this computer</h3>
    <div class="hp-list">
      {#each providers?.local ?? [] as l (l.id)}
        <div class="hp-row prov">
          <span class="hp-row-text">
            <span class="hp-name">{l.name}{l.in_use ? "" : ""}</span>
            <span class="hp-sub mono">{l.model} · {l.address}</span>
          </span>
          <button class="hp-icon-btn" title="Remove" aria-label="Remove {l.name}" disabled={busy === l.id} onclick={() => dropLocal(l.id)}>
            <Icon name="trash" size={13} />
          </button>
        </div>
      {/each}
      {#if localOpen}
        <form
          class="hp-card"
          transition:wispSlide
          onsubmit={(e) => {
            e.preventDefault();
            addLocal();
          }}
        >
          <label class="hp-field">
            <span class="hp-label">Address</span>
            <input class="hp-input" bind:value={localAddress} spellcheck="false" />
            <span class="hp-sub">Ollama: http://localhost:11434/v1 · LM Studio: http://localhost:1234/v1</span>
          </label>
          <label class="hp-field">
            <span class="hp-label">Model</span>
            <input class="hp-input" bind:value={localModel} placeholder="llama3.2" spellcheck="false" />
          </label>
          <div class="hp-actions">
            <button type="button" class="hp-btn small" onclick={() => (localOpen = false)}>Cancel</button>
            <button type="submit" class="hp-btn small blue" disabled={busy === "local"}>{busy === "local" ? "Adding…" : "Add"}</button>
          </div>
        </form>
      {:else}
        <button class="hp-link" onclick={() => (localOpen = true)}><Icon name="plus" size={13} /><span>Add a local model</span></button>
      {/if}
    </div>
  </div>
{:else if sub === "apps"}
  <div class="hp">
    <p class="hp-intro">Apps and services Will can use through MCP, like your calendar, GitHub or Notion.</p>
    <button class="hp-primary" onclick={() => go("add-app", "Add an app")}><Icon name="plus" size={15} /><span>Add an app</span></button>
    {#if note}<p class="hp-note {note.tone}">{note.text}</p>{/if}
    {#if servers === null}
      <div class="hp-loading"><span class="hp-spin"></span></div>
    {:else if servers.length === 0}
      <p class="hp-empty">None yet.</p>
    {:else}
      <div class="hp-list">
        {#each servers as s (s.name)}
          <div class="hp-row" class:dim={!s.enabled}>
            <span class="hp-row-text">
              <span class="hp-name">{s.name}</span>
              <span class="hp-sub mono">{s.reach}</span>
              <span class="row-actions">
                {#if s.oauth}<button class="hp-link small" disabled={appBusy[s.name]} onclick={() => signInServer(s.name)}>Sign in</button>{/if}
                {#if !s.from_plugin}<button class="hp-link small danger" disabled={appBusy[s.name]} onclick={() => dropServer(s)}>Remove</button>{/if}
              </span>
            </span>
            <span class="hp-switch"><Switch on={s.enabled} busy={appBusy[s.name]} label="Use {s.name}" onChange={(on) => flipServer(s, on)} /></span>
          </div>
        {/each}
      </div>
    {/if}
  </div>
{:else if sub === "add-app"}
  <div class="hp">
    <form
      class="hp-search"
      onsubmit={(e) => {
        e.preventDefault();
        searchCatalog();
      }}
    >
      <Icon name="search" size={14} />
      <input bind:this={searchField} bind:value={query} oninput={searchCatalog} placeholder="Calendar, GitHub, Notion…" aria-label="Search apps" />
    </form>
    {#if note}<p class="hp-note {note.tone}">{note.text}</p>{/if}
    {#if catalog === null}
      <div class="hp-loading"><span class="hp-spin"></span>Loading the list…</div>
    {:else}
      <div class="hp-list">
        {#each catalog.slice(0, 40) as c (c.name)}
          <div class="hp-row hit">
            <span class="hp-row-text">
              <span class="hp-name">{c.name}</span>
              <span class="hp-desc">{c.description}</span>
              {#if c.oauth}<span class="hp-sub">Signs in through your browser</span>{/if}
              {#if c.needs.length && !c.installed}
                {#each c.needs as key (key)}
                  <input
                    class="hp-input need"
                    type="password"
                    placeholder={key}
                    autocomplete="off"
                    oninput={(e) => (needs[c.name] = { ...(needs[c.name] ?? {}), [key]: (e.target as HTMLInputElement).value })}
                  />
                {/each}
              {/if}
            </span>
            {#if c.installed}
              <span class="added"><Icon name="check" size={13} />Added</span>
            {:else if appBusy[c.name]}
              <span class="hp-spin"></span>
            {:else}
              <button class="hp-btn small" onclick={() => addFromCatalog(c)}>Add</button>
            {/if}
          </div>
        {/each}
        {#if catalog.length === 0}<p class="hp-empty">Not in the list. Add it by its address below.</p>{/if}
      </div>
    {/if}
    <h3 class="hp-section">Not in the list?</h3>
    <form
      class="hp-card"
      onsubmit={(e) => {
        e.preventDefault();
        addCustom();
      }}
    >
      <input class="hp-input" bind:value={customName} placeholder="Name, like my-notes" spellcheck="false" />
      <input class="hp-input" bind:value={customAddress} placeholder="https://… or the command that starts it" spellcheck="false" />
      <p class="hp-sub">Only add servers you trust: Will can do whatever the server allows.</p>
      <div class="hp-actions">
        <button type="submit" class="hp-btn small blue" disabled={appBusy["custom"] || !customName.trim() || !customAddress.trim()}>Add</button>
      </div>
    </form>
  </div>
{:else}
  <div class="hp">
    {#if problem}<p class="hp-note bad">{problem}</p>{/if}
    {#if providers === null && !problem}
      <div class="hp-loading"><span class="hp-spin"></span>Starting Will’s settings…</div>
    {:else}
      <h3 class="hp-section first">Will’s brain</h3>
      <button class="hp-row click nav" onclick={() => go("providers", "AI providers")}>
        <span class="hp-row-text">
          <span class="hp-name">AI providers</span>
          <span class="hp-sub">{connected.length ? connected.join(", ") : "None yet: add one so Will can think"}</span>
        </span>
        <span class="go"><Icon name="next" size={12} /></span>
      </button>

      <label class="hp-field pad">
        <span class="hp-label">Model for new chats</span>
        <select class="hp-input" value={modelValue} disabled={savingModel || !options?.providers.length} onchange={(e) => pickModel((e.target as HTMLSelectElement).value)}>
          {#if current && !options?.providers.some((p) => p.slug === current!.provider && p.models.some((m) => m.id === current!.model))}
            <option value={modelValue}>{current.model ? prettyModel(current.model) : "Not chosen yet"}</option>
          {/if}
          {#each options?.providers ?? [] as p (p.slug)}
            <optgroup label={p.name}>
              {#each p.models as m (m.id)}
                <option value={`${p.slug}\u0000${m.id}`}>{prettyModel(m.id)}</option>
              {/each}
            </optgroup>
          {/each}
        </select>
      </label>
      {#if expensive}
        <div class="hp-note warn" transition:wispSlide>
          {expensive.message}
          <div class="hp-actions" style="margin-top: 8px">
            <button class="hp-btn small" onclick={() => (expensive = null)}>Keep the old one</button>
            <button class="hp-btn small" onclick={() => pickModel(`${expensive!.provider}\u0000${expensive!.model}`, true)}>Use it anyway</button>
          </div>
        </div>
      {/if}
      <div class="hp-field pad">
        <span class="hp-label">How long Will thinks</span>
        <div class="seg" role="radiogroup" aria-label="Effort">
          {#each EFFORTS as e (e.label)}
            <button role="radio" aria-checked={(current?.effort ?? "") === (e.value ?? "")} class:on={(current?.effort ?? "") === (e.value ?? "")} onclick={() => pickEffort(e.value ?? "")}>{e.label}</button>
          {/each}
        </div>
      </div>

      <h3 class="hp-section">How careful Will is</h3>
      <div class="levels" role="radiogroup" aria-label="How careful Will is">
        {#each LEVELS as l (l.id)}
          <button role="radio" aria-checked={level === l.id} class="level" class:on={level === l.id} onclick={() => pickLevel(l.id)}>
            <span class="radio" aria-hidden="true"></span>
            <span class="hp-row-text">
              <span class="hp-name">{l.name}{l.id === "balanced" ? " (default)" : ""}</span>
              <span class="hp-sub">{l.about}</span>
            </span>
          </button>
        {/each}
      </div>
      <p class="hp-sub pad">On every level Will asks before deleting files, admin changes, money and passwords.</p>

      <h3 class="hp-section">Projects</h3>
      <div class="hp-row">
        <span class="hp-row-text">
          <span class="hp-name">Will makes a project for new work</span>
          <span class="hp-sub">
            {#if makesProjects}
              When a chat turns into something with files of its own, like a website, Will gives it a folder in {projectsRoot} and moves the chat into it.
            {:else}
              Will only makes a project when you ask. Otherwise he works where you tell him.
            {/if}
          </span>
        </span>
        <span class="hp-switch"><Switch on={makesProjects} busy={projectsBusy} label="Will makes a project for new work" onChange={flipProjects} /></span>
      </div>

      <h3 class="hp-section">What Will can use</h3>
      <button class="hp-row click nav" onclick={() => go("apps", "Apps and services")}>
        <span class="hp-row-text">
          <span class="hp-name">Apps and services</span>
          <span class="hp-sub">{servers?.length ? `${servers.filter((s) => s.enabled).length} on, through MCP` : "Connect apps through MCP"}</span>
        </span>
        <span class="go"><Icon name="next" size={12} /></span>
      </button>
      <button class="hp-row click nav" onclick={() => go("search", "Web search")}>
        <span class="hp-row-text">
          <span class="hp-name">Web search</span>
          <span class="hp-sub">{search ? (search.using === "Free, no sign-up" ? "Free, no sign-up" : `With ${search.using}`) : "Free, no sign-up"}</span>
        </span>
        <span class="go"><Icon name="next" size={12} /></span>
      </button>
    {/if}
  </div>
{/if}

<style>
  .first { padding-top: 0; }
  .using { padding: 2px 4px 0; }
  .using .hp-row-text { gap: 2px; }
  .nav { align-items: center; }
  .go { color: var(--t3); display: grid; place-items: center; }
  .pad { padding: 0 4px; }
  .prov { align-items: center; }
  .prov .hp-btn { flex: none; }
  .mono { font-family: var(--wisp-font-mono, "JetBrains Mono", monospace); font-size: 11px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  select.hp-input { appearance: none; cursor: pointer; padding-right: 26px; background-image: linear-gradient(45deg, transparent 50%, #8A8B91 50%), linear-gradient(135deg, #8A8B91 50%, transparent 50%); background-position: calc(100% - 14px) 50%, calc(100% - 9px) 50%; background-size: 5px 5px; background-repeat: no-repeat; }
  .seg {
    display: grid;
    grid-template-columns: repeat(5, 1fr);
    padding: 3px;
    border-radius: var(--wisp-radius-control);
    background: var(--wisp-surface-sunken);
  }
  .seg button { height: 26px; border-radius: 8px; font-size: 11.5px; font-weight: 600; color: var(--wisp-text-secondary); }
  .seg button.on { background: var(--wisp-surface); color: var(--wisp-text); box-shadow: 0 1px 3px rgba(17, 18, 20, 0.08); }
  .levels { display: flex; flex-direction: column; gap: 6px; }
  .level {
    display: flex;
    gap: 10px;
    align-items: flex-start;
    text-align: left;
    padding: 9px 10px;
    border-radius: var(--wisp-radius-control);
    box-shadow: 0 0 0 1px var(--wisp-border);
  }
  .level:hover { background: #FBFBFA; }
  .level.on { box-shadow: 0 0 0 2px var(--wisp-accent); background: rgba(79, 107, 255, 0.04); }
  .level .hp-name { font-size: 13px; }
  .radio { width: 14px; height: 14px; margin-top: 2px; flex: none; border-radius: 50%; box-shadow: inset 0 0 0 1.5px #B9BAC0; }
  .level.on .radio { box-shadow: inset 0 0 0 4px var(--wisp-accent); }
  .code-card { align-items: center; text-align: center; }
  .code { font-family: var(--wisp-font-mono, "JetBrains Mono", monospace); font-size: 22px; font-weight: 600; letter-spacing: 0.12em; }
  .code-card .hp-actions { align-self: stretch; justify-content: center; }
  .get { margin-right: auto; }
  .start { justify-content: flex-start; }
  code { font-family: var(--wisp-font-mono, "JetBrains Mono", monospace); font-size: 11.5px; }
  .row-actions { display: flex; gap: 2px; margin: 2px 0 0 -8px; }
  .hp-link.small { font-size: 12px; }
  .hp-link.danger { color: var(--danger); }
  .hp-row.dim .hp-name { opacity: 0.55; }
  .hit { align-items: flex-start; }
  .hit .hp-row-text { gap: 3px; }
  .need { margin-top: 4px; font-size: 12px; padding: 6px 8px; }
  .added { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; font-weight: 600; color: #1E7A4C; padding-top: 3px; white-space: nowrap; }
</style>
