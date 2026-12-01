<script lang="ts">
  import SchemaNode from "$lib/SchemaNode.svelte";

  let { name, schema, required = false } = $props<{
    name: string;
    schema: Record<string, unknown>;
    required?: boolean;
  }>();

  const type = $derived(
    (schema?.type as string) ??
      (schema?.$ref as string)?.split("/").pop() ??
      (schema?.anyOf ? "anyOf" : "object")
  );
  const description = $derived((schema?.title as string) ?? (schema?.description as string) ?? "");
  const example = $derived(
    Array.isArray(schema?.examples) ? String(schema.examples[0]) : schema?.default !== undefined ? String(schema.default) : ""
  );
  const properties = $derived((schema?.properties as Record<string, Record<string, unknown>>) ?? null);
  const items = $derived((schema?.items as Record<string, unknown>) ?? null);
  const requiredKeys = $derived(new Set((schema?.required as string[]) ?? []));
  const constraints = $derived(
    [
      schema?.format ? `format ${schema.format}` : "",
      schema?.pattern ? `pattern ${schema.pattern}` : "",
      schema?.minimum !== undefined ? `min ${schema.minimum}` : "",
      schema?.maximum !== undefined ? `max ${schema.maximum}` : "",
      schema?.minItems !== undefined ? `min items ${schema.minItems}` : ""
    ].filter(Boolean) as string[]
  );
</script>

<div class="node">
  <div class="head">
    <span class="name">{name}</span>
    <span class="type">{type}</span>
    {#if required}<span class="req">required</span>{/if}
  </div>

  {#if description}
    <div class="desc">{description}</div>
  {/if}

  {#if constraints.length}
    <div class="row" style="gap: 6px; flex-wrap: wrap; margin-top: 6px">
      {#each constraints as constraint}
        <span class="badge">{constraint}</span>
      {/each}
    </div>
  {/if}

  {#if example}
    <div class="example mono">e.g. {example}</div>
  {/if}

  {#if properties}
    <div class="children">
      {#each Object.entries(properties) as [key, value]}
        <SchemaNode name={key} schema={value} required={requiredKeys.has(key)} />
      {/each}
    </div>
  {/if}

  {#if items}
    <div class="children">
      <SchemaNode name={`${name}[]`} schema={items} />
    </div>
  {/if}
</div>

<style>
  .node {
    padding: 10px 0 10px 14px;
    border-left: 1px solid var(--border);
  }

  .head {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }

  .name {
    font-family: var(--mono);
    font-size: 12.5px;
    font-weight: 520;
  }

  .type {
    font-size: 11.5px;
    color: var(--accent-hover);
    background: var(--accent-soft);
    border-radius: var(--radius-sm);
    padding: 1px 6px;
  }

  .req {
    font-size: 11px;
    color: var(--warning);
    background: var(--warning-soft);
    border-radius: var(--radius-sm);
    padding: 1px 6px;
  }

  .desc {
    margin-top: 3px;
    font-size: 12.5px;
    color: var(--text-muted);
  }

  .example {
    margin-top: 4px;
    font-size: 12px;
    color: var(--text-subtle);
  }

  .children {
    margin-top: 6px;
    margin-left: 4px;
  }
</style>
