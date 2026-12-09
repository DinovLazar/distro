<script lang="ts">
  // The few line icons chat-view needs, drawn like the mockups (1.6 px strokes).
  let { name, size = 16 }: { name: string; size?: number } = $props();
</script>

<svg width={size} height={size} viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6"
  stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
  {#if name === "harness"}
    <rect x="2" y="2.5" width="12" height="11" rx="2.5" /><path d="M6 2.5v11" />
  {:else if name === "plus"}
    <path d="M8 3v10M3 8h10" />
  {:else if name === "mic"}
    <rect x="5.5" y="1.5" width="5" height="8" rx="2.5" /><path d="M3 7.5a5 5 0 0 0 10 0M8 12.5v2" />
  {:else if name === "send"}
    <path d="M8 13V3M3.5 7.5 8 3l4.5 4.5" />
  {:else if name === "stop"}
    <rect x="4" y="4" width="8" height="8" rx="1.5" fill="currentColor" stroke="none" />
  {:else if name === "close"}
    <path d="M4 4l8 8M12 4l-8 8" />
  {:else if name === "check"}
    <path d="M3 8.5 6.5 12 13 4.5" />
  {:else if name === "file"}
    <path d="M4 1.5h5l3.5 3.5v9.5H4z" /><path d="M9 1.5V5h3.5" />
  {:else if name === "folder"}
    <path d="M1.5 4a1.5 1.5 0 0 1 1.5-1.5h3l1.5 1.5H13A1.5 1.5 0 0 1 14.5 5.5v6.5A1.5 1.5 0 0 1 13 13.5H3A1.5 1.5 0 0 1 1.5 12z" />
  {:else if name === "image"}
    <rect x="1.5" y="2.5" width="13" height="11" rx="2" /><circle cx="5.5" cy="6.5" r="1.3" /><path d="m2 12 4-4 3 3 2-2 3.5 3.5" />
  {:else if name === "arrow-down"}
    <path d="M8 3v10M3.5 8.5 8 13l4.5-4.5" />
  {:else if name === "copy"}
    <rect x="5" y="5" width="9" height="9" rx="2" /><path d="M11 5V3.5A1.5 1.5 0 0 0 9.5 2h-6A1.5 1.5 0 0 0 2 3.5v6A1.5 1.5 0 0 0 3.5 11H5" />
  {:else if name === "retry"}
    <path d="M13 8a5 5 0 1 1-1.5-3.5" /><path d="M13 2.5v3h-3" />
  {:else if name === "edit"}
    <path d="M10.5 2.5l3 3L6 13H3v-3z" />
  {:else if name === "chevron"}
    <path d="M4 6l4 4 4-4" />
  {:else if name === "minimize"}
    <path d="M4 8h8" />
  {:else if name === "search"}
    <circle cx="7" cy="7" r="4.5" /><path d="m10.5 10.5 3 3" />
  {:else if name === "compose"}
    <path d="M13.5 8.5v4a1.5 1.5 0 0 1-1.5 1.5H4A1.5 1.5 0 0 1 2.5 12.5V4A1.5 1.5 0 0 1 4 2.5h4" /><path d="M11.5 2a1.4 1.4 0 0 1 2 2L8 9.5l-2.5.5.5-2.5z" />
  {:else if name === "back"}
    <path d="M10 3 5 8l5 5" />
  {:else if name === "clock"}
    <circle cx="8" cy="8" r="6.2" /><path d="M8 4.5V8l2.5 1.6" />
  {:else if name === "plugin"}
    <path d="M6 2.5v2.5M10 2.5v2.5" /><path d="M3.5 5h9v2.5a4.5 4.5 0 0 1-9 0z" /><path d="M8 12v2" />
  {:else if name === "settings"}
    <path d="M2.5 4.5h6M11.5 4.5h2M2.5 11.5h2M7.5 11.5h6" /><circle cx="10" cy="4.5" r="1.6" /><circle cx="6" cy="11.5" r="1.6" />
  {:else if name === "memory"}
    <path d="M8 2.5c-3 0-5 2.2-5 4.8 0 1.7.9 3 2.2 3.8v2.4h5.6v-2.4C12.1 10.3 13 9 13 7.3c0-2.6-2-4.8-5-4.8z" /><path d="M6.2 7.5 8 6l1.8 1.5" />
  {:else if name === "build"}
    <path d="M9.8 2.6a3.2 3.2 0 0 0-3.9 4.1L2.4 10.2a1.3 1.3 0 0 0 1.9 1.9l3.5-3.5a3.2 3.2 0 0 0 4.1-3.9L10 6.6 8.9 6.5 8.8 5.4z" /><path d="M10.5 11.5h3M12 10v3" />
  {:else if name === "skills"}
    <path d="M8 1.8 9.4 6.6 14.2 8 9.4 9.4 8 14.2 6.6 9.4 1.8 8 6.6 6.6z" />
  {:else if name === "usage"}
    <path d="M2.5 13.5h11" /><path d="M4.5 13.5V9M8 13.5V4.5M11.5 13.5V7" />
  {:else if name === "activity"}
    <path d="M1.8 8.5h2.7L6.3 4l3.4 8 1.8-4h2.7" />
  {:else if name === "phone"}
    <rect x="4.2" y="1.5" width="7.6" height="13" rx="2" /><path d="M7 12h2" />
  {:else if name === "next"}
    <path d="M6 3l5 5-5 5" />
  {:else if name === "pin"}
    <path d="M6 2h4l-.5 4 2.5 2.5H4L6.5 6z" /><path d="M8 8.5V14" />
  {:else if name === "trash"}
    <path d="M2.5 4.5h11M6.5 4.5V3a1 1 0 0 1 1-1h1a1 1 0 0 1 1 1v1.5" /><path d="M4 4.5l.7 8.6a1.5 1.5 0 0 0 1.5 1.4h3.6a1.5 1.5 0 0 0 1.5-1.4l.7-8.6" />
  {:else if name === "more"}
    <circle cx="3.5" cy="8" r=".9" fill="currentColor" /><circle cx="8" cy="8" r=".9" fill="currentColor" /><circle cx="12.5" cy="8" r=".9" fill="currentColor" />
  {:else if name === "open"}
    <path d="M9.5 2.5h4v4M13.5 2.5 8 8" /><path d="M12 9.5V12a1.5 1.5 0 0 1-1.5 1.5H4A1.5 1.5 0 0 1 2.5 12V5.5A1.5 1.5 0 0 1 4 4h2.5" />
  {:else if name === "record"}
    <circle cx="8" cy="8" r="6" /><circle cx="8" cy="8" r="2.6" fill="currentColor" stroke="none" />
  {:else if name === "maximize"}
    <rect x="3.5" y="3.5" width="9" height="9" rx="1.5" />
  {/if}
</svg>
