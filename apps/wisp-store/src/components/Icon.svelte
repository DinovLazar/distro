<script lang="ts">
  // The store's line icons, drawn like the Wisp app's (1.6 px strokes).
  let { name, size = 16 }: { name: string; size?: number } = $props();
</script>

<svg width={size} height={size} viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6"
  stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
  {#if name === "home"}
    <path d="M2.5 7.2 8 2.5l5.5 4.7V13a1 1 0 0 1-1 1h-3v-3.5h-3V14h-3a1 1 0 0 1-1-1z" />
  {:else if name === "apps"}
    <rect x="2.2" y="2.2" width="4.6" height="4.6" rx="1.4" /><rect x="9.2" y="2.2" width="4.6" height="4.6" rx="1.4" /><rect x="2.2" y="9.2" width="4.6" height="4.6" rx="1.4" /><rect x="9.2" y="9.2" width="4.6" height="4.6" rx="1.4" />
  {:else if name === "skills"}
    <path d="M8 1.8 9.4 6.6 14.2 8 9.4 9.4 8 14.2 6.6 9.4 1.8 8 6.6 6.6z" />
  {:else if name === "addons"}
    <path d="M6.5 2.5h3v2a1.2 1.2 0 1 0 2.4 0v-.2h1.6v3.2h-1.8a1.3 1.3 0 1 0 0 2.6h1.8v3.4H3.5V10h1.7a1.3 1.3 0 1 0 0-2.6H3.5V4.3h3z" />
  {:else if name === "plugin"}
    <path d="M6 2.5v2.5M10 2.5v2.5" /><path d="M3.5 5h9v2.5a4.5 4.5 0 0 1-9 0z" /><path d="M8 12v2" />
  {:else if name === "installed"}
    <rect x="2" y="2.5" width="12" height="11" rx="2.5" /><path d="m5.3 8.2 1.9 1.9 3.6-3.9" />
  {:else if name === "updates"}
    <path d="M13 8a5 5 0 1 1-1.5-3.6" /><path d="M13.2 2.6v2.6h-2.6" />
  {:else if name === "search"}
    <circle cx="7" cy="7" r="4.5" /><path d="m10.5 10.5 3 3" />
  {:else if name === "back"}
    <path d="M10 3 5 8l5 5" />
  {:else if name === "next"}
    <path d="M6 3l5 5-5 5" />
  {:else if name === "close"}
    <path d="M4 4l8 8M12 4l-8 8" />
  {:else if name === "minimize"}
    <path d="M4 8h8" />
  {:else if name === "maximize"}
    <rect x="3.5" y="3.5" width="9" height="9" rx="1.5" />
  {:else if name === "download"}
    <path d="M8 2.5v8M4.5 7 8 10.5 11.5 7" /><path d="M3 13.5h10" />
  {:else if name === "send"}
    <path d="M14 2 7.2 8.8" /><path d="M14 2 9.6 14l-2.4-5.2L2 6.4z" />
  {:else if name === "check"}
    <path d="M3 8.5 6.5 12 13 4.5" />
  {:else if name === "verified"}
    <path d="M8 1.5 9.6 3l2.2-.2.4 2.2L14 6.3l-1 2 1 2-1.8 1.3-.4 2.2-2.2-.2L8 15l-1.6-1.4-2.2.2-.4-2.2L2 10.3l1-2-1-2L3.8 5l.4-2.2 2.2.2z" fill="currentColor" stroke="none" /><path d="m5.6 8.2 1.6 1.6 3.2-3.4" stroke="#fff" stroke-width="1.5" />
  {:else if name === "open"}
    <path d="M9.5 2.5h4v4M13.5 2.5 8 8" /><path d="M12 9.5V12a1.5 1.5 0 0 1-1.5 1.5H4A1.5 1.5 0 0 1 2.5 12V5.5A1.5 1.5 0 0 1 4 4h2.5" />
  {:else if name === "trash"}
    <path d="M2.5 4.5h11M6.5 4.5V3a1 1 0 0 1 1-1h1a1 1 0 0 1 1 1v1.5" /><path d="M4 4.5l.7 8.6a1.5 1.5 0 0 0 1.5 1.4h3.6a1.5 1.5 0 0 0 1.5-1.4l.7-8.6" />
  {:else if name === "copy"}
    <rect x="5" y="5" width="9" height="9" rx="2" /><path d="M11 5V3.5A1.5 1.5 0 0 0 9.5 2h-6A1.5 1.5 0 0 0 2 3.5v6A1.5 1.5 0 0 0 3.5 11H5" />
  {:else if name === "restart"}
    <path d="M8 2v5" /><path d="M4.4 4.3a5 5 0 1 0 7.2 0" />
  {:else if name === "warn"}
    <path d="M8 2 14.5 13.5h-13z" /><path d="M8 6.5v3M8 11.6v.1" />
  {:else if name === "music"}
    <path d="M6 12.5V3.5l7-1.5v9" /><circle cx="4.3" cy="12.5" r="1.8" /><circle cx="11.3" cy="11" r="1.8" />
  {:else if name === "code"}
    <path d="M5.5 4.5 2 8l3.5 3.5M10.5 4.5 14 8l-3.5 3.5M9 3 7 13" />
  {:else if name === "school"}
    <path d="M1.5 6 8 3l6.5 3L8 9z" /><path d="M4 7.3v3.2c1 1 2.4 1.5 4 1.5s3-.5 4-1.5V7.3" />
  {:else if name === "game"}
    <path d="M4.5 5h7a3 3 0 0 1 3 3.2l-.3 2.3a1.6 1.6 0 0 1-2.8.8L10 10H6l-1.4 1.3a1.6 1.6 0 0 1-2.8-.8l-.3-2.3A3 3 0 0 1 4.5 5z" /><path d="M5 7v2M4 8h2" />
  {:else if name === "image"}
    <rect x="1.5" y="2.5" width="13" height="11" rx="2" /><circle cx="5.5" cy="6.5" r="1.3" /><path d="m2 12 4-4 3 3 2-2 3.5 3.5" />
  {:else if name === "globe"}
    <circle cx="8" cy="8" r="6" /><path d="M2 8h12M8 2c1.8 1.7 2.6 3.7 2.6 6S9.8 12.3 8 14C6.2 12.3 5.4 10.3 5.4 8S6.2 3.7 8 2z" />
  {:else if name === "office"}
    <path d="M4 1.5h5l3.5 3.5v9.5H4z" /><path d="M9 1.5V5h3.5M6 8.5h4.5M6 11h4.5" />
  {:else if name === "science"}
    <path d="M6 2h4M6.5 2v4.2L3 12.6A1 1 0 0 0 3.9 14h8.2a1 1 0 0 0 .9-1.4L9.5 6.2V2" /><path d="M4.6 10h6.8" />
  {:else if name === "system"}
    <rect x="1.8" y="2.5" width="12.4" height="8.5" rx="1.5" /><path d="M5.5 13.5h5M8 11v2.5" />
  {:else if name === "tool"}
    <path d="M9.8 2.6a3.2 3.2 0 0 0-3.9 4.1L2.4 10.2a1.3 1.3 0 0 0 1.9 1.9l3.5-3.5a3.2 3.2 0 0 0 4.1-3.9L10 6.6 8.9 6.5 8.8 5.4z" />
  {:else if name === "terminal"}
    <rect x="1.8" y="2.5" width="12.4" height="11" rx="2" /><path d="m4.5 6.5 2 1.8-2 1.8M8.5 10.5h3" />
  {/if}
</svg>
