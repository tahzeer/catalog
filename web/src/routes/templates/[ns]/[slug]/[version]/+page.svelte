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
          ["Margin", String((version.manifest.page as Record<string, unknown>)?.margin ?? "—")],
          ["Formats", ((version.manifest.formats as string[]) ?? []).join(", ")],
          ["Entry", String(version.manifest.entry ?? "main.typ")],
          ["License", String(version.manifest.license ?? "—")],
          ["Engine", version.engine],
          ["Hash", version.content_hash.slice(0, 21)]
        ]
      : []
  );
</script>

{#if error}
  <section class="rounded-card border border-line bg-surface shadow-lift">
    <div class="px-6 py-16 text-center">
      <h3 class="mb-1.5 text-[15px] font-medium">Not found</h3>
      <p class="m-0 text-muted">{error}</p>
    </div>
  </section>
{:else if !version}
  <div class="px-6 py-16 text-center text-muted">Loading version...</div>
{:else}
  <header class="mb-6 flex items-end justify-between gap-6">
    <div>
      <h1 class="text-[32px] leading-[1.1] font-[560] tracking-[-0.032em]">{version.slug}</h1>
      <p class="mt-2 max-w-[58ch] text-sm text-muted">
        {version.namespace}/{version.slug} at {version.version}. The contract on the left is what a
        caller has to satisfy before anything compiles.
      </p>
    </div>
    <div class="flex items-center gap-2.5">
      <span
        class="inline-flex h-[22px] items-center rounded-[6px] bg-accent-soft px-2 text-[11.5px] font-medium text-accent-strong"
        >{version.version}</span
      >
      <a
        class="inline-flex h-9 items-center rounded-[9px] border border-line-strong bg-surface px-3.5 text-[13px] font-medium hover:bg-sunken"
        href={`/v1/templates/${version.namespace}/${version.slug}/versions/${version.version}/schema`}
        >Raw schema</a
      >
    </div>
  </header>

  <div class="grid grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)] items-start gap-4 max-[1100px]:grid-cols-1">
    <section class="rounded-card border border-line bg-surface shadow-lift">
      <div class="flex items-center justify-between border-b border-line px-5 py-4">
        <h2 class="text-sm font-medium">Input contract</h2>
        <span class="text-[12.5px] text-muted">JSON Schema 2020-12</span>
      </div>
      <div class="px-5 pt-4 pb-5">
        {#each Object.entries(rootProperties) as [key, value]}
          <SchemaNode name={key} schema={value} required={requiredKeys.has(key)} />
        {/each}
      </div>
    </section>

    <div class="flex flex-col gap-4">
      <section class="rounded-card border border-line bg-surface shadow-lift">
        <div class="border-b border-line px-5 py-4">
          <h2 class="text-sm font-medium">Manifest</h2>
        </div>
        <div class="px-5 py-5">
          <dl class="grid grid-cols-[148px_1fr] gap-x-5 gap-y-2.5 text-[13px]">
            {#each manifestRows as [label, value]}
              <dt class="text-muted">{label}</dt>
              <dd class="m-0 font-mono text-[12px] tracking-[-0.02em]">{value}</dd>
            {/each}
          </dl>
        </div>
      </section>

      <section class="rounded-card border border-line bg-surface shadow-lift">
        <div class="border-b border-line px-5 py-4">
          <h2 class="text-sm font-medium">Sample data</h2>
        </div>
        <pre
          class="m-5 max-h-[320px] overflow-auto rounded-[9px] border border-line bg-sunken px-4 py-3 font-mono text-[12px] leading-relaxed">{JSON.stringify(
            version.sample,
            null,
            2
          )}</pre>
      </section>
    </div>
  </div>
{/if}
