<script lang="ts">
  // A desktop add-on's or one of Will's plugins' page.
  import { api, errorText, type Card, type ExtensionDetails, type Platform, type PluginDetails } from "../lib/api";
  import Actions from "./Actions.svelte";
  import Description from "./Description.svelte";
  import DetailHeader from "./DetailHeader.svelte";
  import Info from "./Info.svelte";
  import Shots from "./Shots.svelte";
  let { card, platform }: { card: Card; platform: Platform } = $props();

  let ext = $state<ExtensionDetails | null>(null);
  let plugin = $state<PluginDetails | null>(null);
  let error = $state("");
  let generation = 0;
  async function load() {
    const mine = ++generation;
    error = "";
    try {
      if (card.kind === "extension") { const result = await api.extensionDetails(card.id); if (mine !== generation) return; ext = result; }
      else { const result = await api.pluginDetails(card.id); if (mine !== generation) return; plugin = result; }
    } catch (e) {
      if (mine !== generation) return;
      error = errorText(e);
    }
  }
  $effect(() => {
    card;
    ext = plugin = null;
    load();
  });
</script>

{#if error}
  <div class="empty"><p>{error}</p><button class="pill" style="margin-top: 12px" onclick={load}>Try again</button></div>
{:else if card.kind === "extension"}
  <DetailHeader icon={ext?.icon ?? card.icon} kind="extension" name={ext?.name ?? card.name} by={ext?.creator ?? card.by} summary="A desktop add-on for GNOME">
    <Actions kind="extension" id={card.id} name={card.name} source="gnome" {platform} />
  </DetailHeader>
  {#if ext}
    <Shots shots={ext.screenshot ? [ext.screenshot] : []} />
    <Description text={ext.description} />
    <Info
      rows={[
        { label: "Version", value: ext.version },
        { label: "Downloads", value: ext.downloads ? ext.downloads.toLocaleString() : "" },
        { label: "Comes from", value: "extensions.gnome.org", link: ext.page },
        { label: "Website", value: ext.homepage.replace(/^https?:\/\//, "").replace(/\/$/, ""), link: ext.homepage },
      ]}
    />
  {/if}
{:else}
  <DetailHeader icon={plugin?.icon || card.icon} kind="plugin" name={plugin?.title || card.name} by={plugin?.maintainer ?? card.by} verified={card.verified} verifiedText="Official" summary="A plugin for Will">
    <Actions kind="plugin" id={card.id} name={plugin?.title || card.name} source="hermes" {platform} />
  </DetailHeader>
  {#if plugin}
    {#if plugin.too_new}<p class="warn">This plugin needs a newer version of Will's engine than this Wisp has.</p>{/if}
    <Shots shots={plugin.screenshots} />
    <Description text={plugin.description} />
    <Info
      rows={[
        { label: "Version", value: plugin.version },
        { label: "Kind", value: plugin.tier === "official" ? "Official" : "Community" },
        { label: "Topic", value: plugin.category },
        { label: "Gives Will", value: plugin.tools.length ? `${plugin.tools.length} ${plugin.tools.length === 1 ? "tool" : "tools"}` : "" },
        { label: "Code", value: plugin.repo.replace(/^https?:\/\/(www\.)?github\.com\//, ""), link: plugin.repo },
        { label: "Guide", value: plugin.docs ? "Read it" : "", link: plugin.docs },
      ]}
    />
  {/if}
{/if}

<style>
  .warn { margin: -12px 12px 20px; font-size: 13px; color: var(--wisp-warning-text); }
</style>
