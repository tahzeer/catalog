<script lang="ts">
	import { goto } from "$app/navigation";
	import { session } from "#lib/session.svelte";
	import Mark from "#lib/Mark.svelte";

	let name = $state("");
	let email = $state("");
	let password = $state("");
	let submitting = $state(false);

	const valid = $derived(email.includes("@") && password.length >= 10);

	async function submit(event: SubmitEvent) {
		event.preventDefault();
		submitting = true;
		const ok = await session.setup(email, password, name);
		submitting = false;
		if (ok) await goto("/templates");
	}
</script>

<svelte:head>
	<title>Create account · Catalog</title>
</svelte:head>

<div class="grid min-h-screen place-items-center px-5 py-16">
	<div class="w-full max-w-[380px]">
		<a href="/" class="mb-10 flex items-center gap-2.5 text-ui-lg font-medium text-ink">
			<Mark />
			Catalog
		</a>

		<h1 class="text-[24px] leading-[1.2] font-medium tracking-[-0.015em] text-ink">
			Create the owner account
		</h1>
		<p class="mt-2 text-ui-sm text-muted">
			The only account this instance will create. It owns the templates and the registry.
		</p>

		<form class="mt-7 flex flex-col gap-3.5" onsubmit={submit}>
			<label class="flex flex-col gap-1.5 text-ui-sm text-muted">
				Name
				<input
					autocomplete="name"
					class="h-9 rounded-control border border-line-strong bg-surface px-2.5 text-ui text-ink outline-none transition-colors duration-150 placeholder:text-subtle focus:border-accent focus:ring-[3px] focus:ring-accent-soft"
					bind:value={name}
					placeholder="Your name"
				/>
			</label>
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
					minlength="10"
					autocomplete="new-password"
					class="h-9 rounded-control border border-line-strong bg-surface px-2.5 text-ui text-ink outline-none transition-colors duration-150 focus:border-accent focus:ring-[3px] focus:ring-accent-soft"
					bind:value={password}
				/>
				<span class="text-ui-xs text-subtle">At least 10 characters</span>
			</label>

			{#if session.error}
				<p class="m-0 rounded-[6px] border border-danger/20 bg-danger-soft px-2.5 py-2 text-ui-sm text-danger">
					{session.error}
				</p>
			{/if}

			<button
				type="submit"
				disabled={submitting || !valid}
				class="mt-1 h-9 rounded-control bg-ink text-ui font-medium text-white transition-colors duration-150 hover:bg-body disabled:opacity-40"
			>
				{submitting ? "Creating" : "Create account"}
			</button>
		</form>
	</div>
</div>
