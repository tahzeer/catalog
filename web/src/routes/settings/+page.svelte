<script lang="ts">
  import { onMount } from "svelte";
  import { api, clearKey, getKey, setKey, type Meta } from "$lib/api";

  let meta = $state<Meta | null>(null);
  let keyInput = $state("");
  let saved = $state(false);

  onMount(async () => {
    keyInput = getKey();
    try {
      meta = await api<Meta>("/v1/meta");
    } catch {
      meta = null;
    }
  });

  function save() {
    setKey(keyInput);
    saved = true;
    setTimeout(() => (saved = false), 1600);
  }

  function forget() {
    clearKey();
    keyInput = "";
  }

  const metaRows = $derived(
    meta
      ? [
          ["Version", meta.version],
          ["Engines", meta.engines.join(", ")],
          ["Image", meta.image_digest],
          ["Storage", meta.storage],
          ["Queue", meta.queue],
          ["Max pages", String(meta.limits.max_pages)],
          ["Default wait", `${meta.limits.default_wait}s`]
        ]
      : []
  );
</script>

<header class="mb-6">
  <h1 class="text-[32px] leading-[1.1] font-[560] tracking-[-0.032em]">Settings</h1>
  <p class="mt-2 max-w-[58ch] text-sm text-muted">
    What this build can render, and the key this browser uses to reach it.
  </p>
</header>

<div class="flex flex-col gap-4">
  <section class="rounded-card border border-line bg-surface shadow-lift">
    <div class="border-b border-line px-5 py-4">
      <h2 class="text-sm font-medium">Instance</h2>
    </div>
    <div class="px-5 py-5">
      {#if meta}
        <dl class="grid grid-cols-[148px_1fr] gap-x-5 gap-y-2.5 text-[13px]">
          {#each metaRows as [label, value]}
            <dt class="text-muted">{label}</dt>
            <dd class="m-0 font-mono text-[12px] tracking-[-0.02em]">{value}</dd>
          {/each}
        </dl>
      {:else}
        <p class="m-0 text-muted">Could not reach the API.</p>
      {/if}
    </div>
  </section>

  <section class="rounded-card border border-line bg-surface shadow-lift">
    <div class="border-b border-line px-5 py-4">
      <h2 class="text-sm font-medium">API key</h2>
    </div>
    <div class="flex flex-col gap-4 px-5 py-5">
      <p class="m-0 text-[13px] text-muted">
        The first key comes from the CLI. Paste it here to unlock the render log and settings.
      </p>
      <pre
        class="m-0 rounded-[9px] border border-line bg-sunken px-4 py-3 font-mono text-xs">catalog admin bootstrap --print-key</pre>
      <div class="flex items-center gap-2.5">
        <input
          class="h-9 min-w-0 flex-1 rounded-[9px] border border-line-strong bg-surface px-3 font-mono text-[12.5px] outline-none placeholder:text-subtle focus:border-accent focus:ring-[3px] focus:ring-accent-soft"
          placeholder="cat_..."
          bind:value={keyInput}
        />
        <button
          class="h-9 rounded-[9px] bg-ink px-3.5 text-[13px] font-medium text-white hover:bg-[#26262c]"
          onclick={save}>Save</button
        >
        <button
          class="h-9 rounded-[9px] border border-line-strong bg-surface px-3.5 text-[13px] font-medium hover:bg-sunken"
          onclick={forget}>Forget</button
        >
      </div>
      {#if saved}
        <span
          class="inline-flex h-[22px] w-fit items-center rounded-[6px] bg-success-soft px-2 text-[11.5px] font-medium text-success"
          >saved</span
        >
      {/if}
      <p class="m-0 text-xs text-subtle">Stored in localStorage. Never rendered as HTML.</p>
    </div>
  </section>
</div>
