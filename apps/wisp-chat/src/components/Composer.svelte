<script lang="ts">
  // The composer: a soft field with "+" on the left (add a file, folder or
  // picture) and the microphone on the right (section 7). Enter sends,
  // Shift+Enter makes a new line. While Will works, send turns into stop.
  import { open } from "@tauri-apps/plugin-dialog";
  import { onDestroy, tick } from "svelte";
  import { voiceCancel, voiceStart, voiceStop, type Attachment } from "../lib/engine";
  import type { ModelChoice } from "../lib/models";
  import Chips from "./Chips.svelte";
  import ModelPicker from "./ModelPicker.svelte";
  import Icon from "./Icon.svelte";
  import { pop } from "../lib/motion";
  import { menu } from "../lib/a11y.svelte";

  let {
    items = $bindable([]),
    choice = $bindable(),
    previews,
    busy,
    disabled,
    note = "",
    onSend,
    onStop,
    onAdd,
  }: {
    items: Attachment[];
    choice: ModelChoice;
    previews: Record<string, string>;
    busy: boolean;
    disabled: boolean;
    /** Why the box is off, as its placeholder (a Scheduled chat, say). */
    note?: string;
    onSend: (text: string) => void;
    onStop: () => void;
    onAdd: (paths: string[]) => void;
  } = $props();

  let text = $state("");
  let field = $state<HTMLTextAreaElement>();
  let plus = $state<HTMLButtonElement>();
  let done = $state<HTMLButtonElement>();
  let stopWords = $state<HTMLButtonElement>();
  let menuOpen = $state(false);
  let voice = $state<"idle" | "recording" | "transcribing">("idle");
  let voiceError = $state("");
  let seconds = $state(0);
  let timer: ReturnType<typeof setInterval> | undefined;
  let cancelling = $state(false); // Cancel was pressed while transcribing

  const canSend = $derived(!disabled && !busy && voice === "idle" && (text.trim().length > 0 || items.length > 0));

  export function focus() {
    field?.focus();
  }

  /** Put text in the box, ready to finish and send ("Make a scheduled job: "). */
  export async function setText(value: string) {
    text = value;
    await tick();
    grow();
    field?.focus();
    field?.setSelectionRange(value.length, value.length);
  }

  function grow() {
    if (!field) return;
    field.style.height = "auto";
    field.style.height = Math.min(field.scrollHeight, 200) + "px";
  }

  async function send() {
    if (!canSend) return;
    onSend(text);
    text = "";
    await tick();
    grow();
  }

  // The button turned from Send into Stop a moment ago: a double click, a
  // second Enter or a held Enter must not stop the run it just started
  // (A11Y-14). Stop works again after STOP_WAIT_MS.
  const STOP_WAIT_MS = 600;
  let busySince = 0;
  $effect(() => {
    if (busy) busySince = performance.now();
  });
  function sendOrStop(e: MouseEvent) {
    if (!busy) {
      send();
      return;
    }
    if (e.detail > 1 || performance.now() - busySince < STOP_WAIT_MS) return;
    onStop();
  }
  function sendKey(e: KeyboardEvent) {
    // A held Enter repeats the click on every repeat: only its first counts.
    if (e.repeat && e.key === "Enter") e.preventDefault();
  }

  function onKey(e: KeyboardEvent) {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
      e.preventDefault();
      send();
    }
  }

  async function pick(kind: "file" | "folder" | "image") {
    menuOpen = false;
    const picked = await open({
      multiple: kind !== "folder",
      directory: kind === "folder",
      title: kind === "folder" ? "Add a folder" : kind === "image" ? "Add pictures" : "Add files",
      filters: kind === "image" ? [{ name: "Pictures", extensions: ["png", "jpg", "jpeg", "gif", "webp", "bmp"] }] : undefined,
    });
    if (!picked) return;
    onAdd(Array.isArray(picked) ? picked : [picked]);
    focus();
  }

  // The voice parts take the place of the box and its buttons, so focus
  // moves along with them instead of being dropped (A11Y-14): to Done while
  // you talk, to Cancel while the words come, then back to the box.
  async function startVoice() {
    voiceError = "";
    try {
      await voiceStart();
      voice = "recording";
      seconds = 0;
      timer = setInterval(() => seconds++, 1000);
      await tick();
      done?.focus();
    } catch (e) {
      voiceError = String(e);
    }
  }

  async function finishVoice(keep: boolean) {
    clearInterval(timer);
    if (!keep) {
      voice = "idle";
      await tick();
      focus();
      await voiceCancel();
      return;
    }
    voice = "transcribing";
    cancelling = false;
    tick().then(() => stopWords?.focus());
    try {
      const said = await voiceStop();
      // Cancel pressed just as it finished: throw the words away too.
      if (!cancelling) {
        if (said) text = text.trim() ? `${text.trim()} ${said}` : said;
        else voiceError = "Couldn’t hear any words in that recording.";
      }
    } catch (e) {
      // "cancelled": the user threw it away, so there's nothing to say (CHB-19).
      if (!cancelling && String(e) !== "cancelled") voiceError = String(e);
    }
    voice = "idle";
    cancelling = false;
    await tick();
    grow();
    focus();
  }

  /** Throw away the transcription that is running; finishVoice then ends. */
  function cancelTranscribing() {
    cancelling = true;
    voiceCancel().catch(() => {});
  }

  // If the composer goes, the microphone goes off with it, and a
  // transcription stops (CHB-02). The app quitting is handled on the Rust
  // side (voice::stop_now).
  onDestroy(() => {
    clearInterval(timer);
    if (voice !== "idle") voiceCancel().catch(() => {});
  });

  const clock = $derived(`${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`);
  // Said to screen readers by an always-there region; the clock isn't, or
  // it would be read every second (A11Y-04).
  const voiceStatus = $derived(
    voice === "recording" ? "Listening…" : voice === "transcribing" ? "Turning your words into text…" : voiceError,
  );
  const remove = (a: Attachment) => (items = items.filter((i) => i.path !== a.path));
</script>

<div class="composer">
  {#if items.length}
    <div class="attached"><Chips {items} {previews} onRemove={remove} /></div>
  {/if}
  <div class="field" class:recording={voice !== "idle"}>
    <div class="add">
      <button class="ib" bind:this={plus} aria-label="Add a file, folder or picture" aria-haspopup="menu"
        aria-expanded={menuOpen} disabled={disabled || voice !== "idle"} onclick={() => (menuOpen = !menuOpen)}>
        <Icon name="plus" />
      </button>
      {#if menuOpen}
        <!-- A click outside closes the menu; keyboard users have Escape. -->
        <div class="scrim" aria-hidden="true" onclick={() => (menuOpen = false)}></div>
        <div class="menu" role="menu" aria-label="Add to your message" transition:pop
          use:menu={{ onClose: () => (menuOpen = false), returnTo: plus }}>
          <button role="menuitem" onclick={() => pick("file")}><Icon name="file" /> Add files</button>
          <button role="menuitem" onclick={() => pick("folder")}><Icon name="folder" /> Add a folder</button>
          <button role="menuitem" onclick={() => pick("image")}><Icon name="image" /> Add pictures</button>
        </div>
      {/if}
    </div>

    {#if voice === "recording"}
      <div class="voice"><span class="rec"></span> Listening… <span class="clock">{clock}</span></div>
      <button class="ib" aria-label="Throw the recording away" title="Cancel" onclick={() => finishVoice(false)}>
        <Icon name="close" size={12} />
      </button>
      <button class="send" bind:this={done} aria-label="Done talking" title="Done" onclick={() => finishVoice(true)}>
        <Icon name="check" size={14} />
      </button>
    {:else if voice === "transcribing"}
      <div class="voice"><span class="rec off"></span> Turning your words into text…</div>
      <button class="ib" bind:this={stopWords} aria-label="Stop turning the recording into text" title="Cancel"
        aria-disabled={cancelling} onclick={() => !cancelling && cancelTranscribing()}>
        <Icon name="close" size={12} />
      </button>
    {:else}
      <textarea
        bind:this={field}
        bind:value={text}
        rows="1"
        aria-label="Message Will"
        placeholder={note || (disabled ? "Will isn’t ready yet" : "Message Will…")}
        {disabled}
        oninput={grow}
        onkeydown={onKey}
      ></textarea>
      <ModelPicker bind:choice {disabled} />
      <button class="ib" aria-label="Record a voice message" title="Voice message" disabled={disabled}
        onclick={startVoice}>
        <Icon name="mic" />
      </button>
      <!-- One button that turns from Send into Stop and back, so focus
           stays on it (A11Y-14). Waiting, it is aria-disabled, not
           disabled, for the same reason; send() checks canSend. -->
      <button class="send" aria-label={busy ? "Stop Will" : "Send"} title={busy ? "Stop" : "Send"}
        aria-disabled={!busy && !canSend} onclick={sendOrStop} onkeydown={sendKey}>
        {#key busy}
          <span class="glyph" in:pop><Icon name={busy ? "stop" : "send"} size={14} /></span>
        {/key}
      </button>
    {/if}
  </div>
  {#if voice === "transcribing"}
    <p class="hint">This stays on your PC. The first time takes longer while Will gets its speech model.</p>
  {:else if voiceError}<p class="hint error">{voiceError}</p>{/if}
  <p class="sr-only" aria-live="polite">{voiceStatus}</p>
</div>

<style>
  .composer { width: min(680px, 100% - 48px); margin: 0 auto; padding: 10px 0 18px; }
  .attached { margin-bottom: 10px; }
  .field {
    background: var(--wisp-surface-sunken);
    /* A visible 3:1 edge at rest (D-7.02-9); focus swaps it for the ring. */
    box-shadow: inset 0 0 0 1px var(--wisp-control-edge);
    border-radius: var(--wisp-radius-field);
    min-height: 54px;
    display: flex;
    align-items: flex-end;
    gap: 8px;
    padding: 9px 9px 9px 11px;
    transition: box-shadow 0.18s ease-out, background-color 0.18s ease-out;
  }
  /* Focused, the field lifts a little and gets a clear blue ring: the
     ring is the box's focus mark, so it is solid and 2 px (A11Y-06). */
  .field:focus-within {
    background: var(--wisp-surface);
    box-shadow: 0 0 0 2px var(--wisp-focus-ring), 0 8px 24px rgba(var(--wisp-shadow-rgb), 0.08);
  }
  @media (prefers-reduced-motion: reduce) { .field { transition: none; } }
  textarea {
    flex: 1;
    border: 0;
    outline: 0;
    background: transparent;
    resize: none;
    font: inherit;
    color: var(--wisp-text);
    line-height: 1.5;
    padding: 7px 2px;
    max-height: 200px;
  }
  /* The field's ring above shows the focus. */
  textarea:focus-visible { outline: none; }
  textarea::placeholder { color: var(--t3); }
  .ib {
    width: 36px;
    height: 36px;
    flex: none;
    border-radius: var(--wisp-radius-control);
    display: grid;
    place-items: center;
    color: var(--wisp-text-secondary);
  }
  .ib:hover:not(:disabled, [aria-disabled="true"]) { background: rgba(var(--wisp-tint-rgb), 0.06); color: var(--wisp-text); }
  .ib:disabled, .ib[aria-disabled="true"] { opacity: 0.4; cursor: default; }
  .send {
    width: 36px;
    height: 36px;
    flex: none;
    border-radius: 50%;
    background: var(--wisp-text);
    color: var(--wisp-on-primary);
    display: grid;
    place-items: center;
    transition: opacity 0.15s;
  }
  .send:hover:not(:disabled, [aria-disabled="true"]) { background: var(--wisp-primary-button-hover); }
  .send:disabled, .send[aria-disabled="true"] { opacity: 0.22; cursor: default; }
  .glyph { display: grid; place-items: center; }
  .add { position: relative; }
  .scrim { position: fixed; inset: 0; z-index: 4; }
  .menu {
    position: absolute;
    bottom: 44px;
    left: 0;
    transform-origin: bottom left;
    z-index: 5;
    min-width: 190px;
    padding: 6px;
    border-radius: 14px;
    background: var(--wisp-surface);
    box-shadow: var(--wisp-shadow-raised), 0 0 0 1px rgba(var(--wisp-shadow-rgb), 0.04);
    display: flex;
    flex-direction: column;
  }
  .menu button {
    height: 36px;
    padding: 0 10px;
    border-radius: 9px;
    display: flex;
    align-items: center;
    gap: 10px;
    font-size: 14px;
    color: var(--wisp-text);
    text-align: left;
  }
  .menu button:hover, .menu button:focus-visible { background: var(--wisp-surface-sunken); }
  .menu button:focus-visible { outline: none; box-shadow: inset 0 0 0 2px var(--wisp-focus-ring); }
  .voice {
    flex: 1;
    height: 36px;
    display: flex;
    align-items: center;
    gap: 10px;
    font-size: 14px;
    color: var(--wisp-text-secondary);
  }
  .clock { font-variant-numeric: tabular-nums; color: var(--wisp-text); }
  .rec { width: 10px; height: 10px; border-radius: 50%; background: #E5484D; animation: blink 1.2s ease-in-out infinite; }
  .rec.off { background: var(--wisp-accent); }
  @keyframes blink { 50% { opacity: 0.3; } }
  @media (prefers-reduced-motion: reduce) { .rec { animation: none; } }
  .hint { margin-top: 8px; text-align: center; font-size: 12px; color: var(--t3); }
  .hint.error { color: var(--wisp-danger-text); }
</style>
