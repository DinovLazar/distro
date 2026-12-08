<script lang="ts">
  // Phone chat (Phase 4.04): talk to Will from an app you already use.
  // Hermes Agent's gateway does the talking (D-4.01-2); chats from the
  // phone show up in the chat list with the app's name. Telegram and
  // WhatsApp get a guided QR setup, Signal, Discord and Slack a short form
  // (D-4.04-2). Telegram offers the quick QR first, where Hermes's setup
  // service (Nous Research) makes the bot, and a bot you make yourself
  // with BotFather (D-4.04-3). Every app needs someone on its allow list
  // before it can be turned on (D-4.04-8).
  import { onDestroy, onMount, tick } from "svelte";
  import { wispSlide } from "../lib/motion";
  import { openUrl } from "@tauri-apps/plugin-opener";
  import { asEngineError } from "../lib/engine";
  import {
    FIELD_WORDS,
    PHONE_STATE,
    phoneApps,
    phoneCancelSetup,
    phoneForget,
    phoneSave,
    phoneSetEnabled,
    telegramQuickFinish,
    telegramQuickPoll,
    telegramQuickStart,
    whatsappFinish,
    whatsappPoll,
    whatsappStart,
    type PhoneApp,
    type QuickStart,
    type WhatsAppState,
  } from "../lib/harness";
  import Icon from "./Icon.svelte";
  import Switch from "./Switch.svelte";

  let { onSub }: { onSub: (title: string | null) => void } = $props();

  const ABOUT: Record<string, string> = {
    telegram: "Scan a code and Will gets its own Telegram bot.",
    whatsapp: "Link Will like WhatsApp Web, by scanning a code.",
    signal: "Needs signal-cli running on a computer.",
    discord: "A Discord bot you make in the Developer Portal.",
    slack: "A Slack app in your workspace.",
  };
  // Each app's own colour; the tile behind it is that colour at 14% over
  // the theme's surface, so it works in every theme (D-7.04-7).
  const TILE: Record<string, { fg: string; letter: string }> = {
    telegram: { fg: "#1D8BD1", letter: "T" },
    whatsapp: { fg: "#1E9E57", letter: "W" },
    signal: { fg: "#3A66E3", letter: "S" },
    discord: { fg: "#5865F2", letter: "D" },
    slack: { fg: "#9B2C74", letter: "S" },
  };

  let apps = $state<PhoneApp[] | null>(null);
  let problem = $state("");
  // A change saved while Will is busy: it starts working once Will is free
  // and the engine restarts (CHB-07). A calm note, not a problem.
  let waiting = $state("");
  let busy = $state<Record<string, boolean>>({});
  let openId = $state<string | null>(null);
  const open = $derived(apps?.find((a) => a.id === openId) ?? null);

  // The open app's form and setups.
  let values = $state<Record<string, string>>({});
  let saving = $state(false);
  let note = $state<{ tone: string; text: string } | null>(null);
  // The field "Fill in …" points at: marked invalid and tied to the
  // note, which is read out when it appears (A11Y-15).
  let missingKey = $state<string | null>(null);
  const uid = $props.id();
  let manual = $state(false);
  let confirmForget = $state(false);
  let quick = $state<QuickStart | null>(null);
  let quickBot = $state<string | null>(null);
  let wa = $state<WhatsAppState | null>(null);
  let waMode = $state<"self-chat" | "bot">("self-chat");
  let waAllowed = $state("");
  let waSince = 0;
  let timer: ReturnType<typeof setTimeout> | undefined;

  async function load() {
    try {
      apps = await phoneApps();
      problem = "";
    } catch (e) {
      problem = asEngineError(e).message;
      apps ??= [];
    }
  }

  onMount(() => {
    load();
    const t = setInterval(() => {
      if (!openId) load();
    }, 15_000);
    return () => clearInterval(t);
  });
  onDestroy(() => stopSetups());

  function stopSetups() {
    clearTimeout(timer);
    if (quick) phoneCancelSetup("telegram", quick.pairing_id).catch(() => {});
    if (wa && wa.status !== "connected") phoneCancelSetup("whatsapp", wa.pairing_id).catch(() => {});
    quick = null;
    wa = null;
  }

  function show(app: PhoneApp) {
    openId = app.id;
    values = {};
    note = null;
    missingKey = null;
    manual = false;
    confirmForget = false;
    quickBot = null;
    waAllowed = "";
    onSub(app.name);
  }

  /** Called by the panel's back arrow and Esc: true if handled here. */
  export function back(): boolean {
    if (!openId) return false;
    stopSetups();
    openId = null;
    onSub(null);
    load();
    return true;
  }

  async function flip(app: PhoneApp, on: boolean) {
    busy[app.id] = true;
    waiting = "";
    try {
      const wait = await phoneSetEnabled(app.id, on);
      if (wait && openId) note = { tone: "", text: `Saved. ${wait}` };
      else if (wait) waiting = `Saved. ${wait}`;
      await load();
    } catch (e) {
      problem = asEngineError(e).message;
    } finally {
      busy[app.id] = false;
    }
  }

  async function save(app: PhoneApp) {
    const missing = app.fields.find((f) => f.required && !f.set && !values[f.key]?.trim());
    if (missing) {
      note = { tone: "bad", text: `Fill in “${words(missing.key, missing.label).label}”.` };
      missingKey = missing.key;
      await tick();
      document.getElementById(fieldId(missing.key))?.focus();
      return;
    }
    missingKey = null;
    saving = true;
    note = null;
    try {
      const wait = await phoneSave(app.id, values);
      values = {};
      manual = false;
      note = wait ? { tone: "", text: `Saved. ${wait}` } : { tone: "good", text: `Saved. Will is connecting to ${app.name}.` };
      await load();
    } catch (e) {
      note = { tone: "bad", text: asEngineError(e).message };
    } finally {
      saving = false;
    }
  }

  async function forget(app: PhoneApp) {
    saving = true;
    try {
      const wait = await phoneForget(app.id);
      confirmForget = false;
      const gone = wait ? `${app.name}’s settings are gone. ${wait}` : `${app.name} is off and its settings are gone.`;
      // Wisp can't log the linked device out; only the phone can (CHB-27).
      note = {
        tone: "",
        text: app.id === "whatsapp" ? `${gone} On your phone, open WhatsApp › Settings › Linked devices and log out the device linked for Will.` : gone,
      };
      await load();
    } catch (e) {
      note = { tone: "bad", text: asEngineError(e).message };
    } finally {
      saving = false;
    }
  }

  // --- Telegram quick setup ---
  async function startQuick() {
    note = null;
    saving = true;
    try {
      quick = await telegramQuickStart();
      pollQuick();
    } catch (e) {
      note = { tone: "bad", text: asEngineError(e).message };
    } finally {
      saving = false;
    }
  }

  async function pollQuick() {
    if (!quick) return;
    try {
      const s = await telegramQuickPoll(quick.pairing_id);
      if (s.status === "ready" && s.owner_user_id) {
        quickBot = s.bot_username;
        const wait = await telegramQuickFinish(quick.pairing_id, s.owner_user_id);
        quick = null;
        const bot = s.bot_username ? "@" + s.bot_username : "your new bot";
        note = wait ? { tone: "", text: `Done. ${wait} Then say hi to ${bot} in Telegram.` } : { tone: "good", text: `Done. Say hi to ${bot} in Telegram.` };
        await load();
        return;
      }
    } catch (e) {
      note = { tone: "bad", text: asEngineError(e).message };
      quick = null;
      return;
    }
    timer = setTimeout(pollQuick, 2500);
  }

  // --- WhatsApp ---
  // A number just for Will answers only the numbers you add (D-4.04-8);
  // a list saved before counts. Your own number needs none.
  async function startWhatsApp() {
    const saved = open?.fields.some((f) => f.key === "WHATSAPP_ALLOWED_USERS" && f.set) ?? false;
    if (waMode === "bot" && !waAllowed.trim() && !saved) {
      note = { tone: "bad", text: `Fill in “${words("WHATSAPP_ALLOWED_USERS", "").label}”.` };
      // Like a missing field in the form: marked, and the keyboard goes there (A11Y-15).
      missingKey = "WHATSAPP_ALLOWED_USERS";
      await tick();
      document.getElementById(fieldId(missingKey))?.focus();
      return;
    }
    missingKey = null;
    note = null;
    saving = true;
    try {
      wa = await whatsappStart(waMode, waMode === "bot" ? waAllowed : "");
      waSince = Date.now();
      pollWhatsApp();
    } catch (e) {
      note = { tone: "bad", text: asEngineError(e).message };
    } finally {
      saving = false;
    }
  }

  async function pollWhatsApp() {
    if (!wa) return;
    if (wa.status === "connected") {
      try {
        const wait = await whatsappFinish(wa.pairing_id, waMode);
        const who = wa.account_name ?? wa.account_phone;
        const linked = `Linked${who ? ` to ${who}` : ""}.`;
        note = wait
          ? { tone: "", text: `${linked} ${wait}` }
          : {
              tone: "good",
              text:
                waMode === "self-chat"
                  ? `${linked} Talk to Will in WhatsApp’s “Message yourself” chat.`
                  : `${linked} Message that number to talk to Will.`,
            };
        wa = null;
        waAllowed = "";
        await load();
      } catch (e) {
        note = { tone: "bad", text: asEngineError(e).message };
      }
      return;
    }
    if (wa.status === "error" || wa.status === "expired" || wa.status === "cancelled") {
      note = { tone: "bad", text: wa.problem ?? "The code ran out. Try again." };
      wa = null;
      return;
    }
    if (!wa.qr_svg && Date.now() - waSince > 180_000) {
      note = { tone: "bad", text: "WhatsApp didn’t answer. Check the internet connection and try again." };
      stopSetups();
      return;
    }
    timer = setTimeout(async () => {
      if (!wa) return;
      try {
        wa = await whatsappPoll(wa.pairing_id);
      } catch (e) {
        note = { tone: "bad", text: asEngineError(e).message };
        wa = null;
        return;
      }
      pollWhatsApp();
    }, 2000);
  }

  function words(key: string, fallback: string) {
    return FIELD_WORDS[key] ?? { label: fallback, help: "" };
  }

  function setUp(app: PhoneApp) {
    return app.state !== "not-set-up";
  }

  // An app with nobody on its allow list says so, in gray, whatever its
  // state (D-4.04-8).
  function stateWords(app: PhoneApp) {
    return app.needs_allow_list ? "No one allowed yet" : PHONE_STATE[app.state];
  }

  // What to do about it, by what the page offers here. WhatsApp that is off
  // comes back only by linking again, with a new QR code (CHB-27); on your
  // own number, a new link adds that number.
  function allowNote(app: PhoneApp) {
    if (app.id === "whatsapp") {
      if (app.state === "off") return "Link again to turn it on.";
      if (app.mode === "self-chat") return "Link again so Will knows your number.";
      return `Nobody can message Will here until you add numbers under “${words("WHATSAPP_ALLOWED_USERS", "").label}”.`;
    }
    return app.state === "off" ? "Add who may talk to Will to turn it on." : "Nobody can talk to Will here until you add who may.";
  }

  // An app nobody may talk to can't be turned on, so it has no switch
  // while it's off; turning off is never held back (D-4.04-8).
  function canFlip(app: PhoneApp) {
    return setUp(app) && !(app.needs_allow_list && app.state === "off");
  }

  const fieldId = (key: string) => `${uid}-field-${key}`;

  // "Which number": one tab stop, the arrow keys move and choose, like
  // GNOME's own radio buttons (A11Y-13).
  const WA_MODES = ["self-chat", "bot"] as const;
  function modeKeys(e: KeyboardEvent) {
    const step = e.key === "ArrowDown" || e.key === "ArrowRight" ? 1 : e.key === "ArrowUp" || e.key === "ArrowLeft" ? -1 : 0;
    if (!step) return;
    e.preventDefault();
    const i = (WA_MODES.indexOf(waMode) + step + WA_MODES.length) % WA_MODES.length;
    waMode = WA_MODES[i];
    const radios = (e.currentTarget as HTMLElement).parentElement?.querySelectorAll<HTMLElement>('[role="radio"]');
    radios?.[i]?.focus();
  }
</script>

{#snippet form(app: PhoneApp)}
  <form
    class="hp-card"
    transition:wispSlide
    onsubmit={(e) => {
      e.preventDefault();
      save(app);
    }}
  >
    {#each app.fields as f (f.key)}
      {@const w = words(f.key, f.label)}
      <label class="hp-field">
        <span class="hp-label">{w.label}{f.required ? "" : " (optional)"}</span>
        <input
          id={fieldId(f.key)}
          class="hp-input"
          type={f.secret ? "password" : "text"}
          bind:value={values[f.key]}
          aria-invalid={missingKey === f.key}
          aria-describedby={missingKey === f.key ? `${uid}-alert` : undefined}
          oninput={() => {
            if (missingKey === f.key) missingKey = null;
          }}
          placeholder={f.set ? `Saved${f.preview && !f.secret ? `: ${f.preview}` : ""}. Type to change` : (w.placeholder ?? "")}
          autocomplete="off"
          spellcheck="false"
        />
        <span class="hp-sub help">
          {w.help || f.help}
          {#if f.url}<button type="button" class="inline-link" onclick={() => openUrl(f.url!)}>Open</button>{/if}
        </span>
      </label>
    {/each}
    <div class="hp-actions">
      <button type="submit" class="hp-btn blue" disabled={saving}>{saving ? "Saving…" : setUp(app) ? "Save" : "Save and turn on"}</button>
    </div>
  </form>
{/snippet}

{#if open}
  {@const app = open}
  <div class="hp">
    <div class="head">
      <span class="tile big" style="background: color-mix(in srgb, {TILE[app.id]?.fg} 14%, var(--wisp-surface)); color: {TILE[app.id]?.fg}">{TILE[app.id]?.letter}</span>
      <span class="hp-row-text">
        <span class="hp-name">{app.name}</span>
        <span class="state {app.needs_allow_list ? 'off' : app.state}"><span class="dot"></span>{stateWords(app)}</span>
      </span>
      {#if canFlip(app)}
        <Switch on={app.state !== "off"} busy={busy[app.id]} label="Use {app.name}" onChange={(on) => flip(app, on)} />
      {/if}
    </div>
    {#if app.needs_allow_list}<p class="hp-note">{allowNote(app)}</p>{/if}
    {#if app.problem}<p class="hp-note bad">{app.problem}</p>{/if}
    <!-- Always there while the app's page is open, so a note is read out
         when it appears: problems at once, the rest politely (A11Y-15). -->
    <div id="{uid}-alert" class="hp-live" role="alert">{#if note?.tone === "bad"}<p class="hp-note bad">{note.text}</p>{/if}</div>
    <div class="hp-live" role="status">{#if note && note.tone !== "bad"}<p class="hp-note {note.tone}">{note.text}</p>{/if}</div>

    {#if app.id === "telegram"}
      {#if quick}
        <div class="hp-card qr-card" transition:wispSlide>
          {#if quick.qr_svg}<div class="qr" role="img" aria-label="QR code to scan with your phone">{@html quick.qr_svg}</div>{/if}
          <p class="steps">Scan this with your phone’s camera, or open it here, then press <b>Start</b> in Telegram. Telegram asks you to confirm the new bot.</p>
          <div class="hp-actions">
            <button class="hp-btn" onclick={stopSetups}>Cancel</button>
            <button class="hp-btn blue" onclick={() => openUrl(quick!.link)}>Open Telegram</button>
          </div>
          <div class="hp-loading"><span class="hp-spin"></span>Waiting for Telegram…</div>
        </div>
      {:else if !setUp(app) && !manual}
        <div class="hp-card">
          <span class="hp-name">Quick setup</span>
          <p class="hp-sub">Will gets a bot of its own and only you can talk to it. Hermes’s setup service (Nous Research) makes the bot for you; the bot’s key passes through it once.</p>
          <button class="hp-btn blue" disabled={saving} onclick={startQuick}>{saving ? "Starting…" : "Make Will’s bot"}</button>
        </div>
      {/if}
      {#if !quick}
        {#if manual || setUp(app)}
          {#if !setUp(app)}
            <p class="hp-sub pad">In Telegram, message <button class="inline-link" onclick={() => openUrl("https://t.me/BotFather")}>@BotFather</button>, send <code>/newbot</code>, pick a name, and paste the token it gives you here.</p>
          {/if}
          {@render form(app)}
        {:else}
          <button class="hp-link" onclick={() => (manual = true)}><Icon name="compose" size={13} /><span>Or make the bot yourself with BotFather</span></button>
        {/if}
      {/if}
    {:else if app.id === "whatsapp"}
      {#if wa}
        <div class="hp-card qr-card" transition:wispSlide>
          {#if wa.qr_svg}
            <div class="qr" role="img" aria-label="QR code to scan with your phone">{@html wa.qr_svg}</div>
            <p class="steps">On your phone: WhatsApp › <b>Settings</b> › <b>Linked devices</b> › <b>Link a device</b>, then scan this.</p>
          {:else}
            <div class="hp-loading"><span class="hp-spin"></span>Getting WhatsApp ready… The first time takes about a minute.</div>
          {/if}
          <div class="hp-actions"><button class="hp-btn" onclick={stopSetups}>Cancel</button></div>
        </div>
      {:else}
        <!-- Only while it's on: saving never turns WhatsApp on, and one
             that is off links again (CHB-27). -->
        {#if setUp(app) && app.needs_allow_list && app.mode !== "self-chat" && app.state !== "off"}
          {@render form(app)}
        {/if}
        <div class="hp-card">
          <span class="hp-name">{setUp(app) ? "Link again" : "Link WhatsApp"}</span>
          <div class="choices" role="radiogroup" aria-label="Which number">
            <button
              role="radio"
              aria-checked={waMode === "self-chat"}
              tabindex={waMode === "self-chat" ? 0 : -1}
              class="choice"
              class:on={waMode === "self-chat"}
              onclick={() => (waMode = "self-chat")}
              onkeydown={modeKeys}
            >
              <span class="hp-name">My own number</span>
              <span class="hp-sub">Talk to Will in “Message yourself”. Nobody else can.</span>
            </button>
            <button
              role="radio"
              aria-checked={waMode === "bot"}
              tabindex={waMode === "bot" ? 0 : -1}
              class="choice"
              class:on={waMode === "bot"}
              onclick={() => (waMode = "bot")}
              onkeydown={modeKeys}
            >
              <span class="hp-name">A number just for Will</span>
              <span class="hp-sub">Use a second phone number. Only the numbers you add can message Will.</span>
            </button>
          </div>
          {#if waMode === "bot"}
            {@const w = words("WHATSAPP_ALLOWED_USERS", "")}
            {@const saved = app.fields.find((f) => f.key === "WHATSAPP_ALLOWED_USERS" && f.set)}
            <label class="hp-field">
              <span class="hp-label">{w.label}</span>
              <input
                id={fieldId("WHATSAPP_ALLOWED_USERS")}
                class="hp-input"
                type="text"
                bind:value={waAllowed}
                aria-invalid={missingKey === "WHATSAPP_ALLOWED_USERS"}
                aria-describedby={missingKey === "WHATSAPP_ALLOWED_USERS" ? `${uid}-alert` : undefined}
                oninput={() => {
                  if (missingKey === "WHATSAPP_ALLOWED_USERS") missingKey = null;
                }}
                placeholder={saved ? `Saved${saved.preview ? `: ${saved.preview}` : ""}. Type to change` : (w.placeholder ?? "")}
                autocomplete="off"
                spellcheck="false"
              />
              <span class="hp-sub help">{w.help}</span>
            </label>
          {/if}
          <button class="hp-btn blue" disabled={saving} onclick={() => startWhatsApp()}>{saving ? "Starting…" : "Show the QR code"}</button>
        </div>
      {/if}
    {:else}
      {@render form(app)}
    {/if}

    {#if setUp(app) && !quick && !wa}
      {#if confirmForget}
        <div class="hp-note">
          Turn {app.name} off and forget its settings?
          <div class="hp-actions" style="margin-top: 8px">
            <button class="hp-btn small" onclick={() => (confirmForget = false)}>Cancel</button>
            <button class="hp-btn small red" disabled={saving} onclick={() => forget(app)}>Forget</button>
          </div>
        </div>
      {:else}
        <button class="hp-link danger" onclick={() => (confirmForget = true)}><Icon name="trash" size={13} /><span>Forget {app.name}</span></button>
      {/if}
    {/if}
  </div>
{:else}
  <div class="hp">
    <p class="hp-intro">Talk to Will from your phone, through an app you already use. Those chats show up with the rest.</p>
    {#if problem}<p class="hp-note bad">{problem}</p>{/if}
    {#if waiting}<p class="hp-note">{waiting}</p>{/if}
    {#if apps === null}
      <div class="hp-loading"><span class="hp-spin"></span>Starting Will’s settings…</div>
    {:else}
      <div class="hp-list">
        {#each apps as app (app.id)}
          <!-- The row is a real button that opens the app's page, so the
               keyboard and Orca can set an app up; its switch sits beside
               it, not inside it (A11Y-03, CHF-13). -->
          <div class="hp-item app-item">
            <button class="hp-row click app" onclick={() => show(app)}>
              <span class="tile" aria-hidden="true" style="background: color-mix(in srgb, {TILE[app.id]?.fg} 14%, var(--wisp-surface)); color: {TILE[app.id]?.fg}">{TILE[app.id]?.letter}</span>
              <span class="hp-row-text">
                <span class="hp-name">{app.name}</span>
                {#if setUp(app)}
                  <span class="state {app.needs_allow_list ? 'off' : app.state}"><span class="dot"></span>{stateWords(app)}</span>
                {:else}
                  <span class="hp-sub">{ABOUT[app.id]}</span>
                {/if}
              </span>
              {#if !canFlip(app)}
                <span class="go" aria-hidden="true"><Icon name="next" size={12} /></span>
              {/if}
            </button>
            {#if canFlip(app)}
              <span class="hp-switch">
                <Switch on={app.state !== "off"} busy={busy[app.id]} label="Use {app.name}" onChange={(on) => flip(app, on)} />
              </span>
            {/if}
          </div>
        {/each}
      </div>
      <p class="hp-sub pad">Only people you allow can talk to Will. Will asks the same questions on the phone as on the PC before it acts.</p>
    {/if}
  </div>
{/if}

<style>
  .app { align-items: center; }
  .app-item { align-items: center; }
  .app-item > .hp-switch { padding: 0 8px 0 0; }
  .tile {
    width: 30px;
    height: 30px;
    flex: none;
    border-radius: 9px;
    display: grid;
    place-items: center;
    font-size: 14px;
    font-weight: 700;
  }
  .tile.big { width: 40px; height: 40px; border-radius: 12px; font-size: 18px; }
  .go { color: var(--t3); display: grid; place-items: center; }
  .head { display: flex; align-items: center; gap: 12px; padding: 0 6px 4px; }
  .state { display: inline-flex; align-items: center; gap: 6px; font-size: 12px; color: var(--t3); }
  .dot { width: 7px; height: 7px; border-radius: 50%; background: var(--wisp-dot-gray); }
  .state.on .dot { background: var(--wisp-dot-green); }
  .state.on { color: var(--wisp-success-text); }
  .state.connecting .dot { background: #fff; box-shadow: 0 0 0 1.5px var(--wisp-control-edge); } /* 3:1 ring, A11Y-09 */
  .state.problem .dot { background: var(--danger); }
  .state.problem { color: var(--wisp-danger-text); }
  .qr-card { align-items: center; text-align: center; }
  .qr { width: 200px; height: 200px; border-radius: 10px; overflow: hidden; box-shadow: 0 0 0 1px var(--wisp-border); }
  .qr :global(svg) { width: 100%; height: 100%; display: block; }
  .steps { font-size: 12.5px; line-height: 1.5; color: var(--wisp-text-secondary); }
  .qr-card .hp-actions { align-self: stretch; justify-content: center; }
  .choices { display: flex; flex-direction: column; gap: 6px; }
  .choice {
    display: flex;
    flex-direction: column;
    gap: 2px;
    text-align: left;
    padding: 8px 10px;
    border-radius: var(--wisp-radius-control);
    box-shadow: 0 0 0 1px var(--wisp-border);
  }
  .choice.on { box-shadow: 0 0 0 2px var(--wisp-accent); background: rgba(var(--wisp-accent-rgb), 0.04); }
  .choice .hp-name { font-size: 13px; }
  .help { padding: 0 2px; }
  .pad { padding: 0 8px; line-height: 1.5; }
  .inline-link { color: var(--accent-text); font-size: inherit; font-weight: 500; padding: 0; }
  .inline-link:hover { text-decoration: underline; }
  code { font-family: var(--wisp-font-mono, "JetBrains Mono", monospace); font-size: 11.5px; }
  .hp-link.danger { color: var(--wisp-danger-text); }
  .hp-link.danger:hover { background: rgba(194, 65, 45, 0.08); }
</style>
