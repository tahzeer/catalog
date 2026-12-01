<script lang="ts">
  import { onMount } from "svelte";
  import { page } from "$app/state";
  import { api } from "$lib/api";
  import SchemaNode from "$lib/SchemaNode.svelte";

  type VersionBody = {
    namespace: string;
    slug: string;
    version: string;
    engine: string;
    content_hash: string;
    manifest: Record<string, unknown>;
    sample: Record<string, unknown>;
  };

  let version = $state<VersionBody | null>(null);
  let schema = $state<Record<string, unknown> | null>(null);
  let error = $state("");

  const namespace = $derived(page.params.ns ?? "");
  const slug = $derived(page.params.slug ?? "");
  const revision = $derived(page.params.version ?? "");

  onMount(async () => {
    const base = `/v1/templates/${namespace}/${slug}/versions/${revision}`;
    try {
      version = await api<VersionBody>(base);
      schema = await api<Record<string, unknown>>(`${base}/schema`);
    } catch (cause) {
      error = cause instanceof Error ? cause.message : "could not load version";
    }
  });

  const rootProperties = $derived(
    (schema?.properties as Record<string, Record<string, unknown>>) ?? {}
  );
  const requiredKeys = $derived(new Set((schema?.required as string[]) ?? []));
  const manifestRows = $derived(
    version
      ? [
          ["Page", String((version.manifest.page as Record<string, unknown>)?.size ?? "a4")],
          ["Margin", String((version.manifest.page as Record<string, unknown>)?.margin ?? "-")],
          ["Formats", ((version.manifest.formats as string[]) ?? []).join(", ")],
          ["Entry", String(version.manifest.entry ?? "main.typ")],
          ["License", String(version.manifest.license ?? "-")],
          ["Engine", version.engine],
          ["Hash", version.content_hash.slice(0, 21)]
        ]
      : []
  );
</script>

{#if error}
  <div class="card"><div class="empty"><h3>Not found</h3><p>{error}</p></div></div>
{:else if !version}
  <div class="card"><div class="empty">Loading version...</div></div>
{:else}
  <div class="stack">
    <div class="spread">
      <div class="row" style="gap: 10px">
        <span class="mono muted">{version.namespace}/{version.slug}</span>
        <span class="badge badge-accent">{version.version}</span>
      </div>
      <div class="row">
        <a class="btn" href={`/v1/templates/${version.namespace}/${version.slug}/versions/${version.version}/schema`}>
          Raw schema
        </a>
      </div>
    </div>

    <div class="split">
      <section class="card">
        <div class="card-header">
          <h2 style="font-size: 14px">Input contract</h2>
          <span class="muted" style="font-size: 12.5px">JSON Schema 2020-12</span>
        </div>
        <div style="padding: 16px 20px 20px">
          {#each Object.entries(rootProperties) as [key, value]}
            <SchemaNode name={key} schema={value} required={requiredKeys.has(key)} />
          {/each}
        </div>
      </section>

      <div class="stack">
        <section class="card">
          <div class="card-header"><h2 style="font-size: 14px">Manifest</h2></div>
          <div style="padding: 16px 20px">
            <dl class="kv">
              {#each manifestRows as [label, value]}
                <dt>{label}</dt>
                <dd class="mono">{value}</dd>
              {/each}
            </dl>
          </div>
        </section>

        <section class="card">
          <div class="card-header"><h2 style="font-size: 14px">Sample data</h2></div>
          <pre class="code" style="margin: 16px 20px; max-height: 320px">{JSON.stringify(version.sample, null, 2)}</pre>
        </section>
      </div>
    </div>
  </div>
{/if}

<style>
  .split {
    display: grid;
    grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr);
    gap: 16px;
    align-items: start;
  }

  @media (max-width: 1100px) {
    .split {
      grid-template-columns: 1fr;
    }
  }
</style>
