<script lang="ts">
	import { onMount } from "svelte";
	import { loadSheet, type Sheet as SheetData } from "#lib/sheets";

	let {
		namespace,
		slug,
		version,
		matClass = "",
		onready
	}: {
		namespace: string;
		slug: string;
		version: string | null;
		matClass?: string;
		onready?: (sheet: SheetData) => void;
	} = $props();

	let mat = $state<HTMLDivElement | null>(null);
	let sheet = $state<SheetData | null>(null);
	let status = $state<"waiting" | "loading" | "done">("waiting");
	let visible = $state(false);
	let request = 0;

	onMount(() => {
		const node = mat;
		if (!node) return;
		const observer = new IntersectionObserver(
			(entries) => {
				if (!entries.some((entry) => entry.isIntersecting)) return;
				observer.disconnect();
				visible = true;
			},
			{ rootMargin: "200px" }
		);
		observer.observe(node);
		return () => observer.disconnect();
	});

	$effect(() => {
		if (!visible) return;
		const token = ++request;
		status = "loading";
		void loadSheet(namespace, slug, version ?? "").then((loaded) => {
			if (token !== request) return;
			sheet = loaded;
			status = "done";
			if (loaded) onready?.(loaded);
		});
	});
</script>

<div bind:this={mat} class="mat grid h-full w-full place-items-center {matClass}">
	{#if sheet}
		<div
			class="page overflow-hidden rounded-sheet bg-raised shadow-sheet"
			style="--ratio: {sheet.ratio}"
		>
			{@html sheet.svg}
		</div>
	{:else}
		<div
			class="page flex items-center justify-center overflow-hidden rounded-sheet bg-raised shadow-sheet"
			style="--ratio: 0.7071"
		>
			{#if status === "done"}
				<span class="font-mono text-ui-xs text-subtle">no sample</span>
			{/if}
		</div>
	{/if}
</div>

<style>
	.mat {
		container-type: size;
	}

	.page {
		width: min(100cqw, calc(100cqh * var(--ratio, 0.7071)));
		aspect-ratio: var(--ratio, 0.7071);
	}

	.page :global(svg) {
		display: block;
		width: 100%;
		height: 100%;
	}
</style>
