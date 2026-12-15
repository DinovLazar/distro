<script lang="ts">
  // An app's page: Download and Send to agent, screenshots, what it does,
  // and where it comes from (Flathub first, D-5.01-4).
  import { api, errorText, sizeText, type AppDetails, type Card, type Platform } from "../lib/api";
  import Actions from "./Actions.svelte";
  import Description from "./Description.svelte";
  import DetailHeader from "./DetailHeader.svelte";
  import Info from "./Info.svelte";
  import Shots from "./Shots.svelte";
  let { card, platform }: { card: Card; platform: Platform } = $props();

  let app = $state<AppDetails | null>(null);
  let error = $state("");
  let generation = 0;
  async function load() {
    const mine = ++generation;
    error = "";
    try {
      { const result = await api.appDetails(card.id, card.source); if (mine !== generation) return; app = result; }
    } catch (e) {
      if (mine !== generation) return;
      error = errorText(e);
    }
  }
  $effect(() => {
    card;
    app = null;
    load();
  });
  const date = (t: number) => (t ? new Date(t * 1000).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" }) : "");
  const sourceText = $derived(
    !app ? "" : app.source === "flathub" ? "Flathub" : `${platform.distro}${platform.image_based ? " (added to the system)" : ""}`,
  );
</script>

{#if error}
  <div class="empty"><p>{error}</p><button class="pill" style="margin-top: 12px" onclick={load}>Try again</button></div>
{:else if !app}
  <div class="loading">
    <div class="ghost" style="width: 96px; height: 96px; border-radius: 26px"></div>
    <div style="flex: 1"><div class="ghost" style="height: 28px; width: 40%; margin-bottom: 10px"></div><div class="ghost" style="height: 16px; width: 60%"></div></div>
  </div>
{:else}
  <DetailHeader icon={app.icon || card.icon} kind="app" name={app.name} by={app.developer} verified={app.verified} verifiedText="Verified by Flathub" summary={app.summary}>
    <Actions kind="app" id={app.id} name={app.name} source={app.source} pkg={app.package} {platform} />
  </DetailHeader>
  <Shots shots={app.screenshots} />
  <Description html={app.description} />
  <Info
    rows={[
      { label: "Version", value: app.version },
      { label: "Updated", value: date(app.released) },
      { label: "Licence", value: app.license },
      { label: "Comes from", value: sourceText },
      { label: "Download", value: sizeText(app.download_size) },
      { label: "Size on disk", value: sizeText(app.installed_size) },
      { label: "Website", value: app.homepage.replace(/^https?:\/\//, "").replace(/\/$/, ""), link: app.homepage },
      { label: "Package", value: app.package },
    ]}
  />
{/if}

<style>
  .loading { display: flex; gap: 24px; margin: 4px 12px; }
</style>
