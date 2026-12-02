<script lang="ts">
	import { Pencil, Plus } from "@lucide/svelte";
	import { onMount } from "svelte";
	import { page } from "$app/state";
	import { api, type TemplateDetail } from "#lib/api";
	import SchemaTree from "#lib/SchemaTree.svelte";

	let detail = $state<TemplateDetail | null>(null);
	let schema = $state<Record<string, unknown> | null>(null);
	let selected = $state<string | null>(null);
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
		schema = await api<Record<string, unknown>>(
			`/v1/templates/${namespace}/${slug}/versions/${version}/schema`
		);
	}

	const rootProperties = $derived(
		(schema?.properties as Record<string, Record<string, unknown>>) ?? {}
	);
	const requiredKeys = $derived(new Set((schema?.required as string[]) ?? []));
	const tone: Record<string, string> = {
		published: "bg-success-soft text-success",
		yanked: "bg-danger-soft text-danger",
		draft: "bg-[#f4f4f6] text-muted"
	};
</script>

{#if error}
	<section class="rounded-[14px] border border-line bg-surface shadow-card">
		<div class="px-6 py-16 text-center">
			<h3 class="mb-1.5 text-[15px] font-medium">Not found</h3>
			<p class="m-0 text-muted">{error}</p>
		</div>
	</section>
{:else if !detail}
	<div class="px-6 py-16 text-center text-muted">Loading...</div>
{:else}
	<header class="mb-6 flex flex-wrap items-end justify-between gap-4">
		<div>
			<h1 class="text-[32px] leading-[1.1] font-[560] tracking-[-0.032em]">{detail.title}</h1>
			<p class="mt-2 max-w-[58ch] text-sm text-muted">
				{detail.description || `${detail.namespace}/${detail.slug}`}
			</p>
			<div class="mt-3 flex flex-wrap items-center gap-1.5">
				<span class="font-mono text-[12px] text-subtle">{detail.namespace}/{detail.slug}</span>
				<span class="rounded-[6px] bg-[#f4f4f6] px-2 py-px text-[11.5px] text-muted"
					>{detail.license}</span
				>
				{#each detail.tags as tag}
					<span class="rounded-[6px] bg-[#f4f4f6] px-2 py-px text-[11.5px] text-muted">{tag}</span>
				{/each}
			</div>
		</div>
		<div class="flex items-center gap-2">
			<a
				class="inline-flex h-9 items-center gap-1.5 rounded-[9px] border border-line-strong bg-surface px-3.5 text-[13px] font-medium hover:bg-sunken"
				href={`/templates/${detail.namespace}/${detail.slug}/edit`}
			>
				<Pencil size={14} strokeWidth={1.75} aria-hidden="true" />
				Edit
			</a>
			<a
				class="inline-flex h-9 items-center gap-1.5 rounded-[9px] bg-ink px-3.5 text-[13px] font-medium text-white hover:bg-[#26262c]"
				href={`/templates/${detail.namespace}/${detail.slug}/edit`}
			>
				<Plus size={14} strokeWidth={2} aria-hidden="true" />
				New version
			</a>
		</div>
	</header>

	<div class="grid items-start gap-4 lg:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
		<section class="rounded-[14px] border border-line bg-surface shadow-card">
			<div class="flex items-center justify-between border-b border-line px-5 py-3.5">
				<h2 class="text-sm font-medium">Input contract</h2>
				<select
					class="h-8 rounded-[7px] border border-line-strong bg-surface px-2 text-[12px] outline-none"
					value={selected ?? ""}
					onchange={(event) => void loadSchema(event.currentTarget.value)}
				>
					{#each detail.versions as version (version.version)}
						<option value={version.version}>{version.version}</option>
					{/each}
				</select>
			</div>
			<div class="px-5 pt-4 pb-5">
				{#each Object.entries(rootProperties) as [key, value] (key)}
					<SchemaTree name={key} schema={value} required={requiredKeys.has(key)} />
				{/each}
			</div>
		</section>

		<section class="rounded-[14px] border border-line bg-surface shadow-card">
			<div class="border-b border-line px-5 py-3.5">
				<h2 class="text-sm font-medium">Versions</h2>
			</div>
			<table class="w-full border-collapse text-[13px]">
				<thead>
					<tr class="border-b border-line">
						<th class="px-5 py-2.5 text-left text-xs font-medium text-subtle">Version</th>
						<th class="px-5 py-2.5 text-left text-xs font-medium text-subtle">Status</th>
						<th class="px-5 py-2.5 text-left text-xs font-medium text-subtle">Published</th>
					</tr>
				</thead>
				<tbody>
					{#each detail.versions as version (version.version)}
						<tr class="border-b border-line last:border-0">
							<td class="px-5 py-3 font-mono text-[12px]">{version.version}</td>
							<td class="px-5 py-3">
								<span
									class="inline-flex h-[22px] items-center rounded-[6px] px-2 text-[11.5px] font-medium {tone[
										version.status
									] ?? tone.draft}">{version.status}</span
								>
							</td>
							<td class="px-5 py-3 text-muted">{version.published_at?.slice(0, 10) ?? "—"}</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</section>
	</div>
{/if}
