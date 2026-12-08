<script lang="ts">
  // Wisp's first-run setup (Phase 7.06, D-7.06-2 to 5): full screen, at the
  // first login, before the desktop. The installer already asked for the
  // language, keyboard, disk and account, so this starts at Welcome. Wi-Fi
  // and Time zone show only when needed; then Look, Connect AI, Try the
  // Super key and Ready, which leads into Meet Will (App's intro).
  import { getCurrentWindow, LogicalSize } from "@tauri-apps/api/window";
  import { openUrl } from "@tauri-apps/plugin-opener";
  import { onMount, tick } from "svelte";
  import { fade } from "svelte/transition";
  import markLight from "../../../../design/logo/wisp-mark.svg";
  import markDark from "../../../../design/logo/wisp-mark-on-dark.svg";
  import avatar from "../assets/will-avatar.png";
  import { announce, live } from "../lib/a11y.svelte";
  import { asEngineError } from "../lib/engine";
  import { addLocalModel, chatgptSignIn, chatgptSignInStatus, saveKey, setDefaultModel } from "../lib/harness";
  import { MOTION, reducedMotion } from "../lib/motion";
  import { modelOptions } from "../lib/models";
  import {
    findZones,
    markDone,
    onboardingStart,
    openWifiSettings,
    setAutomaticTimeZone,
    setLook,
    setTimeZone,
    setupPages,
    STEP_NAMES,
    timeZones,
    wifiConnect,
    wifiNetworks,
    type Network,
    type Page,
    type Scheme,
    type Start,
    type WispTheme,
    type Zone,
  } from "../lib/onboarding";
  import { appearance } from "../lib/theme.svelte";
  import Icon from "./Icon.svelte";

  let { onDone }: { onDone: (meetWill: boolean) => void } = $props();

  const win = getCurrentWindow();
  // The mark's chevron is ink: the light version on the dark themes.
  const mark = $derived(appearance.theme === "night" || appearance.theme === "dusk" ? markDark : markLight);
  let start = $state<Start | null>(null);
  let pages = $state<Page[]>(["welcome"]);
  let at = $state(0);
  const page = $derived(pages[at]);
  let heading = $state<HTMLElement>();

  // --- Wi-Fi ---
  let networks = $state<Network[]>([]);
  let joining = $state<string | null>(null);
  let password = $state("");
  let wifiBusy = $state(false);
  let wifiNote = $state<{ bad: boolean; text: string } | null>(null);
  let online = $state(true);

  // --- Time zone ---
  let zones: Zone[] = [];
  let zoneQuery = $state("");
  let zone = $state("");
  let autoZone = $state(true);
  let zoneNote = $state("");
  const zoneHits = $derived(findZones(zones, zoneQuery));

  // --- Look ---
  let scheme = $state<Scheme>("light");
  let theme = $state<WispTheme>("follow");
  let largeText = $state(false);
  let lookNote = $state("");

  // --- Connect AI ---
  const KEYS = [
    { id: "anthropic", name: "Claude", url: "https://console.anthropic.com/settings/keys", hint: "sk-ant-…" },
    { id: "openai", name: "OpenAI", url: "https://platform.openai.com/api-keys", hint: "sk-…" },
    { id: "gemini", name: "Gemini", url: "https://aistudio.google.com/app/apikey", hint: "AIza…" },
    { id: "openrouter", name: "OpenRouter", url: "https://openrouter.ai/keys", hint: "sk-or-…" },
  ];
  let keyId = $state("anthropic");
  let keyValue = $state("");
  let localAddress = $state("http://localhost:11434/v1");
  let localModel = $state("");
  let localOpen = $state(false);
  let aiBusy = $state<string | null>(null);
  let aiNote = $state<{ bad: boolean; text: string } | null>(null);
  let connected = $state<string | null>(null); // "Claude (API key)"
  let signIn = $state<{ session_id: string; code: string; url: string } | null>(null);
  let leaving = false;
  const key = $derived(KEYS.find((k) => k.id === keyId)!);

  // --- Try it ---
  let tried = $state(false);

  // --- Ready ---
  let aiSkipped = $state(false);

  const stepPages = $derived(pages.filter((p) => STEP_NAMES[p]));

  async function go(to: number) {
    at = Math.max(0, Math.min(pages.length - 1, to));
    await tick();
    heading?.focus();
    if (page === "wifi") loadNetworks();
    if (page === "timezone" && !zones.length) zones = await timeZones().catch(() => []);
  }
  const next = () => go(at + 1);
  const back = () => go(at - 1);

  // --- Wi-Fi ---
  async function loadNetworks() {
    try {
      networks = await wifiNetworks();
    } catch (e) {
      wifiNote = { bad: true, text: asEngineError(e).message };
    }
  }
  $effect(() => {
    if (page !== "wifi") return;
    const t = setInterval(async () => {
      await loadNetworks();
      const s = await onboardingStart().catch(() => null);
      if (s) online = s.online;
    }, 5000);
    return () => clearInterval(t);
  });

  async function join(n: Network) {
    if (n.enterprise) {
      openWifiSettings().catch(() => {});
      return;
    }
    wifiBusy = true;
    wifiNote = null;
    try {
      await wifiConnect(n.ssid, n.secure ? password : null);
      online = true;
      joining = null;
      password = "";
      wifiNote = { bad: false, text: `Connected to ${n.ssid}.` };
      announce(wifiNote.text);
      await loadNetworks();
    } catch (e) {
      wifiNote = { bad: true, text: asEngineError(e).message };
      announce(wifiNote.text, "assertive");
    } finally {
      wifiBusy = false;
    }
  }

  // --- Time zone ---
  async function pickZone(z: Zone) {
    zoneNote = "";
    try {
      await setTimeZone(z.id);
      zone = z.id;
      zoneQuery = "";
      autoZone = false;
      await setAutomaticTimeZone(false).catch(() => {});
      announce(`Time zone set to ${z.city}`);
    } catch (e) {
      zoneNote = asEngineError(e).message;
    }
  }
  async function toggleAutoZone() {
    autoZone = !autoZone;
    await setAutomaticTimeZone(autoZone).catch((e) => (zoneNote = asEngineError(e).message));
  }

  // --- Look: each pick takes effect at once ---
  async function applyLook() {
    lookNote = "";
    try {
      await setLook(scheme, theme, largeText);
    } catch (e) {
      lookNote = asEngineError(e).message;
    }
  }

  // --- Connect AI ---
  /** Make sure Will has a model from a provider that works now. */
  async function useNewProvider(hint: string) {
    try {
      const o = await modelOptions();
      if (o.providers.some((p) => p.slug === o.provider && p.models.some((m) => m.id === o.model))) return;
      const p = o.providers.find((p) => p.slug.includes(hint)) ?? o.providers[0];
      if (p?.models[0]) await setDefaultModel(p.slug, p.models[0].id, true);
    } catch {
      // Settings can still pick one later.
    }
  }

  async function connectKey(e: SubmitEvent) {
    e.preventDefault();
    aiBusy = "key";
    aiNote = null;
    try {
      const warning = await saveKey(keyId, keyValue);
      keyValue = "";
      await useNewProvider(keyId);
      connected = `${key.name} (API key)`;
      aiNote = { bad: false, text: warning ?? `Connected. Will uses ${key.name}.` };
      announce(aiNote.text);
    } catch (err) {
      aiNote = { bad: true, text: asEngineError(err).message };
      announce(aiNote.text, "assertive");
    } finally {
      aiBusy = null;
    }
  }

  async function connectChatGpt() {
    aiBusy = "chatgpt";
    aiNote = null;
    try {
      signIn = await chatgptSignIn();
      openUrl(signIn.url).catch(() => {});
      while (signIn && !leaving) {
        const [status, why] = await chatgptSignInStatus(signIn.session_id);
        if (status === "pending") continue;
        signIn = null;
        if (status === "approved" || status === "success" || status === "done") {
          await useNewProvider("codex");
          connected = "your ChatGPT plan";
          aiNote = { bad: false, text: "Signed in. Will uses your ChatGPT plan." };
        } else {
          aiNote = { bad: true, text: why ?? "The sign-in didn’t finish. Try again." };
        }
        announce(aiNote.text);
      }
    } catch (err) {
      signIn = null;
      aiNote = { bad: true, text: asEngineError(err).message };
    } finally {
      aiBusy = null;
    }
  }

  async function connectLocal(e: SubmitEvent) {
    e.preventDefault();
    aiBusy = "local";
    aiNote = null;
    try {
      await addLocalModel(localAddress, localModel);
      await useNewProvider("custom");
      connected = `${localModel} on this PC`;
      aiNote = { bad: false, text: `Connected. Will uses ${localModel} on this PC.` };
      announce(aiNote.text);
    } catch (err) {
      aiNote = { bad: true, text: asEngineError(err).message };
    } finally {
      aiBusy = null;
    }
  }

  async function skipAi() {
    aiSkipped = true;
    await markDone("ai-skipped").catch(() => {});
    go(pages.indexOf("ready"));
  }

  // --- Try it: the Super bar takes the keyboard, so this window loses it ---
  $effect(() => {
    if (page !== "try" || tried) return;
    let un: (() => void) | undefined;
    win.onFocusChanged((e) => {
      if (!e.payload) {
        tried = true;
        announce("That’s the Super bar. Press Escape to close it.");
      }
    }).then((u) => (un = u));
    return () => un?.();
  });

  async function finish(meetWill: boolean) {
    leaving = true;
    await markDone("setup").catch(() => {});
    await win.setFullscreen(false).catch(() => {});
    await win.setSize(new LogicalSize(760, 820)).catch(() => {});
    await win.center().catch(() => {});
    onDone(meetWill && !aiSkipped);
  }

  onMount(() => {
    win.setFullscreen(true).catch(() => {});
    (async () => {
      start = await onboardingStart().catch(() => null);
      if (start) {
        pages = setupPages(start);
        online = start.online;
        zone = start.timezone;
      } else {
        pages = setupPages({ online: true, wifi: false, timezone_needed: false });
      }
      await tick();
      heading?.focus();
    })();
    return () => (leaving = true);
  });

  const SCHEMES: { id: Scheme; name: string; sub: string }[] = [
    { id: "light", name: "Light", sub: "Soft and bright" },
    { id: "dark", name: "Dark", sub: "Easy on the eyes at night" },
    { id: "auto", name: "Automatic", sub: "Dark from sunset to sunrise" },
  ];
  const THEMES: { id: WispTheme; name: string; sub: string; a: string; b: string; dot: string }[] = [
    { id: "follow", name: "Same as GNOME", sub: "Paper or Night", a: "#FAFAF8", b: "#0F1115", dot: "#4F6BFF" },
    { id: "paper", name: "Paper", sub: "Always light", a: "#FAFAF8", b: "#FFFFFF", dot: "#4F6BFF" },
    { id: "night", name: "Night", sub: "Always dark", a: "#0F1115", b: "#171A21", dot: "#7D90FF" },
    { id: "forest", name: "Forest", sub: "Green, light", a: "#F3F5EF", b: "#E8ECE2", dot: "#2F7D4F" },
    { id: "dusk", name: "Dusk", sub: "Violet, dark", a: "#17131E", b: "#211B2B", dot: "#F0A070" },
  ];
  const bars = (s: number) => (s > 66 ? 3 : s > 33 ? 2 : 1);
</script>

<div class="sr-only" aria-live="polite" aria-atomic="true">{live.polite}</div>
<div class="sr-only" aria-live="assertive" aria-atomic="true">{live.assertive}</div>

<div class="setup">
  <header class="top">
    <span class="lock"><img src={mark} alt="" />wisp</span>
    {#if STEP_NAMES[page]}
      <ol class="steps" aria-label="Setup steps">
        {#each stepPages as p (p)}
          {@const i = pages.indexOf(p)}
          <li class:done={i < at} class:on={i === at} aria-current={i === at ? "step" : undefined}><i></i>{STEP_NAMES[p]}</li>
        {/each}
      </ol>
    {:else}
      <span></span>
    {/if}
    <span class="part">{#if aiSkipped}Set up{:else}Part <b>1</b> of 2 · Set up{/if}</span>
  </header>

  {#key page}
    <main class="stage" in:fade={{ duration: reducedMotion() ? 0 : MOTION.base }}>
      {#if page === "welcome"}
        <img class="big-mark" src={mark} alt="" />
        <h1 class="h1 xl" tabindex="-1" bind:this={heading}>Welcome to Wisp{start?.name ? `, ${start.name}` : ""}</h1>
        <p class="sub">A few quick things and your computer is ready. About two minutes.</p>
        <button class="btn pri big" onclick={next}>Get started</button>
        <div class="chips">
          <span class="chip"><b>1</b> Choose your look</span>
          <span class="chip"><b>2</b> Connect your AI</span>
          <span class="chip"><b>3</b> Try the Super key</span>
          <span class="hint">then meet Will, your AI</span>
        </div>
      {:else if page === "wifi"}
        <h1 class="h1" tabindex="-1" bind:this={heading}>Connect to the internet</h1>
        <p class="sub">Will needs it to reach your AI model, and Wisp uses it for updates.</p>
        <div class="card list wide">
          {#each networks as n (n.ssid)}
            <div class="net" class:sel={joining === n.ssid || n.active}>
              <button class="row" onclick={() => (n.enterprise ? join(n) : n.secure ? (joining = joining === n.ssid ? null : n.ssid) : join(n))} disabled={wifiBusy}>
                <span class="bars" aria-hidden="true">{#each [1, 2, 3] as b (b)}<i class:lit={b <= bars(n.strength)}></i>{/each}</span>
                <span class="row-text">
                  <span class="row-name">{n.ssid}</span>
                  <span class="row-sub">{n.active ? "Connected" : n.enterprise ? "Work or school network: set up in Settings" : n.secure ? "Needs a password" : "Open network"}</span>
                </span>
                {#if n.active}<span class="check"><Icon name="check" size={11} /></span>{/if}
              </button>
              {#if joining === n.ssid && !n.active}
                <form class="join" onsubmit={(e) => { e.preventDefault(); join(n); }}>
                  <label class="sr-only" for="wifi-pw">Password for {n.ssid}</label>
                  <!-- svelte-ignore a11y_autofocus -->
                  <input id="wifi-pw" class="field" type="password" bind:value={password} placeholder="Password" autocomplete="off" autofocus />
                  <button class="btn pri" disabled={wifiBusy || password.length < 8}>{wifiBusy ? "Joining…" : "Join"}</button>
                </form>
              {/if}
            </div>
          {:else}
            <p class="empty">Looking for networks…</p>
          {/each}
        </div>
        {#if wifiNote}<p class="note" class:bad={wifiNote.bad}>{wifiNote.text}</p>{/if}
        <button class="link" onclick={() => openWifiSettings()}>Hidden network or more options</button>
      {:else if page === "timezone"}
        <h1 class="h1" tabindex="-1" bind:this={heading}>Where are you?</h1>
        <p class="sub">For the clock, and so Will knows what “tomorrow morning” means.</p>
        <div class="card wide pad">
          <div class="switch-row">
            <span><b>Set the time zone automatically</b><span class="hint block">Uses Location Services when you move around</span></span>
            <button class="switch" role="switch" aria-checked={autoZone} aria-label="Set the time zone automatically" onclick={toggleAutoZone}><i></i></button>
          </div>
          <label class="label" for="zone">Or pick your city</label>
          <input id="zone" class="field" bind:value={zoneQuery} placeholder="Search for a city, such as Skopje" autocomplete="off" />
          {#if zoneHits.length}
            <div class="list zones">
              {#each zoneHits as z (z.id)}
                <button class="row" onclick={() => pickZone(z)}><span class="row-text"><span class="row-name">{z.city}</span><span class="row-sub">{z.region}</span></span></button>
              {/each}
            </div>
          {/if}
          <p class="hint now">Now: <b>{zone.replace(/_/g, " ")}</b></p>
          {#if zoneNote}<p class="note bad">{zoneNote}</p>{/if}
        </div>
      {:else if page === "look"}
        <h1 class="h1" tabindex="-1" bind:this={heading}>Choose your look</h1>
        <p class="sub">GNOME, Wisp’s apps, Will’s chat and the Super bar all follow it. Change it any time in Settings.</p>
        <div class="modes" role="radiogroup" aria-label="Light or dark">
          {#each SCHEMES as s (s.id)}
            <button class="card mode" class:sel={scheme === s.id} role="radio" aria-checked={scheme === s.id} onclick={() => { scheme = s.id; applyLook(); }}>
              <span class="mini {s.id}" aria-hidden="true"><span class="win"><i></i><i class="bub"></i><i></i><i class="short"></i></span>{#if s.id === "auto"}<span class="win dark"><i></i><i class="bub"></i><i></i><i class="short"></i></span>{/if}</span>
              <span class="mode-foot"><span><b>{s.name}</b><span class="hint block">{s.sub}</span></span>{#if scheme === s.id}<span class="check"><Icon name="check" size={11} /></span>{:else}<span class="ring"></span>{/if}</span>
            </button>
          {/each}
        </div>
        <div class="card pad colours">
          <div class="colours-head"><b>Wisp’s colours</b><span class="hint">For Wisp’s apps, Will’s chat and the Super bar</span></div>
          <div class="swatches" role="radiogroup" aria-label="Wisp’s colours">
            {#each THEMES as t (t.id)}
              <button class="swatch" class:sel={theme === t.id} role="radio" aria-checked={theme === t.id} onclick={() => { theme = t.id; applyLook(); }}>
                <span class="sw" style:background="linear-gradient(135deg, {t.a} 0 50%, {t.b} 50% 100%)"><i style:background={t.dot}></i></span>
                <b>{t.name}</b><span class="hint">{t.sub}</span>
              </button>
            {/each}
          </div>
        </div>
        <div class="card pad switch-row large">
          <span class="row-text"><b>Larger text</b><span class="hint">Makes everything easier to read</span></span>
          <button class="switch" role="switch" aria-checked={largeText} aria-label="Larger text" onclick={() => { largeText = !largeText; applyLook(); }}><i></i></button>
        </div>
        {#if lookNote}<p class="note bad">{lookNote}</p>{/if}
      {:else if page === "ai"}
        <h1 class="h1" tabindex="-1" bind:this={heading}>Connect your AI</h1>
        <p class="sub">Will thinks with an AI model you choose. Pick one way in.<br />Your sign-in or key stays on this computer.</p>
        <div class="ways">
          <section class="card way" aria-labelledby="way-chatgpt">
            <div class="way-head"><h2 id="way-chatgpt">Your ChatGPT plan</h2><span class="tag good">Easiest</span></div>
            <p class="hint">Plus or Pro. Sign in on OpenAI’s page; Will uses your plan. No key needed.</p>
            <span class="grow"></span>
            {#if signIn}
              <div class="code-box">
                <span class="hint">On OpenAI’s page, type this code:</span>
                <span class="code">{signIn.code}</span>
                <button class="link" onclick={() => openUrl(signIn!.url)}>Open the page again</button>
              </div>
            {:else}
              <button class="btn pri full" disabled={!!aiBusy} onclick={connectChatGpt}>Continue with ChatGPT</button>
            {/if}
          </section>
          <section class="card way" aria-labelledby="way-key">
            <div class="way-head"><h2 id="way-key">An API key</h2><span class="tag">Pay per use</span></div>
            <div class="seg" role="radiogroup" aria-label="Provider">
              {#each KEYS as k (k.id)}
                <button role="radio" aria-checked={keyId === k.id} class:on={keyId === k.id} onclick={() => (keyId = k.id)}>{k.name}</button>
              {/each}
            </div>
            <form onsubmit={connectKey}>
              <label class="sr-only" for="ai-key">{key.name} API key</label>
              <input id="ai-key" class="field mono" type="password" bind:value={keyValue} placeholder={key.hint} autocomplete="off" spellcheck="false" />
              <div class="key-foot">
                <button type="button" class="link" onclick={() => openUrl(key.url)}>Get a {key.name} key</button>
                <button class="btn pri small" disabled={!keyValue.trim() || !!aiBusy}>{aiBusy === "key" ? "Checking…" : "Connect"}</button>
              </div>
            </form>
          </section>
          <section class="card way" aria-labelledby="way-local">
            <div class="way-head"><h2 id="way-local">A model on this PC</h2><span class="tag">Free, private</span></div>
            <p class="hint">Ollama, LM Studio or llama.cpp. Needs a strong computer; slower than the others.</p>
            <span class="grow"></span>
            {#if localOpen}
              <form onsubmit={connectLocal} class="local">
                <label class="label" for="local-address">Address</label>
                <input id="local-address" class="field mono" bind:value={localAddress} autocomplete="off" spellcheck="false" />
                <label class="label" for="local-model">Model</label>
                <input id="local-model" class="field mono" bind:value={localModel} placeholder="llama3.2" autocomplete="off" spellcheck="false" />
                <button class="btn pri full" disabled={!localModel.trim() || !!aiBusy}>{aiBusy === "local" ? "Connecting…" : "Connect"}</button>
              </form>
            {:else}
              <button class="btn sec full" onclick={() => (localOpen = true)}>Set one up</button>
            {/if}
          </section>
        </div>
        {#if aiNote}<p class="note" class:bad={aiNote.bad} class:good={!aiNote.bad}>{aiNote.text}</p>{/if}
        <p class="info">
          <span class="i" aria-hidden="true">i</span>
          <span><b>Have Claude Pro or Max?</b> Anthropic doesn’t let other apps use Claude plans, so Will needs a Claude API key, which is billed separately. You can still use your plan in Anthropic’s own Claude Code.</span>
        </p>
      {:else if page === "try"}
        <h1 class="h1" tabindex="-1" bind:this={heading}>{tried ? "That’s it!" : "Try the Super key"}</h1>
        {#if tried}
          <p class="sub">Whatever you asked is now a chat with Will: its dot is in the top bar. Press <kbd>Escape</kbd> to close the bar.</p>
        {:else}
          <p class="sub">Press <kbd>Super</kbd> once, anywhere. Type an app, a file, or just ask Will.</p>
        {/if}
        <div class="bar-demo" class:done={tried} aria-hidden="true">
          <div class="bar-in"><img src={mark} alt="" /><span>what’s the weather<span class="ghost"> like tomorrow</span></span></div>
          <div class="bar-row"><span class="tile"></span><span>Weather</span><span class="hint">App</span></div>
          <div class="bar-row sel"><img class="tile" src={avatar} alt="" /><span><b>Ask Will</b> <span class="hint">“what’s the weather like tomorrow”</span></span><kbd>Enter</kbd></div>
        </div>
        <div class="tips">
          <span>Tap <kbd>Super</kbd> for this bar</span><span>Tap it twice for the overview</span><span><kbd>Super</kbd> + <kbd>A</kbd> for all apps</span>
        </div>
      {:else if page === "ready"}
        <img class="big-mark mid" src={mark} alt="" />
        <h1 class="h1 xl" tabindex="-1" bind:this={heading}>You’re all set</h1>
        {#if aiSkipped}
          <p class="sub">Will stays off until you connect an AI. Press <kbd>Super</kbd>, or open Wisp’s Settings, whenever you’re ready.</p>
          <button class="btn pri big" onclick={() => finish(false)}>Go to the desktop</button>
        {:else}
          <p class="sub">Last thing: Will would like to say hello and learn how you like to work.</p>
          <button class="btn pri big will" onclick={() => finish(true)}><img src={avatar} alt="" />Meet Will</button>
          <p class="hint">Or later: open Wisp’s Settings and choose “Meet Will”.</p>
        {/if}
      {/if}
    </main>
  {/key}

  <footer class="foot">
    {#if at > 0 && page !== "ready"}
      <button class="btn sec" onclick={back}>Back</button>
    {:else if page === "welcome"}
      <span class="hint">Language, keyboard and your account were set in the installer.</span>
    {:else}
      <span></span>
    {/if}
    <span class="foot-right">
      {#if page === "wifi"}
        <button class="btn ghost" onclick={next}>Set up later</button>
        <button class="btn pri" disabled={!online} onclick={next}>Continue <Icon name="next" size={12} /></button>
      {:else if page === "ai"}
        {#if !connected}<button class="btn ghost" onclick={skipAi}>Skip AI setup for now</button>{/if}
        <button class="btn pri" disabled={!connected} onclick={next}>Continue <Icon name="next" size={12} /></button>
      {:else if page === "try"}
        {#if !tried}<button class="btn ghost" onclick={next}>Skip</button>{/if}
        <button class="btn pri" onclick={next}>Continue <Icon name="next" size={12} /></button>
      {:else if page === "ready"}
        {#if !aiSkipped}<button class="btn ghost" onclick={() => finish(false)}>Go to the desktop</button>{/if}
      {:else if page !== "welcome"}
        <button class="btn pri" onclick={next}>Continue <Icon name="next" size={12} /></button>
      {/if}
    </span>
  </footer>
</div>

<style>
  .setup {
    position: fixed;
    inset: 0;
    display: flex;
    flex-direction: column;
    background: var(--wisp-canvas);
    color: var(--wisp-text);
    overflow: hidden;
  }
  /* a soft blue glow behind the top, as in the mockups */
  .setup::before {
    content: "";
    position: absolute;
    width: 900px;
    height: 900px;
    left: calc(50% - 450px);
    top: -440px;
    border-radius: 50%;
    background: radial-gradient(circle, rgba(79, 107, 255, 0.1), rgba(79, 107, 255, 0) 65%);
    pointer-events: none;
  }
  .top, .foot {
    position: relative;
    z-index: 1;
    flex: none;
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0 40px;
  }
  .top { height: 84px; }
  .foot { height: 96px; }
  .lock { display: flex; align-items: center; gap: 8px; font-weight: 700; font-size: 21px; letter-spacing: -0.02em; color: var(--wisp-ink); width: 220px; }
  .lock img { width: 30px; height: 30px; }
  .part { width: 220px; text-align: right; font-size: 12px; letter-spacing: 0.04em; text-transform: uppercase; color: var(--wisp-text-secondary); font-weight: 600; }
  .part b { color: var(--wisp-accent-strong); }
  .steps { display: flex; gap: 6px; list-style: none; padding: 7px 8px; background: var(--wisp-surface); box-shadow: var(--wisp-shadow-raised); border-radius: 999px; }
  .steps li { display: flex; align-items: center; gap: 7px; padding: 6px 12px; border-radius: 999px; font-size: 13px; color: var(--wisp-text-tertiary); font-weight: 500; }
  .steps li i { width: 8px; height: 8px; border-radius: 50%; background: var(--wisp-dot-gray); }
  .steps li.done { color: var(--wisp-text-secondary); }
  .steps li.done i { background: var(--wisp-dot-green); }
  .steps li.on { background: var(--wisp-surface-sunken); color: var(--wisp-text); }
  .steps li.on i { background: var(--wisp-accent); box-shadow: 0 0 0 4px rgba(79, 107, 255, 0.18); }

  .stage { position: relative; z-index: 1; flex: 1; min-height: 0; overflow-y: auto; display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 12px 24px; }
  .h1 { font-size: 34px; font-weight: 700; letter-spacing: -0.025em; color: var(--wisp-ink); text-align: center; outline: none; }
  .h1.xl { font-size: 48px; }
  .sub { font-size: 16px; color: var(--wisp-text-secondary); margin-top: 10px; text-align: center; line-height: 1.5; max-width: 720px; text-wrap: balance; }
  .hint { font-size: 13px; color: var(--wisp-text-tertiary); }
  .block { display: block; margin-top: 2px; }
  .big-mark { width: 140px; height: 140px; margin-bottom: 18px; }
  .big-mark.mid { width: 110px; height: 110px; }
  .chips { display: flex; gap: 10px; margin-top: 44px; align-items: center; flex-wrap: wrap; justify-content: center; }
  .chip { height: 30px; padding: 0 14px; border-radius: 999px; background: var(--wisp-surface-sunken); font-size: 13px; font-weight: 500; display: inline-flex; align-items: center; gap: 6px; }
  .chip b { color: var(--wisp-accent-strong); }

  .btn { display: inline-flex; align-items: center; justify-content: center; gap: 8px; height: 44px; padding: 0 22px; border-radius: 999px; font-size: 14px; font-weight: 600; }
  .btn.pri { background: var(--wisp-primary-button); color: var(--wisp-on-primary, #fff); box-shadow: 0 6px 16px rgba(var(--wisp-shadow-rgb), 0.18); }
  .btn.sec { background: var(--wisp-surface-sunken); }
  .btn.ghost { color: var(--wisp-text-secondary); }
  .btn.big { height: 52px; padding: 0 30px; font-size: 15px; margin-top: 34px; }
  .btn.small { height: 36px; padding: 0 16px; font-size: 13px; }
  .btn.full { width: 100%; }
  .btn:disabled { opacity: 0.45; cursor: default; box-shadow: none; }
  .btn.will img { width: 26px; height: 26px; border-radius: 50%; background: #fff; }
  .foot-right { display: flex; gap: 8px; }
  .link { color: var(--wisp-accent-strong); font-weight: 600; font-size: 13px; margin-top: 14px; }

  .card { background: var(--wisp-surface); border-radius: var(--wisp-radius-card); box-shadow: var(--wisp-shadow-raised); }
  .card.pad { padding: 18px 22px; }
  .wide { width: min(600px, 100%); margin-top: 28px; }
  .list { overflow: hidden; }
  .row { width: 100%; display: flex; align-items: center; gap: 14px; min-height: 54px; padding: 8px 20px; text-align: left; border-top: 1px solid var(--wisp-border); }
  .list > :first-child .row, .list > .row:first-child { border-top: 0; }
  .row:hover:not(:disabled) { background: var(--wisp-surface-sunken); }
  .row-text { flex: 1; display: flex; flex-direction: column; }
  .row-name { font-weight: 500; }
  .row-sub { font-size: 13px; color: var(--wisp-text-tertiary); }
  .net.sel .row-sub { color: var(--wisp-success-text); }
  .bars { display: flex; align-items: flex-end; gap: 2px; width: 20px; height: 16px; }
  .bars i { width: 4px; border-radius: 1px; background: var(--wisp-border); }
  .bars i:nth-child(1) { height: 6px; } .bars i:nth-child(2) { height: 11px; } .bars i:nth-child(3) { height: 16px; }
  .bars i.lit { background: var(--wisp-text); }
  .join { display: flex; gap: 8px; padding: 0 20px 14px 54px; }
  .empty { padding: 18px 20px; color: var(--wisp-text-tertiary); }
  .check { width: 22px; height: 22px; border-radius: 50%; background: var(--wisp-accent-strong); color: var(--wisp-on-accent); display: grid; place-items: center; flex: none; }
  .ring { width: 22px; height: 22px; border-radius: 50%; box-shadow: inset 0 0 0 1.5px var(--wisp-control-edge); flex: none; }

  .field { width: 100%; height: 44px; border-radius: var(--wisp-radius-field); background: var(--wisp-surface-sunken); border: 0; padding: 0 14px; font: inherit; font-size: 14px; color: var(--wisp-text); }
  .field:focus { outline: none; background: var(--wisp-surface); box-shadow: 0 0 0 2px var(--wisp-accent-strong), 0 0 0 6px rgba(79, 107, 255, 0.14); }
  .mono { font-family: "JetBrains Mono Variable", var(--wisp-font-mono); font-size: 13px; }
  .label { display: block; font-size: 12px; font-weight: 600; letter-spacing: 0.04em; text-transform: uppercase; color: var(--wisp-text-secondary); margin: 16px 0 6px; }
  .zones { margin-top: 8px; border-radius: 12px; box-shadow: 0 0 0 1px var(--wisp-border); }
  .now { margin-top: 14px; }
  .note { margin-top: 14px; font-size: 14px; color: var(--wisp-text-secondary); }
  .note.bad { color: var(--wisp-danger-text); }
  .note.good { color: var(--wisp-success-text); }

  .switch-row { display: flex; align-items: center; justify-content: space-between; gap: 16px; }
  .switch { width: 44px; height: 26px; border-radius: 13px; background: var(--wisp-switch-off, #D5D5D9); box-shadow: inset 0 0 0 1px var(--wisp-control-edge); position: relative; flex: none; }
  .switch i { position: absolute; left: 3px; top: 3px; width: 20px; height: 20px; border-radius: 50%; background: #fff; box-shadow: 0 1px 3px rgba(0, 0, 0, 0.2); transition: transform 0.16s ease-out; }
  .switch[aria-checked="true"] { background: var(--wisp-accent-strong); box-shadow: none; }
  .switch[aria-checked="true"] i { transform: translateX(18px); }

  .modes { display: flex; gap: 18px; margin-top: 28px; }
  .mode { width: 250px; padding: 10px; text-align: left; }
  .mode.sel, .swatch.sel .sw { box-shadow: 0 0 0 2px var(--wisp-accent-strong), 0 12px 32px rgba(79, 107, 255, 0.16); }
  .mini { display: flex; height: 120px; border-radius: 12px; overflow: hidden; background: linear-gradient(135deg, #dfe4ff, #f6efe6); }
  .mini.dark { background: linear-gradient(135deg, #1b2140, #0c0e14); }
  .mini .win { flex: 1; margin: 22px 20px 14px; border-radius: 9px; background: #fff; box-shadow: 0 8px 20px rgba(0, 0, 0, 0.2); padding: 10px 12px; display: flex; flex-direction: column; gap: 6px; }
  .mini .win i { height: 5px; border-radius: 3px; background: #e4e3de; width: 70%; }
  .mini .win i.bub { height: 12px; width: 45%; align-self: flex-end; background: #111214; border-radius: 7px 7px 2px 7px; }
  .mini .win i.short { width: 50%; }
  .mini.dark .win, .mini .win.dark { background: #171a21; }
  .mini.dark .win i, .mini .win.dark i { background: #2a2e38; }
  .mini.dark .win i.bub, .mini .win.dark i.bub { background: #eceef3; }
  .mini.auto { background: linear-gradient(90deg, #dfe4ff 0 50%, #1b2140 50% 100%); }
  .mini.auto .win { margin: 22px 10px 14px; }
  .mode-foot { display: flex; justify-content: space-between; align-items: center; padding: 12px 6px 2px; }
  .colours { margin-top: 18px; width: 786px; }
  .colours-head { display: flex; justify-content: space-between; align-items: baseline; }
  .swatches { display: flex; justify-content: space-between; margin-top: 14px; }
  .swatch { display: flex; flex-direction: column; align-items: center; gap: 4px; width: 130px; font-size: 13.5px; }
  .sw { width: 84px; height: 56px; border-radius: 14px; position: relative; box-shadow: 0 0 0 1px var(--wisp-border); margin-bottom: 4px; }
  .sw i { position: absolute; right: 8px; bottom: 8px; width: 14px; height: 14px; border-radius: 50%; box-shadow: 0 0 0 2px rgba(255, 255, 255, 0.7); }
  .large { margin-top: 12px; width: 786px; }

  .ways { display: flex; gap: 18px; margin-top: 26px; align-items: stretch; }
  .way { width: 330px; padding: 22px; display: flex; flex-direction: column; gap: 6px; }
  .way-head { display: flex; justify-content: space-between; align-items: center; }
  .way h2 { font-size: 17px; font-weight: 600; }
  .grow { flex: 1; min-height: 14px; }
  .tag { font-size: 11px; font-weight: 600; color: var(--wisp-text-secondary); background: var(--wisp-surface-sunken); padding: 4px 9px; border-radius: 999px; }
  .tag.good { color: var(--wisp-success-text); background: rgba(60, 203, 127, 0.14); }
  .seg { display: flex; background: var(--wisp-surface-sunken); border-radius: 12px; padding: 3px; gap: 2px; margin: 8px 0 10px; }
  .seg button { flex: 1; font-size: 13px; font-weight: 500; padding: 7px 0; border-radius: 9px; color: var(--wisp-text-secondary); }
  .seg button.on { background: var(--wisp-surface); box-shadow: 0 1px 3px rgba(var(--wisp-shadow-rgb), 0.12); color: var(--wisp-text); font-weight: 600; }
  .key-foot { display: flex; justify-content: space-between; align-items: center; margin-top: 10px; }
  .key-foot .link { margin: 0; }
  .local .label:first-child { margin-top: 0; }
  .local .btn { margin-top: 12px; }
  .code-box { display: flex; flex-direction: column; align-items: center; gap: 6px; background: var(--wisp-surface-sunken); border-radius: 14px; padding: 14px; }
  .code { font-family: "JetBrains Mono Variable", var(--wisp-font-mono); font-size: 24px; font-weight: 700; letter-spacing: 0.08em; }
  .code-box .link { margin-top: 0; }
  .info { margin-top: 18px; width: min(1026px, 100%); background: var(--wisp-surface-sunken); border-radius: 14px; padding: 12px 18px; font-size: 13.5px; line-height: 1.5; color: var(--wisp-text-secondary); display: flex; gap: 12px; align-items: flex-start; }
  .info b { color: var(--wisp-text); }
  .i { width: 20px; height: 20px; border-radius: 50%; background: var(--wisp-surface); display: grid; place-items: center; font-weight: 700; font-size: 12px; color: var(--wisp-text); flex: none; }

  kbd { display: inline-flex; align-items: center; justify-content: center; min-width: 28px; height: 26px; padding: 0 8px; border-radius: 7px; background: var(--wisp-surface); box-shadow: 0 1px 0 #d9d8d2, 0 0 0 1px var(--wisp-border); font-size: 12px; font-weight: 600; vertical-align: 1px; }
  .bar-demo { margin-top: 34px; width: min(720px, 100%); background: var(--wisp-surface); border-radius: 20px; box-shadow: var(--wisp-shadow-window); overflow: hidden; padding-bottom: 8px; transition: opacity 0.2s; }
  .bar-demo.done { opacity: 0.5; }
  .bar-in { display: flex; align-items: center; gap: 12px; padding: 0 20px; height: 62px; border-bottom: 1px solid var(--wisp-border); font-size: 19px; margin-bottom: 8px; }
  .bar-in img { width: 22px; }
  .ghost { color: var(--wisp-dot-gray); }
  .bar-row { display: flex; align-items: center; gap: 12px; padding: 10px 12px; margin: 0 8px; border-radius: 12px; }
  .bar-row > span:nth-child(2) { flex: 1; }
  .bar-row.sel { background: rgba(79, 107, 255, 0.08); }
  .tile { width: 30px; height: 30px; border-radius: 8px; background: linear-gradient(135deg, #8ab4f8, #4f6bff); }
  img.tile { background: #fff; box-shadow: 0 0 0 1px var(--wisp-border); }
  .tips { display: flex; gap: 28px; margin-top: 30px; font-size: 13px; color: var(--wisp-text-tertiary); align-items: center; }

  @media (max-height: 760px) {
    .big-mark { width: 96px; height: 96px; }
    .h1.xl { font-size: 38px; }
    .mini { height: 90px; }
  }
  @media (max-width: 1100px) {
    .ways { flex-direction: column; }
    .way { width: min(480px, 100%); }
    .colours, .large { width: 100%; }
    .modes { flex-wrap: wrap; justify-content: center; }
  }
</style>
