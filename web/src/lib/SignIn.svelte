<script lang="ts">
	import { goto } from "$app/navigation";
	import { session } from "#lib/session.svelte";
	import Mark from "#lib/Mark.svelte";

	let email = $state("");
	let password = $state("");
	let submitting = $state(false);

	async function submit(event: SubmitEvent) {
		event.preventDefault();
		submitting = true;
		const ok = await session.login(email, password);
		submitting = false;
		if (ok) await goto("/templates");
	}

	$effect(() => {
		if (session.loaded && session.user) void goto("/templates");
	});
</script>

<svelte:head>
	<title>Sign in · Catalog</title>
</svelte:head>

<div class="grid min-h-screen place-items-center px-5 py-16">
	<div class="w-full max-w-[360px]">
		<div class="mb-10 flex items-center gap-2.5 text-ui-lg font-medium text-ink">
			<Mark />
			Catalog
		</div>

		<h1 class="text-[24px] leading-[1.2] font-medium tracking-[-0.015em] text-ink">Sign in</h1>
		<p class="mt-2 text-ui-sm text-muted">
			Use the account you created when this instance was first started.
		</p>

		<form class="mt-7 flex flex-col gap-3.5" onsubmit={submit}>
			<label class="flex flex-col gap-1.5 text-ui-sm text-muted">
				Email
				<input
					type="email"
					required
					autocomplete="username"
					class="h-9 rounded-control border border-line-strong bg-surface px-2.5 text-ui text-ink outline-none transition-colors duration-150 focus:border-accent focus:ring-[3px] focus:ring-accent-soft"
					bind:value={email}
				/>
			</label>
			<label class="flex flex-col gap-1.5 text-ui-sm text-muted">
				Password
				<input
					type="password"
					required
					autocomplete="current-password"
					class="h-9 rounded-control border border-line-strong bg-surface px-2.5 text-ui text-ink outline-none transition-colors duration-150 focus:border-accent focus:ring-[3px] focus:ring-accent-soft"
					bind:value={password}
				/>
			</label>

			{#if session.error}
				<p class="m-0 rounded-[6px] border border-danger/20 bg-danger-soft px-2.5 py-2 text-ui-sm text-danger">
					{session.error}
				</p>
			{/if}

			<button
				type="submit"
				disabled={submitting}
				class="mt-1 h-9 rounded-control bg-ink text-ui font-medium text-white transition-colors duration-150 hover:bg-body disabled:opacity-50"
			>
				{submitting ? "Signing in" : "Sign in"}
			</button>
		</form>

		{#if session.setupRequired}
			<p class="mt-8 text-ui-sm text-muted">
				This instance has no account yet.
				<a class="text-accent-ink hover:underline" href="/setup">Create one</a>
			</p>
		{:else}
			<p class="mt-8 font-mono text-ui-xs text-subtle">self-hosted · Apache-2.0 · no telemetry</p>
		{/if}
	</div>
</div>
