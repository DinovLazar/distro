<script lang="ts">
  // Settings > Updates (D-1.02-4; GAP1-05, GAP1-12): which Wisp this is, and
  // "Go back to the previous Wisp". Going back shows first what it forgets
  // (system settings changed since this Wisp was made, apps the previous one
  // may remove, an update waiting for a restart), then asks for an
  // administrator's password and starts at the next restart. Nothing goes
  // back or restarts by itself.
  import { onMount, tick } from "svelte";
  import { wispSlide } from "../lib/motion";
  import { asEngineError } from "../lib/engine";
  import {
    buildDay,
    goBack,
    goBackPreview,
    restartNow,
    wispBuild,
    type GoBackPreview,
    type WispBuild,
  } from "../lib/updates";

  const SET_NOTE = "Wisp goes back the next time you restart.";
  // BLD-40: background updates go on after going back, so the next one
  // brings the newest Wisp back. Said plainly until the user decides
  // whether going back should hold (an open question).
  const UNTIL_UPDATE = "The next update brings the newest Wisp back.";

  let build = $state<WispBuild | null>(null);
  let preview = $state<GoBackPreview | null>(null);
  let loadProblem = $state("");
  /** rows: the two rows; confirm: what going back forgets; set: it starts at the next restart. */
  let stage = $state<"rows" | "confirm" | "set">("rows");
  let restartAsked = $state(false);
  let busy = $state(false);
  let problem = $state("");
  let heading = $state<HTMLElement>();
  let row = $state<HTMLButtonElement>();
  let goButton = $state<HTMLButtonElement>();
  let restartButton = $state<HTMLButtonElement>();
  let setNote = $state<HTMLElement>();

  const built = $derived(build ? buildDay(build) : null);
  const engine = $derived(build?.engine_version?.replace(/^v/, "") ?? null);
  const previousDay = $derived(buildDay(preview?.previous ?? null));
  const canGoBack = $derived(!!preview?.can_go_back && !!preview.previous);
  /** The apps going back may remove, by name where Wisp's list gives one. */
  const appsRemoved = $derived(
    preview?.apps_removed_names?.length === preview?.apps_removed.length
      ? (preview?.apps_removed_names ?? [])
      : (preview?.apps_removed ?? []),
  );
  const rowLabel = $derived(
    preview?.previous_is_newer && previousDay ? `Use the Wisp from ${previousDay} again` : "Go back to the previous Wisp",
  );

  async function load() {
    wispBuild()
      .then((b) => (build = b))
      .catch(() => (build = { build_date: null, commit: null, engine_version: null }));
    try {
      preview = await goBackPreview();
      loadProblem = "";
      if (preview.going_back) stage = "set";
    } catch (e) {
      loadProblem = asEngineError(e).message;
    }
  }

  onMount(load);

  async function openCard() {
    problem = "";
    stage = "confirm";
    await tick();
    heading?.focus();
  }

  async function cancel() {
    // Going back is running: closing the card now would hide its outcome.
    if (busy) return;
    stage = "rows";
    problem = "";
    await tick();
    row?.focus();
  }

  // The buttons are aria-disabled, not disabled, while busy: a disabled
  // button drops keyboard focus to the page, so they only ignore presses (A11Y-14).
  async function confirm() {
    if (busy) return;
    busy = true;
    problem = "";
    try {
      // false: the password dialog was closed. Nothing changed; the card stays.
      if (await goBack()) {
        stage = "set";
        busy = false;
        await tick();
        setNote?.focus();
        return;
      }
    } catch (e) {
      problem = asEngineError(e).message;
    }
    busy = false;
    await tick();
    goButton?.focus();
  }

  async function restart() {
    if (busy) return;
    busy = true;
    problem = "";
    try {
      // GNOME's restart dialog is up, or the PC restarts: the keyboard stays where it is.
      await restartNow();
      busy = false;
      return;
    } catch (e) {
      problem = asEngineError(e).message;
    }
    // Couldn't restart: the keyboard goes back to Restart now, as in confirm() (A11Y-14).
    busy = false;
    await tick();
    restartButton?.focus();
  }

  async function later() {
    if (busy) return;
    restartAsked = true;
    await tick();
    setNote?.focus();
  }
</script>

<div class="hp-row">
  <span class="hp-row-text">
    <span class="hp-name">This Wisp</span>
    {#if build && (built || build.commit || engine)}
      {#if built}<span class="hp-sub">Built {built}</span>{/if}
      {#if build.commit}<span class="hp-sub mono">{build.commit}</span>{/if}
      {#if engine}<span class="hp-sub">Will’s engine {engine}</span>{/if}
    {:else if build}
      <span class="hp-sub">A development build</span>
    {/if}
  </span>
</div>

{#if stage === "set"}
  <div class="hp-note good" tabindex="-1" bind:this={setNote} transition:wispSlide>
    {SET_NOTE} {UNTIL_UPDATE}
    {#if !restartAsked}
      <div class="hp-actions acts">
        <button class="hp-btn small" aria-disabled={busy || undefined} onclick={later}>Later</button>
        <button class="hp-btn small blue" bind:this={restartButton} aria-disabled={busy || undefined} onclick={restart}>Restart now</button>
      </div>
    {/if}
  </div>
{:else}
  <button
    class="hp-row click nav"
    bind:this={row}
    disabled={!canGoBack}
    class:dim={!canGoBack || busy}
    aria-expanded={stage === "confirm"}
    aria-disabled={busy || undefined}
    onclick={stage === "confirm" ? cancel : openCard}
  >
    <span class="hp-row-text">
      <span class="hp-name">{rowLabel}</span>
      {#if preview === null && !loadProblem}
        <span class="hp-sub">Looking for it…</span>
      {:else if canGoBack && !preview?.previous_is_newer && previousDay}
        <span class="hp-sub">The Wisp from {previousDay}</span>
      {/if}
    </span>
  </button>
  <!-- There from the first render, before the look for the previous Wisp
       ends, so a failure is read out when it appears (A11Y-15). -->
  <div class="hp-live" role="alert">{#if loadProblem}<p class="hp-note bad">{loadProblem}</p>{/if}</div>
  {#if preview && !preview.can_go_back}
    <p class="hp-note">There is no previous Wisp on this PC yet.</p>
  {/if}
{/if}

{#if stage === "confirm" && preview?.previous}
  <div class="hp-card" transition:wispSlide>
    <h4 class="hp-name" tabindex="-1" bind:this={heading}>
      {previousDay ? `Go back to the Wisp from ${previousDay}?` : "Go back to the previous Wisp?"}
    </h4>
    {#if preview.forgets.length}
      <div class="text">
        <p>Going back forgets:</p>
        <ul>
          {#each preview.forgets as line (line)}<li>{line}</li>{/each}
        </ul>
      </div>
    {/if}
    {#if appsRemoved.length}
      <p class="text">These apps may be removed: {appsRemoved.join(", ")}</p>
    {/if}
    {#if preview.staged_update}
      <p class="text">The update waiting for a restart is dropped.</p>
    {/if}
    <p class="text">Your files stay as they are. {UNTIL_UPDATE}</p>
    <div class="hp-live" role="alert">{#if problem}<p class="hp-note bad">{problem}</p>{/if}</div>
    <div class="hp-actions">
      <button class="hp-btn small" aria-disabled={busy || undefined} onclick={cancel}>Cancel</button>
      <button class="hp-btn small blue" bind:this={goButton} aria-disabled={busy || undefined} onclick={confirm}>{busy ? "Going back…" : "Go back"}</button>
    </div>
  </div>
{:else if stage === "set"}
  <div class="hp-live" role="alert">{#if problem}<p class="hp-note bad">{problem}</p>{/if}</div>
{/if}

<style>
  .nav { align-items: center; }
  /* Busy rows are aria-disabled (A11Y-14) and look like disabled ones. */
  .hp-row.click:is(:disabled, [aria-disabled="true"]) { cursor: default; }
  .hp-row.click:is(:disabled, [aria-disabled="true"]):hover { background: none; }
  /* Busy buttons keep their colour on hover and press too, like the
     approval card's (harness.css already fades them). */
  .hp-btn[aria-disabled="true"] { background: var(--wisp-surface-sunken); }
  .hp-btn.blue[aria-disabled="true"] { background: var(--wisp-accent-strong); }
  .mono { font-family: var(--wisp-font-mono, "JetBrains Mono", monospace); font-size: 11px; }
  h4 { outline: none; }
  .hp-note:focus { outline: none; }
  .text { font-size: 12.5px; line-height: 1.45; color: var(--wisp-text-secondary); }
  ul { margin: 4px 0 0; padding-left: 18px; }
  .acts { justify-content: flex-start; margin-top: 8px; }
</style>
