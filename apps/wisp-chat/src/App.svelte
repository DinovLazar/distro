<script lang="ts">
  // Wisp chat-view (Phase 3.01): one clean chat with Will. No side panels,
  // no options outside the chat (product-spec.md, Part 2).
  // Linked chats (Phase 3.02): any chat, however it was started, opens here,
  // live if Will is still on it; the chat list shows them all (D-3.02-1);
  // and the taskbar dots follow the chats started here (D-3.02-2).
  // Switch button (Phase 3.03): the top-left button turns chat-view into
  // extended-view, whose two panels pop out on both sides of the chat:
  // all chats on the left, the harness parts on the right (D-3.03-1, 2).
  // Side panels (Phase 4.01): projects above the chats on the left; on the
  // right the harness parts in groups, each opening as a page inside the
  // panel while the chat stays in the middle (D-4.01-1 to 3).
  // Old chats and projects (Phase 4.02): a project is a folder with its
  // chats (D-4.02-1); its page opens inside the left panel, with its own
  // New chat, and chats move in and out from their menus (D-4.02-2).
  import { getCurrentWebview } from "@tauri-apps/api/webview";
  import { getCurrentWindow } from "@tauri-apps/api/window";
  import { onMount, tick, untrack } from "svelte";
  import avatar from "./assets/will-avatar.png";
  import { fade } from "svelte/transition";
  import { MOTION, pop, reducedMotion, rise, wispFly } from "./lib/motion";
  import ChatList from "./components/ChatList.svelte";
  import Composer from "./components/Composer.svelte";
  import HarnessPanel from "./components/HarnessPanel.svelte";
  import Header from "./components/Header.svelte";
  import Icon from "./components/Icon.svelte";
  import ProjectList from "./components/ProjectList.svelte";
  import ProjectPage from "./components/ProjectPage.svelte";
  import SafetyBanner from "./components/SafetyBanner.svelte";
  import IntroCard from "./components/IntroCard.svelte";
  import TaughtSkill from "./components/TaughtSkill.svelte";
  import UserMessage from "./components/UserMessage.svelte";
  import AutomationBar from "./components/AutomationBar.svelte";
  import WillMessage from "./components/WillMessage.svelte";
  import { readApproval, type Approval } from "./lib/approval";
  import { OUTCOME } from "./components/ApprovalCard.svelte";
  import { announce, firstSentence, live } from "./lib/a11y.svelte";
  import { splitAttachments, withAttachments } from "./lib/attachments";
  import {
    answerApproval,
    asEngineError,
    chatTitle,
    describePaths,
    engineStatus,
    followRun,
    unfollowRuns,
    imagePreview,
    launch,
    listChats,
    loadChat,
    newChatId,
    renameChat,
    sendMessage,
    runStatus,
    stopRun,
    undoLastTurn,
    chatAutomation,
    type ChatAutomation,
    type Attachment,
    type ChatSummary,
    type EngineError,
    type EngineEvent,
  } from "./lib/engine";
  import { chatName, whenLabel } from "./lib/chats";
  import { recordingTaught, setAutonomyLevel, setMemory, type Lesson } from "./lib/harness";
  import {
    aboutLine,
    firstJobs,
    INTRO_STEPS,
    introSaveAbout,
    introSaveStyle,
    introSaveUses,
    introTexts,
    LEVELS,
    markDone,
    onboardingStart,
    practiceAnswer,
    setIntroChat,
    startPractice,
    usesLine,
    type IntroStep,
  } from "./lib/onboarding";
  import { growForPanels, PANEL, shrinkAfterPanels } from "./lib/extend";
  import { shellActiveRun, shellFocusChat, shellStarted, shellViewing } from "./lib/link";
  import { bindSkillUndo, prepareSkillUndo } from "./lib/taught";
  import { loadChoice, type ModelChoice } from "./lib/models";
  import { listProjects, moveChat, projectOf, shortPath, type Project } from "./lib/projects";
  import { toolLabel } from "./lib/tools";
  import { addWillText, willApprovals, willText, type Turn, type UserTurn, type WillTurn } from "./lib/turns";

  // Meet Will (Phase 7.06, D-7.06-6): straight after the first-run setup
  // (Root), or with `wisp-chat --intro`.
  let { intro = false }: { intro?: boolean } = $props();

  const win = getCurrentWindow();

  let extended = $state(false); // extended-view's panels are out
  let leaving = $state(false); // the panels are fading before they close
  let switching = false;
  let pinned = $state<number | null>(null); // the chat's width while the window resizes
  let center: HTMLElement;
  let stamp = $state(0); // tells the chat list to reload
  let chatId = $state<string | null>(null);
  let recent = $state<ChatSummary[]>([]);
  let focused = $state(true);
  let opening = $state(false);
  let slowOpen = $state(false); // opening takes long enough to show placeholders
  // Each open of a chat gets its own number: a later open, or New chat,
  // wins over one still loading (CHF-02).
  let openSeq = 0;
  let scrolled = $state(false); // the chat runs under the header
  let behind = $state(false); // scrolled up, away from the newest message
  let title = $state("New chat");
  let turns = $state<Turn[]>([]);
  let engine = $state<"checking" | "ready" | EngineError>("checking");
  let rechecking = $state(false); // a quiet look at Will is on its way
  let items = $state<Attachment[]>([]);
  let recordingToOpen = $state<string | null>(null);
  let choice = $state<ModelChoice>(loadChoice());
  let previews = $state<Record<string, string>>({});
  let dropping = $state(false);
  // A short note at the bottom. Notes go after 4 s; problems stay until
  // dismissed or replaced, so slow readers don't lose them (A11Y-15).
  let toast = $state<{ text: string; error: boolean } | null>(null);
  let maximized = $state(false);
  let scroller: HTMLElement;
  let composer = $state<Composer>();
  let nextId = 1;
  // Turns from this id on arrived while the chat was open: they rise in.
  let liveFrom = $state(Infinity);
  let projects = $state<Project[]>([]);
  let shownProject = $state<string | null>(null); // a project's page in the left panel
  let newIn = $state<string | null>(null); // a new chat that will start in this project

  // The project of the chat on screen, or of the new chat about to start.
  const chatProject = $derived(chatId ? projectOf(projects, chatId) : (projects.find((p) => p.id === newIn) ?? null));
  const pageProject = $derived(projects.find((p) => p.id === shownProject) ?? null);

  // The projects file couldn't be read: say so once, not on every reload,
  // and keep the old list rather than show none (CHB-05).
  let projectsProblem = "";
  async function loadProjects() {
    try {
      projects = await listProjects();
      projectsProblem = "";
    } catch (e) {
      const message = String(e);
      if (message !== projectsProblem) problem(message);
      projectsProblem = message;
    }
  }

  // A chat was renamed, pinned, moved or deleted, or a project changed.
  function changed() {
    loadProjects();
    stamp++;
    refreshTitle();
  }

  function deleted(id: string) {
    if (id === chatId) newChat(newIn);
  }

  // Back from a project's page: focus lands on its row in the list, or on
  // New chat if the project was removed, not on the page (A11Y-14).
  async function closeProject() {
    const id = shownProject;
    shownProject = null;
    await tick();
    const panel = document.querySelector(".panel.left");
    const row = id ? panel?.querySelector<HTMLElement>(`[data-project="${CSS.escape(id)}"]`) : null;
    (row ?? panel?.querySelector<HTMLElement>(".new-chat"))?.focus();
  }

  // The new-chat screen says hello by the time of day and offers a few
  // first things to ask, for people who don't know where to start.
  const hour = new Date().getHours();
  const greeting = hour >= 5 && hour < 12 ? "Good morning" : hour >= 12 && hour < 18 ? "Good afternoon" : "Good evening";
  const STARTERS: { icon: string; text: string }[] = [
    { icon: "folder", text: "Tidy up my Downloads folder" },
    { icon: "search", text: "Why is my computer slow?" },
    { icon: "clock", text: "Every morning at 8, tell me the weather" },
  ];

  const current = $derived(
    turns.findLast((t): t is WillTurn => t.role === "will" && (t.status === "thinking" || t.status === "streaming")),
  );
  const ready = $derived(engine === "ready");
  // A run of a scheduled job (Phase 4.03) is its own chat, and Hermes
  // keeps it read-only.
  const scheduled = $derived(!!chatId?.startsWith("cron_"));

  // A quiet check looks again without blanking the chat: for the re-checks
  // while Will is away, and the Try again beside an open chat (CHF-03).
  async function checkEngine(quiet = false) {
    if (quiet && rechecking) return;
    if (quiet) rechecking = true;
    else engine = "checking";
    try {
      await engineStatus();
      engine = "ready";
    } catch (e) {
      engine = asEngineError(e);
    } finally {
      if (quiet) rechecking = false;
    }
  }

  // While Will is away, look again quietly: after 2, 4, 8 and 16 seconds,
  // then every 30, and whenever the window gets focus (CHF-03).
  const away = $derived(engine !== "ready" && engine !== "checking");
  $effect(() => {
    if (!away) return;
    let tries = 0;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let stopped = false;
    const next = () => {
      const wait = tries < 4 ? 2000 * 2 ** tries : 30000;
      tries++;
      timer = setTimeout(async () => {
        await checkEngine(true);
        if (!stopped) next();
      }, wait);
    };
    next();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  });

  // A chat this window was opened for (--chat) while Will wasn't ready
  // opens once he is (CHF-03).
  let pendingStart: { chat: string; run: string | null } | null = null;
  let launched = false;
  async function whenReady() {
    if (!launched || engine !== "ready") return;
    if (introWanted) {
      await startIntro();
    } else if (pendingStart) {
      const { chat, run } = pendingStart;
      pendingStart = null;
      await openChat(chat, run);
    } else if (!chatId) loadRecent();
  }
  $effect(() => {
    if (ready) untrack(whenReady);
  });

  async function refreshTitle() {
    if (!chatId) return;
    try {
      const t = await chatTitle(chatId);
      if (t && t !== title) {
        title = t;
        stamp++;
      }
    } catch {
      // keep the old title
    }
  }

  $effect(() => {
    win.setTitle(title === "New chat" ? "Wisp" : `${title} – Wisp`);
  });

  // Tell the taskbar dots what this window shows: an answer on screen
  // counts as seen, and its questions ask here instead of in a popup.
  $effect(() => {
    shellViewing(chatId ?? "", focused);
  });

  function newChat(project: string | null = null) {
    unfollowRuns().catch(() => {});
    // A chat still opening stops there: its history won't land here (CHF-02).
    openSeq++;
    opening = false;
    slowOpen = false;
    pendingStart = null;
    newIn = project;
    chatId = null;
    introOn = false;
    introStep = null;
    title = "New chat";
    turns = [];
    liveFrom = Infinity;
    items = [];
    previews = {};
    loadRecent();
    composer?.focus();
  }

  // The switch button. The window grows (or shrinks) by a panel's width on
  // both sides while the chat keeps its width, so it stays put on screen;
  // the panels slide in once there is room, and fade before it goes.
  async function setExtended(on: boolean) {
    if (switching || on === extended) return;
    switching = true;
    try {
      if (on) {
        pinned = center?.clientWidth ?? null;
        await growForPanels();
        extended = true;
        pinned = null;
      } else {
        leaving = true;
        await new Promise((r) => setTimeout(r, 140));
        pinned = center?.clientWidth ?? null;
        extended = false;
        leaving = false;
        await shrinkAfterPanels();
        pinned = null;
      }
    } finally {
      switching = false;
    }
    if (!on) composer?.focus();
  }

  // A chat picked in the list: its own window if another one shows it.
  async function pick(id: string) {
    if (id !== chatId && (await shellFocusChat(id))) return;
    if (id !== chatId || current) await openChat(id);
    else scrollDown(true);
  }

  // A few recent chats under the hello on the new-chat screen.
  async function loadRecent() {
    try {
      recent = (await listChats(0, 3)).chats;
    } catch {
      recent = [];
    }
  }

  async function openChat(id: string, run: string | null = null) {
    const mine = ++openSeq;
    await unfollowRuns();
    if (mine !== openSeq) return;
    pendingStart = null;
    chatId = id;
    newIn = null;
    introOn = false;
    introStep = null;
    title = "New chat";
    turns = [];
    liveFrom = Infinity;
    opening = true;
    slowOpen = false;
    const slow = setTimeout(() => mine === openSeq && opening && (slowOpen = true), 220);
    try {
      // Is Will still on this chat? Then follow it live after the history.
      run ??= await shellActiveRun(id);
      const live = run ? await runStatus(run).catch(() => null) : null;
      const following = live?.live && (!live.session_id || live.session_id === id) ? run : null;
      const chat = await loadChat(id);
      if (mine !== openSeq) return; // another chat was picked meanwhile
      if (chat.title) title = chat.title;
      let messages = chat.messages;
      if (following) {
        // The running answer replays from its start: drop what Hermes has
        // already saved of it, after the newest message from the user.
        const lastUser = messages.findLastIndex((m) => m.role === "user");
        messages = messages.slice(0, lastUser + 1);
      }
      const loaded: Turn[] = [];
      for (const m of messages) {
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
      if (following) {
        loaded.push({ id: nextId++, role: "will", parts: [], breakNext: false, status: "thinking", activity: null, runId: following });
      }
      turns = loaded;
      if (following) {
        const turn = turns[turns.length - 1] as WillTurn; // the reactive copy
        followRun(following, (e) => {
          if (mine === openSeq) onEvent(turn, e);
        }).catch((e) => {
          turn.status = "error";
          turn.error = asEngineError(e).message;
        });
      }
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
      if (mine === openSeq) problem(`Couldn’t open that chat. ${asEngineError(e).message}`);
    } finally {
      clearTimeout(slow);
      if (mine === openSeq) {
        opening = false;
        slowOpen = false;
      }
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
            problem(asEngineError(e).message);
            items = items.filter((i) => i.path !== a.path);
          });
      }
    }
  }

  function nearBottom() {
    return !scroller || scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight < 120;
  }

  async function scrollDown(force = false, smooth = false) {
    const stick = force || nearBottom();
    await tick();
    if (!stick || !scroller) return;
    if (smooth && !reducedMotion()) scroller.scrollTo({ top: scroller.scrollHeight, behavior: "smooth" });
    else scroller.scrollTop = scroller.scrollHeight;
  }

  function onScroll() {
    scrolled = scroller.scrollTop > 2;
    behind = scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight > 240;
  }

  // Runs already said to be thinking, and runs that took steps (tools,
  // questions: their first words aren't the answer), by turn. Screen
  // readers hear a run's start and end, never each word (A11Y-04, CHF-15).
  const saidThinking = new Set<number>();
  const usedTools = new Set<number>();

  function onEvent(turn: WillTurn, e: EngineEvent) {
    const stick = nearBottom();
    // Only the chat on screen speaks; a run left behind in another chat doesn't.
    const here = turns.some((t) => t.id === turn.id);
    const thinking = () => {
      if (here && !saidThinking.has(turn.id)) announce("Will is thinking");
      saidThinking.add(turn.id);
    };
    switch (e.event) {
      case "message.delta":
        thinking();
        addWillText(turn, String(e.delta ?? ""));
        turn.status = "streaming";
        turn.activity = null;
        break;
      case "tool.started":
        thinking();
        usedTools.add(turn.id);
        turn.status = "streaming";
        turn.breakNext = true;
        turn.activity = toolLabel(String(e.tool ?? ""));
        break;
      case "tool.completed":
        turn.activity = "Thinking";
        // Will made (or took back) a project for this chat (Phase 6.02):
        // show it in the left panel and the chat's header at once.
        if (e.tool === "wisp_project") loadProjects();
        break;
      case "message.interim":
        usedTools.add(turn.id);
        if (!e.already_streamed && e.text) {
          turn.breakNext = true;
          addWillText(turn, String(e.text));
          turn.breakNext = true;
        }
        break;
      case "approval.request": {
        usedTools.add(turn.id);
        const approval = readApproval(e, turn.runId ?? "");
        turn.parts.push({ kind: "approval", approval });
        turn.breakNext = false;
        turn.activity = "Waiting for your answer";
        // The card takes focus on Deny itself, unless your keyboard is in a
        // text box or elsewhere outside the chat (D-2.05-9).
        if (here) announce(`Will needs your yes: ${approval.title}`, "assertive");
        break;
      }
      case "approval.responded":
      case "approval.resolved":
      case "approval.settled": {
        const id = (e.request_id ?? e.prompt_id ?? null) as string | null;
        // Answered here, over the dots, or before this window followed the
        // chat: show the answer when the engine says what it was.
        const answered = e.choice === "deny" ? "denied" : e.choice === "always" ? "always" : e.choice === "once" ? "allowed" : "gone";
        let closed = false;
        for (const a of willApprovals(turn)) {
          if (a.state === "open" && (!id || !a.requestId || a.requestId === id)) {
            a.state = answered;
            closed = true;
          }
        }
        // A question still open here was answered elsewhere, or went. With
        // focus on its buttons, the card moves focus to the outcome, which
        // is read then: no need to say it twice.
        if (here && closed && !document.activeElement?.closest("[data-approval]")) announce(OUTCOME[answered]);
        turn.activity = "Thinking";
        break;
      }
      case "run.completed": {
        // The deltas already showed the answer; the final text only fills in
        // what a stream may have missed.
        const output = typeof e.output === "string" ? e.output.trim() : "";
        if (output && !willText(turn).endsWith(output)) {
          const last = turn.parts.findLast((p) => p.kind === "text");
          if (last?.kind === "text" && output.startsWith(last.text.trim())) last.text = output;
          else { turn.breakNext = true; addWillText(turn, output); }
        }
        turn.status = "done";
        turn.activity = null;
        if (here) {
          // A plain answer's first sentence too, when no step came first.
          const start = usedTools.has(turn.id) ? "" : firstSentence(willText(turn));
          announce(start ? `Will answered: ${start}` : "Will answered");
        }
        stamp++;
        loadProjects(); // Will may have made a project in a chat started elsewhere
        refreshTitle();
        setTimeout(refreshTitle, 4000); // Hermes names a chat just after its first answer
        introAdvance(turn, false);
        break;
      }
      case "run.cancelled":
        turn.status = "stopped";
        turn.activity = null;
        if (here) announce("Stopped");
        introAdvance(turn, true);
        break;
      case "run.failed":
      case "run.interrupted":
        turn.status = "error";
        turn.activity = null;
        turn.error = typeof e.error === "string" ? e.error : "Something went wrong. Try again.";
        if (typeof e.output === "string" && e.output.trim() && !willText(turn).trim()) addWillText(turn, e.output);
        if (here) announce(`Will hit a problem: ${turn.error}`, "assertive");
        introAdvance(turn, true);
        break;
    }
    if (stick) scrollDown(true);
  }

  // --- Meet Will (D-7.06-6, D-7.06-7) -----------------------------------
  // Wisp's own greeting comes first; then for each answer picked on a card
  // Wisp saves it in ~/Will (or Settings), sends it as the person's message,
  // and Will, told what to say next, reacts and asks the next question.
  // If Will can't answer, Wisp asks in its own words, so it never sticks.
  let introWanted = false;
  // From the desktop tour (D-7.06-8): the chat whose dot already shows, and
  // the first message the user sent from the Super bar.
  let introFrom: { chat: string | null; hello: string | null } = { chat: null, hello: null };
  let introOn = $state(false); // the chat on screen is Meet Will
  // Will's practice question is showing as a notification (D-7.06-9, D-2.05-10).
  let practicing = $state(false);
  let practiceSkipped = false;
  let introStep = $state<IntroStep | "jobs" | null>(null);
  let introName = $state("");
  let introUses = $state<string[]>([]);
  let introSaved = $state<{ level: string; memory: boolean }>({ level: "Balanced", memory: false });
  let introFallbacks: Partial<Record<IntroStep, string>> = {};
  // Will's turns that answer a step, and which step comes after them.
  const introAfter = new Map<number, IntroStep | "jobs">();

  async function startIntro() {
    introWanted = false;
    const start = await onboardingStart().catch(() => null);
    introName = start?.name ?? "";
    const texts = await introTexts(introName).catch(() => null);
    introFallbacks = texts?.fallbacks ?? {};
    newChat();
    chatId = introFrom.chat ?? (await newChatId());
    setIntroChat(chatId).catch(() => {});
    title = "Meet Will";
    introOn = true;
    liveFrom = nextId;
    const hello = introFrom.hello?.trim();
    introFrom = { chat: null, hello: null };
    if (hello) turns.push({ id: nextId++, role: "user", text: hello, items: [], previews: {} });
    turns.push({
      id: nextId++,
      role: "will",
      parts: [{ kind: "text", text: texts?.greeting ?? "Hi! I’m **Will**. **First: how should I talk to you?**" }],
      breakNext: false,
      status: "done",
      activity: null,
    });
    introStep = "style";
    announce("Will says hello and asks how he should talk to you.");
  }

  function nextStep(step: IntroStep): IntroStep | "jobs" {
    const i = INTRO_STEPS.indexOf(step);
    return INTRO_STEPS[i + 1] ?? "jobs";
  }

  // Will answered (or couldn't): show the next question's buttons.
  function introAdvance(turn: WillTurn, failed: boolean) {
    const next = introAfter.get(turn.id);
    if (!next) return;
    introAfter.delete(turn.id);
    if (failed) {
      const step = INTRO_STEPS[INTRO_STEPS.indexOf(next as IntroStep) - 1] ?? "memory";
      const words = introFallbacks[next === "jobs" ? "memory" : step];
      if (words) {
        turns.push({ id: nextId++, role: "will", parts: [{ kind: "text", text: words }], breakNext: false, status: "done", activity: null });
      }
    }
    if (next === "careful") {
      practiceFirst();
      return;
    }
    introStep = next;
    if (next === "jobs") markDone("intro").catch(() => {});
    scrollDown(true);
  }

  // Before "how careful should I be?" (D-7.06-9): a practice question drops
  // down under the taskbar dots, the way Will's real ones do, and the
  // choices show once it is answered. Without the Wisp extension they show
  // at once.
  async function practiceFirst() {
    const id = chatId;
    const shown = id ? await startPractice(id).catch(() => false) : false;
    if (shown && id) {
      practicing = true;
      practiceSkipped = false;
      announce("A practice question from Will is at the top of your screen. Press Allow on it.");
      await scrollDown(true);
      while (introOn && chatId === id && !practiceSkipped) {
        await new Promise((r) => setTimeout(r, 500));
        const answer = await practiceAnswer(id).catch(() => "gone");
        if (answer !== "waiting") break;
      }
      practicing = false;
    }
    if (!introOn || chatId !== id) return;
    introStep = "careful";
    scrollDown(true);
  }

  async function introAnswer(step: IntroStep, said: string, save: () => Promise<unknown>) {
    introStep = null;
    try {
      await save();
    } catch (e) {
      problem(`Couldn’t save that answer. ${asEngineError(e).message}`);
    }
    try {
      await deliver(said, false, step);
    } catch {
      // Will isn't there: Wisp asks the next question itself.
      const turn: WillTurn = { id: nextId++, role: "will", parts: [], breakNext: false, status: "done", activity: null };
      introAfter.set(turn.id, nextStep(step));
      introAdvance(turn, true);
    }
  }

  function skipIntro() {
    markDone("intro").catch(() => {});
    introOn = false;
    introStep = null;
    newChat();
  }

  function introJob(text: string | null) {
    introStep = null;
    introOn = false;
    title = "Meet Will";
    if (text) deliver(text, false).catch(() => {});
    else composer?.focus();
  }

  // The composer's Send. A failed send already shows in the chat, or its
  // text goes back into the box, so nothing is left to do with the error.
  function send(text: string) {
    if (opening) {
      // A chat still opening would replace this turn when its history
      // arrives (CHF-02); the box is off meanwhile, so this is only a guard.
      tick().then(() => composer?.setText(text));
      return;
    }
    // Meet Will: a typed answer to the question on screen counts as one.
    const step = introStep;
    if (step === "style") return void introAnswer("style", text, () => introSaveStyle("own", text, introName));
    if (step === "about") return void introAnswer("about", text, () => introSaveAbout(introName, text));
    if (step === "uses") return void introAnswer("uses", text, () => introSaveUses([], text));
    if (step === "jobs") {
      introStep = null;
      introOn = false;
    }
    deliver(text).catch(() => {});
  }

  // Send text to Will in the chat on screen, or in a new one. A failure is
  // shown first and then thrown, so teach() can tell (CHF-05). typed: the
  // text came from the message box, and goes back there if Will is away.
  async function deliver(text: string, typed = true, step: IntroStep | null = null) {
    const seq = openSeq;
    if (!chatId) {
      const id = await newChatId();
      // A new chat in a project joins it before its first message, so Will
      // hears the project's folder and notes from the start (D-4.02-2).
      if (seq !== openSeq) return;
      if (newIn) {
        try {
          await moveChat(id, newIn);
          await loadProjects();
        } catch (e) {
          problem(String(e));
        }
      }
      if (seq !== openSeq) return;
      chatId = id;
      setTimeout(() => stamp++, 1500); // Hermes saves the chat once the run starts
    }
    const sendingId = chatId;
    const sendingChoice = { ...choice };
    const sendingTitle = title;
    const sent = items;
    liveFrom = Math.min(liveFrom, nextId);
    const userTurn: UserTurn = { id: nextId++, role: "user", text: text.trim(), items: sent, previews: { ...previews } };
    turns.push(userTurn);
    turns.push({ id: nextId++, role: "will", parts: [], breakNext: false, status: "thinking", activity: null });
    const turn = turns[turns.length - 1] as WillTurn; // the reactive copy
    if (step) introAfter.set(turn.id, nextStep(step));
    items = [];
    previews = {};
    await scrollDown(true, true);
    try {
      const images = sent.filter((a) => a.kind === "image").map((a) => a.path);
      const id = sendingId;
      turn.runId = await sendMessage(id, withAttachments(text, sent), images, sendingChoice, (e) => onEvent(turn, e), step);
      // The run gets a taskbar dot too (D-3.02-2).
      shellStarted(id, turn.runId, sendingTitle !== "New chat" ? sendingTitle : text.trim().split("\n")[0]);
    } catch (e) {
      const err = asEngineError(e);
      if (err.kind !== "failed" && seq === openSeq) {
        // Will isn't there: the message goes back into the box with its
        // files, so nothing is lost, and the chat keeps no dead turn (CHF-03).
        const gone = [userTurn.id, turn.id];
        turns = turns.filter((t) => !gone.includes(t.id));
        items = [...sent, ...items.filter((i) => !sent.some((s) => s.path === i.path))];
        previews = { ...userTurn.previews, ...previews };
        if (typed) composer?.setText(text);
      } else {
        turn.status = "error";
        turn.error = err.message;
        if (seq === openSeq) announce(`Will hit a problem: ${err.message}`, "assertive");
      }
      if (err.kind !== "failed") engine = err;
      throw err;
    }
  }

  // Skill recording (Phase 4.07): a checked recording goes to Will as a new
  // chat with its pictures attached, so the user sees exactly what he got.
  // He saves the skill at once (D-4.07-2); the skill as it was is kept
  // first, so the chat can offer Undo (D-4.07-5, TaughtSkill).
  async function teach(lesson: Lesson, recording: string): Promise<string | null> {
    newChat();
    title = lesson.title;
    await addPaths(lesson.images);
    const undo = await prepareSkillUndo(lesson.skill).catch(() => null);
    try {
      await deliver(lesson.text, false);
    } catch (e) {
      // Will didn't get the lesson: the recording stays untaught and its
      // page says why. A chat left empty starts over clean (CHF-05).
      if (!turns.length) newChat();
      throw e;
    }
    const id = chatId;
    if (!id) return null;
    if (undo) await bindSkillUndo(undo, id).catch(() => {});
    renameChat(id, lesson.title).catch(() => {});
    await recordingTaught(recording, id, lesson.skill).catch(() => {});
    stamp++;
    return id;
  }

  // Try again and Edit (D-3.01-8): your last message and Will's answer
  // leave the chat, in Hermes too, so Will no longer sees them. Then the
  // message goes again (Try again) or back into the box with its files
  // (Edit). Offered only once Will has finished in this chat.
  let undoing = false;
  async function undoLast(again: boolean) {
    const id = chatId;
    const at = turns.findLastIndex((t) => t.role === "user");
    if (!id || at < 0 || current || opening || undoing || scheduled) return;
    const navigation = openSeq;
    const mine = turns[at] as UserTurn;
    undoing = true;
    try {
      await undoLastTurn(id);
    } catch (e) {
      problem(asEngineError(e).message);
      return;
    } finally {
      undoing = false;
    }
    if (navigation !== openSeq || chatId !== id) return;
    turns = turns.slice(0, at);
    items = [...mine.items];
    previews = { ...mine.previews };
    if (again) {
      deliver(mine.text).catch(() => {});
    } else {
      await tick();
      composer?.setText(mine.text);
      composer?.focus();
    }
  }
  // Which messages offer them: your last one and Will's answer to it.
  const canUndo = $derived(!!chatId && !current && !opening && !scheduled && !introStep);
  const lastUserId = $derived(turns.findLast((t) => t.role === "user")?.id ?? -1);
  const lastWillId = $derived(turns[turns.length - 1]?.role === "will" ? turns[turns.length - 1].id : -1);

  // Goals and loops (D-3.01-9): what Will keeps at in this chat, shown above
  // the message box. Read again while Will works (he may set one) and while
  // one runs; the next step Will starts on his own is followed live, as when
  // the chat is opened.
  let auto = $state<ChatAutomation | null>(null);
  let autoBusy = $state(false);
  function refreshAuto() {
    const id = chatId;
    if (!id || scheduled) {
      auto = null;
      return;
    }
    chatAutomation(id)
      .then((a) => {
        if (chatId === id) auto = a.goal || a.loop ? a : null;
      })
      .catch(() => {});
  }
  const autoActive = () => auto?.goal?.status === "active" || auto?.loop?.status === "active";
  $effect(() => {
    const id = chatId;
    untrack(refreshAuto);
    if (!id) return;
    const timer = setInterval(() => {
      const active = autoActive();
      if (active || current) refreshAuto();
      if (active && !current && !opening) {
        shellActiveRun(id)
          .then((run) => {
            if (run && chatId === id && !current && !opening) openChat(id, run);
          })
          .catch(() => {});
      }
    }, 4000);
    return () => clearInterval(timer);
  });
  async function actOnAuto(action: "pause" | "resume" | "stop", kind: "goal" | "loop") {
    const id = chatId;
    if (!id) return;
    autoBusy = true;
    try {
      const a = await chatAutomation(id, action, kind);
      if (chatId === id) auto = a.goal || a.loop ? a : null;
      const word = action === "stop" ? "stopped" : action === "pause" ? "paused" : "running again";
      announce(`${kind === "goal" ? "Goal" : "Loop"} ${word}`);
    } catch (e) {
      problem(asEngineError(e).message);
    } finally {
      autoBusy = false;
    }
  }

  async function stop() {
    if (current?.runId) {
      try {
        await stopRun(current.runId);
      } catch (e) {
        problem(asEngineError(e).message);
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
      problem(asEngineError(e).message);
    }
  }

  /** A plain note (a link that can't open): gone after 4 s. */
  function note(text: string) {
    toast = { text, error: false };
    announce(text);
  }
  /** Something went wrong: stays until dismissed, and is read at once. */
  function problem(text: string) {
    toast = { text, error: true };
    announce(text, "assertive");
  }
  $effect(() => {
    if (!toast || toast.error) return;
    const t = setTimeout(() => (toast = null), 4000);
    return () => clearTimeout(t);
  });

  // Will went away (or a Try again found him still away): say so, as the
  // screen does, at once in the middle of a chat (A11Y-15).
  let saidAway = false;
  $effect(() => {
    const now = away;
    if (now === saidAway) return;
    saidAway = now;
    if (now && engine !== "ready" && engine !== "checking") {
      const words = engine.kind === "not-set-up" ? "Will isn’t set up yet." : "Will isn’t running. It may still be starting.";
      announce(words, untrack(() => turns.length) > 0 ? "assertive" : "polite");
    }
  });

  // The runs Will is still on in the chat on screen, handed to the taskbar
  // dots (D-3.02-2). A dot that already follows the run stays as it is.
  // Waits at most a second, so closing never hangs.
  async function handOverRuns() {
    const id = chatId;
    if (!id) return;
    const name = title !== "New chat" ? title : "Chat with Will";
    const running = turns.filter(
      (t): t is WillTurn => t.role === "will" && (t.status === "thinking" || t.status === "streaming") && !!t.runId,
    );
    if (!running.length) return;
    await Promise.race([
      Promise.all(running.map((t) => shellStarted(id, t.runId!, name))),
      new Promise((resolve) => setTimeout(resolve, 1000)),
    ]);
  }

  onMount(() => {
    const cleanups: Array<() => void> = [];
    (async () => {
      await checkEngine();
      loadProjects();
      const start = await launch();
      // "Show all chats" in the taskbar widget opens extended-view (D-3.03-1).
      if (start.list) setExtended(true);
      // A skill recording just stopped: Skills, on its check page.
      if (start.recording) {
        recordingToOpen = start.recording;
        setExtended(true);
      }
      if (start.chat) pendingStart = { chat: start.chat, run: start.run };
      if (intro || start.intro) {
        introWanted = true;
        introFrom = { chat: start.intro_chat ?? null, hello: start.hello ?? null };
      }
      launched = true;
      await whenReady();
      await tick(); // the box is back on once the chat has opened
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
    win
      .onFocusChanged((e) => {
        focused = e.payload;
        if (e.payload && away) checkEngine(true);
      })
      .then((un) => cleanups.push(un));
    // Ctrl+B flips between chat-view and extended-view, like a sidebar.
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && !e.shiftKey && !e.altKey && e.key.toLowerCase() === "b") {
        e.preventDefault();
        setExtended(!extended);
      }
    };
    window.addEventListener("keydown", onKey);
    cleanups.push(() => window.removeEventListener("keydown", onKey));
    // Closing the window never stops Will: a chat he is still on keeps its
    // dot in the top bar, and its answer turns it green (the user, 13 Dec).
    // Its run is handed to the dots once more on the way out, in case the
    // dot it got when it started went missing.
    win
      .onCloseRequested(async () => {
        await handOverRuns().catch(() => {});
      })
      .then((un) => cleanups.push(un));
    const syncMax = async () => (maximized = await win.isMaximized());
    syncMax();
    win.onResized(syncMax).then((un) => cleanups.push(un));
    return () => cleanups.forEach((un) => un());
  });
</script>

<!-- What screen readers are told: mounted once and never inside an {#if},
     so each new text is read (A11Y-04, A11Y-15). -->
<div class="sr-only" aria-live="polite" aria-atomic="true">{live.polite}</div>
<div class="sr-only" aria-live="assertive" aria-atomic="true">{live.assertive}</div>

<div class="window" class:maximized class:leaving style:--panel="{PANEL}px">
  {#if extended}
    <!-- Extended-view, left: projects, then every chat (D-3.03-1, D-4.01-3). -->
    <aside class="panel left" aria-label="Chats" transition:wispFly={{ x: -24, duration: MOTION.panel }}>
      {#if pageProject}
        <ProjectPage
          project={pageProject}
          {projects}
          active={chatId}
          {stamp}
          onBack={closeProject}
          onNewChat={() => newChat(pageProject.id)}
          onOpen={pick}
          onChanged={changed}
          onDeleted={deleted}
          onError={problem}
        />
      {:else}
        <div class="panel-head" data-tauri-drag-region>
          <button class="new-chat" title="New chat" onclick={() => newChat()}>
            <Icon name="compose" size={15} />
            <span>New chat</span>
          </button>
        </div>
        <div class="panel-body">
          <ProjectList
            {projects}
            current={chatProject?.id ?? null}
            onOpen={(p) => (shownProject = p.id)}
            onCreated={(p) => {
              loadProjects();
              shownProject = p.id;
              newChat(p.id);
            }}
            onError={problem}
          />
          <h3 class="section">Chats</h3>
          <ChatList
            onOpen={pick}
            active={chatId}
            {stamp}
            autofocus={false}
            {projects}
            onChanged={changed}
            onDeleted={deleted}
            onError={problem}
          />
        </div>
      {/if}
    </aside>
  {/if}

  <div class="center" class:away={away && turns.length > 0} class:toasting={!!toast} bind:this={center} style:max-width={pinned ? `${pinned}px` : null}>
  <Header
    {title}
    {scrolled}
    project={chatProject?.name ?? null}
    {extended}
    showClose={!extended}
    intro={introOn}
    onSkipIntro={skipIntro}
    onSwitch={() => setExtended(!extended)}
    onProject={() => {
      if (!chatProject) return;
      shownProject = chatProject.id;
      setExtended(true);
    }}
  />
  <SafetyBanner />

  <main bind:this={scroller} onscroll={onScroll}>
    <!-- The chat is a log, read when you go to it, not word by word as it
         streams: App's live regions say when Will starts and answers
         (A11Y-04, CHF-15). On the column, so <main> stays a landmark. -->
    <div class="col" class:empty={turns.length === 0} role="log" aria-live="off" aria-label="Chat with Will">
      {#if engine === "checking" || opening}
        <!-- nothing yet: a blank chat for a moment is calmer than a flash;
             only a slow chat gets soft placeholders -->
        {#if slowOpen}
          <div class="ghost" in:fade={{ duration: reducedMotion() ? 0 : MOTION.base }} aria-hidden="true">
            <span class="g-bubble"></span>
            <span class="g-line"></span><span class="g-line"></span><span class="g-line short"></span>
          </div>
        {/if}
      {:else if engine !== "ready" && turns.length === 0}
        <div class="hello" in:rise|global>
          <img src={avatar} alt="" />
          {#if engine.kind === "not-set-up"}
            <h2>Will isn’t set up yet</h2>
            <p>Add an AI provider for Will first. Once Will is set up, this chat works right away.</p>
          {:else}
            <h2>Will isn’t running</h2>
            <p>Will’s engine didn’t answer. It may still be starting.</p>
          {/if}
          <button class="pill" onclick={() => checkEngine()}>Try again</button>
        </div>
      {:else if turns.length === 0}
        <div class="hello" in:rise|global>
          <img src={avatar} alt="" />
          {#if chatProject}
            <h2>New chat in {chatProject.name}</h2>
            <p>Will works in <code>{shortPath(chatProject.folder)}</code> and reads the project’s notes in every chat here.</p>
          {:else}
            <h2>{greeting}. What can I do for you?</h2>
            <p>Ask anything, or add a file, folder or picture with <b>+</b>. You can also talk: press the microphone.</p>
            <div class="starters">
              {#each STARTERS as s (s.text)}
                <button class="starter" onclick={() => composer?.setText(s.text)}>
                  <Icon name={s.icon} size={14} />
                  <span>{s.text}</span>
                </button>
              {/each}
            </div>
          {/if}
          {#if recent.length && !extended && !chatProject}
            <div class="recent">
              <div class="recent-head">
                <span>Recent chats</span>
                <button onclick={() => setExtended(true)}>All chats</button>
              </div>
              {#each recent as chat (chat.id)}
                <button class="recent-row" onclick={() => pick(chat.id)}>
                  <span class="recent-name">{chatName(chat)}</span>
                  <span class="recent-when">{whenLabel(chat.last_active)}</span>
                </button>
              {/each}
            </div>
          {/if}
        </div>
      {:else}
        {#each turns as turn (turn.id)}
          {#if turn.role === "user"}
            <UserMessage
              {turn}
              fresh={turn.id >= liveFrom}
              onEdit={canUndo && turn.id === lastUserId ? () => undoLast(false) : undefined}
            />
          {:else}
            <WillMessage
              {turn}
              onAnswer={answer}
              fresh={turn.id >= liveFrom}
              onNote={note}
              onOpenChat={pick}
              onRetry={canUndo && turn.id === lastWillId && lastUserId >= 0 ? () => undoLast(true) : undefined}
            />
          {/if}
        {/each}
        {#if practicing && !current}
          <div class="practice-note" role="status">
            <span class="practice-arrow" aria-hidden="true">↗</span>
            <span><b>Look at the top of your screen.</b> That’s how Will asks before risky steps. This one is only practice: press Allow on it.</span>
            <button class="practice-skip" onclick={() => (practiceSkipped = true)}>Skip</button>
          </div>
        {/if}
        {#if introStep && !current}
          <IntroCard
            step={introStep}
            name={introName}
            jobs={firstJobs(introUses)}
            saved={introSaved}
            onStyle={(id, label) => introAnswer("style", label, () => introSaveStyle(id, id === "own" ? label : "", introName))}
            onAbout={(name, about) => {
              if (name.trim()) introName = name.trim();
              introAnswer("about", aboutLine(name, about), () => introSaveAbout(name, about));
            }}
            onUses={(uses, own) => {
              introUses = uses;
              introAnswer("uses", usesLine(uses, own), () => introSaveUses(uses, own));
            }}
            onLevel={(id, label) => {
              introSaved.level = LEVELS.find((l) => l.id === id)?.name ?? id;
              introAnswer("careful", label, () => setAutonomyLevel(id as "careful" | "balanced" | "free"));
            }}
            onMemory={(on) => {
              introSaved.memory = on;
              introAnswer("memory", on ? "Yes, remember things." : "No, start fresh each chat.", () => setMemory(on));
            }}
            onJob={introJob}
          />
        {/if}
        <TaughtSkill chat={chatId} {stamp} busy={!!current} />
      {/if}
    </div>
  </main>

  {#if behind && turns.length}
    <button class="jump" aria-label="Jump to the newest message" title="Newest message"
      onclick={() => scrollDown(true, true)} transition:pop>
      <Icon name="arrow-down" size={15} />
    </button>
  {/if}

  <!-- Not a live region itself: note() and problem() announce it. -->
  {#if toast}
    <div class="toast" class:error={toast.error} transition:pop>
      <span>{toast.text}</span>
      {#if toast.error}
        <button class="dismiss" aria-label="Dismiss" title="Dismiss" onclick={() => {
          toast = null;
          composer?.focus(); // the button goes: focus back to the message box
        }}>
          <Icon name="close" size={11} />
        </button>
      {/if}
    </div>
  {/if}

  {#if auto && chatId && !opening}
    <AutomationBar {auto} busy={autoBusy} onAct={actOnAuto} />
  {/if}

  {#if engine !== "ready" && engine !== "checking" && turns.length > 0}
    <!-- Will went away in the middle of a chat: say so, with a way back.
         The app also looks again on its own (CHF-03). -->
    <div class="away-note" transition:pop>
      <span>{engine.kind === "not-set-up" ? "Will isn’t set up yet." : "Will isn’t running. It may still be starting."}</span>
      <button class="pill small" disabled={rechecking} onclick={() => checkEngine(true)}>Try again</button>
    </div>
  {/if}

  <Composer
    bind:this={composer}
    bind:items
    bind:choice
    {previews}
    busy={!!current}
    disabled={!ready || scheduled || opening}
    note={scheduled ? "A scheduled run can’t be continued. Start a new chat to follow up." : opening ? "Opening the chat…" : ""}
    onSend={send}
    onStop={stop}
    onAdd={addPaths}
  />
  </div>

  {#if extended}
    <!-- Extended-view, right: the harness parts, each opening as a page
         inside the panel (D-4.01-1, D-4.01-2). -->
    <aside class="panel right" aria-label="Harness" transition:wispFly={{ x: 24, duration: MOTION.panel }}>
      <HarnessPanel
        onClose={() => win.close()}
        onAsk={(text) => {
          newChat();
          composer?.setText(text);
        }}
        onOpenChat={pick}
        onTeach={teach}
        openRecording={recordingToOpen}
        onRecordingShown={() => (recordingToOpen = null)}
      />
    </aside>
  {/if}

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
    background: var(--wisp-surface);
    border-radius: var(--wisp-radius-window);
    overflow: hidden;
  }
  /* the hairline edge, drawn over the panels too */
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
  .center {
    position: relative;
    flex: 1;
    min-width: 0;
    width: 100%;
    margin: 0 auto;
    display: flex;
    flex-direction: column;
  }
  /* Extended-view's panels: the canvas colour, a hairline from the chat. */
  .panel {
    flex: none;
    width: var(--panel);
    display: flex;
    flex-direction: column;
    background: var(--wisp-canvas);
    transition: opacity 0.14s ease-out, transform 0.14s ease-out;
  }
  .panel.left { border-right: 1px solid var(--wisp-border); }
  .panel.right { border-left: 1px solid var(--wisp-border); }
  .leaving .panel { opacity: 0; }
  .leaving .panel.left { transform: translateX(-16px); }
  .leaving .panel.right { transform: translateX(16px); }
  @media (prefers-reduced-motion: reduce) {
    .panel { transition: none; }
    .leaving .panel.left, .leaving .panel.right { transform: none; }
  }
  .panel-head {
    height: 52px;
    flex: none;
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0 12px 0 12px;
    user-select: none;
  }
  .panel-body { flex: 1; min-height: 0; overflow-y: auto; }
  .new-chat {
    height: 32px;
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 0 12px 0 10px;
    border-radius: var(--wisp-radius-control);
    font-size: 13.5px;
    font-weight: 600;
    color: var(--wisp-text);
  }
  .new-chat :global(svg) { color: var(--wisp-text-secondary); }
  .new-chat:hover { background: var(--wisp-surface-sunken); }
  .section {
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.01em;
    color: var(--wisp-text-secondary);
    padding: 8px 20px 6px;
  }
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
  .hello img { width: 72px; height: 72px; border-radius: 50%; box-shadow: 0 0 0 3px var(--wisp-surface), 0 6px 20px rgba(var(--wisp-shadow-rgb), 0.15); margin-bottom: 10px; }
  .hello h2 { font-size: 22px; font-weight: 700; letter-spacing: -0.015em; }
  .hello p { max-width: 400px; color: var(--wisp-text-secondary); }
  .hello code { font-size: 13px; color: var(--wisp-text); background: var(--wisp-surface-sunken); border-radius: 6px; padding: 1px 6px; }
  .starters { margin-top: 18px; display: flex; flex-wrap: wrap; justify-content: center; gap: 8px; max-width: 560px; }
  .starter {
    height: 34px;
    padding: 0 14px 0 12px;
    border-radius: var(--wisp-radius-pill);
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-size: 13.5px;
    font-weight: 500;
    color: var(--wisp-text);
    background: var(--wisp-surface);
    box-shadow: 0 0 0 1px var(--wisp-border), 0 1px 2px rgba(var(--wisp-shadow-rgb), 0.04);
  }
  .starter :global(svg) { color: var(--wisp-text-secondary); }
  .starter:hover { background: var(--wisp-canvas); box-shadow: 0 0 0 1px var(--wisp-border-strong), 0 4px 12px rgba(var(--wisp-shadow-rgb), 0.06); }
  .recent {
    width: min(420px, 100%);
    margin-top: 26px;
    text-align: left;
    display: flex;
    flex-direction: column;
  }
  .recent-head {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    padding: 0 12px 6px;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.02em;
    color: var(--t3);
  }
  .recent-head button { font-size: 12.5px; font-weight: 600; color: var(--accent-text); }
  .recent-head button:hover { text-decoration: underline; }
  .recent-row {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 8px 12px;
    border-radius: 12px;
    text-align: left;
  }
  .recent-row:hover { background: var(--wisp-surface-sunken); }
  .recent-name { flex: 1; min-width: 0; font-size: 14px; font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .recent-when { font-size: 12.5px; color: var(--t3); }
  .pill {
    margin-top: 10px;
    height: 36px;
    padding: 0 18px;
    border-radius: var(--wisp-radius-pill);
    background: var(--wisp-primary-button);
    color: var(--wisp-on-primary);
    font-size: 14px;
    font-weight: 600;
  }
  .pill.small { margin-top: 0; height: 30px; padding: 0 14px; font-size: 13px; flex: none; }
  .pill:disabled { opacity: 0.5; cursor: default; }
  /* Will is away in an open chat: a calm line over the message box. */
  .away-note {
    width: min(680px, 100% - 48px);
    margin: 0 auto;
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 7px 7px 7px 16px;
    border-radius: var(--wisp-radius-pill);
    background: var(--wisp-surface);
    box-shadow: 0 0 0 1px var(--wisp-border), 0 1px 2px rgba(var(--wisp-shadow-rgb), 0.04);
    font-size: 13px;
    color: var(--wisp-text-secondary);
  }
  .away-note span { flex: 1; min-width: 0; }
  .center.away .jump, .center.away .toast { bottom: 140px; }
  /* Soft placeholders while a long chat loads. */
  .ghost { display: flex; flex-direction: column; gap: 10px; padding-bottom: 8px; }
  .ghost span { display: block; border-radius: 10px; background: var(--wisp-surface-sunken); animation: shimmer 1.4s ease-in-out infinite; }
  .g-bubble { align-self: flex-end; width: 46%; height: 44px; border-radius: 18px 18px 6px 18px !important; margin-bottom: 14px; }
  .g-line { width: 88%; height: 14px; margin-left: 50px; }
  .g-line.short { width: 52%; }
  @keyframes shimmer { 50% { opacity: 0.55; } }
  @media (prefers-reduced-motion: reduce) { .ghost span { animation: none; } }
  /* Back to the newest message, when you have scrolled away from it. */
  .practice-note {
    display: flex;
    align-items: center;
    gap: 12px;
    margin: 8px 0 4px 52px;
    padding: 12px 14px;
    border-radius: 14px;
    background: var(--wisp-surface-sunken);
    color: var(--wisp-text-secondary);
    font-size: 14px;
    line-height: 1.45;
  }
  .practice-note b { color: var(--wisp-text); }
  .practice-arrow { font-size: 20px; color: var(--wisp-accent-text); flex: none; }
  .practice-skip {
    flex: none;
    margin-left: auto;
    border: 0;
    background: none;
    color: var(--wisp-text-tertiary);
    font: inherit;
    font-weight: 600;
    cursor: pointer;
    padding: 4px 6px;
    border-radius: 8px;
  }
  .practice-skip:hover { color: var(--wisp-text); }
  .practice-skip:focus-visible { outline: 2px solid var(--wisp-focus-ring); outline-offset: 2px; }

  .jump {
    position: absolute;
    left: 50%;
    bottom: 96px;
    margin-left: -18px;
    width: 36px;
    height: 36px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    background: var(--wisp-surface);
    color: var(--wisp-text-secondary);
    box-shadow: var(--wisp-shadow-raised), 0 0 0 1px rgba(var(--wisp-shadow-rgb), 0.05);
    z-index: 5;
  }
  .jump:hover { color: var(--wisp-text); }
  /* A problem stays up: the jump button moves above it. */
  .center.toasting .jump { margin-bottom: 46px; }
  .toast {
    position: absolute;
    left: 50%;
    bottom: 96px;
    transform: translateX(-50%);
    max-width: 80%;
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 9px 16px;
    border-radius: var(--wisp-radius-pill);
    background: var(--wisp-text);
    color: var(--wisp-on-primary);
    font-size: 13px;
    box-shadow: var(--wisp-shadow-raised);
    z-index: 6;
  }
  .toast.error { padding-right: 6px; }
  .dismiss {
    flex: none;
    width: 24px;
    height: 24px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    color: color-mix(in srgb, var(--wisp-on-primary) 80%, transparent);
  }
  .dismiss:hover { background: color-mix(in srgb, var(--wisp-on-primary) 16%, transparent); color: var(--wisp-on-primary); }
  /* On the toast the usual blue ring is only 3.3:1: the toast's own text
     colour, like the store's (A11Y-06). */
  .dismiss:focus-visible { outline-color: var(--wisp-on-primary); }
  .drop {
    position: absolute;
    inset: 8px;
    border-radius: 16px;
    border: 2px dashed var(--wisp-accent);
    background: rgba(var(--wisp-accent-rgb), 0.06);
    display: grid;
    place-items: center;
    pointer-events: none;
    z-index: 7;
  }
  .drop p { font-weight: 600; color: var(--accent-text); }
</style>
