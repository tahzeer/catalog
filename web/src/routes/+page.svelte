<script lang="ts">
  import { onMount } from "svelte";
  import { api, type TemplateSummary } from "$lib/api";

  let templates = $state<TemplateSummary[]>([]);
  let query = $state("");
  let loading = $state(true);
  let error = $state("");

  const filtered = $derived(
    templates.filter((item) => {
      const needle = query.trim().toLowerCase();
      if (!needle) return true;
      return (
        item.title.toLowerCase().includes(needle) ||
        item.slug.toLowerCase().includes(needle) ||
        item.tags.some((tag) => tag.includes(needle))
      );
    })
  );

  onMount(async () => {
    try {
      const body = await api<{ data: TemplateSummary[] }>("/v1/templates");
      templates = body.data;
    } catch (cause) {
      error = cause instanceof Error ? cause.message : "could not load templates";
    } finally {
      loading = false;
    }
  });
</script>

<header class="mb-6 flex items-end justify-between gap-6 max-[700px]:flex-col max-[700px]:items-start">
  <div>
    <h1 class="text-[32px] leading-[1.1] font-[560] tracking-[-0.032em]">Templates</h1>
    <p class="mt-2 max-w-[58ch] text-sm text-muted">
      Every document this instance can render, with the JSON contract it expects at the version you
      pin.
    </p>
  </div>
  <div class="flex items-center gap-3">
    <span class="text-[13px] text-muted">{templates.length} published</span>
    <input
      class="h-9 w-[260px] rounded-[9px] border border-line-strong bg-surface px-3 text-[13px] outline-none placeholder:text-subtle focus:border-accent focus:ring-[3px] focus:ring-accent-soft"
      placeholder="Search templates"
      bind:value={query}
    />
  </div>
</header>

<section class="overflow-hidden rounded-card border border-line bg-surface shadow-lift">
  {#if loading}
    <div class="px-6 py-16 text-center text-muted">Loading templates...</div>
  {:else if error}
    <div class="px-6 py-16 text-center">
      <h3 class="mb-1.5 text-[15px] font-medium">The API did not answer</h3>
      <p class="m-0 text-muted">{error}</p>
    </div>
  {:else if filtered.length === 0}
    <div class="px-6 py-16 text-center">
      <h3 class="mb-1.5 text-[15px] font-medium">
        {templates.length ? "No match" : "No templates yet"}
      </h3>
      <p class="m-0 text-muted">
        {templates.length
          ? "Try a different term."
          : "Publish a directory to give this instance something to render."}
      </p>
      {#if !templates.length}
        <pre
          class="mt-3.5 inline-block rounded-[9px] border border-line bg-sunken px-4 py-3 text-left font-mono text-xs">catalog publish --dir ./invoice --namespace local</pre>
      {/if}
    </div>
  {:else}
    <table class="w-full border-collapse text-[13.5px]">
      <thead>
        <tr class="border-b border-line">
          <th class="w-10 px-5 py-3 text-left text-xs font-medium text-subtle">#</th>
          <th class="px-5 py-3 text-left text-xs font-medium text-subtle">Template</th>
          <th class="px-5 py-3 text-left text-xs font-medium text-subtle">Tags</th>
          <th class="w-[92px] px-5 py-3 text-left text-xs font-medium text-subtle">Latest</th>
          <th class="w-[92px] px-5 py-3 text-left text-xs font-medium text-subtle">Stable</th>
          <th class="w-[100px] px-5 py-3 text-left text-xs font-medium text-subtle">License</th>
          <th class="w-[130px] px-5 py-3 text-left text-xs font-medium text-subtle">Updated</th>
        </tr>
      </thead>
      <tbody>
        {#each filtered as item, index}
          <tr class="border-b border-line last:border-0 hover:bg-[#fbfbfc]">
            <td class="px-5 py-3.5 tabular-nums text-subtle">{index + 1}</td>
            <td class="px-5 py-3.5">
              <a
                class="text-sm font-medium tracking-[-0.01em] hover:text-accent-strong"
                href={`/templates/${item.namespace}/${item.slug}/${item.latest ?? ""}`}
              >
                {item.title}
              </a>
              <div class="mt-0.5 font-mono text-[12px] tracking-[-0.02em] text-subtle">
                {item.namespace}/{item.slug}
              </div>
            </td>
            <td class="px-5 py-3.5">
              <div class="flex flex-wrap items-center gap-1.5">
                {#each item.tags.slice(0, 3) as tag}
                  <span
                    class="inline-flex h-[22px] items-center rounded-[6px] bg-[#f4f4f6] px-2 text-[11.5px] font-medium text-muted"
                    >{tag}</span
                  >
                {/each}
              </div>
            </td>
            <td class="px-5 py-3.5">{item.latest ?? "—"}</td>
            <td class="px-5 py-3.5 text-muted">{item.stable ?? "—"}</td>
            <td class="px-5 py-3.5 text-muted">{item.license}</td>
            <td class="px-5 py-3.5 text-muted">{item.updated_at.slice(0, 10)}</td>
          </tr>
        {/each}
      </tbody>
    </table>
  {/if}
</section>
