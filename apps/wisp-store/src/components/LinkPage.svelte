<script lang="ts">
  // A link or install file for something Wisp Store doesn't offer (Phase
  // 5.03): what it is, why, and a hand-off to GNOME Software, which stays on
  // Wisp next to the store (D-5.03-1).
  import { api, errorText, type Opened } from "../lib/api";
  import { say } from "../lib/jobs.svelte";
  import DetailHeader from "./DetailHeader.svelte";
  let { opened }: { opened: Extract<Opened, { kind: "elsewhere" }> } = $props();

  let busy = $state(false);
  async function handOff() {
    busy = true;
    try {
      await api.openElsewhere(opened.app, opened.file);
      say("Opening it in GNOME Software");
    } catch (e) {
      say(errorText(e), true);
    } finally {
      setTimeout(() => (busy = false), 1500);
    }
  }
</script>

<DetailHeader icon={opened.icon} kind="app" name={opened.name} summary={opened.reason}>
  {#if opened.can_hand_off}
    <button class="pill primary" disabled={busy} onclick={handOff}>Open in GNOME Software</button>
  {/if}
</DetailHeader>
