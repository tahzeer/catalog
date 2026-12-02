<script lang="ts">
	import type { TemplateSummary } from "#lib/api";
	import Sheet from "#lib/Sheet.svelte";
	import { measure, type Sheet as SheetData } from "#lib/sheets";

	let { item }: { item: TemplateSummary } = $props();

	let sheet = $state<SheetData | null>(null);
	const tags = $derived(item.tags.slice(0, 2).join(" · "));
	const href = $derived(`/templates/${item.namespace}/${item.slug}/${item.latest ?? ""}`);
</script>

<a href={href} class="group block">
	<div
		class="relative aspect-[4/5] overflow-hidden rounded-card border border-line bg-sunken px-7 py-7 transition-colors duration-200 group-hover:border-line-strong"
	>
		<Sheet
			namespace={item.namespace}
			slug={item.slug}
			version={item.latest}
			onready={(loaded) => (sheet = loaded)}
		/>
	</div>

	<div class="mt-3 flex items-baseline justify-between gap-3">
		<h2 class="truncate text-ui-lg font-medium text-ink">{item.title}</h2>
		<span class="shrink-0 font-mono text-ui-xs tabular-nums text-muted"
			>{item.latest ?? "draft"}</span
		>
	</div>
	<p class="mt-0.5 truncate font-mono text-ui-xs text-subtle">{item.namespace}/{item.slug}</p>
	<p class="mt-2 truncate text-ui-xs text-muted">
		{sheet ? `${measure(sheet)} · ` : ""}{tags}
	</p>
</a>
