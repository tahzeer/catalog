<script lang="ts">
	import { onMount, untrack } from "svelte";
	import { goto } from "$app/navigation";
	import {
		ApiError,
		api,
		type FilesResponse,
		type PreviewResponse,
		type PublishResponse
	} from "#lib/api";

	let {
		namespace = "local",
		slug = "",
		version = null
	}: { namespace?: string; slug?: string; version?: string | null } = $props();

	const isNew = $derived(slug === "");

	const STARTER: Record<string, string> = {
		"catalog.json": JSON.stringify(
			{
				$schema: "https://catalog.dev/schemas/manifest-1.json",
				name: "document",
				version: "0.1.0",
				title: "Untitled document",
				description: "",
				entry: "main.typ",
				formats: ["pdf", "svg", "png"],
				page: { size: "a4", margin: "20mm" },
				license: "MIT",
				tags: []
			},
			null,
			"\t"
		),
		"schema.json": JSON.stringify(
			{
				$schema: "https://json-schema.org/draft/2020-12/schema",
				title: "Document",
				type: "object",
				additionalProperties: false,
				required: ["title"],
				properties: {
					title: { type: "string", title: "Title", examples: ["Hello"] },
					subtitle: { type: "string", title: "Subtitle" }
				}
			},
			null,
			"\t"
		),
		"sample.json": JSON.stringify(
			{ title: "Hello from Catalog", subtitle: "Edit the data, the source, or both." },
			null,
			"\t"
		),
		"main.typ": `#let data = json("data.json")
#set page(paper: "a4", margin: 20mm)
#set text(size: 11pt)

= #data.title

#v(0.6em)
#if "subtitle" in data [
  #data.subtitle
]
`
	};

	let files = $state<Record<string, string>>({ ...STARTER });
	let tabs = $derived(Object.keys(files));
	let active = $state("main.typ");
	let name = $state(untrack(() => slug || "document"));
	let ns = $state(untrack(() => namespace));
	let changelog = $state("");
	let svg = $state("");
	let problems = $state<{ pointer: string; message: string }[]>([]);
	let note = $state("");
	let busy = $state<"idle" | "loading" | "preview" | "publish">("idle");
	let published = $state<PublishResponse | null>(null);
	let timer: ReturnType<typeof setTimeout> | null = null;

	onMount(async () => {
		if (isNew) {
			schedulePreview(0);
			return;
		}
		busy = "loading";
		try {
			const body = await api<FilesResponse>(`/v1/templates/${namespace}/${slug}/files`);
			files = { ...body.files };
			active = body.entry in body.files ? body.entry : (Object.keys(body.files)[0] ?? "main.typ");
			schedulePreview(0);
		} catch (cause) {
			problems = cause instanceof ApiError ? cause.problems : [];
			note = cause instanceof Error ? cause.message : "could not load the template";
		} finally {
			busy = "idle";
		}
	});

	function sample(): Record<string, unknown> {
		try {
			return JSON.parse(files["sample.json"] ?? "{}");
		} catch {
			return {};
		}
	}

	async function preview() {
		busy = "preview";
		problems = [];
		note = "";
		try {
			const body = await api<PreviewResponse>("/v1/preview", {
				method: "POST",
				body: JSON.stringify({
					template: `${ns}/${name}`,
					version,
					data: sample(),
					files
				})
			});
			svg = body.svg;
			note = `${body.page_count} page${body.page_count === 1 ? "" : "s"} in ${body.duration_ms} ms`;
		} catch (cause) {
			problems = cause instanceof ApiError ? cause.problems : [];
			note = cause instanceof ApiError ? `preview failed (${cause.status})` : "preview failed";
		} finally {
			busy = "idle";
		}
	}

	function schedulePreview(delay = 700) {
		if (timer) clearTimeout(timer);
		timer = setTimeout(() => void preview(), delay);
	}

	async function publish() {
		busy = "publish";
		problems = [];
		note = "";
		try {
			const body = await api<PublishResponse>(`/v1/templates/${ns}/${name}/versions`, {
				method: "POST",
				body: JSON.stringify({ files, changelog })
			});
			published = body;
			note = `published ${body.version}`;
			setTimeout(() => goto(`/templates/${ns}/${name}/${body.version}`), 900);
		} catch (cause) {
			problems = cause instanceof ApiError ? cause.problems : [];
			note = cause instanceof ApiError ? `publish failed (${cause.status})` : "publish failed";
		} finally {
			busy = "idle";
		}
	}

	function onKeydown(event: KeyboardEvent) {
		if (event.key === "Tab") {
			event.preventDefault();
			const target = event.currentTarget as HTMLTextAreaElement;
			const { selectionStart, selectionEnd, value } = target;
			target.value = `${value.slice(0, selectionStart)}\t${value.slice(selectionEnd)}`;
			target.selectionStart = target.selectionEnd = selectionStart + 1;
			files[active] = target.value;
			schedulePreview();
		}
	}
</script>

<div class="stack flex flex-col gap-4">
	<header class="flex flex-wrap items-end justify-between gap-4">
		<div>
			<h1 class="text-[28px] leading-[1.15] font-[560] tracking-[-0.03em]">
				{isNew ? "New template" : `${namespace}/${slug}`}
			</h1>
			<p class="mt-1.5 text-[13px] text-muted">
				{isNew
					? "Write the source and the contract, watch it compile, then publish the first version."
					: "Edit the package. Publishing writes an immutable version; fix forward with a new one."}
			</p>
		</div>
		<div class="flex items-center gap-2">
			<button
				class="h-9 rounded-[9px] border border-line-strong bg-surface px-3.5 text-[13px] font-medium hover:bg-sunken disabled:opacity-50"
				onclick={() => void preview()}
				disabled={busy !== "idle"}
				>Preview</button
			>
			<button
				class="h-9 rounded-[9px] bg-ink px-3.5 text-[13px] font-medium text-white hover:bg-[#26262c] disabled:opacity-50"
				onclick={() => void publish()}
				disabled={busy !== "idle"}
				>{busy === "publish" ? "Publishing..." : "Publish version"}</button
			>
		</div>
	</header>

	{#if isNew}
		<div class="flex flex-wrap items-end gap-3 rounded-[12px] border border-line bg-surface px-4 py-3">
			<label class="flex flex-col gap-1 text-[12px] text-muted">
				Namespace
				<input
					class="h-8 w-[140px] rounded-[7px] border border-line-strong bg-surface px-2 font-mono text-[12px] outline-none focus:border-accent"
					bind:value={ns}
				/>
			</label>
			<label class="flex flex-col gap-1 text-[12px] text-muted">
				Slug
				<input
					class="h-8 w-[200px] rounded-[7px] border border-line-strong bg-surface px-2 font-mono text-[12px] outline-none focus:border-accent"
					bind:value={name}
				/>
			</label>
			<label class="flex flex-1 flex-col gap-1 text-[12px] text-muted">
				Changelog
				<input
					class="h-8 rounded-[7px] border border-line-strong bg-surface px-2 text-[12.5px] outline-none focus:border-accent"
					bind:value={changelog}
					placeholder="first version"
				/>
			</label>
		</div>
	{/if}

	<div class="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,460px)]">
		<section class="overflow-hidden rounded-[14px] border border-line bg-surface shadow-card">
			<div class="flex items-center gap-1 overflow-x-auto border-b border-line px-2 py-1.5">
				{#each tabs as tab (tab)}
					<button
						class="h-7 rounded-[6px] px-2.5 font-mono text-[11.5px] {active === tab
							? 'bg-[#f1f1f3] text-body'
							: 'text-muted hover:text-body'}"
						onclick={() => (active = tab)}
					>
						{tab}
					</button>
				{/each}
			</div>
			<textarea
				class="block h-[520px] w-full resize-y border-0 bg-surface p-4 font-mono text-[12.5px] leading-[1.7] text-body outline-none"
				spellcheck="false"
				autocomplete="off"
				bind:value={files[active]}
				onkeydown={onKeydown}
				oninput={() => schedulePreview()}
			></textarea>
		</section>

		<section class="sticky top-4 overflow-hidden rounded-[14px] border border-line bg-surface shadow-card">
			<div class="flex items-center justify-between border-b border-line px-4 py-2.5">
				<span class="text-[12.5px] font-medium">Preview</span>
				<span class="text-[11.5px] text-subtle">{note}</span>
			</div>
			<div class="preview h-[560px] overflow-auto bg-[#e9e9ec] p-4">
				{#if svg}
					{@html svg}
				{:else}
					<div class="grid h-full place-items-center text-[13px] text-muted">
						{busy === "preview" ? "Compiling..." : "No preview yet"}
					</div>
				{/if}
			</div>
		</section>
	</div>

	{#if problems.length}
		<div class="rounded-[12px] border border-danger/30 bg-danger-soft px-4 py-3">
			<div class="mb-1.5 text-[12.5px] font-medium text-danger">Fix these before publishing</div>
			<ul class="m-0 flex list-none flex-col gap-1 p-0">
				{#each problems as problem}
					<li class="font-mono text-[12px] text-danger">
						<span class="opacity-70">{problem.pointer}</span>
						{problem.message}
					</li>
				{/each}
			</ul>
		</div>
	{/if}

	{#if published}
		<div class="rounded-[12px] border border-success/30 bg-success-soft px-4 py-3 text-[12.5px]">
			<span class="font-medium text-success">Published {published.version}</span>
			<span class="ml-2 font-mono text-[11.5px] text-success/80">{published.content_hash}</span>
		</div>
	{/if}
</div>

<style>
	.preview :global(svg) {
		width: 100%;
		height: auto;
		display: block;
		background: #fff;
		box-shadow: 0 1px 2px rgba(20, 20, 23, 0.08);
	}
</style>
