<script lang="ts">
  // Pick which model Will uses and how hard it thinks, for this message and
  // the ones after it. Lives inside the composer: no options outside the chat.
  import { EFFORTS, modelOptions, prettyModel, saveChoice, type ModelChoice, type ModelOptions } from "../lib/models";
  import Icon from "./Icon.svelte";
  import { pop } from "../lib/motion";
  import { popover, roving } from "../lib/a11y.svelte";

  let { choice = $bindable(), disabled }: { choice: ModelChoice; disabled: boolean } = $props();

  let open = $state(false);
  let trigger = $state<HTMLButtonElement>();
  const uid = $props.id();
  let options = $state<ModelOptions | null>(null);
  let error = $state("");

  async function refresh() {
    try {
      options = await modelOptions();
      error = "";
      // A remembered model that is gone (key removed) falls back to the default.
      if (choice.model && !options.providers.some((p) => p.slug === choice.provider && p.models.some((m) => m.id === choice.model))) {
        choice = { ...choice, provider: null, model: null };
        saveChoice(choice);
      }
    } catch {
      error = "Couldn’t load Will’s models.";
    }
  }

  $effect(() => {
    if (!disabled) refresh();
  });

  const current = $derived(
    choice.model ? { provider: choice.provider, model: choice.model } : { provider: options?.provider ?? "", model: options?.model ?? "" },
  );
  const reasoning = $derived(
    options?.providers.find((p) => p.slug === current.provider)?.models.find((m) => m.id === current.model)?.reasoning ?? true,
  );
  const effortLabel = $derived(EFFORTS.find((e) => e.value === choice.effort)?.label ?? "Auto");
  const label = $derived(current.model ? prettyModel(current.model) : "Model");

  function pick(provider: string | null, model: string | null) {
    choice = { ...choice, provider, model };
    saveChoice(choice);
  }
  function effort(value: string | null) {
    choice = { ...choice, effort: value };
    saveChoice(choice);
  }
  function toggle() {
    open = !open;
    if (open) refresh();
  }
</script>

<div class="picker">
  <button class="pill" bind:this={trigger} {disabled} aria-haspopup="dialog" aria-expanded={open} onclick={toggle}
    title="Choose the model and how hard Will thinks">
    <span class="name">{label}</span>
    {#if reasoning && choice.effort}<span class="effort">· {effortLabel}</span>{/if}
    <Icon name="chevron" size={10} />
  </button>

  {#if open}
    <!-- A click outside closes the panel; keyboard users have Escape. The
         panel takes focus on the model in use and gives it back to the
         button when it closes (A11Y-13, CHF-14). The two lists are
         radiogroups with one tab stop each: the arrow keys pick. -->
    <div class="scrim" aria-hidden="true" onclick={() => (open = false)}></div>
    <div class="panel" role="dialog" aria-label="Model and effort" tabindex="-1" transition:pop
      use:popover={{ onClose: () => (open = false), returnTo: trigger, initial: '.row[aria-checked="true"]' }}>
      <p class="caption" id="{uid}-model">Model</p>
      <div class="list" role="radiogroup" aria-labelledby="{uid}-model" use:roving>
        {#if options}
          <button class="row" class:on={!choice.model} role="radio" aria-checked={!choice.model}
            onclick={() => pick(null, null)}>
            <span class="text">
              <span class="title">Will’s default</span>
              <span class="sub">{prettyModel(options.model)}</span>
            </span>
            {#if !choice.model}<Icon name="check" size={14} />{/if}
          </button>
          {#each options.providers as p (p.slug)}
            <p class="group">{p.name}</p>
            {#each p.models as m (m.id)}
              {@const on = choice.provider === p.slug && choice.model === m.id}
              <button class="row" class:on role="radio" aria-checked={on} onclick={() => pick(p.slug, m.id)} title={m.id}>
                <span class="text"><span class="title">{prettyModel(m.id)}</span></span>
                {#if on}<Icon name="check" size={14} />{/if}
              </button>
            {/each}
          {/each}
        {:else}
          <p class="note">{error || "Loading…"}</p>
        {/if}
      </div>

      <p class="caption" id="{uid}-effort">Effort</p>
      {#if reasoning}
        <div class="efforts" role="radiogroup" aria-labelledby="{uid}-effort" use:roving>
          {#each EFFORTS as e (e.label)}
            <button role="radio" aria-checked={choice.effort === e.value} class:on={choice.effort === e.value}
              onclick={() => effort(e.value)}>{e.label}</button>
          {/each}
        </div>
        <p class="note">Higher effort thinks longer: better on hard jobs, slower and costs more.</p>
      {:else}
        <p class="note">This model has no effort setting.</p>
      {/if}
    </div>
  {/if}
</div>

<style>
  .picker { position: relative; flex: none; }
  .pill {
    height: 36px;
    max-width: 200px;
    padding: 0 10px 0 12px;
    border-radius: var(--wisp-radius-pill);
    display: inline-flex;
    align-items: center;
    gap: 5px;
    font-size: 13px;
    font-weight: 500;
    color: var(--wisp-text-secondary);
  }
  .pill:hover:not(:disabled) { background: rgba(var(--wisp-tint-rgb), 0.06); color: var(--wisp-text); }
  .pill:disabled { opacity: 0.4; cursor: default; }
  .name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .effort { white-space: nowrap; }
  .scrim { position: fixed; inset: 0; z-index: 4; }
  .panel {
    position: absolute;
    right: 0;
    bottom: 46px;
    transform-origin: bottom right;
    z-index: 5;
    width: 290px;
    padding: 10px;
    border-radius: 16px;
    background: var(--wisp-surface);
    box-shadow: var(--wisp-shadow-raised), 0 0 0 1px rgba(var(--wisp-shadow-rgb), 0.04);
  }
  .caption {
    font-size: 12px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    font-weight: 600;
    color: var(--t3);
    padding: 4px 8px 6px;
  }
  .caption + .efforts, .list + .caption { margin-top: 6px; }
  .list { max-height: 280px; overflow-y: auto; display: flex; flex-direction: column; }
  .group { font-size: 12px; font-weight: 600; color: var(--wisp-text-secondary); padding: 10px 8px 4px; }
  .row {
    min-height: 36px;
    padding: 6px 8px;
    border-radius: 9px;
    display: flex;
    align-items: center;
    gap: 8px;
    text-align: left;
    color: var(--wisp-text);
  }
  .row:hover, .row:focus-visible { background: var(--wisp-surface-sunken); }
  .row:focus-visible, .efforts button:focus-visible { outline: none; box-shadow: inset 0 0 0 2px var(--wisp-focus-ring); }
  .panel:focus { outline: none; }
  .row :global(svg) { color: var(--wisp-accent); flex: none; }
  .text { flex: 1; min-width: 0; display: flex; flex-direction: column; }
  .title { font-size: 14px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .sub { font-size: 12px; color: var(--wisp-text-secondary); }
  .efforts { display: flex; gap: 4px; padding: 0 4px; }
  .efforts button {
    flex: 1;
    height: 32px;
    border-radius: var(--wisp-radius-pill);
    background: var(--wisp-surface-sunken);
    font-size: 13px;
    font-weight: 600;
    color: var(--wisp-text-secondary);
  }
  .efforts button:hover { color: var(--wisp-text); }
  .efforts button.on { background: var(--wisp-text); color: var(--wisp-on-primary); }
  .note { font-size: 12px; color: var(--wisp-text-secondary); padding: 8px 8px 2px; }
</style>
