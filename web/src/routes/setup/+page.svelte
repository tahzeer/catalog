<script lang="ts">
	import { goto } from "$app/navigation";
	import { session } from "#lib/session.svelte";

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

<div class="grid min-h-screen place-items-center px-5 py-16">
	<div class="w-full max-w-[420px]">
		<a href="/" class="mb-8 flex items-center gap-2.5 text-[15px] font-semibold tracking-[-0.02em]">
			<span
				class="size-[18px] rounded-[5px] bg-[linear-gradient(140deg,#8cc8ff_0%,#0a7aff_52%,#0050b8_100%)]"
			></span>
			Catalog
		</a>

		<h1 class="text-[26px] leading-[1.15] font-[560] tracking-[-0.03em]">Create the owner account</h1>
		<p class="mt-2 text-[13.5px] text-muted">
			This is the only account this instance will create. It owns the templates and the
			registry. Invite nobody; this build has one person.
		</p>

		<form class="mt-6 flex flex-col gap-3" onsubmit={submit}>
			<label class="flex flex-col gap-1.5 text-[12.5px] text-muted">
				Name
				<input
					autocomplete="name"
					class="h-10 rounded-[9px] border border-line-strong bg-surface px-3 text-[13.5px] text-body outline-none focus:border-accent focus:ring-[3px] focus:ring-accent-soft"
					bind:value={name}
					placeholder="Your name"
				/>
			</label>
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
					minlength="10"
					autocomplete="new-password"
					class="h-10 rounded-[9px] border border-line-strong bg-surface px-3 text-[13.5px] text-body outline-none focus:border-accent focus:ring-[3px] focus:ring-accent-soft"
					bind:value={password}
				/>
				<span class="text-[11.5px] text-subtle">At least 10 characters.</span>
			</label>

			{#if session.error}
				<p class="m-0 rounded-[8px] bg-danger-soft px-3 py-2 text-[12.5px] text-danger">
					{session.error}
				</p>
			{/if}

			<button
				type="submit"
				disabled={submitting || !valid}
				class="mt-1 h-10 rounded-[9px] bg-ink text-[13.5px] font-medium text-white hover:bg-[#26262c] disabled:opacity-40"
			>
				{submitting ? "Creating..." : "Create account"}
			</button>
		</form>
	</div>
</div>
