<script lang="ts">
  // Wisp chat-view (Phase 3.01): one clean chat with Will. No side panels,
  // no options outside the chat (product-spec.md, Part 2).
  import { getCurrentWebview } from "@tauri-apps/api/webview";
  import { getCurrentWindow } from "@tauri-apps/api/window";
  import { onMount, tick } from "svelte";
  import avatar from "./assets/will-avatar.png";
  import Composer from "./components/Composer.svelte";
  import Header from "./components/Header.svelte";
  import UserMessage from "./components/UserMessage.svelte";
  import WillMessage from "./components/WillMessage.svelte";
  import { readApproval, type Approval } from "./lib/approval";
  import { splitAttachments, withAttachments } from "./lib/attachments";
  import {
    answerApproval,
    asEngineError,
    chatTitle,
    describePaths,
    engineStatus,
    imagePreview,
    initialChat,
    loadChat,
    newChatId,
    sendMessage,
    stopRun,
    type Attachment,
    type EngineError,
    type EngineEvent,
  } from "./lib/engine";
  import { loadChoice, type ModelChoice } from "./lib/models";
  import { toolLabel } from "./lib/tools";
  import { addWillText, willApprovals, willText, type Turn, type UserTurn, type WillTurn } from "./lib/turns";

  const win = getCurrentWindow();

  let chatId = $state<string | null>(null);
  let title = $state("New chat");
  let turns = $state<Turn[]>([]);
  let engine = $state<"checking" | "ready" | EngineError>("checking");
  let items = $state<Attachment[]>([]);
  let choice = $state<ModelChoice>(loadChoice());
  let previews = $state<Record<string, string>>({});
  let dropping = $state(false);
  let toast = $state("");
  let maximized = $state(false);
  let scroller: HTMLElement;
  let composer: Composer;
  let nextId = 1;

  const current = $derived(
    turns.findLast((t): t is WillTurn => t.role === "will" && (t.status === "thinking" || t.status === "streaming")),
  );
  const ready = $derived(engine === "ready");

  async function checkEngine() {
    engine = "checking";
    try {
      await engineStatus();
      engine = "ready";
    } catch (e) {
      engine = asEngineError(e);
    }
  }

  async function refreshTitle() {
    if (!chatId) return;
    try {
      const t = await chatTitle(chatId);
      if (t) title = t;
    } catch {
      // keep the old title
    }
  }

  $effect(() => {
    win.setTitle(title === "New chat" ? "Wisp" : `${title} – Wisp`);
  });

  async function openChat(id: string) {
    chatId = id;
    try {
      const chat = await loadChat(id);
      if (chat.title) title = chat.title;
      const loaded: Turn[] = [];
      for (const m of chat.messages) {
        const last = loaded[loaded.length - 1];
        if (m.role === "user") {
          const { text, items } = splitAttachments(m.text);
          loaded.push({ id: nextId++, role: "user", text, items, previews: {} });
        } else if (last?.role === "will") {
          // one answer that used tools is stored as several messages
          last.breakNext = true;
          addWillText(last, m.text);
        } else {
          loaded.push({
            id: nextId++,
            role: "will",
            parts: [{ kind: "text", text: m.text }],
            breakNext: false,
            status: "done",
            activity: null,
          });
        }
      }
      turns = loaded;
      // Pictures that are still on disk get their thumbnails back.
      for (const t of turns) {
        if (t.role !== "user") continue;
        for (const a of t.items.filter((i) => i.kind === "image")) {
          imagePreview(a.path)
            .then((url) => {
              t.previews[a.path] = url;
              scrollDown();
            })
            .catch(() => {});
        }
      }
      await scrollDown(true);
      // once fonts and layout settle, land on the newest message
      requestAnimationFrame(() => scrollDown(true));
      document.fonts?.ready.then(() => scrollDown(true));
    } catch (e) {
      toast = `Couldn’t open that chat. ${asEngineError(e).message}`;
    }
  }

  async function addPaths(paths: string[]) {
    const found = await describePaths(paths);
    for (const a of found) {
      if (items.some((i) => i.path === a.path)) continue;
      items = [...items, a];
      if (a.kind === "image") {
        imagePreview(a.path)
          .then((url) => (previews[a.path] = url))
          .catch((e) => {
            toast = asEngineError(e).message;
            items = items.filter((i) => i.path !== a.path);
          });
      }
    }
  }

  function nearBottom() {
    return !scroller || scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight < 120;
  }

  async function scrollDown(force = false) {
    const stick = force || nearBottom();
    await tick();
    if (stick && scroller) scroller.scrollTop = scroller.scrollHeight;
  }

  function onEvent(turn: WillTurn, e: EngineEvent) {
    const stick = nearBottom();
    switch (e.event) {
      case "message.delta":
        addWillText(turn, String(e.delta ?? ""));
        turn.status = "streaming";
        turn.activity = null;
        break;
      case "tool.started":
        turn.status = "streaming";
        turn.breakNext = true;
        turn.activity = toolLabel(String(e.tool ?? ""));
        break;
      case "tool.completed":
        turn.activity = "Thinking";
        break;
      case "message.interim":
        if (!e.already_streamed && e.text) {
          turn.breakNext = true;
          addWillText(turn, String(e.text));
          turn.breakNext = true;
        }
        break;
      case "approval.request":
        turn.parts.push({ kind: "approval", approval: readApproval(e, turn.runId ?? "") });
        turn.breakNext = false;
        turn.activity = "Waiting for your answer";
        break;
      case "approval.responded":
      case "approval.resolved":
      case "approval.settled": {
        const id = (e.request_id ?? e.prompt_id ?? null) as string | null;
        for (const a of willApprovals(turn)) {
          if (a.state === "open" && (!id || !a.requestId || a.requestId === id)) a.state = "gone";
        }
        turn.activity = "Thinking";
        break;
      }
      case "run.completed": {
        // The deltas already showed the answer; the final text only fills in
        // what a stream may have missed.
        const output = typeof e.output === "string" ? e.output.trim() : "";
        if (output && !willText(turn).includes(output.slice(0, 60))) {
          turn.breakNext = true;
          addWillText(turn, output);
        }
        turn.status = "done";
        turn.activity = null;
        refreshTitle();
        setTimeout(refreshTitle, 4000); // Hermes names a chat just after its first answer
        break;
      }
      case "run.cancelled":
        turn.status = "stopped";
        turn.activity = null;
        break;
      case "run.failed":
      case "run.interrupted":
        turn.status = "error";
        turn.activity = null;
        turn.error = typeof e.error === "string" ? e.error : "Something went wrong. Try again.";
        if (typeof e.output === "string" && e.output.trim() && !willText(turn).trim()) addWillText(turn, e.output);
        break;
    }
    if (stick) scrollDown(true);
  }

  async function send(text: string) {
    if (!chatId) chatId = await newChatId();
    const sent = items;
    const userTurn: UserTurn = { id: nextId++, role: "user", text: text.trim(), items: sent, previews: { ...previews } };
    turns.push(userTurn);
    turns.push({ id: nextId++, role: "will", parts: [], breakNext: false, status: "thinking", activity: null });
    const turn = turns[turns.length - 1] as WillTurn; // the reactive copy
    items = [];
    previews = {};
    await scrollDown(true);
    try {
      const images = sent.filter((a) => a.kind === "image").map((a) => a.path);
      turn.runId = await sendMessage(chatId, withAttachments(text, sent), images, choice, (e) =>
        onEvent(turn, e),
      );
    } catch (e) {
      const err = asEngineError(e);
      turn.status = "error";
      turn.error = err.message;
      if (err.kind !== "failed") engine = err;
    }
  }

  async function stop() {
    if (current?.runId) {
      try {
        await stopRun(current.runId);
      } catch (e) {
        toast = asEngineError(e).message;
      }
    }
  }

  async function answer(a: Approval, choice: "once" | "always" | "deny") {
    a.state = "answering";
    try {
      const took = await answerApproval(a.runId, a.requestId, a.generation, choice);
      a.state = !took ? "gone" : choice === "deny" ? "denied" : choice === "always" ? "always" : "allowed";
      if (current) current.activity = "Thinking";
    } catch (e) {
      a.state = "open";
      toast = asEngineError(e).message;
    }
  }

  $effect(() => {
    if (!toast) return;
    const t = setTimeout(() => (toast = ""), 4000);
    return () => clearTimeout(t);
  });

  onMount(() => {
    const cleanups: Array<() => void> = [];
    (async () => {
      await checkEngine();
      const id = await initialChat();
      if (id && engine === "ready") await openChat(id);
      composer?.focus();
    })();
    getCurrentWebview()
      .onDragDropEvent((e) => {
        if (e.payload.type === "enter" || e.payload.type === "over") dropping = true;
        else if (e.payload.type === "drop") {
          dropping = false;
          if (ready) addPaths(e.payload.paths);
        } else dropping = false;
      })
      .then((un) => cleanups.push(un));
    const syncMax = async () => (maximized = await win.isMaximized());
    syncMax();
    win.onResized(syncMax).then((un) => cleanups.push(un));
    return () => cleanups.forEach((un) => un());
  });
</script>

<div class="window" class:maximized>
  <Header {title} onHarness={() => (toast = "Extended view (harness mode) comes in a later step.")} />

  <main bind:this={scroller}>
    <div class="col" class:empty={turns.length === 0}>
      {#if engine === "checking"}
        <!-- nothing yet: a blank chat for a moment is calmer than a flash -->
      {:else if engine !== "ready" && turns.length === 0}
        <div class="hello">
          <img src={avatar} alt="" />
          {#if engine.kind === "not-set-up"}
            <h2>Will isn’t set up yet</h2>
            <p>Add an AI provider for Will first. Once Will is set up, this chat works right away.</p>
          {:else}
            <h2>Will isn’t running</h2>
            <p>Will’s engine didn’t answer. It may still be starting.</p>
          {/if}
          <button class="pill" onclick={checkEngine}>Try again</button>
        </div>
      {:else if turns.length === 0}
        <div class="hello">
          <img src={avatar} alt="" />
          <h2>What can I do for you?</h2>
          <p>Ask anything, or add a file, folder or picture with <b>+</b>. You can also talk: press the microphone.</p>
        </div>
      {:else}
        {#each turns as turn (turn.id)}
          {#if turn.role === "user"}
            <UserMessage {turn} />
          {:else}
            <WillMessage {turn} onAnswer={answer} />
          {/if}
        {/each}
      {/if}
    </div>
  </main>

  {#if toast}<div class="toast" role="status">{toast}</div>{/if}

  <Composer
    bind:this={composer}
    bind:items
    bind:choice
    {previews}
    busy={!!current}
    disabled={!ready}
    onSend={send}
    onStop={stop}
    onAdd={addPaths}
  />

  {#if dropping}
    <div class="drop"><p>Drop to add to your message</p></div>
  {/if}
</div>

<style>
  /* A white window with 20 px corners (section 7). GNOME draws no frame
     around it; maximised, the corners go square. */
  .window {
    position: relative;
    height: 100%;
    display: flex;
    flex-direction: column;
    background: var(--wisp-surface);
    border-radius: var(--wisp-radius-window);
    box-shadow: inset 0 0 0 1px rgba(17, 18, 20, 0.08);
    overflow: hidden;
  }
  .window.maximized { border-radius: 0; box-shadow: none; }
  main { flex: 1; overflow-y: auto; overflow-x: hidden; scrollbar-gutter: stable both-edges; }
  .col {
    width: min(680px, 100% - 48px);
    min-height: 100%;
    margin: 0 auto;
    padding: 26px 0 10px;
    display: flex;
    flex-direction: column;
    justify-content: flex-end;
    gap: 18px;
  }
  .col.empty { justify-content: center; }
  .hello { text-align: center; display: flex; flex-direction: column; align-items: center; gap: 8px; padding-bottom: 40px; }
  .hello img { width: 72px; height: 72px; border-radius: 50%; box-shadow: 0 0 0 3px #fff, 0 6px 20px rgba(17, 18, 20, 0.15); margin-bottom: 10px; }
  .hello h2 { font-size: 22px; font-weight: 700; letter-spacing: -0.015em; }
  .hello p { max-width: 400px; color: var(--wisp-text-secondary); }
  .pill {
    margin-top: 10px;
    height: 36px;
    padding: 0 18px;
    border-radius: var(--wisp-radius-pill);
    background: var(--wisp-primary-button);
    color: #fff;
    font-size: 14px;
    font-weight: 600;
  }
  .toast {
    position: absolute;
    left: 50%;
    bottom: 96px;
    transform: translateX(-50%);
    max-width: 80%;
    padding: 9px 16px;
    border-radius: var(--wisp-radius-pill);
    background: var(--wisp-text);
    color: #fff;
    font-size: 13px;
    box-shadow: var(--wisp-shadow-raised);
    z-index: 6;
  }
  .drop {
    position: absolute;
    inset: 8px;
    border-radius: 16px;
    border: 2px dashed var(--wisp-accent);
    background: rgba(79, 107, 255, 0.06);
    display: grid;
    place-items: center;
    pointer-events: none;
    z-index: 7;
  }
  .drop p { font-weight: 600; color: var(--accent-text); }
</style>
