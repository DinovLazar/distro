<script lang="ts">
  // Extended-view's right panel (Phase 3.03, D-3.03-1): the parts of the
  // harness, greyed until Part 4 builds each one (roadmap.md, 4.02 to 4.06).
  import Icon from "./Icon.svelte";

  const PARTS = [
    { icon: "folder", name: "Projects", about: "Your Projects folder", phase: "4.02" },
    { icon: "clock", name: "Crons", about: "Jobs on a schedule", phase: "4.03" },
    { icon: "plugin", name: "Plugins", about: "Add-ons for Will", phase: "4.03" },
    { icon: "settings", name: "Settings", about: "Providers, keys, MCPs", phase: "4.04" },
    { icon: "memory", name: "Memory", about: "Off by default", phase: "4.05" },
    { icon: "build", name: "Self-building", about: "Off by default", phase: "4.06" },
  ];
</script>

<nav aria-label="Harness">
  {#each PARTS as part (part.name)}
    <div class="part" aria-disabled="true" title="Coming in Part 4 (phase {part.phase})">
      <span class="icon"><Icon name={part.icon} size={15} /></span>
      <span class="text">
        <span class="name">{part.name}</span>
        <span class="about">{part.about}</span>
      </span>
      <span class="soon">Part 4</span>
    </div>
  {/each}
  <p class="note">These arrive in Part 4. Chats on the left work now.</p>
</nav>

<style>
  nav { display: flex; flex-direction: column; gap: 2px; padding: 0 10px 20px; }
  .part {
    display: grid;
    grid-template-columns: 30px 1fr auto;
    align-items: center;
    gap: 10px;
    padding: 8px 10px;
    border-radius: var(--wisp-radius-control);
    cursor: default;
  }
  .icon {
    width: 30px;
    height: 30px;
    border-radius: var(--wisp-radius-control);
    background: var(--wisp-surface-sunken);
    display: grid;
    place-items: center;
    color: var(--t3);
  }
  .text { display: flex; flex-direction: column; min-width: 0; }
  .name { font-size: 13.5px; font-weight: 600; color: var(--wisp-text-secondary); line-height: 1.4; }
  .about { font-size: 12px; color: var(--t3); line-height: 1.4; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .soon {
    font-size: 10.5px;
    font-weight: 600;
    letter-spacing: 0.02em;
    color: var(--t3);
    border: 1px solid var(--wisp-border);
    border-radius: var(--wisp-radius-pill);
    padding: 0 7px;
    line-height: 18px;
  }
  .note { margin-top: 12px; padding: 0 10px; font-size: 12px; color: var(--t3); line-height: 1.5; }
</style>
