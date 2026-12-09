<script lang="ts">
  // Settings (Phase 4.04): how Will thinks and what it may do. The page
  // holds Will's default model and effort and how careful Will is
  // (D-2.01-4); "AI providers" and "Apps and services" open as sub-pages.
  // "Web search" (Phase 2.06) opens as a sub-page too: free with no
  // sign-up (D-2.06-1), or a key for one search service. A backup model
  // and helper settings sit under the model, and "Pictures" opens as a
  // sub-page: who makes pictures for Will, with which key and model
  // (D-4.04-9, `brain.rs`).
  // Providers are every way D-2.01-1 allows: an API key for Claude,
  // OpenAI, Gemini or OpenRouter, Sign in with ChatGPT and a local model.
  // Claude plans can't be used by other apps (Anthropic's rules, checked
  // 8 Dec 2026), so Claude is by API key only (D-7.06-5); a plan sign-in
  // saved by an older Wisp can only be removed here.
  import { onDestroy, onMount, tick } from "svelte";
  import { appearance, setTheme, type Appearance } from "../lib/theme.svelte";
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
    claudePlanRemove,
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
    getBrain,
    setBackupModel,
    setHelpers,
    getPictures,
    pictureModels,
    usePictureMaker,
    setPicturesOn,
    getWake,
    setWake,
    type Wake,
    HELPERS_AT_ONCE,
    HELPER_STEPS,
    type Brain,
    type Pictures,
    type PictureModels,
  } from "../lib/harness";
  import { EFFORTS, modelOptions, prettyModel, type ModelOptions } from "../lib/models";
  import Icon from "./Icon.svelte";
  import Switch from "./Switch.svelte";
  import { projectsFolder, setWillMakesProjects, willMakesProjects } from "../lib/projects";
  import UpdatesSection from "./UpdatesSection.svelte";
  import { openOnboarding, startTour } from "../lib/onboarding";

  let { onSub }: { onSub: (title: string | null) => void } = $props();

  type Sub = null | "providers" | "apps" | "add-app" | "search" | "pictures";
  let sub = $state<Sub>(null);
  let problem = $state("");
  // field: the form a problem is about, marked invalid and tied to the
  // note (A11Y-15). A new note replaces it, so it never points at an old one.
  let note = $state<{ tone: string; text: string; field?: string } | null>(null);
  const uid = $props.id();
  let modelSelect = $state<HTMLSelectElement>();

  // Main page
  let providers = $state<Providers | null>(null);
  let options = $state<ModelOptions | null>(null);
  let current = $state<DefaultModel | null>(null);
  let level = $state<Level | null>(null);
  // Projects (Phase 6.02): Will makes a project for new work on his own.
  let makesProjects = $state(true);
  let projectsBusy = $state(false);
  let projectsRoot = $state("~/Projects");
  // "Hey Will" (D-2.02-4).
  let wake = $state<Wake | null>(null);
  let wakeBusy = $state(false);
  let wakePhrase = $state("");
  let wakeNote = $state("");
  let servers = $state<McpServer[] | null>(null);
  let search = $state<WebSearch | null>(null);
  let savingModel = $state(false);
  // Backup model and helpers (D-4.04-9).
  let brain = $state<Brain | null>(null);
  let savingBrain = $state(false);
  // Pictures sub-page (D-4.04-9).
  let pictures = $state<Pictures | null>(null);
  let pickMaker = $state<string | null>(null);
  let makerModels = $state<PictureModels | null>(null);
  let pickModelId = $state("");
  let expensive = $state<{ provider: string; model: string; message: string } | null>(null);

  // Providers sub-page
  let openKey = $state<string | null>(null);
  let keyValue = $state("");
  let busy = $state<string | null>(null);
  let signIn = $state<{ session_id: string; code: string; url: string } | null>(null);
  let localOpen = $state(false);
  let localAddress = $state("http://localhost:11434/v1");
  let localModel = $state("");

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
    for (const l of providers.local) out.push(l.name);
    return out;
  });
  const modelValue = $derived(current ? `${current.provider}\u0000${current.model}` : "");

  async function loadMain() {
    const [p, o, c, l, s, w, b, pic] = await Promise.allSettled([getProviders(), modelOptions(), getDefaultModel(), autonomyLevel(), mcpServers(), getWebSearch(), getBrain(), getPictures()]);
    if (b.status === "fulfilled") brain = b.value;
    if (pic.status === "fulfilled") pictures = pic.value;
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
    getWake().then((w) => ((wake = w), (wakePhrase = w.phrase))).catch(() => {});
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

  async function changeWake(on: boolean, phrase: string | null = null) {
    wakeBusy = true;
    wakeNote = "";
    try {
      wake = await setWake(on, phrase);
      wakePhrase = wake.phrase;
      wakeNote = wake.note;
    } catch (e) {
      wakeNote = asEngineError(e).message;
    } finally {
      wakeBusy = false;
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

  // --- Backup model and helpers (D-4.04-9) ---
  const backupValue = $derived(brain?.backup ? `${brain.backup.provider}\u0000${brain.backup.model}` : "");
  const helperValue = $derived(brain?.helpers.model ? `${brain.helpers.provider}\u0000${brain.helpers.model}` : "");

  async function pickBackup(value: string) {
    const [provider, model] = value ? value.split("\u0000") : ["", ""];
    savingBrain = true;
    try {
      await setBackupModel(provider, model);
      brain = await getBrain();
    } catch (e) {
      problem = asEngineError(e).message;
    } finally {
      savingBrain = false;
    }
  }

  async function changeHelpers(change: Partial<Brain["helpers"]>) {
    if (!brain) return;
    const next = { ...brain.helpers, ...change };
    savingBrain = true;
    try {
      await setHelpers(next);
      brain = await getBrain();
    } catch (e) {
      problem = asEngineError(e).message;
    } finally {
      savingBrain = false;
    }
  }

  // --- Pictures (D-4.04-9) ---
  const activeMaker = $derived(pictures?.makers.find((m) => m.active) ?? null);

  async function openMaker(id: string) {
    note = null;
    keyValue = "";
    pickMaker = pickMaker === id ? null : id;
    makerModels = null;
    pickModelId = "";
    if (!pickMaker) return;
    try {
      makerModels = await pictureModels(id);
      const maker = pictures?.makers.find((m) => m.id === id);
      pickModelId = (maker?.active && pictures?.model) || makerModels.default || makerModels.models[0]?.id || "";
    } catch (e) {
      note = { tone: "bad", text: asEngineError(e).message };
    }
  }

  async function useMaker(id: string) {
    const maker = pictures?.makers.find((m) => m.id === id);
    if (!maker) return;
    if (maker.status === "needs_auth") {
      note = { tone: "bad", text: "Sign in with ChatGPT under AI providers first." };
      return;
    }
    if (maker.key && !maker.key_set && !keyValue.trim()) {
      note = { tone: "bad", text: "Paste the key first.", field: "picture-key" };
      return;
    }
    busy = id;
    note = null;
    try {
      await usePictureMaker(id, keyValue.trim() || null, pickModelId || null);
      keyValue = "";
      pictures = await getPictures();
      pickMaker = null;
      note = { tone: "good", text: `Will makes pictures with ${maker.name} now. Ask him for one in any chat.` };
    } catch (e) {
      note = { tone: "bad", text: asEngineError(e).message, field: "picture-key" };
    } finally {
      busy = null;
    }
  }

  async function flipPictures(on: boolean) {
    busy = "pictures";
    try {
      await setPicturesOn(on);
      pictures = await getPictures();
    } catch (e) {
      note = { tone: "bad", text: asEngineError(e).message };
    } finally {
      busy = null;
    }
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
    // "Use it anyway" goes away with its question: back to the list.
    if (sure) {
      await tick();
      modelSelect?.focus();
    }
  }

  // "Keep the old one": the list shows the old model again and gets the
  // focus back, instead of the page losing it (A11Y-14).
  async function keepModel() {
    expensive = null;
    await tick();
    if (modelSelect) {
      modelSelect.value = modelValue;
      modelSelect.focus();
    }
  }

  // Radio groups (Effort, How careful Will is): one tab stop, and the
  // arrow keys move and choose, like GNOME's own radio buttons (A11Y-13).
  // How careful Will is is a safety setting (D-2.01-4): there the arrows
  // only move, Space or Enter chooses, and they stop at the ends, so a
  // stray arrow can't put Will on Free.
  // Appearance (D-7.04-7): GNOME's Light and Dark by default, or one theme.
  const LOOKS: { id: Appearance["setting"]; name: string; about: string }[] = [
    { id: "follow", name: "Same as GNOME", about: "Wisp Paper in Light, Wisp Night in Dark (default)" },
    { id: "paper", name: "Wisp Paper", about: "Light" },
    { id: "night", name: "Wisp Night", about: "Dark" },
    { id: "forest", name: "Forest", about: "Light green" },
    { id: "dusk", name: "Dusk", about: "Dark plum" },
  ];

  async function pickLook(id: Appearance["setting"]) {
    try {
      await setTheme(id);
    } catch (e) {
      problem = `Couldn’t change the theme: ${e}`;
    }
  }

  function radioKeys(e: KeyboardEvent, choose: (i: number) => void, { safe = false } = {}) {
    const step = e.key === "ArrowDown" || e.key === "ArrowRight" ? 1 : e.key === "ArrowUp" || e.key === "ArrowLeft" ? -1 : 0;
    if (!step) return;
    e.preventDefault();
    const radios = [...((e.currentTarget as HTMLElement).parentElement?.querySelectorAll<HTMLElement>('[role="radio"]') ?? [])];
    const next = radios.indexOf(e.currentTarget as HTMLElement) + step;
    if (safe && (next < 0 || next >= radios.length)) return;
    const i = (next + radios.length) % radios.length;
    if (!safe) choose(i);
    radios[i]?.focus();
  }

  const effortNow = $derived(current?.effort ?? "");
  const effortKnown = $derived(EFFORTS.some((e) => (e.value ?? "") === effortNow));

  /** Typing again in a field with a problem takes its red edge away. */
  function edited(field: string) {
    if (note?.field === field) note = { ...note, field: undefined };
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
      note = { tone: "bad", text: asEngineError(e).message, field: "key" };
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
      note = { tone: "bad", text: asEngineError(e).message, field: "key" };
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

  async function again(part: "setup" | "intro") {
    try {
      await openOnboarding(part);
    } catch (e) {
      problem = asEngineError(e).message;
    }
  }

  // The desktop tour (D-7.06-8) runs on the desktop, in the shell.
  async function tourAgain() {
    const started = await startTour(true).catch(() => false);
    if (!started) problem = "The tour needs Wisp’s desktop add-on, which isn’t running.";
  }

  async function removeClaudePlan() {
    busy = "claude";
    try {
      await claudePlanRemove();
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
      note = { tone: "bad", text: asEngineError(e).message, field: "local" };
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
      note = { tone: "bad", text: asEngineError(e).message, field: `need:${c.name}` };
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
      note = { tone: "bad", text: asEngineError(e).message, field: "custom" };
    } finally {
      appBusy["custom"] = false;
    }
  }
</script>

{#snippet notes()}
  <!-- Always there on each sub-page, so a note is read out when it
       appears: problems at once, the rest politely (A11Y-15). -->
  <div id="{uid}-alert" class="hp-live" role="alert">{#if note?.tone === "bad"}<p class="hp-note bad">{note.text}</p>{/if}</div>
  <div class="hp-live" role="status">{#if note && note.tone !== "bad"}<p class="hp-note {note.tone}">{note.text}</p>{/if}</div>
{/snippet}

{#if sub === "pictures"}
  <div class="hp">
    <p class="hp-intro">Will can draw pictures when you ask: a logo, an illustration, a photo-like scene, or a change to a picture you give him. Pick who makes them. Each picture costs a little on that service.</p>
    {@render notes()}
    {#if activeMaker}
      <div class="hp-row">
        <span class="hp-row-text">
          <span class="hp-name">Will makes pictures</span>
          <span class="hp-sub">{pictures?.on ? `With ${activeMaker.name}${pictures.model ? ` · ${pictures.model}` : ""}` : "Off. Your choice below is kept."}</span>
        </span>
        <span class="hp-switch"><Switch on={pictures?.on ?? false} busy={busy === "pictures"} label="Will makes pictures" onChange={flipPictures} /></span>
      </div>
    {/if}
    <h3 class="hp-section">Who makes them</h3>
    <div class="hp-list">
      {#each pictures?.makers ?? [] as m (m.id)}
        <div class="hp-row prov" class:open={pickMaker === m.id}>
          <button class="maker" onclick={() => openMaker(m.id)} aria-expanded={pickMaker === m.id}>
            <span class="hp-row-text">
              <span class="hp-name">{m.name}{m.active ? " · in use" : ""}</span>
              <span class="hp-sub">{m.about}</span>
              {#if m.status === "needs_auth"}<span class="hp-sub">Sign in with ChatGPT under AI providers first.</span>{/if}
            </span>
          </button>
        </div>
        {#if pickMaker === m.id}
          <div class="hp-card" transition:wispSlide>
            {#if m.key}
              <label class="hp-field">
                <span class="hp-label">{m.key_set ? "Key saved. Paste a new one to change it" : "Key"}</span>
                <input
                  class="hp-input"
                  type="password"
                  bind:value={keyValue}
                  placeholder={m.key_set ? "Leave empty to keep it" : "Paste the key"}
                  autocomplete="off"
                  spellcheck="false"
                  aria-invalid={note?.field === "picture-key"}
                  aria-describedby={note?.field === "picture-key" ? `${uid}-alert` : undefined}
                  oninput={() => edited("picture-key")}
                />
              </label>
              {#if m.key_url}<button class="hp-link" onclick={() => openUrl(m.key_url!).catch(() => {})}>Get a key</button>{/if}
            {/if}
            {#if makerModels === null}
              <div class="hp-loading"><span class="hp-spin"></span>Looking for models…</div>
            {:else if makerModels.models.length}
              <label class="hp-field">
                <span class="hp-label">Model</span>
                <select class="hp-input" bind:value={pickModelId}>
                  {#each makerModels.models as model (model.id)}
                    <option value={model.id}>{model.name}{model.id === makerModels.default ? " (default)" : ""}</option>
                  {/each}
                </select>
              </label>
            {/if}
            <div class="hp-actions">
              <button class="hp-btn small" onclick={() => (pickMaker = null)}>Cancel</button>
              <button class="hp-btn small blue" disabled={busy === m.id || m.status === "needs_auth"} onclick={() => useMaker(m.id)}>
                {busy === m.id ? "Saving…" : m.active ? "Save" : "Use this"}
              </button>
            </div>
          </div>
        {/if}
      {/each}
    </div>
  </div>
{:else if sub === "search"}
  <div class="hp">
    <p class="hp-intro">Will searches the web and reads pages for free, with no sign-up, through the free plans of Exa, Parallel, Firecrawl and Keenable. For steadier searching, add a key for one of these services.</p>
    {@render notes()}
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
          <button class="hp-btn small" onclick={() => { openKey = openKey === k.id ? null : k.id; keyValue = ""; edited("key"); }}>{k.set ? "Change" : "Add"}</button>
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
            <label class="hp-field">
              <span class="hp-label">{k.name} API key</span>
              <input
                class="hp-input"
                type="password"
                bind:value={keyValue}
                placeholder="Paste it here"
                autocomplete="off"
                spellcheck="false"
                aria-invalid={note?.field === "key"}
                aria-describedby={note?.field === "key" ? `${uid}-alert` : undefined}
                oninput={() => edited("key")}
              />
            </label>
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
    {@render notes()}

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
          <span class="hp-sub">{providers?.claude_code.signed_in ? "A Claude plan sign-in is saved, which Anthropic doesn’t allow here" : "Anthropic doesn’t let other apps use Claude plans"}</span>
        </span>
        {#if providers?.claude_code.signed_in}
          <button class="hp-btn small" disabled={busy === "claude"} onclick={removeClaudePlan}>Remove it</button>
        {/if}
      </div>
      <div class="hp-note">
        To use Claude with Will, add a Claude API key below. Claude Code, Anthropic’s own app, can use your plan by itself.
      </div>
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
          <button class="hp-btn small" onclick={() => { openKey = openKey === k.id ? null : k.id; keyValue = ""; edited("key"); }}>{k.set ? "Change" : "Add"}</button>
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
            <label class="hp-field">
              <span class="hp-label">{k.name} API key</span>
              <input
                class="hp-input"
                type="password"
                bind:value={keyValue}
                placeholder="Paste it here"
                autocomplete="off"
                spellcheck="false"
                aria-invalid={note?.field === "key"}
                aria-describedby={note?.field === "key" ? `${uid}-alert` : undefined}
                oninput={() => edited("key")}
              />
            </label>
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
            <input
              class="hp-input"
              bind:value={localAddress}
              spellcheck="false"
              aria-invalid={note?.field === "local"}
              aria-describedby={note?.field === "local" ? `${uid}-alert` : undefined}
              oninput={() => edited("local")}
            />
            <span class="hp-sub">Ollama: http://localhost:11434/v1 · LM Studio: http://localhost:1234/v1</span>
          </label>
          <label class="hp-field">
            <span class="hp-label">Model</span>
            <input
              class="hp-input"
              bind:value={localModel}
              placeholder="llama3.2"
              spellcheck="false"
              aria-invalid={note?.field === "local"}
              aria-describedby={note?.field === "local" ? `${uid}-alert` : undefined}
              oninput={() => edited("local")}
            />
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
    {@render notes()}
    {#if servers === null}
      <div class="hp-loading"><span class="hp-spin"></span>Loading…</div>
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
    {@render notes()}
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
                  <!-- The key's name stays in view after typing (A11Y-17). -->
                  <label class="hp-field need">
                    <span class="hp-label">{key}</span>
                    <input
                      class="hp-input"
                      type="password"
                      autocomplete="off"
                      aria-invalid={note?.field === `need:${c.name}`}
                      aria-describedby={note?.field === `need:${c.name}` ? `${uid}-alert` : undefined}
                      oninput={(e) => {
                        needs[c.name] = { ...(needs[c.name] ?? {}), [key]: (e.target as HTMLInputElement).value };
                        edited(`need:${c.name}`);
                      }}
                    />
                  </label>
                {/each}
              {/if}
            </span>
            {#if c.installed}
              <span class="added"><Icon name="check" size={13} />Added</span>
            {:else if appBusy[c.name]}
              <span class="hp-spin"><span class="sr-only">Adding…</span></span>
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
      <label class="hp-field">
        <span class="hp-label">Name</span>
        <input
          class="hp-input"
          bind:value={customName}
          placeholder="my-notes"
          spellcheck="false"
          aria-invalid={note?.field === "custom"}
          aria-describedby={note?.field === "custom" ? `${uid}-alert` : undefined}
          oninput={() => edited("custom")}
        />
      </label>
      <label class="hp-field">
        <span class="hp-label">Address</span>
        <input
          class="hp-input"
          bind:value={customAddress}
          placeholder="https://… or the command that starts it"
          spellcheck="false"
          aria-invalid={note?.field === "custom"}
          aria-describedby={note?.field === "custom" ? `${uid}-alert` : undefined}
          oninput={() => edited("custom")}
        />
      </label>
      <p class="hp-sub">Only add servers you trust: Will can do whatever the server allows.</p>
      <div class="hp-actions">
        <button type="submit" class="hp-btn small blue" disabled={appBusy["custom"] || !customName.trim() || !customAddress.trim()}>Add</button>
      </div>
    </form>
  </div>
{:else}
  <div class="hp">
    <div class="hp-live" role="alert">{#if problem}<p class="hp-note bad">{problem}</p>{/if}</div>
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
        <select bind:this={modelSelect} class="hp-input" value={modelValue} disabled={savingModel || !options?.providers.length} onchange={(e) => pickModel((e.target as HTMLSelectElement).value)}>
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
      <div class="hp-live" role="status">
        {#if expensive}
          <div class="hp-note warn" transition:wispSlide>
            {expensive.message}
            <div class="hp-actions" style="margin-top: 8px">
              <button class="hp-btn small" onclick={keepModel}>Keep the old one</button>
              <button class="hp-btn small" onclick={() => pickModel(`${expensive!.provider}\u0000${expensive!.model}`, true)}>Use it anyway</button>
            </div>
          </div>
        {/if}
      </div>
      <div class="hp-field pad">
        <span class="hp-label" id="{uid}-effort">How long Will thinks</span>
        <div class="seg" role="radiogroup" aria-labelledby="{uid}-effort">
          {#each EFFORTS as e, i (e.label)}
            {@const on = effortNow === (e.value ?? "")}
            <button
              role="radio"
              aria-checked={on}
              tabindex={on || (!effortKnown && i === 0) ? 0 : -1}
              class:on
              onclick={() => pickEffort(e.value ?? "")}
              onkeydown={(ev) => radioKeys(ev, (n) => pickEffort(EFFORTS[n].value ?? ""))}>{e.label}</button
            >
          {/each}
        </div>
      </div>

      <label class="hp-field pad">
        <span class="hp-label">Backup model</span>
        <select class="hp-input" value={backupValue} disabled={savingBrain || !brain || !options?.providers.length} onchange={(e) => pickBackup((e.target as HTMLSelectElement).value)}>
          <option value="">None</option>
          {#if brain?.backup && !options?.providers.some((p) => p.slug === brain!.backup!.provider && p.models.some((m) => m.id === brain!.backup!.model))}
            <option value={backupValue}>{prettyModel(brain.backup.model)}</option>
          {/if}
          {#each options?.providers ?? [] as p (p.slug)}
            <optgroup label={p.name}>
              {#each p.models as m (m.id)}
                <option value={`${p.slug}\u0000${m.id}`}>{prettyModel(m.id)}</option>
              {/each}
            </optgroup>
          {/each}
        </select>
        <span class="hp-sub">If Will’s model fails (out of credit, down or too busy), he answers with this one and goes back next time.</span>
      </label>

      <h3 class="hp-section" id="{uid}-helpers">Helpers</h3>
      <p class="hp-sub pad">For big jobs Will can hand parts to helpers that work at the same time. Their steps follow the same safety rules as Will’s.</p>
      <label class="hp-field pad">
        <span class="hp-label">Model for helpers</span>
        <select class="hp-input" value={helperValue} disabled={savingBrain || !brain} onchange={(e) => {
          const [provider, model] = (e.target as HTMLSelectElement).value ? (e.target as HTMLSelectElement).value.split("\u0000") : ["", ""];
          changeHelpers({ provider, model });
        }}>
          <option value="">Same as Will</option>
          {#if brain?.helpers.model && !options?.providers.some((p) => p.slug === brain!.helpers.provider && p.models.some((m) => m.id === brain!.helpers.model))}
            <option value={helperValue}>{prettyModel(brain.helpers.model)}</option>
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
      <div class="hp-field pad">
        <span class="hp-label" id="{uid}-helper-effort">How long helpers think</span>
        <div class="seg" role="radiogroup" aria-labelledby="{uid}-helper-effort">
          {#each [{ value: "", label: "Same as Will" }, ...EFFORTS.filter((e) => e.value).map((e) => ({ value: e.value ?? "", label: e.label }))] as e, i (e.label)}
            {@const on = (brain?.helpers.effort ?? "") === e.value}
            <button
              role="radio"
              aria-checked={on}
              tabindex={on || (!brain && i === 0) ? 0 : -1}
              class:on
              disabled={savingBrain || !brain}
              onclick={() => changeHelpers({ effort: e.value })}
              onkeydown={(ev) => radioKeys(ev, (n) => changeHelpers({ effort: n === 0 ? "" : (EFFORTS.filter((x) => x.value)[n - 1].value ?? "") }))}>{e.label}</button
            >
          {/each}
        </div>
      </div>
      <div class="hp-field pad">
        <span class="hp-label" id="{uid}-helper-count">Helpers at once</span>
        <div class="seg" role="radiogroup" aria-labelledby="{uid}-helper-count">
          {#each HELPERS_AT_ONCE as n, i (n)}
            {@const on = brain?.helpers.at_once === n}
            <button
              role="radio"
              aria-checked={on}
              tabindex={on || (!HELPERS_AT_ONCE.includes(brain?.helpers.at_once ?? 0) && i === 0) ? 0 : -1}
              class:on
              disabled={savingBrain || !brain}
              onclick={() => changeHelpers({ at_once: n })}
              onkeydown={(ev) => radioKeys(ev, (k) => changeHelpers({ at_once: HELPERS_AT_ONCE[k] }))}>{n}</button
            >
          {/each}
        </div>
      </div>
      <label class="hp-field pad">
        <span class="hp-label">Most steps for each helper</span>
        <select class="hp-input" value={String(brain?.helpers.steps ?? 250)} disabled={savingBrain || !brain} onchange={(e) => changeHelpers({ steps: Number((e.target as HTMLSelectElement).value) })}>
          {#if brain && !HELPER_STEPS.some((s) => s.value === brain!.helpers.steps)}
            <option value={String(brain.helpers.steps)}>{brain.helpers.steps}</option>
          {/if}
          {#each HELPER_STEPS as st (st.value)}
            <option value={String(st.value)}>{st.label}</option>
          {/each}
        </select>
      </label>

      <h3 class="hp-section" id="{uid}-level">How careful Will is</h3>
      <div class="levels" role="radiogroup" aria-labelledby="{uid}-level">
        {#each LEVELS as l, i (l.id)}
          <button
            role="radio"
            aria-checked={level === l.id}
            tabindex={level === l.id || (level === null && i === 0) ? 0 : -1}
            class="level"
            class:on={level === l.id}
            onclick={() => pickLevel(l.id)}
            onkeydown={(ev) => radioKeys(ev, (n) => pickLevel(LEVELS[n].id), { safe: true })}
          >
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

      <h3 class="hp-section">Hey Will</h3>
      <div class="hp-row">
        <span class="hp-row-text">
          <span class="hp-name">Start a chat by saying “{wake?.phrase ?? "hey will"}”</span>
          <span class="hp-sub">
            {#if wake?.on}
              Say it, then what you want. The microphone listens for the phrase on this computer only; what you say next becomes text here too.
            {:else}
              Off. When on, the microphone listens for the phrase on this computer only. Nothing is recorded before it hears it.
            {/if}
          </span>
        </span>
        <span class="hp-switch"><Switch on={wake?.on ?? false} busy={wakeBusy || !wake} label="Start a chat by saying Hey Will" onChange={(on) => changeWake(on)} /></span>
      </div>
      {#if wake?.on}
        <form
          class="hp-field pad wake"
          transition:wispSlide
          onsubmit={(e) => {
            e.preventDefault();
            changeWake(true, wakePhrase);
          }}
        >
          <label class="hp-label" for="{uid}-wake">Wake phrase</label>
          <div class="hp-actions">
            <input id="{uid}-wake" class="hp-input" bind:value={wakePhrase} maxlength="40" autocomplete="off" spellcheck="false" placeholder="hey will" />
            <button type="submit" class="hp-btn small" disabled={wakeBusy || !wakePhrase.trim() || wakePhrase.trim().toLowerCase() === wake.phrase}>{wakeBusy ? "Saving…" : "Save"}</button>
          </div>
        </form>
      {/if}
      {#if wakeNote}
        <p class="hp-sub pad" role="status">{wakeNote}</p>
      {/if}

      <h3 class="hp-section">What Will can use</h3>
      <button class="hp-row click nav" onclick={() => go("apps", "Apps and services")}>
        <span class="hp-row-text">
          <span class="hp-name">Apps and services</span>
          <span class="hp-sub">{servers?.length ? `${servers.filter((s) => s.enabled).length} on, through MCP` : "Connect apps through MCP"}</span>
        </span>
        <span class="go"><Icon name="next" size={12} /></span>
      </button>
      <button class="hp-row click nav" onclick={() => go("pictures", "Pictures")}>
        <span class="hp-row-text">
          <span class="hp-name">Pictures</span>
          <span class="hp-sub">{pictures?.on && activeMaker ? `With ${activeMaker.name}` : "Off: pick who makes pictures for Will"}</span>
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
    <h3 class="hp-section" id="{uid}-look">Appearance</h3>
    <div class="looks" role="radiogroup" aria-labelledby="{uid}-look">
      {#each LOOKS as l, i (l.id)}
        {@const on = appearance.setting === l.id}
        <button
          role="radio"
          aria-checked={on}
          tabindex={on ? 0 : -1}
          class="look"
          class:on
          class:wide={l.id === "follow"}
          onclick={() => pickLook(l.id)}
          onkeydown={(ev) => radioKeys(ev, (n) => pickLook(LOOKS[n].id))}
        >
          {#if l.id === "follow"}
            <span class="pair" aria-hidden="true">
              <span class="mini" data-wisp-theme-preview="paper"><span class="bubble"></span><span class="line"></span><span class="spot"></span></span>
              <span class="mini" data-wisp-theme-preview="night"><span class="bubble"></span><span class="line"></span><span class="spot"></span></span>
            </span>
          {:else}
            <span class="mini" aria-hidden="true" data-wisp-theme-preview={l.id}><span class="bubble"></span><span class="line"></span><span class="spot"></span></span>
          {/if}
          <span class="hp-row-text">
            <span class="hp-name">{l.name}</span>
            <span class="hp-sub">{l.about}</span>
          </span>
        </button>
      {/each}
    </div>
    <p class="hp-sub pad">The Super bar, Will’s questions and Wisp Store take the theme too.</p>

    <h3 class="hp-section">Getting started</h3>
    <div class="hp-list">
      <button class="hp-row click nav" onclick={() => again("setup")}>
        <span class="hp-row-text">
          <span class="hp-name">Set up Wisp again</span>
          <span class="hp-sub">The first-run setup: Wi‑Fi, time zone, look and AI provider</span>
        </span>
        <span class="go"><Icon name="next" size={12} /></span>
      </button>
      <button class="hp-row click nav" onclick={tourAgain}>
        <span class="hp-row-text">
          <span class="hp-name">Take the desktop tour</span>
          <span class="hp-sub">The Super key, the Wisp bar and where your chats live, ending with Meet Will</span>
        </span>
        <span class="go"><Icon name="next" size={12} /></span>
      </button>
      <button class="hp-row click nav" onclick={() => again("intro")}>
        <span class="hp-row-text">
          <span class="hp-name">Meet Will again</span>
          <span class="hp-sub">Tell Will how to talk, who you are and what you use Wisp for</span>
        </span>
        <span class="go"><Icon name="next" size={12} /></span>
      </button>
    </div>

    <h3 class="hp-section">Updates</h3>
    <UpdatesSection />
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
  .maker { flex: 1; min-width: 0; display: flex; text-align: left; }
  .prov .hp-btn { flex: none; }
  .mono { font-family: var(--wisp-font-mono, "JetBrains Mono", monospace); font-size: 11px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  select.hp-input { appearance: none; cursor: pointer; padding-right: 26px; background-image: linear-gradient(45deg, transparent 50%, var(--wisp-text-tertiary) 50%), linear-gradient(135deg, var(--wisp-text-tertiary) 50%, transparent 50%); background-position: calc(100% - 14px) 50%, calc(100% - 9px) 50%; background-size: 5px 5px; background-repeat: no-repeat; }
  .seg {
    display: grid;
    grid-template-columns: repeat(5, 1fr);
    padding: 3px;
    border-radius: var(--wisp-radius-control);
    background: var(--wisp-surface-sunken);
  }
  .seg button { height: 26px; border-radius: 8px; font-size: 11.5px; font-weight: 600; color: var(--wisp-text-secondary); }
  .seg button.on { background: var(--wisp-surface); color: var(--wisp-text); box-shadow: 0 1px 3px rgba(var(--wisp-shadow-rgb), 0.08); }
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
  .level:hover { background: var(--wisp-surface-hover); }
  .level.on { box-shadow: 0 0 0 2px var(--wisp-accent); background: rgba(var(--wisp-accent-rgb), 0.04); }
  .level .hp-name { font-size: 13px; }
  /* The ring is a control edge: 3:1 on white (D-7.02-9; A11Y-09). */
  .radio { width: 14px; height: 14px; margin-top: 2px; flex: none; border-radius: 50%; box-shadow: inset 0 0 0 1.5px var(--wisp-control-edge); }
  .level.on .radio { box-shadow: inset 0 0 0 4px var(--wisp-accent); }
  .looks { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
  .look {
    display: flex;
    flex-direction: column;
    gap: 6px;
    text-align: left;
    padding: 8px;
    border-radius: var(--wisp-radius-control);
    box-shadow: 0 0 0 1px var(--wisp-border);
  }
  .look.wide { grid-column: 1 / -1; flex-direction: row; align-items: center; gap: 10px; }
  .look:hover { background: var(--wisp-surface-hover); }
  .look.on { box-shadow: 0 0 0 2px var(--wisp-accent); background: rgba(var(--wisp-accent-rgb), 0.04); }
  .look .hp-name { font-size: 13px; }
  .look .hp-sub { font-size: 11.5px; }
  .pair { display: flex; gap: 4px; flex: none; }
  .pair .mini { width: 46px; }
  /* A tiny window in the theme's own colours: tokens.css gives each
     [data-wisp-theme-preview] that theme's variables. */
  .mini {
    position: relative;
    display: block;
    height: 34px;
    border-radius: 7px;
    background: var(--wisp-canvas);
    box-shadow: inset 0 0 0 1px var(--wisp-border);
    overflow: hidden;
  }
  .mini .bubble { position: absolute; right: 6px; top: 6px; width: 40%; height: 8px; border-radius: 4px; background: var(--wisp-primary-button); }
  .mini .line { position: absolute; left: 6px; top: 18px; width: 55%; height: 4px; border-radius: 2px; background: var(--wisp-text-tertiary); }
  .mini .spot { position: absolute; left: 6px; bottom: 5px; width: 6px; height: 6px; border-radius: 50%; background: var(--wisp-accent); }
  .code-card { align-items: center; text-align: center; }
  .code { font-family: var(--wisp-font-mono, "JetBrains Mono", monospace); font-size: 22px; font-weight: 600; letter-spacing: 0.12em; }
  .code-card .hp-actions { align-self: stretch; justify-content: center; }
  .wake .hp-actions { justify-content: stretch; }
  .wake .hp-input { flex: 1; }
  .get { margin-right: auto; }
  .start { justify-content: flex-start; }
  .row-actions { display: flex; gap: 2px; margin: 2px 0 0 -8px; }
  .hp-link.small { font-size: 12px; }
  .hp-link.danger { color: var(--wisp-danger-text); }
  .hit { align-items: flex-start; }
  .hit .hp-row-text { gap: 3px; }
  .need { margin-top: 4px; gap: 2px; }
  .need .hp-label { font-family: var(--wisp-font-mono, "JetBrains Mono", monospace); font-size: 11px; font-weight: 500; overflow-wrap: anywhere; }
  .need .hp-input { font-size: 12px; padding: 6px 8px; }
  .added { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; font-weight: 600; color: var(--wisp-success-text); padding-top: 3px; white-space: nowrap; }
</style>
