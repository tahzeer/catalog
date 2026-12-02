<script lang="ts">
	import { KeyRound } from "@lucide/svelte";
	import { onMount } from "svelte";
	import { ApiError, api, type Meta } from "#lib/api";

	type KeyRow = {
		id: string;
		name: string;
		prefix: string;
		scopes: string[];
		created_at: string;
		last_used_at: string | null;
		revoked: boolean;
	};

	let meta = $state<Meta | null>(null);
	let keys = $state<KeyRow[]>([]);
	let fresh = $state<string | null>(null);
	let name = $state("");
	let creating = $state(false);
	let copied = $state(false);

	async function load() {
		try {
			meta = await api<Meta>("/v1/meta");
		} catch {
			meta = null;
		}
		try {
			const body = await api<{ data: KeyRow[] }>("/v1/keys");
			keys = body.data;
		} catch (cause) {
			if (!(cause instanceof ApiError)) throw cause;
		}
	}

	onMount(load);

	async function create() {
		if (!name.trim()) return;
		creating = true;
		try {
			const body = await api<{ key: string }>("/v1/keys", {
				method: "POST",
				body: JSON.stringify({ name })
			});
			fresh = body.key;
			name = "";
			await load();
		} finally {
			creating = false;
		}
	}

	async function revoke(id: string) {
		await api(`/v1/keys/${id}`, { method: "DELETE" });
		await load();
	}

	async function copy() {
		if (!fresh) return;
		await navigator.clipboard.writeText(fresh);
		copied = true;
		setTimeout(() => (copied = false), 1500);
	}

	const rows = $derived(
		meta
			? [
					["Version", meta.version],
					["Engines", meta.engines.join(", ")],
					["Image", meta.image_digest],
					["Storage", meta.storage],
					["Queue", meta.queue],
					["Max pages", String(meta.limits.max_pages)]
				]
			: []
	);
</script>

<svelte:head>
	<title>Settings · Catalog</title>
</svelte:head>

<header class="mb-8">
	<h1 class="text-display font-medium text-ink">Settings</h1>
	<p class="mt-2 max-w-[52ch] text-ui-sm text-muted">
		What this build can render, and the credentials machines use to reach it
	</p>
</header>

<div class="grid items-start gap-5 lg:grid-cols-[minmax(0,340px)_minmax(0,1fr)]">
	<div class="flex flex-col gap-5">
		<section class="rounded-card border border-line bg-surface shadow-card">
			<div class="border-b border-line px-5 py-3">
				<h2 class="text-ui-lg font-medium text-ink">Instance</h2>
			</div>
			<div class="px-5 py-4">
				{#if meta}
					<dl class="grid grid-cols-[84px_1fr] items-baseline gap-x-4 gap-y-2.5 text-ui-sm">
						{#each rows as [label, value]}
							<dt class="text-muted">{label}</dt>
							<dd
								class="m-0 truncate font-mono text-ui-xs text-ink"
								title={value}>{value}</dd
							>
						{/each}
					</dl>
				{:else}
					<p class="m-0 text-ui-sm text-muted">Could not reach the API.</p>
				{/if}
			</div>
		</section>

		<section class="rounded-card border border-line bg-surface shadow-card">
			<div class="flex items-baseline justify-between gap-4 border-b border-line px-5 py-3">
				<h2 class="text-ui-lg font-medium text-ink">Agents</h2>
				<a class="text-ui-xs text-accent-ink hover:underline" href="/mcp.txt">Connection guide</a>
			</div>
			<p class="px-5 py-4 text-ui-sm text-muted">
				Seven tools over MCP at <code class="font-mono text-ui-xs text-ink">/mcp</code>: list
				templates, read a schema, validate data, render one, render many, and poll either. The
				guide has the client config and the workflow.
			</p>
		</section>
	</div>

	<section class="overflow-hidden rounded-card border border-line bg-surface shadow-card">
		<div class="flex items-baseline justify-between gap-4 border-b border-line px-5 py-3">
			<h2 class="flex items-center gap-2 text-ui-lg font-medium text-ink">
				<KeyRound size={15} strokeWidth={1.75} class="text-muted" aria-hidden="true" />
				API keys
			</h2>
			<span class="text-ui-xs text-muted">for scripts and agents</span>
		</div>

		{#if fresh}
			<div class="border-b border-line bg-warning-soft px-5 py-3">
				<p class="text-ui-xs font-medium text-warning">Shown once. Copy it before you leave.</p>
				<div class="mt-2 flex items-center gap-2">
					<code
						class="min-w-0 flex-1 truncate rounded-[6px] border border-warning/20 bg-raised px-2.5 py-1.5 font-mono text-ui-xs text-ink"
						>{fresh}</code
					>
					<button
						class="h-8 shrink-0 rounded-control border border-line-strong bg-surface px-3 text-ui-sm font-medium text-ink hover:bg-sunken"
						onclick={copy}>{copied ? "Copied" : "Copy"}</button
					>
				</div>
			</div>
		{/if}

		<div class="px-5">
			{#if keys.length}
				<div class="sm:hidden">
					{#each keys as key (key.id)}
						<div
							class="flex items-start justify-between gap-3 border-b border-line py-3 last:border-0 {key.revoked
								? 'opacity-45'
								: ''}"
						>
							<div class="min-w-0">
								<div class="truncate text-ui text-ink">{key.name}</div>
								<div class="truncate font-mono text-ui-xs text-muted">{key.prefix}…</div>
								<div class="mt-1 text-ui-xs text-subtle">
									{key.scopes.join(", ")} · {key.last_used_at
										? `used ${key.last_used_at.slice(0, 10)}`
										: "never used"}
								</div>
							</div>
							{#if key.revoked}
								<span class="shrink-0 text-ui-xs text-subtle">revoked</span>
							{:else}
								<button
									class="shrink-0 rounded-[6px] px-2 py-1 text-ui-xs text-danger hover:bg-danger-soft"
									onclick={() => revoke(key.id)}>Revoke</button
								>
							{/if}
						</div>
					{/each}
				</div>

				<div class="hidden sm:block">
					<table class="w-full table-fixed border-collapse text-ui-sm">
						<colgroup>
							<col class="w-[24%]" />
							<col class="w-[28%]" />
							<col class="w-[20%]" />
							<col class="w-[18%]" />
							<col class="w-[10%]" />
						</colgroup>
						<thead>
							<tr class="border-b border-line">
								<th class="py-2 text-left font-medium text-subtle">Name</th>
								<th class="py-2 text-left font-medium text-subtle">Prefix</th>
								<th class="py-2 text-left font-medium text-subtle">Scopes</th>
								<th class="py-2 text-left font-medium text-subtle">Last used</th>
								<th></th>
							</tr>
						</thead>
						<tbody>
							{#each keys as key (key.id)}
								<tr class="border-b border-line last:border-0 {key.revoked ? 'opacity-45' : ''}">
									<td class="h-10 truncate pr-4 text-ink">{key.name}</td>
									<td class="h-10 pr-4 font-mono text-ui-xs text-muted">{key.prefix}…</td>
									<td class="h-10 pr-4 text-ui-xs text-muted">{key.scopes.join(", ")}</td>
									<td class="h-10 pr-4 font-mono text-ui-xs text-muted">
										{key.last_used_at?.slice(0, 10) ?? "never"}
									</td>
									<td class="h-10 text-right">
										{#if key.revoked}
											<span class="text-ui-xs text-subtle">revoked</span>
										{:else}
											<button
												class="rounded-[6px] px-2 py-1 text-ui-xs text-danger transition-colors duration-150 hover:bg-danger-soft"
												onclick={() => revoke(key.id)}>Revoke</button
											>
										{/if}
									</td>
								</tr>
							{/each}
						</tbody>
					</table>
				</div>
			{:else}
				<p class="py-5 text-ui-sm text-muted">
					No keys yet. Your session is enough for the dashboard; a key is for a script or an
					agent.
				</p>
			{/if}
		</div>

		<div class="flex items-center gap-2 border-t border-line px-5 py-3">
			<input
				class="h-8 w-[220px] rounded-control border border-line-strong bg-surface px-2.5 text-ui-sm text-ink outline-none transition-colors duration-150 placeholder:text-subtle focus:border-accent focus:ring-[3px] focus:ring-accent-soft"
				placeholder="Name, e.g. ci"
				bind:value={name}
				onkeydown={(event) => event.key === "Enter" && create()}
			/>
			<button
				class="h-8 rounded-control bg-ink px-3 text-ui-sm font-medium text-white transition-colors duration-150 hover:bg-body disabled:opacity-40"
				disabled={creating || !name.trim()}
				onclick={create}>{creating ? "Creating" : "Create key"}</button
			>
		</div>
	</section>
</div>
