<script lang="ts">
	import { Pencil } from "@lucide/svelte";
	import { onMount } from "svelte";
	import { page } from "$app/state";
	import { api, type TemplateDetail } from "#lib/api";
	import SchemaTree from "#lib/SchemaTree.svelte";
	import Sheet from "#lib/Sheet.svelte";
	import { measure, type Sheet as SheetData } from "#lib/sheets";

	let detail = $state<TemplateDetail | null>(null);
	let schema = $state<Record<string, unknown> | null>(null);
	let selected = $state<string | null>(null);
	let rendered = $state<SheetData | null>(null);
	let error = $state("");

	const namespace = $derived(page.params.ns ?? "");
	const slug = $derived(page.params.slug ?? "");

	onMount(async () => {
		try {
			detail = await api<TemplateDetail>(`/v1/templates/${namespace}/${slug}`);
			selected = detail.channels.stable ?? detail.versions[0]?.version ?? null;
			if (selected) await loadSchema(selected);
		} catch (cause) {
			error = cause instanceof Error ? cause.message : "could not load the template";
		}
	});

	async function loadSchema(version: string) {
		selected = version;
		rendered = null;
		schema = await api<Record<string, unknown>>(
			`/v1/templates/${namespace}/${slug}/versions/${version}/schema`
		);
	}

	const rootProperties = $derived(
		(schema?.properties as Record<string, Record<string, unknown>>) ?? {}
	);
	const requiredKeys = $derived(new Set((schema?.required as string[]) ?? []));
	const channels = $derived(
		detail ? Object.entries(detail.channels).filter(([, value]) => value) : []
	);
	const current = $derived(detail?.versions.find((row) => row.version === selected) ?? null);

	const tone: Record<string, string> = {
		published: "bg-success",
		yanked: "bg-danger",
		draft: "bg-subtle"
	};
</script>

<svelte:head>
	<title>{detail ? `${detail.title} · Catalog` : "Catalog"}</title>
</svelte:head>

{#if error}
	<div class="rounded-card border border-line bg-surface px-6 py-14 shadow-card">
		<h1 class="text-ui-lg font-medium text-ink">Not found</h1>
		<p class="mt-1 text-ui-sm text-muted">{error}</p>
		<a
			href="/templates"
			class="mt-5 inline-flex h-8 items-center rounded-control border border-line-strong bg-surface px-3 text-ui-sm font-medium text-ink hover:bg-sunken"
			>All templates</a
		>
	</div>
{:else if !detail}
	<div class="grid gap-10 lg:grid-cols-[minmax(0,380px)_minmax(0,1fr)]">
		<div class="aspect-[4/5] rounded-card border border-line bg-sunken"></div>
		<div class="h-64 rounded-card border border-line bg-sunken"></div>
	</div>
{:else}
	<header class="mb-8">
		<div class="flex flex-wrap items-start justify-between gap-4">
			<div class="min-w-0">
				<h1 class="text-display font-medium text-ink">{detail.title}</h1>
				<p class="mt-2 max-w-[58ch] text-ui text-muted">
					{detail.description || `${detail.namespace}/${detail.slug}`}
				</p>
			</div>
			<a
				class="inline-flex h-8 shrink-0 items-center gap-1.5 rounded-control border border-line-strong bg-surface px-3 text-ui-sm font-medium text-ink transition-colors duration-150 hover:bg-sunken"
				href={`/templates/${detail.namespace}/${detail.slug}/edit`}
			>
				<Pencil size={14} strokeWidth={1.75} aria-hidden="true" />
				Edit package
			</a>
		</div>

		<div class="mt-4 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-ui-xs text-muted">
			<span class="font-mono text-subtle">{detail.namespace}/{detail.slug}</span>
			<span class="text-subtle">·</span>
			<span>{detail.license}</span>
			{#each detail.tags as tag}
				<span class="text-subtle">·</span>
				<span>{tag}</span>
			{/each}
			<span class="text-subtle">·</span>
			<span>updated {detail.updated_at.slice(0, 10)}</span>
		</div>
	</header>

	<div class="grid items-start gap-10 lg:grid-cols-[minmax(0,380px)_minmax(0,1fr)]">
		<aside class="lg:sticky lg:top-8">
			<div class="rounded-card border border-line bg-surface p-4 shadow-card">
				<div class="aspect-[4/5] rounded-[8px] bg-sunken p-7">
					<Sheet
						namespace={detail.namespace}
						slug={detail.slug}
						version={selected}
						onready={(loaded) => (rendered = loaded)}
					/>
				</div>
				<div
					class="mt-3 flex items-baseline justify-between gap-4 px-1 font-mono text-ui-xs text-muted"
				>
					<span>{rendered ? measure(rendered) : "compiling"}</span>
					<span class="tabular-nums">{rendered ? `${rendered.durationMs} ms` : ""}</span>
				</div>
				<div class="mt-1 px-1 font-mono text-ui-xs text-subtle">
					{current?.engine ?? ""}{current ? " · " : ""}{current?.content_hash ?? ""}
				</div>
			</div>

			<dl class="mt-4 flex flex-col gap-1.5 px-1 text-ui-sm">
				{#each channels as [name, version] (name)}
					<div class="flex items-baseline gap-3">
						<dt class="w-14 shrink-0 text-muted">{name}</dt>
						<dd class="font-mono text-ui-xs text-ink">{version}</dd>
					</div>
				{/each}
			</dl>
		</aside>

		<div class="flex min-w-0 flex-col gap-5">
			<section class="rounded-card border border-line bg-surface shadow-card">
				<div class="flex items-center justify-between gap-4 border-b border-line px-5 py-3">
					<h2 class="text-ui-lg font-medium text-ink">Contract</h2>
					<span class="font-mono text-ui-xs text-muted">{selected}</span>
				</div>

				{#if Object.keys(rootProperties).length}
					<div class="px-5 py-4">
						{#each Object.entries(rootProperties) as [key, value] (key)}
							<SchemaTree name={key} schema={value} required={requiredKeys.has(key)} />
						{/each}
					</div>
				{:else if schema}
					<p class="px-5 py-6 text-ui-sm text-muted">
						This schema declares no top level properties.
					</p>
				{:else}
					<p class="px-5 py-6 text-ui-sm text-muted">Loading the contract</p>
				{/if}
			</section>

			<section class="overflow-hidden rounded-card border border-line bg-surface shadow-card">
				<div class="flex items-baseline justify-between gap-4 border-b border-line px-5 py-3">
					<h2 class="text-ui-lg font-medium text-ink">Versions</h2>
					<span class="text-ui-xs text-muted"
						>{detail.versions.length} total · pick one to inspect</span
					>
				</div>
				<table class="w-full border-collapse text-ui-sm">
					<thead>
						<tr class="border-b border-line">
							<th class="w-[34%] px-5 py-2 text-left font-medium text-subtle">Version</th>
							<th class="w-[33%] px-5 py-2 text-left font-medium text-subtle">Status</th>
							<th class="px-5 py-2 text-left font-medium text-subtle">Published</th>
						</tr>
					</thead>
					<tbody>
						{#each detail.versions as row (row.version)}
							<tr
								class="border-b border-line transition-colors duration-150 last:border-0 {row.version ===
								selected
									? 'bg-sunken/60'
									: 'hover:bg-sunken/30'}"
							>
								<td class="py-0 pr-5 pl-4">
									<button
										class="flex h-10 w-full items-center gap-2 text-left font-mono text-ui-xs {row.version ===
										selected
											? 'text-ink'
											: 'text-muted hover:text-ink'}"
										onclick={() => loadSchema(row.version)}
										aria-current={row.version === selected ? "true" : undefined}
									>
										<span
											class="h-3.5 w-0.5 rounded-full {row.version === selected
												? 'bg-ink'
												: 'bg-transparent'}"
										></span>
										{row.version}
									</button>
								</td>
								<td class="px-5 py-0">
									<span class="flex h-10 items-center gap-1.5 text-muted">
										<span class="size-1.5 rounded-full {tone[row.status] ?? 'bg-subtle'}"></span>
										{row.status}
									</span>
								</td>
								<td class="px-5 py-0">
									<span class="flex h-10 items-center whitespace-nowrap text-ui-xs text-muted">
										{row.published_at?.slice(0, 10) ?? "unpublished"}
									</span>
								</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</section>
		</div>
	</div>
{/if}
