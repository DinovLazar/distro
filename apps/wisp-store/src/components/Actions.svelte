<script lang="ts">
  // The two buttons every app, skill and add-on has (product spec, Part 4):
  // Download and Send to agent. Once something is there they become Open
  // and Remove. While it installs, a bar shows how far it is.
  import { open as pickFolder } from "@tauri-apps/plugin-dialog";
  import { tick } from "svelte";
  import { api, errorText, type Kind, type Platform, type State } from "../lib/api";
  import { doing, finishNote, jobs, key, results, run, say, spoken } from "../lib/jobs.svelte";
  import Icon from "./Icon.svelte";

  let {
    kind,
    id,
    name,
    source,
    pkg = "",
    platform,
    trust = "",
  }: { kind: Kind; id: string; name: string; source: string; pkg?: string; platform: Platform; trust?: string } = $props();

  const k = $derived(key(kind, id));
  const job = $derived(jobs[k]);
  const result = $derived(results[k]);
  let st = $state<State | null>(null);
  let warning = $state(""); // a skill's safety check asks first
  let sending = $state(false);
  let box: HTMLDivElement | undefined = $state();
  let bar: HTMLDivElement | undefined = $state();
  let refreshing: Promise<void> = Promise.resolve();

  async function load() {
    try {
      if (kind === "app") st = await api.appState(id, source, pkg);
      else if (kind === "skill") st = { installed: platform.hermes && (await api.skillInstalled(id)), update: false, pending_restart: false, can_open: false };
      else if (kind === "extension") st = { installed: await api.extensionInstalled(id), update: false, pending_restart: false, can_open: false };
      else st = { installed: await api.pluginInstalled(id), update: false, pending_restart: false, can_open: false };
    } catch {
      st = { installed: false, update: false, pending_restart: false, can_open: false };
    }
  }

  $effect(() => {
    k;
    st = null;
    warning = "";
    load();
  });
  // A job that finished (here or while away) refreshes the buttons.
  $effect(() => {
    if (result && !job) refreshing = load();
  });

  function firstButton() {
    return box?.querySelector<HTMLButtonElement>(".row button:not(:disabled)") ?? null;
  }
  /**
   * Starts a job from these buttons. The job swaps them for the progress
   * bar, and back when it ends. If focus was on them it waits on the bar,
   * then lands on the new first button (Open, Remove or Download) instead
   * of falling to the top of the page (A11Y-14).
   */
  async function tracked(start: () => Promise<unknown>) {
    const had = !!box && box.contains(document.activeElement);
    const running = start();
    if (!had) return running;
    await tick();
    if (jobs[k]) bar?.focus();
    await running;
    await tick(); // the finished job's refresh has started
    await refreshing;
    await tick(); // and its buttons are drawn
    // Not if you have moved on to something else meanwhile.
    const now = document.activeElement;
    if (!now || now === document.body || box?.contains(now)) firstButton()?.focus();
  }

  /** Why Download can't work here, or "". */
  const blocked = $derived.by(() => {
    if (kind === "app" && source === "flathub" && !platform.flatpak) return "Flatpak isn't installed on this computer, so Flathub apps can't be added here.";
    if (kind === "app" && source === "distro" && !platform.packages) return "This distro's packages can't be installed from the store here.";
    if (kind === "extension" && !platform.gnome_shell) return "Desktop add-ons need GNOME.";
    if (kind === "plugin" && !platform.wisp) return "Will's plugins need Wisp.";
    if (kind === "skill" && !platform.hermes && trust === "community")
      return "Community skills are only added through Will's safety check, and Will isn't on this computer. Send to agent copies a prompt instead.";
    return "";
  });

  const needsRestart = $derived(kind === "app" && source === "distro" && platform.image_based);

  function install(anyway = false) {
    return tracked(() => installNow(anyway));
  }
  async function installNow(anyway: boolean) {
    warning = "";
    if (kind === "skill") {
      let folder: string | null = null;
      if (!platform.hermes) {
        let picked: string | string[] | null;
        try {
          picked = await pickFolder({ directory: true, title: `Where should “${name}” be saved?` });
        } catch (e) {
          // No folder picker on this desktop (no portal): say so, don't fail silently.
          say(errorText(e), true);
          return;
        }
        if (!picked || Array.isArray(picked)) return;
        folder = picked;
      }
      await run(k, "install", async () => {
        const added = await api.installSkill(id, anyway, folder);
        if (added.kind === "needs-ok") {
          warning = added.message;
          throw { message: "" };
        }
        if (added.kind === "blocked") throw { message: added.message };
        return { restart: false, relogin: false, message: added.kind === "saved" ? `Saved in ${added.message}` : "" };
      }, name);
      if (results[k] && !results[k].ok && !results[k].text) delete results[k];
      return;
    }
    await run(k, "install", (on) => {
      if (kind === "app") return api.installApp(id, source, pkg, on);
      if (kind === "extension") return api.installExtension(id);
      return api.installPlugin(id);
    }, name);
  }

  function remove() {
    return tracked(() => run(k, "remove", (on) => api.removeItem(kind, id, source, on), name));
  }

  /** The safety check's Cancel: the question goes, focus goes back to Download. */
  async function cancelWarning() {
    warning = "";
    await tick();
    firstButton()?.focus();
  }

  async function openIt() {
    try {
      await api.openApp(id, source);
    } catch (e) {
      say(errorText(e), true);
    }
  }

  async function send() {
    // aria-disabled, not disabled, while it sends: a disabled button drops
    // keyboard focus in WebKit (A11Y-14).
    if (sending) return;
    sending = true;
    try {
      const how = await api.sendToAgent(kind, name, id);
      say(how === "to-will" ? `Sent to Will. Its chat has a dot in the top bar.` : `Prompt copied. Paste it into any AI chat.`);
    } catch (e) {
      say(errorText(e), true);
    } finally {
      sending = false;
    }
  }

  const sendTitle = $derived(
    platform.wisp ? "Will installs it in a new chat in the background" : "Copies a prompt to paste into any AI chat",
  );
</script>

<div class="actions" bind:this={box}>
  {#if job}
    <!-- Not a live region: it would read out every percent. The milestones
         are spoken below instead (A11Y-15). tabindex -1 so focus can wait
         here while the buttons are gone (A11Y-14). -->
    <div class="progress">
      <div
        class="bar"
        class:unknown={job.progress.percent === null}
        role="progressbar"
        aria-label={doing(job.action, name)}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={job.progress.percent ?? undefined}
        tabindex="-1"
        bind:this={bar}
      >
        <span style:width="{job.progress.percent ?? 30}%"></span>
      </div>
      <span class="what">{job.progress.text}{job.progress.percent !== null ? ` · ${job.progress.percent}%` : "…"}</span>
    </div>
  {:else if st === null}
    <div class="ghost" style="width: 260px; height: 36px; border-radius: 999px"></div>
  {:else if st.installed}
    <div class="row">
      {#if st.can_open}
        <button class="pill primary" onclick={openIt}><Icon name="open" size={14} />Open</button>
      {/if}
      {#if st.pending_restart}
        <span class="restart"><Icon name="restart" size={14} />Restart to finish adding it</span>
      {:else if !st.can_open}
        <span class="have"><Icon name="check" size={14} />{kind === "skill" ? "Will has it" : "Installed"}</span>
      {/if}
      <button class="pill danger" onclick={remove}><Icon name="trash" size={14} />Remove</button>
    </div>
  {:else}
    <div class="row">
      <button class="pill primary" onclick={() => install()} disabled={!!blocked}>
        <Icon name="download" size={14} />Download
      </button>
      <button class="pill" onclick={send} aria-disabled={sending} title={sendTitle}>
        <Icon name={platform.wisp ? "send" : "copy"} size={14} />Send to agent
      </button>
    </div>
  {/if}

  <!-- Live regions stay in the page and only their words change: words
       that come with a new region are usually not read (A11Y-15). -->
  <p class="sr-only" role="status">{job ? (spoken[k] ?? "") : ""}</p>
  <div role="status">
    {#if warning}
      <div class="warn">
        <Icon name="warn" size={15} />
        <p>{warning}</p>
        <button class="pill small" onclick={cancelWarning}>Cancel</button>
        <button class="pill small primary" onclick={() => install(true)}>Add anyway</button>
      </div>
    {/if}
  </div>
  <div role="status">
    {#if !job && result}
      <p class="note" class:bad={!result.ok}>
        {#if result.ok}
          {#if result.done && finishNote(result.done, result.action)}{finishNote(result.done, result.action)}
          {:else if result.text}{result.text}
          {:else}<span class="sr-only">{spoken[k] ?? ""}</span>
          {/if}
        {:else}{result.text}{/if}
      </p>
    {/if}
  </div>
  {#if !job && !result && st && !st.installed}
    {#if blocked}
      <p class="note">{blocked}</p>
    {:else if needsRestart}
      <p class="note">From {platform.distro}'s own packages. It's added to the system and shows after a restart.</p>
    {:else if kind === "skill" && !platform.hermes}
      <p class="note">Download saves the skill's folder, for any agent that reads skills.</p>
    {/if}
  {/if}
</div>

<style>
  /* Margins, not gap: the live regions above are always there, empty or not. */
  .actions { display: flex; flex-direction: column; }
  .row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
  .progress { display: flex; flex-direction: column; gap: 6px; width: min(340px, 100%); }
  .bar { height: 6px; border-radius: 999px; background: var(--wisp-surface-sunken); overflow: hidden; }
  .bar span { display: block; height: 100%; border-radius: inherit; background: var(--wisp-accent); transition: width 0.3s ease-out; }
  .bar.unknown span { animation: slide 1.2s ease-in-out infinite; }
  @keyframes slide { from { transform: translateX(-100%); } to { transform: translateX(340%); } }
  .what { font-size: 13px; color: var(--wisp-text-secondary); }
  .have, .restart { display: inline-flex; align-items: center; gap: 6px; font-size: 14px; font-weight: 600; color: var(--ok); padding: 0 6px; }
  .restart { color: var(--wisp-warning-text); } /* 5.3:1 (A11Y-07) */
  .note { font-size: 13px; color: var(--wisp-text-secondary); max-width: 520px; margin-top: 10px; }
  .note.bad { color: var(--danger); }
  .warn {
    display: grid;
    grid-template-columns: auto 1fr auto auto;
    gap: 10px;
    align-items: center;
    padding: 12px 14px;
    border-radius: 14px;
    background: color-mix(in srgb, var(--wisp-dot-yellow) 14%, var(--wisp-surface));
    color: var(--wisp-warning-text);
    font-size: 13px;
    max-width: 640px;
    margin-top: 10px;
  }
  @media (prefers-reduced-motion: reduce) { .bar.unknown span { animation: none; } }
</style>
