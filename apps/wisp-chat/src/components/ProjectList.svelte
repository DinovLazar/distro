<script lang="ts">
  // Projects, at the top of extended-view's left panel, above the chats
  // (Phase 4.01, D-4.01-3). A project groups chats and files; phase 4.02
  // builds them together with old chats. Until then the place is held.
  import Icon from "./Icon.svelte";
</script>

<section aria-label="Projects">
  <h3>Projects</h3>
  <div class="row" aria-disabled="true" title="Projects arrive in phase 4.02">
    <span class="icon"><Icon name="folder" size={14} /></span>
    <span class="text">
      <span class="name">New project</span>
      <span class="about">Group chats and files</span>
    </span>
    <span class="soon">4.02</span>
  </div>
</section>

<style>
  section { display: flex; flex-direction: column; padding: 0 10px 6px; }
  h3 {
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.01em;
    color: var(--wisp-text-secondary);
    padding: 4px 10px 6px;
  }
  .row {
    display: grid;
    grid-template-columns: 28px 1fr auto;
    align-items: center;
    gap: 10px;
    padding: 6px 10px;
    border-radius: var(--wisp-radius-control);
    cursor: default;
  }
  .icon {
    width: 28px;
    height: 28px;
    border-radius: 9px;
    border: 1px dashed #D3D2CC;
    display: grid;
    place-items: center;
    color: var(--t3);
  }
  .text { display: flex; flex-direction: column; min-width: 0; }
  .name { font-size: 13.5px; font-weight: 500; line-height: 1.4; color: var(--wisp-text-secondary); }
  .about { font-size: 12px; line-height: 1.4; color: var(--t3); }
  .soon {
    font-size: 10.5px;
    font-weight: 600;
    color: var(--t3);
    border: 1px solid var(--wisp-border);
    border-radius: var(--wisp-radius-pill);
    padding: 0 7px;
    line-height: 18px;
  }
</style>
