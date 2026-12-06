<script lang="ts">
  // An AppStream description (p, ul, ol, li, em, code), cleaned before it
  // is shown; or plain text with line breaks.
  import DOMPurify from "dompurify";
  let { html = "", text = "" }: { html?: string; text?: string } = $props();
  const clean = $derived(
    html ? DOMPurify.sanitize(html, { ALLOWED_TAGS: ["p", "ul", "ol", "li", "em", "code", "strong", "b", "i", "br"], ALLOWED_ATTR: [] }) : "",
  );
</script>

<div class="desc">
  {#if clean}
    {@html clean}
  {:else}
    {#each text.split(/\n{2,}/) as para, i (i)}<p>{para}</p>{/each}
  {/if}
</div>

<style>
  .desc { margin: 0 12px 28px; max-width: 720px; font-size: 15px; }
  .desc :global(p) { margin-bottom: 10px; white-space: pre-line; }
  .desc :global(ul), .desc :global(ol) { margin: 0 0 10px 20px; padding: 0; }
  .desc :global(li) { margin-bottom: 4px; }
  .desc :global(code) { font-size: 13px; background: var(--wisp-surface-sunken); padding: 1px 5px; border-radius: 5px; }
</style>
