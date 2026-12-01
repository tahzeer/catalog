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

<div class="stack">
  <div class="row" style="justify-content: space-between">
    <div class="row">
      <span class="count-dot"></span>
      <span class="muted">{templates.length} templates</span>
    </div>
    <input class="input" style="width: 280px" placeholder="Search title, slug or tag" bind:value={query} />
  </div>

  <div class="card">
    {#if loading}
      <div class="empty">Loading templates...</div>
    {:else if error}
      <div class="empty">
        <h3>Could not reach the API</h3>
        <p>{error}</p>
      </div>
    {:else if filtered.length === 0}
      <div class="empty">
        <h3>No templates yet</h3>
        <p>Publish one from a template directory:</p>
        <pre class="code" style="display: inline-block; margin-top: 12px">catalog publish --dir ./invoice --namespace local</pre>
      </div>
    {:else}
      <table class="table">
        <thead>
          <tr>
            <th style="width: 44px">#</th>
            <th>Template</th>
            <th>Tags</th>
            <th>Latest</th>
            <th>Stable</th>
            <th>License</th>
            <th>Updated</th>
          </tr>
        </thead>
        <tbody>
          {#each filtered as item, index}
            <tr>
              <td class="num">{index + 1}</td>
              <td>
                <a href={`/templates/${item.namespace}/${item.slug}/${item.latest ?? ""}`} class="title">
                  {item.title}
                </a>
                <div class="mono subtle">{item.namespace}/{item.slug}</div>
              </td>
              <td>
                <div class="row" style="gap: 6px; flex-wrap: wrap">
                  {#each item.tags.slice(0, 3) as tag}
                    <span class="badge">{tag}</span>
                  {/each}
                </div>
              </td>
              <td>{item.latest ?? "-"}</td>
              <td class="muted">{item.stable ?? "-"}</td>
              <td class="muted">{item.license}</td>
              <td class="muted">{item.updated_at.slice(0, 10)}</td>
            </tr>
          {/each}
        </tbody>
      </table>
    {/if}
  </div>
</div>

<style>
  .title {
    font-weight: 520;
  }

  .title:hover {
    color: var(--accent-hover);
  }
</style>
