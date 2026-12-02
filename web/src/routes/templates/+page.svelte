<script lang="ts">
	import { Plus, Search } from "@lucide/svelte";
	import { onMount } from "svelte";
	import { api, type TemplateSummary } from "#lib/api";
	import TemplateCard from "#lib/TemplateCard.svelte";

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
				item.slug.includes(needle) ||
				item.tags.some((tag) => tag.includes(needle))
			);
		})
	);

	async function load() {
		loading = true;
		error = "";
		try {
			const body = await api<{ data: TemplateSummary[] }>("/v1/templates");
			templates = body.data;
		} catch (cause) {
			error = cause instanceof Error ? cause.message : "could not load templates";
		} finally {
			loading = false;
		}
	}

	onMount(load);
</script>

<svelte:head>
	<title>Templates · Catalog</title>
</svelte:head>

<header class="mb-8 flex flex-wrap items-start justify-between gap-x-8 gap-y-4">
	<div>
		<h1 class="text-display font-medium text-ink">Templates</h1>
		<p class="mt-2 max-w-[46ch] text-ui-sm text-muted">
			Versioned Typst packages, with the JSON contract each version expects
		</p>
	</div>

	<div class="flex flex-wrap items-center gap-2 pt-0.5">
		<div class="relative">
			<Search
				size={14}
				strokeWidth={1.75}
				class="pointer-events-none absolute top-1/2 left-2.5 -translate-y-1/2 text-subtle"
				aria-hidden="true"
			/>
			<input
				class="h-8 w-[210px] rounded-control border border-line-strong bg-surface pr-3 pl-8 text-ui-sm text-ink outline-none transition-colors duration-150 placeholder:text-subtle focus:border-accent focus:ring-[3px] focus:ring-accent-soft"
				placeholder="Search templates"
				bind:value={query}
			/>
		</div>
		<a
			href="/new"
			class="inline-flex h-8 items-center gap-1.5 rounded-control bg-ink px-3 text-ui-sm font-medium text-white transition-colors duration-150 hover:bg-body"
		>
			<Plus size={14} strokeWidth={1.75} aria-hidden="true" />
			New template
		</a>
	</div>
</header>

{#if loading}
	<div class="grid grid-cols-[repeat(auto-fill,minmax(220px,1fr))] gap-x-5 gap-y-8">
		{#each Array(4) as _, index (index)}
			<div class="aspect-[4/5] rounded-[10px] border border-line bg-sunken"></div>
		{/each}
	</div>
{:else if error}
	<div class="rounded-card border border-line bg-surface px-6 py-12 shadow-card">
		<h2 class="text-ui-lg font-medium text-ink">The API did not answer</h2>
		<p class="mt-1 max-w-[52ch] text-ui-sm text-muted">{error}</p>
		<button
			class="mt-4 h-8 rounded-control border border-line-strong bg-surface px-3 text-ui-sm font-medium text-ink transition-colors duration-150 hover:bg-sunken"
			onclick={load}>Try again</button
		>
	</div>
{:else if filtered.length === 0}
	<div class="rounded-card border border-line bg-surface px-6 py-14 text-center shadow-card">
		<div
			class="mx-auto flex h-16 w-12 items-center justify-center rounded-sheet border border-line bg-raised shadow-sheet"
		>
			<span class="font-mono text-ui-xs text-subtle">typ</span>
		</div>
		<h2 class="mt-5 text-ui-lg font-medium text-ink">
			{templates.length ? "Nothing matches" : "No templates yet"}
		</h2>
		<p class="mx-auto mt-1 max-w-[38ch] text-ui-sm text-muted">
			{templates.length
				? "Search covers the title, the slug and the tags."
				: "Write a package in the editor, compile it, then publish the first version."}
		</p>
		{#if !templates.length}
			<a
				href="/new"
				class="mt-5 inline-flex h-8 items-center rounded-control bg-ink px-3 text-ui-sm font-medium text-white transition-colors duration-150 hover:bg-body"
				>New template</a
			>
		{:else}
			<button
				class="mt-5 h-8 rounded-control border border-line-strong bg-surface px-3 text-ui-sm font-medium text-ink transition-colors duration-150 hover:bg-sunken"
				onclick={() => (query = "")}>Clear search</button
			>
		{/if}
	</div>
{:else}
	<div class="grid grid-cols-[repeat(auto-fill,minmax(220px,1fr))] gap-x-5 gap-y-8">
		{#each filtered as item (item.namespace + item.slug)}
			<TemplateCard {item} />
		{/each}
	</div>
{/if}
