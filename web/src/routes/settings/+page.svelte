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
</script>

<div class="stack">
  <section class="card">
    <div class="card-header"><h2 style="font-size: 14px">Instance</h2></div>
    <div style="padding: 20px">
      {#if meta}
        <dl class="kv">
          <dt>Version</dt><dd class="mono">{meta.version}</dd>
          <dt>Engines</dt><dd class="mono">{meta.engines.join(", ")}</dd>
          <dt>Image</dt><dd class="mono subtle">{meta.image_digest}</dd>
          <dt>Storage</dt><dd>{meta.storage}</dd>
          <dt>Queue</dt><dd>{meta.queue}</dd>
          <dt>Max pages</dt><dd>{meta.limits.max_pages}</dd>
          <dt>Default wait</dt><dd>{meta.limits.default_wait}s</dd>
        </dl>
      {:else}
        <p class="muted">Could not reach the API.</p>
      {/if}
    </div>
  </section>

  <section class="card">
    <div class="card-header"><h2 style="font-size: 14px">API key</h2></div>
    <div style="padding: 20px" class="stack">
      <p class="muted" style="margin: 0; font-size: 13px">
        The first key comes from the CLI. Paste it here to unlock the render log and settings.
      </p>
      <pre class="code">catalog admin bootstrap --print-key</pre>
      <div class="row">
        <input class="input" style="flex: 1" placeholder="cat_..." bind:value={keyInput} />
        <button class="btn btn-primary" onclick={save}>Save</button>
        <button class="btn" onclick={forget}>Forget</button>
      </div>
      {#if saved}
        <span class="badge badge-success">saved</span>
      {/if}
      <p class="subtle" style="font-size: 12px; margin: 0">
        Stored in localStorage. Never rendered as HTML.
      </p>
    </div>
  </section>
</div>
