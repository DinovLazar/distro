<script lang="ts">
  // An on/off switch for the harness pages (Phase 4.03): a skill or a
  // plugin. Blue when on, like GNOME's own; it waits while the change is
  // being made. While busy it stays focusable and only ignores presses:
  // a disabled button would drop keyboard focus to the page (A11Y-14).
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
  aria-disabled={busy}
  aria-busy={busy}
  onclick={(e) => {
    e.stopPropagation();
    if (busy) return;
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
    background: var(--wisp-switch-off);
    /* The off track's edge, 3.3:1 on white, so an off switch still reads
       as a control (D-7.02-9; A11Y-09, VIS-14). */
    box-shadow: inset 0 0 0 1px var(--wisp-control-edge);
    transition: background 0.16s ease, box-shadow 0.16s ease;
  }
  .switch.on { background: var(--wisp-accent); box-shadow: none; }
  .switch.busy { opacity: 0.55; cursor: progress; }
  .knob {
    position: absolute;
    top: 2px;
    left: 2px;
    width: 16px;
    height: 16px;
    border-radius: 50%;
    background: #fff;
    box-shadow: 0 1px 2px rgba(var(--wisp-shadow-rgb), 0.25);
    transition: transform 0.16s ease;
  }
  .switch.on .knob { transform: translateX(14px); }
</style>
