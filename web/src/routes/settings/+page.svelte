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
	let name = $state("ci");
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

<header class="mb-6">
	<h1 class="text-[32px] leading-[1.1] font-[560] tracking-[-0.032em]">Settings</h1>
	<p class="mt-2 max-w-[58ch] text-sm text-muted">
		What this build can render, and the credentials machines use to reach it.
	</p>
</header>

<div class="flex flex-col gap-4">
	<section class="rounded-[14px] border border-line bg-surface shadow-card">
		<div class="border-b border-line px-5 py-4"><h2 class="text-sm font-medium">Instance</h2></div>
		<div class="px-5 py-5">
			{#if meta}
				<dl class="grid grid-cols-[148px_1fr] gap-x-5 gap-y-2.5 text-[13px]">
					{#each rows as [label, value]}
						<dt class="text-muted">{label}</dt>
						<dd class="m-0 truncate font-mono text-[12px] tracking-[-0.02em]">{value}</dd>
					{/each}
				</dl>
			{:else}
				<p class="m-0 text-muted">Could not reach the API.</p>
			{/if}
		</div>
	</section>

	<section class="rounded-[14px] border border-line bg-surface shadow-card">
		<div class="flex items-center justify-between border-b border-line px-5 py-4">
			<h2 class="text-sm font-medium">Agents</h2>
			<a class="text-[12px] text-accent-strong hover:underline" href="/mcp.txt">Connection guide</a>
		</div>
		<div class="px-5 py-5">
			<p class="m-0 text-[13px] text-muted">
				Catalog exposes seven tools over MCP at <code class="font-mono text-[12px]">/mcp</code>:
				list templates, read a schema, validate data, render one, render many, and poll either.
				The guide has the client config and the workflow.
			</p>
		</div>
	</section>

	<section class="rounded-[14px] border border-line bg-surface shadow-card">
		<div class="flex items-center justify-between border-b border-line px-5 py-4">
			<h2 class="flex items-center gap-2 text-sm font-medium">
				<KeyRound size={14} strokeWidth={1.75} class="text-muted" aria-hidden="true" />
				API keys
			</h2>
			<span class="text-[12px] text-subtle">for scripts and agents</span>
		</div>

		<div class="px-5 py-4">
			{#if fresh}
				<div class="mb-5 rounded-[10px] border border-success/30 bg-success-soft p-3">
					<p class="m-0 text-[12px] font-medium text-success">
						Copy this now. It is shown once.
					</p>
					<div class="mt-2 flex items-center gap-2">
						<code class="min-w-0 flex-1 truncate rounded-[7px] bg-white/70 px-2 py-1.5 font-mono text-[12px]"
							>{fresh}</code
						>
						<button
							class="h-8 rounded-[7px] border border-success/40 bg-white px-2.5 text-[12px] font-medium text-success"
							onclick={copy}>{copied ? "Copied" : "Copy"}</button
						>
					</div>
				</div>
			{/if}

			{#if keys.length}
				<table class="w-full border-collapse text-[13px]">
					<thead>
						<tr class="border-b border-line">
							<th class="py-2 text-left text-xs font-medium text-subtle">Name</th>
							<th class="py-2 text-left text-xs font-medium text-subtle">Prefix</th>
							<th class="py-2 text-left text-xs font-medium text-subtle">Scopes</th>
							<th class="py-2 text-left text-xs font-medium text-subtle">Last used</th>
							<th class="py-2"></th>
						</tr>
					</thead>
					<tbody>
						{#each keys as key (key.id)}
							<tr class="border-b border-line last:border-0 {key.revoked ? 'opacity-50' : ''}">
								<td class="py-2.5">{key.name}</td>
								<td class="py-2.5 font-mono text-[12px] text-muted">{key.prefix}…</td>
								<td class="py-2.5 text-[12px] text-muted">{key.scopes.join(", ")}</td>
								<td class="py-2.5 text-[12px] text-muted">
									{key.last_used_at?.slice(0, 10) ?? "never"}
								</td>
								<td class="py-2.5 text-right">
									{#if key.revoked}
										<span class="text-[11.5px] text-subtle">revoked</span>
									{:else}
										<button
											class="rounded-[6px] px-2 py-1 text-[11.5px] text-danger hover:bg-danger-soft"
											onclick={() => revoke(key.id)}>Revoke</button
										>
									{/if}
								</td>
							</tr>
						{/each}
					</tbody>
				</table>
			{:else}
				<p class="m-0 text-[13px] text-muted">
					No keys yet. Your session is enough for the dashboard; a key is for a script or an
					agent.
				</p>
			{/if}
		</div>

		<div class="flex items-center gap-2 border-t border-line px-5 py-3.5">
			<input
				class="h-9 w-[220px] rounded-[9px] border border-line-strong bg-surface px-3 text-[13px] outline-none placeholder:text-subtle focus:border-accent focus:ring-[3px] focus:ring-accent-soft"
				placeholder="Key name, e.g. ci"
				bind:value={name}
			/>
			<button
				class="h-9 rounded-[9px] bg-ink px-3.5 text-[13px] font-medium text-white hover:bg-[#26262c] disabled:opacity-40"
				disabled={creating || !name.trim()}
				onclick={create}>{creating ? "Creating..." : "Create key"}</button
			>
		</div>
	</section>
</div>
