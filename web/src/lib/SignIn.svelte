<script lang="ts">
	import { goto } from "$app/navigation";
	import { session } from "#lib/session.svelte";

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

<div class="grid min-h-screen place-items-center px-5">
	<div class="w-full max-w-[380px]">
		<div class="mb-8 flex items-center gap-2.5 text-[15px] font-semibold tracking-[-0.02em]">
<img
					src="https://cdn.jsdelivr.net/npm/pixelarticons@2.4.2/svg/file-text.svg"
					alt=""
					width="20"
					height="20"
					class="size-5"
					style="image-rendering: pixelated"
				/>
			Catalog
		</div>

		<h1 class="text-[26px] leading-[1.15] font-[560] tracking-[-0.03em]">Sign in</h1>
		<p class="mt-2 text-[13.5px] text-muted">
			Use the account you created when this instance was first started.
		</p>

		<form class="mt-6 flex flex-col gap-3" onsubmit={submit}>
			<label class="flex flex-col gap-1.5 text-[12.5px] text-muted">
				Email
				<input
					type="email"
					required
					autocomplete="username"
					class="h-10 rounded-[9px] border border-line-strong bg-surface px-3 text-[13.5px] text-body outline-none focus:border-accent focus:ring-[3px] focus:ring-accent-soft"
					bind:value={email}
				/>
			</label>
			<label class="flex flex-col gap-1.5 text-[12.5px] text-muted">
				Password
				<input
					type="password"
					required
					autocomplete="current-password"
					class="h-10 rounded-[9px] border border-line-strong bg-surface px-3 text-[13.5px] text-body outline-none focus:border-accent focus:ring-[3px] focus:ring-accent-soft"
					bind:value={password}
				/>
			</label>

			{#if session.error}
				<p class="m-0 rounded-[8px] bg-danger-soft px-3 py-2 text-[12.5px] text-danger">
					{session.error}
				</p>
			{/if}

			<button
				type="submit"
				disabled={submitting}
				class="mt-1 h-10 rounded-[9px] bg-ink text-[13.5px] font-medium text-white hover:bg-[#26262c] disabled:opacity-50"
			>
				{submitting ? "Signing in..." : "Sign in"}
			</button>
		</form>

		{#if session.setupRequired}
			<p class="mt-6 text-[12.5px] text-muted">
				This instance has no account yet.
				<a class="text-accent-strong hover:underline" href="/setup">Create one</a>
			</p>
		{:else}
			<p class="mt-6 text-[11.5px] text-subtle">
				Self-hosted. Apache-2.0. No telemetry.
			</p>
		{/if}
	</div>
</div>
