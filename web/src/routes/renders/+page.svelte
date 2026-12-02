<script lang="ts">
	import { onMount } from "svelte";
	import { ApiError, api, type RenderSummary } from "#lib/api";

	let renders = $state<RenderSummary[]>([]);
	let loading = $state(true);
	let error = $state("");
	let needsKey = $state(false);

	async function load() {
		loading = true;
		error = "";
		try {
			const body = await api<{ data: RenderSummary[] }>("/v1/renders");
			renders = body.data;
			needsKey = false;
		} catch (cause) {
			if (cause instanceof ApiError && cause.status === 401) needsKey = true;
			else error = cause instanceof Error ? cause.message : "could not load renders";
		} finally {
			loading = false;
		}
	}

	onMount(load);

	const dot: Record<string, string> = {
		succeeded: "bg-success",
		failed: "bg-danger",
		running: "bg-accent",
		queued: "bg-warning",
		canceled: "bg-subtle"
	};
	const label: Record<string, string> = {
		succeeded: "text-muted",
		failed: "text-danger",
		running: "text-accent-ink",
		queued: "text-warning",
		canceled: "text-subtle"
	};
	const cached = $derived(renders.filter((item) => item.cache_hit).length);
</script>

<svelte:head>
	<title>Renders · Catalog</title>
</svelte:head>

<header class="mb-8 flex flex-wrap items-start justify-between gap-x-8 gap-y-4">
	<div>
		<h1 class="text-display font-medium text-ink">Renders</h1>
		<p class="mt-2 max-w-[52ch] text-ui-sm text-muted">
			Every job this instance has compiled, newest first. A cache hit means the bytes already
			existed for that template, data and format
		</p>
	</div>

	<div class="flex items-center gap-3 pt-0.5">
		<span class="font-mono text-ui-xs tabular-nums text-muted"
			>{cached} of {renders.length} cached</span
		>
		<button
			class="h-8 rounded-control border border-line-strong bg-surface px-3 text-ui-sm font-medium text-ink transition-colors duration-150 hover:bg-sunken"
			onclick={load}>Refresh</button
		>
	</div>
</header>

{#if needsKey}
	<div class="rounded-card border border-line bg-surface px-6 py-14 text-center shadow-card">
		<h2 class="text-ui-lg font-medium text-ink">This view needs a key</h2>
		<p class="mt-1 text-ui-sm text-muted">The render log is scoped to an account.</p>
		<a
			href="/settings"
			class="mt-5 inline-flex h-8 items-center rounded-control bg-ink px-3 text-ui-sm font-medium text-white hover:bg-body"
			>Add a key</a
		>
	</div>
{:else if loading}
	<div class="overflow-hidden rounded-card border border-line bg-surface shadow-card">
		{#each Array(6) as _, index (index)}
			<div class="h-11 border-b border-line last:border-0"></div>
		{/each}
	</div>
{:else if error}
	<div class="rounded-card border border-line bg-surface px-6 py-12 shadow-card">
		<h2 class="text-ui-lg font-medium text-ink">Could not load</h2>
		<p class="mt-1 max-w-[52ch] text-ui-sm text-muted">{error}</p>
		<button
			class="mt-4 h-8 rounded-control border border-line-strong bg-surface px-3 text-ui-sm font-medium text-ink hover:bg-sunken"
			onclick={load}>Try again</button
		>
	</div>
{:else if renders.length === 0}
	<div class="rounded-card border border-line bg-surface px-6 py-14 text-center shadow-card">
		<h2 class="text-ui-lg font-medium text-ink">Nothing rendered yet</h2>
		<p class="mx-auto mt-1 max-w-[38ch] text-ui-sm text-muted">
			Send a document and the job appears here with its format, page count and cache result.
		</p>
	</div>
{:else}
	<div class="overflow-hidden rounded-card border border-line bg-surface shadow-card">
		<div class="sm:hidden">
			{#each renders as render (render.id)}
				<div class="flex items-start justify-between gap-3 border-b border-line px-4 py-3 last:border-0">
					<div class="min-w-0">
						<div class="flex items-center gap-2 text-ui-sm">
							<span
								class="size-1.5 shrink-0 rounded-full {dot[render.status] ?? dot.canceled}"
							></span>
							<span class={label[render.status] ?? label.canceled}>{render.status}</span>
							<span class="text-subtle">·</span>
							<span class="font-mono text-ui-xs text-muted">{render.format}</span>
							{#if render.page_count}
								<span class="text-subtle">·</span>
								<span class="font-mono text-ui-xs text-muted"
									>{render.page_count} page{render.page_count === 1 ? "" : "s"}</span
								>
							{/if}
						</div>
						<div class="mt-1 truncate font-mono text-ui-xs text-subtle">{render.id}</div>
					</div>
					<div class="shrink-0 text-right">
						<div class="font-mono text-ui-xs tabular-nums text-muted">
							{render.created_at.slice(2, 16).replace("T", " ")}
						</div>
						<div class="mt-1 text-ui-xs {render.cache_hit ? 'text-ink' : 'text-subtle'}">
							{render.cache_hit ? "hit" : "miss"}
						</div>
					</div>
				</div>
			{/each}
		</div>

		<div class="hidden sm:block">
			<table class="w-full table-fixed border-collapse text-ui-sm">
				<colgroup>
					<col class="w-[28%]" />
					<col class="w-[9%]" />
					<col class="w-[16%]" />
					<col class="w-[8%]" />
					<col class="w-[9%]" />
					<col class="w-[30%]" />
				</colgroup>
				<thead>
					<tr class="border-b border-line">
						<th class="px-5 py-2 text-left font-medium text-subtle">Job</th>
						<th class="px-5 py-2 text-left font-medium text-subtle">Format</th>
						<th class="px-5 py-2 text-left font-medium text-subtle">Status</th>
						<th class="px-5 py-2 text-right font-medium text-subtle">Pages</th>
						<th class="px-5 py-2 text-left font-medium text-subtle">Cache</th>
						<th class="px-5 py-2 text-left font-medium text-subtle">Created</th>
					</tr>
				</thead>
				<tbody>
					{#each renders as render (render.id)}
						<tr
							class="border-b border-line transition-colors duration-150 last:border-0 hover:bg-sunken/25"
						>
							<td class="h-11 px-5">
								<span
									class="block truncate font-mono text-ui-xs text-subtle"
									title={render.id}>{render.id}</span
								>
							</td>
							<td class="h-11 px-5 font-mono text-ui-xs text-muted">{render.format}</td>
							<td class="h-11 px-5">
								<span class="flex items-center gap-2 whitespace-nowrap">
									<span
										class="size-1.5 shrink-0 rounded-full {dot[render.status] ?? dot.canceled}"
									></span>
									<span class={label[render.status] ?? label.canceled}>{render.status}</span>
								</span>
							</td>
							<td class="h-11 px-5 text-right font-mono text-ui-xs tabular-nums text-muted">
								{render.page_count ?? ""}
							</td>
							<td class="h-11 px-5 {render.cache_hit ? 'text-ink' : 'text-subtle'}">
								{render.cache_hit ? "hit" : "miss"}
							</td>
							<td class="h-11 px-5 font-mono text-ui-xs tabular-nums whitespace-nowrap text-muted">
								{render.created_at.slice(0, 19).replace("T", " ")}
							</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
	</div>
{/if}
