<script lang="ts">
  // The two buttons every app, skill and add-on has (product spec, Part 4):
  // Download and Send to agent. Once something is there they become Open
  // and Remove. While it installs, a bar shows how far it is.
  import { open as pickFolder } from "@tauri-apps/plugin-dialog";
  import { api, errorText, type Kind, type Platform, type State } from "../lib/api";
  import { jobs, key, results, run, say } from "../lib/jobs.svelte";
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
    if (result && !job) load();
  });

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

  async function install(anyway = false) {
    warning = "";
    if (kind === "skill") {
      let folder: string | null = null;
      if (!platform.hermes) {
        const picked = await pickFolder({ directory: true, title: `Where should “${name}” be saved?` });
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
      });
      if (results[k] && !results[k].ok && !results[k].text) delete results[k];
      return;
    }
    await run(k, "install", (on) => {
      if (kind === "app") return api.installApp(id, source, pkg, on);
      if (kind === "extension") return api.installExtension(id);
      return api.installPlugin(id);
    });
  }

  async function remove() {
    await run(k, "remove", (on) => api.removeItem(kind, id, source, on));
  }

  async function openIt() {
    try {
      await api.openApp(id, source);
    } catch (e) {
      say(errorText(e));
    }
  }

  async function send() {
    sending = true;
    try {
      const how = await api.sendToAgent(kind, name, id);
      say(how === "to-will" ? `Sent to Will. Its chat has a dot in the top bar.` : `Prompt copied. Paste it into any AI chat.`);
    } catch (e) {
      say(errorText(e));
    } finally {
      sending = false;
    }
  }

  const sendTitle = $derived(
    platform.wisp ? "Will installs it in a new chat in the background" : "Copies a prompt to paste into any AI chat",
  );
</script>

<div class="actions">
  {#if job}
    <div class="progress" role="status" aria-live="polite">
      <div class="bar" class:unknown={job.progress.percent === null}>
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
      <button class="pill" onclick={send} disabled={sending} title={sendTitle}>
        <Icon name={platform.wisp ? "send" : "copy"} size={14} />Send to agent
      </button>
    </div>
  {/if}

  {#if warning}
    <div class="warn">
      <Icon name="warn" size={15} />
      <p>{warning}</p>
      <button class="pill small" onclick={() => (warning = "")}>Cancel</button>
      <button class="pill small primary" onclick={() => install(true)}>Add anyway</button>
    </div>
  {/if}

  {#if !job && result}
    <p class="note" class:bad={!result.ok}>
      {#if result.ok}
        {#if result.done?.restart}Added. Restart the computer to finish.
        {:else if result.done?.relogin}Done. Log out and back in to see it.
        {:else if result.text}{result.text}
        {/if}
      {:else}{result.text}{/if}
    </p>
  {:else if !job && st && !st.installed}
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
  .actions { display: flex; flex-direction: column; gap: 10px; }
  .row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
  .progress { display: flex; flex-direction: column; gap: 6px; width: min(340px, 100%); }
  .bar { height: 6px; border-radius: 999px; background: var(--wisp-surface-sunken); overflow: hidden; }
  .bar span { display: block; height: 100%; border-radius: inherit; background: var(--wisp-accent); transition: width 0.3s ease-out; }
  .bar.unknown span { animation: slide 1.2s ease-in-out infinite; }
  @keyframes slide { from { transform: translateX(-100%); } to { transform: translateX(340%); } }
  .what { font-size: 13px; color: var(--wisp-text-secondary); }
  .have, .restart { display: inline-flex; align-items: center; gap: 6px; font-size: 14px; font-weight: 600; color: var(--ok); padding: 0 6px; }
  .restart { color: #A86A00; }
  .note { font-size: 13px; color: var(--wisp-text-secondary); max-width: 520px; }
  .note.bad { color: var(--danger); }
  .warn {
    display: grid;
    grid-template-columns: auto 1fr auto auto;
    gap: 10px;
    align-items: center;
    padding: 12px 14px;
    border-radius: 14px;
    background: #FFF6E5;
    color: #7A4B00;
    font-size: 13px;
    max-width: 640px;
  }
  @media (prefers-reduced-motion: reduce) { .bar.unknown span { animation: none; } }
</style>
