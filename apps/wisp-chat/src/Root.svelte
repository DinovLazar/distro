<script lang="ts">
  // What the window shows: the first-run setup (`wisp-chat --setup`, Phase
  // 7.06), then Meet Will in the chat; otherwise the chat at once.
  import { getCurrentWindow } from "@tauri-apps/api/window";
  import { onMount } from "svelte";
  import App from "./App.svelte";
  import Setup from "./components/Setup.svelte";
  import { launch } from "./lib/engine";

  let mode = $state<"loading" | "setup" | "chat">("loading");
  let intro = $state(false);

  onMount(async () => {
    const start = await launch().catch(() => null);
    mode = start?.setup ? "setup" : "chat";
  });

  function done(meetWill: boolean) {
    if (!meetWill) {
      getCurrentWindow().close();
      return;
    }
    intro = true;
    mode = "chat";
  }
</script>

{#if mode === "setup"}
  <Setup onDone={done} />
{:else if mode === "chat"}
  <App {intro} />
{/if}
