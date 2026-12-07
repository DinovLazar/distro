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

  async function startVoice() {
    voiceError = "";
    try {
      await voiceStart();
      voice = "recording";
      seconds = 0;
      timer = setInterval(() => seconds++, 1000);
    } catch (e) {
      voiceError = String(e);
    }
  }

  async function finishVoice(keep: boolean) {
    clearInterval(timer);
    if (!keep) {
      voice = "idle";
      await voiceCancel();
      return;
    }
    voice = "transcribing";
    cancelling = false;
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
  const remove = (a: Attachment) => (items = items.filter((i) => i.path !== a.path));
</script>

<div class="composer">
  {#if items.length}
    <div class="attached"><Chips {items} {previews} onRemove={remove} /></div>
  {/if}
  <div class="field" class:recording={voice !== "idle"}>
    <div class="add">
      <button class="ib" aria-label="Add a file, folder or picture" aria-expanded={menuOpen}
        disabled={disabled || voice !== "idle"} onclick={() => (menuOpen = !menuOpen)}>
        <Icon name="plus" />
      </button>
      {#if menuOpen}
        <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
        <div class="scrim" onclick={() => (menuOpen = false)}></div>
        <div class="menu" role="menu" transition:pop>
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
      <button class="send" aria-label="Done talking" title="Done" onclick={() => finishVoice(true)}>
        <Icon name="check" size={14} />
      </button>
    {:else if voice === "transcribing"}
      <div class="voice"><span class="rec off"></span> Turning your words into text…</div>
      <button class="ib" aria-label="Stop turning the recording into text" title="Cancel" disabled={cancelling}
        onclick={cancelTranscribing}>
        <Icon name="close" size={12} />
      </button>
    {:else}
      <textarea
        bind:this={field}
        bind:value={text}
        rows="1"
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
      {#if busy}
        <button class="send" aria-label="Stop Will" title="Stop" onclick={onStop} in:pop><Icon name="stop" size={14} /></button>
      {:else}
        <button class="send" aria-label="Send" title="Send" disabled={!canSend} onclick={send} in:pop>
          <Icon name="send" size={14} />
        </button>
      {/if}
    {/if}
  </div>
  {#if voice === "transcribing"}
    <p class="hint">This stays on your PC. The first time takes longer while Will gets its speech model.</p>
  {:else if voiceError}<p class="hint error">{voiceError}</p>{/if}
</div>

<style>
  .composer { width: min(680px, 100% - 48px); margin: 0 auto; padding: 10px 0 18px; }
  .attached { margin-bottom: 10px; }
  .field {
    background: var(--wisp-surface-sunken);
    border-radius: var(--wisp-radius-field);
    min-height: 54px;
    display: flex;
    align-items: flex-end;
    gap: 8px;
    padding: 9px 9px 9px 11px;
    transition: box-shadow 0.18s ease-out, background-color 0.18s ease-out;
  }
  /* Focused, the field lifts a little and gets a soft blue halo. */
  .field:focus-within {
    background: var(--wisp-surface);
    box-shadow: 0 0 0 1px rgba(79, 107, 255, 0.5), 0 0 0 4px rgba(79, 107, 255, 0.12), 0 8px 24px rgba(17, 18, 20, 0.08);
  }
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
  .ib:hover:not(:disabled) { background: rgba(17, 18, 20, 0.06); color: var(--wisp-text); }
  .ib:disabled { opacity: 0.4; cursor: default; }
  .send {
    width: 36px;
    height: 36px;
    flex: none;
    border-radius: 50%;
    background: var(--wisp-text);
    color: #fff;
    display: grid;
    place-items: center;
    transition: opacity 0.15s;
  }
  .send:hover:not(:disabled) { background: #2A2C31; }
  .send:disabled { opacity: 0.22; cursor: default; }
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
    box-shadow: var(--wisp-shadow-raised), 0 0 0 1px rgba(17, 18, 20, 0.04);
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
  .hint.error { color: var(--danger); }
</style>
