<script lang="ts">
  // An on/off switch for the harness pages (Phase 4.03): a skill or a
  // plugin. Blue when on, like GNOME's own; it waits while the change is
  // being made.
  let {
    on,
    label,
    busy = false,
    onChange,
  }: { on: boolean; label: string; busy?: boolean; onChange: (on: boolean) => void } = $props();
</script>

<button
  class="switch"
  class:on
  class:busy
  role="switch"
  aria-checked={on}
  aria-label={label}
  title={on ? "On" : "Off"}
  disabled={busy}
  onclick={(e) => {
    e.stopPropagation();
    onChange(!on);
  }}
>
  <span class="knob"></span>
</button>

<style>
  .switch {
    flex: none;
    position: relative;
    width: 34px;
    height: 20px;
    border-radius: 10px;
    background: #D9D9D6;
    transition: background 0.16s ease;
  }
  .switch.on { background: var(--wisp-accent); }
  .switch.busy { opacity: 0.55; cursor: progress; }
  .knob {
    position: absolute;
    top: 2px;
    left: 2px;
    width: 16px;
    height: 16px;
    border-radius: 50%;
    background: #fff;
    box-shadow: 0 1px 2px rgba(17, 18, 20, 0.25);
    transition: transform 0.16s ease;
  }
  .switch.on .knob { transform: translateX(14px); }
</style>
