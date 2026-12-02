<script lang="ts">
	import SchemaTree from "#lib/SchemaTree.svelte";

	let {
		name,
		schema,
		required = false
	}: { name: string; schema: Record<string, unknown>; required?: boolean } = $props();

	const type = $derived(
		(schema?.type as string) ??
			(schema?.$ref as string)?.split("/").pop() ??
			(schema?.anyOf ? "anyOf" : "object")
	);
	const description = $derived((schema?.title as string) ?? (schema?.description as string) ?? "");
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
			schema?.minItems !== undefined ? `min ${schema.minItems}` : ""
		].filter(Boolean) as string[]
	);
</script>

<div class="py-1.5">
	<div class="flex flex-wrap items-baseline gap-x-2 gap-y-1">
		<span class="font-mono text-ui-xs font-medium text-ink">{name}</span>
		<span class="font-mono text-ui-xs text-subtle">{type}</span>
		{#each constraints as constraint}
			<span class="font-mono text-ui-xs text-subtle">· {constraint}</span>
		{/each}
		{#if required}
			<span class="text-ui-xs text-muted">required</span>
		{/if}
	</div>

	{#if description}
		<div class="mt-1 text-ui-sm text-muted">{description}</div>
	{/if}

	{#if example}
		<div class="mt-0.5 font-mono text-ui-xs text-subtle">e.g. {example}</div>
	{/if}

	{#if properties}
		<div class="mt-1.5 border-l border-line pl-4">
			{#each Object.entries(properties) as [key, value] (key)}
				<SchemaTree name={key} schema={value} required={requiredKeys.has(key)} />
			{/each}
		</div>
	{/if}

	{#if items}
		<div class="mt-1.5 border-l border-line pl-4">
			<SchemaTree name={`${name}[]`} schema={items} />
		</div>
	{/if}
</div>
