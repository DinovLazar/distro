<script lang="ts">
  // Crons (Phase 4.03): jobs Will runs on its own, on a schedule. New job
  // opens a short form, what and when in plain words, with an "or ask Will
  // in a chat" link under it (D-4.03-1). Each job opens in place: run it
  // now, pause or resume it, delete it, and open the chats of its past
  // runs. When a run finishes, the taskbar dot goes green and a
  // notification says so (D-4.03-2, the Wisp GNOME Shell extension).
  import { onMount, tick } from "svelte";
  import { slide } from "svelte/transition";
  import { asEngineError, type ChatSummary } from "../lib/engine";
  import { chatName, whenLabel } from "../lib/chats";
  import {
    createJob,
    dayTime,
    deleteJob,
    jobAction,
    jobRuns,
    jobStatus,
    listJobs,
    whenText,
    WHEN_PICKS,
    type Job,
  } from "../lib/harness";
  import Icon from "./Icon.svelte";

  let {
    onAsk,
    onOpenChat,
  }: {
    /** Start a new chat with this text in the message box. */
    onAsk: (text: string) => void;
    onOpenChat: (id: string) => void;
  } = $props();

  let jobs = $state<Job[] | null>(null);
  let problem = $state("");
  let making = $state(false);
  let what = $state("");
  let when = $state("");
  let saving = $state(false);
  let formError = $state("");
  let openId = $state<string | null>(null);
  let runs = $state<ChatSummary[] | null>(null);
  let busy = $state<string | null>(null);
  let confirmDelete = $state(false);
  let whatField = $state<HTMLTextAreaElement>();

  async function load() {
    try {
      jobs = await listJobs();
      problem = "";
    } catch (e) {
      problem = asEngineError(e).message;
      jobs ??= [];
    }
  }

  onMount(() => {
    load();
    // Keep "Next:" and "Running now" honest while the page is open.
    const t = setInterval(load, 20_000);
    return () => clearInterval(t);
  });

  async function startForm() {
    making = true;
    formError = "";
    await tick();
    whatField?.focus();
  }

  function cancelForm() {
    making = false;
    what = when = formError = "";
  }

  async function save() {
    if (saving) return;
    if (!what.trim()) return void (formError = "Say what Will should do.");
    if (!when.trim()) return void (formError = "Say when, or pick one below.");
    saving = true;
    formError = "";
    try {
      const job = await createJob("", what, when);
      cancelForm();
      await load();
      openId = job.id;
      runs = [];
    } catch (e) {
      formError = asEngineError(e).message;
    } finally {
      saving = false;
    }
  }

  async function toggle(job: Job) {
    confirmDelete = false;
    if (openId === job.id) {
      openId = null;
      return;
    }
    openId = job.id;
    runs = null;
    try {
      runs = await jobRuns(job.id);
    } catch {
      runs = [];
    }
  }

  async function act(job: Job, action: "pause" | "resume" | "run") {
    busy = job.id;
    try {
      await jobAction(job.id, action);
      await load();
    } catch (e) {
      problem = asEngineError(e).message;
    } finally {
      busy = null;
    }
  }

  async function remove(job: Job) {
    busy = job.id;
    try {
      await deleteJob(job.id);
      openId = null;
      await load();
    } catch (e) {
      problem = asEngineError(e).message;
    } finally {
      busy = null;
      confirmDelete = false;
    }
  }

  function dot(job: Job): string {
    if (job.state === "running") return "white";
    if (job.state === "paused" || job.state === "completed") return "gray";
    if (job.last_status === "error" || job.state === "error") return "red";
    return "green";
  }
</script>

<div class="hp">
  <p class="hp-intro">Jobs Will runs on its own, on a schedule you set. Each run is a chat, marked Scheduled.</p>

  {#if making}
    <form
      class="hp-card"
      transition:slide={{ duration: 160 }}
      onsubmit={(e) => {
        e.preventDefault();
        save();
      }}
    >
      <label class="hp-field">
        <span class="hp-label">What should Will do?</span>
        <textarea
          bind:this={whatField}
          bind:value={what}
          class="hp-textarea"
          rows="3"
          maxlength="5000"
          placeholder="Sum up my unread email and today’s calendar"
        ></textarea>
      </label>
      <label class="hp-field">
        <span class="hp-label">When?</span>
        <input bind:value={when} class="hp-input" placeholder="every weekday at 8am" spellcheck="false" />
      </label>
      <div class="hp-chips">
        {#each WHEN_PICKS as pick (pick.when)}
          <button type="button" class="hp-chip" class:on={when === pick.when} onclick={() => (when = pick.when)}>
            {pick.label}
          </button>
        {/each}
      </div>
      {#if formError}<p class="hp-note bad">{formError}</p>{/if}
      <div class="hp-actions">
        <button type="button" class="hp-btn" onclick={cancelForm}>Cancel</button>
        <button type="submit" class="hp-btn blue" disabled={saving}>{saving ? "Making…" : "Make job"}</button>
      </div>
    </form>
  {:else}
    <button class="hp-primary" onclick={startForm}><Icon name="plus" size={15} /><span>New job</span></button>
  {/if}
  <button class="hp-link" onclick={() => onAsk("Make a scheduled job: ")}>
    <Icon name="compose" size={13} /><span>Or just ask Will in a chat</span>
  </button>

  {#if problem}<p class="hp-note bad">{problem}</p>{/if}

  {#if jobs === null}
    <div class="hp-loading"><span class="hp-spin"></span>Looking for jobs…</div>
  {:else if jobs.length === 0}
    {#if !problem}
      <p class="hp-empty">No jobs yet. Try a morning summary, a weekly clean-up of Downloads, or a reminder.</p>
    {/if}
  {:else}
    <h3 class="hp-section">Jobs <span class="hp-count">{jobs.length}</span></h3>
    <div class="hp-list">
      {#each jobs as job (job.id)}
        {@const open = openId === job.id}
        <div class="job" class:open>
          <button class="hp-row click" class:open onclick={() => toggle(job)} aria-expanded={open}>
            <span class="state {dot(job)}" class:pulse={job.state === "running"}></span>
            <span class="hp-row-text">
              <span class="hp-name">{job.name}</span>
              <span class="hp-sub">{whenText(job.when)}</span>
              {#if jobStatus(job)}<span class="hp-sub">{jobStatus(job)}</span>{/if}
            </span>
          </button>
          {#if open}
            <div class="details" transition:slide={{ duration: 160 }}>
              <p class="prompt">{job.prompt}</p>
              {#if job.last_run}
                <p class="hp-sub">
                  Last run {dayTime(new Date(job.last_run))}{job.last_status === "error" ? ", with a problem" : ""}
                </p>
              {/if}
              {#if job.last_error && job.last_status === "error"}<p class="hp-note bad">{job.last_error}</p>{/if}
              <div class="hp-actions start">
                <button class="hp-btn small" disabled={busy === job.id || job.state === "running"} onclick={() => act(job, "run")}>
                  Run now
                </button>
                {#if job.state === "paused"}
                  <button class="hp-btn small" disabled={busy === job.id} onclick={() => act(job, "resume")}>Resume</button>
                {:else if job.state !== "completed"}
                  <button class="hp-btn small" disabled={busy === job.id} onclick={() => act(job, "pause")}>Pause</button>
                {/if}
                <span class="grow"></span>
                <button class="hp-icon-btn" title="Delete job" aria-label="Delete job" onclick={() => (confirmDelete = true)}>
                  <Icon name="trash" size={14} />
                </button>
              </div>
              {#if confirmDelete}
                <div class="hp-note">
                  Delete “{job.name}”? Chats from its past runs stay.
                  <div class="hp-actions" style="margin-top: 8px">
                    <button class="hp-btn small" onclick={() => (confirmDelete = false)}>Cancel</button>
                    <button class="hp-btn small red" disabled={busy === job.id} onclick={() => remove(job)}>Delete</button>
                  </div>
                </div>
              {/if}
              <h4>Past runs</h4>
              {#if runs === null}
                <div class="hp-loading"><span class="hp-spin"></span></div>
              {:else if runs.length === 0}
                <p class="hp-sub">None yet.</p>
              {:else}
                {#each runs as run (run.id)}
                  <button class="run" onclick={() => onOpenChat(run.id)}>
                    <span class="run-name">{chatName(run)}</span>
                    <span class="hp-sub">{whenLabel(run.last_active)}</span>
                  </button>
                {/each}
              {/if}
            </div>
          {/if}
        </div>
      {/each}
    </div>
  {/if}
</div>

<style>
  .job.open { background: var(--wisp-surface-sunken); border-radius: var(--wisp-radius-control); }
  .job.open .hp-row { background: none; }
  .details :global(.hp-btn) { background: var(--wisp-surface); box-shadow: 0 0 0 1px var(--wisp-border); }
  .details :global(.hp-btn:hover) { background: #FBFBFA; }
  .details :global(.hp-btn.red) { background: var(--danger); box-shadow: none; }
  .state {
    flex: none;
    width: 8px;
    height: 8px;
    margin-top: 6px;
    border-radius: 50%;
    background: var(--wisp-dot-green);
  }
  .state.white { background: #fff; box-shadow: 0 0 0 1.5px #B9BAC0; }
  .state.gray { background: var(--wisp-dot-gray); }
  .state.red { background: var(--danger); }
  .state.pulse { animation: pulse 1.2s ease-in-out infinite; }
  @keyframes pulse { 50% { opacity: 0.35; } }
  .details { padding: 0 10px 10px 28px; display: flex; flex-direction: column; gap: 8px; }
  .prompt {
    font-size: 12.5px;
    line-height: 1.5;
    color: var(--wisp-text);
    white-space: pre-wrap;
    overflow-wrap: anywhere;
    max-height: 140px;
    overflow-y: auto;
  }
  .start { justify-content: flex-start; }
  .grow { flex: 1; }
  h4 { font-size: 11.5px; font-weight: 600; color: var(--t3); letter-spacing: 0.02em; margin-top: 2px; }
  .run {
    display: flex;
    align-items: baseline;
    gap: 8px;
    padding: 5px 8px;
    margin: 0 -8px;
    border-radius: 8px;
    text-align: left;
  }
  .run:hover { background: #E9E8E3; }
  .run-name { flex: 1; min-width: 0; font-size: 12.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
</style>
