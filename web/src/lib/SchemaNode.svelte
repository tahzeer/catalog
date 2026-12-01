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
  const description = $derived(
    (schema?.title as string) ?? (schema?.description as string) ?? ""
  );
  const example = $derived(
    Array.isArray(schema?.examples)
      ? String(schema.examples[0])
      : schema?.default !== undefined
        ? String(schema.default)
        : ""
  );
  const properties = $derived(
    (schema?.properties as Record<string, Record<string, unknown>>) ?? null
  );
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

<div class="border-l border-line py-2.5 pl-3.5">
  <div class="flex flex-wrap items-center gap-2">
    <span class="font-mono text-[12.5px] font-medium">{name}</span>
    <span class="rounded-[5px] bg-accent-soft px-1.5 py-px text-[11.5px] text-accent-strong"
      >{type}</span
    >
    {#if required}
      <span class="rounded-[5px] bg-warning-soft px-1.5 py-px text-[11px] text-warning">required</span>
    {/if}
  </div>

  {#if description}
    <div class="mt-1 text-[12.5px] text-muted">{description}</div>
  {/if}

  {#if constraints.length}
    <div class="mt-1.5 flex flex-wrap items-center gap-1.5">
      {#each constraints as constraint}
        <span class="rounded-[5px] bg-[#f4f4f6] px-1.5 py-px font-mono text-[11px] text-muted"
          >{constraint}</span
        >
      {/each}
    </div>
  {/if}

  {#if example}
    <div class="mt-1 font-mono text-[11.5px] text-subtle">e.g. {example}</div>
  {/if}

  {#if properties}
    <div class="mt-1.5 ml-1">
      {#each Object.entries(properties) as [key, value]}
        <SchemaNode name={key} schema={value} required={requiredKeys.has(key)} />
      {/each}
    </div>
  {/if}

  {#if items}
    <div class="mt-1.5 ml-1">
      <SchemaNode name={`${name}[]`} schema={items} />
    </div>
  {/if}
</div>
