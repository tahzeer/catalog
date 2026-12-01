<script lang="ts">
  import { onMount } from "svelte";
  import { ApiError, api, type RenderSummary } from "$lib/api";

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
    succeeded: "bg-success-soft text-success",
    failed: "bg-danger-soft text-danger",
    running: "bg-accent-soft text-accent-strong",
    queued: "bg-warning-soft text-warning",
    canceled: "bg-[#f4f4f6] text-muted"
  };

  const cached = $derived(renders.filter((item) => item.cache_hit).length);
</script>

<header class="mb-6 flex items-end justify-between gap-6 max-[700px]:flex-col max-[700px]:items-start">
  <div>
    <h1 class="text-[32px] leading-[1.1] font-[560] tracking-[-0.032em]">Renders</h1>
    <p class="mt-2 max-w-[58ch] text-sm text-muted">
      What this instance has compiled, newest first. A cache hit means the bytes already existed for
      that template, data and format.
    </p>
  </div>
  <div class="flex items-center gap-3">
    <span class="text-[13px] text-muted">{cached} of {renders.length} cached</span>
    <button
      class="h-9 rounded-[9px] border border-line-strong bg-surface px-3.5 text-[13px] font-medium hover:bg-sunken"
      onclick={load}>Refresh</button
    >
  </div>
</header>

<section class="overflow-hidden rounded-card border border-line bg-surface shadow-lift">
  {#if needsKey}
    <div class="px-6 py-16 text-center">
      <h3 class="mb-1.5 text-[15px] font-medium">This view needs a key</h3>
      <p class="m-0 text-muted">The render log is scoped to an account.</p>
      <a
        href="/settings"
        class="mt-4 inline-flex h-9 items-center rounded-[9px] bg-ink px-3.5 text-[13px] font-medium text-white"
        >Add a key</a
      >
    </div>
  {:else if loading}
    <div class="px-6 py-16 text-center text-muted">Loading renders...</div>
  {:else if error}
    <div class="px-6 py-16 text-center">
      <h3 class="mb-1.5 text-[15px] font-medium">Could not load</h3>
      <p class="m-0 text-muted">{error}</p>
    </div>
  {:else if renders.length === 0}
    <div class="px-6 py-16 text-center">
      <h3 class="mb-1.5 text-[15px] font-medium">Nothing rendered yet</h3>
      <p class="m-0 text-muted">
        Send a document and it appears here with its hash and page count.
      </p>
    </div>
  {:else}
    <table class="w-full border-collapse text-[13.5px]">
      <thead>
        <tr class="border-b border-line">
          <th class="px-5 py-3 text-left text-xs font-medium text-subtle">Id</th>
          <th class="w-[80px] px-5 py-3 text-left text-xs font-medium text-subtle">Format</th>
          <th class="w-[110px] px-5 py-3 text-left text-xs font-medium text-subtle">Status</th>
          <th class="w-[70px] px-5 py-3 text-left text-xs font-medium text-subtle">Pages</th>
          <th class="w-[80px] px-5 py-3 text-left text-xs font-medium text-subtle">Cache</th>
          <th class="w-[170px] px-5 py-3 text-left text-xs font-medium text-subtle">Created</th>
        </tr>
      </thead>
      <tbody>
        {#each renders as render}
          <tr class="border-b border-line last:border-0 hover:bg-[#fbfbfc]">
            <td class="px-5 py-3.5 font-mono text-[12px] tracking-[-0.02em] text-subtle">
              {render.id.slice(0, 16)}
            </td>
            <td class="px-5 py-3.5">{render.format}</td>
            <td class="px-5 py-3.5">
              <span
                class="inline-flex h-[22px] items-center rounded-[6px] px-2 text-[11.5px] font-medium {tone[
                  render.status
                ] ?? tone.canceled}">{render.status}</span
              >
            </td>
            <td class="px-5 py-3.5 tabular-nums text-subtle">{render.page_count ?? "—"}</td>
            <td class="px-5 py-3.5 text-muted">{render.cache_hit ? "hit" : "miss"}</td>
            <td class="px-5 py-3.5 text-muted">
              {render.created_at.slice(0, 19).replace("T", " ")}
            </td>
          </tr>
        {/each}
      </tbody>
    </table>
  {/if}
</section>
