<script lang="ts">
  import { onMount } from "svelte";
  import { ApiError, api, getKey, type RenderSummary } from "$lib/api";

  let renders = $state<RenderSummary[]>([]);
  let loading = $state(true);
  let error = $state("");
  let needsKey = $state(false);

  async function load() {
    loading = true;
    error = "";
    try {
      const body = await api<{ data: RenderSummary[] }>("/v1/renders");
      renders = body.data;
      needsKey = false;
    } catch (cause) {
      if (cause instanceof ApiError && cause.status === 401) {
        needsKey = true;
      } else {
        error = cause instanceof Error ? cause.message : "could not load renders";
      }
    } finally {
      loading = false;
    }
  }

  onMount(load);

  const tone: Record<string, string> = {
    succeeded: "badge-success",
    failed: "badge-danger",
    running: "badge-accent",
    queued: "badge-warning",
    canceled: "badge"
  };
</script>

<div class="stack">
  <div class="spread">
    <div class="row">
      <span class="count-dot"></span>
      <span class="muted">{renders.length} recent</span>
    </div>
    <button class="btn" onclick={load}>Refresh</button>
  </div>

  <div class="card">
    {#if needsKey}
      <div class="empty">
        <h3>Unlock the render log</h3>
        <p>This list needs an API key.</p>
        <a class="btn btn-primary" href="/settings" style="margin-top: 12px">Add a key</a>
      </div>
    {:else if loading}
      <div class="empty">Loading renders...</div>
    {:else if error}
      <div class="empty"><h3>Could not load</h3><p>{error}</p></div>
    {:else if renders.length === 0}
      <div class="empty">
        <h3>No renders yet</h3>
        <p>Send one and it appears here.</p>
      </div>
    {:else}
      <table class="table">
        <thead>
          <tr>
            <th>Id</th>
            <th>Format</th>
            <th>Status</th>
            <th>Pages</th>
            <th>Cache</th>
            <th>Created</th>
          </tr>
        </thead>
        <tbody>
          {#each renders as render}
            <tr>
              <td class="mono subtle">{render.id.slice(0, 14)}</td>
              <td>{render.format}</td>
              <td><span class={`badge ${tone[render.status] ?? "badge"}`}>{render.status}</span></td>
              <td class="num">{render.page_count ?? "-"}</td>
              <td class="muted">{render.cache_hit ? "hit" : "miss"}</td>
              <td class="muted">{render.created_at.slice(0, 19).replace("T", " ")}</td>
            </tr>
          {/each}
        </tbody>
      </table>
    {/if}
  </div>

  {#if getKey()}
    <p class="subtle" style="font-size: 12.5px">Key is stored in this browser only.</p>
  {/if}
</div>
