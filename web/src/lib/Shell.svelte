<script lang="ts">
	import { LayoutGrid, List, LogOut, Settings } from "@lucide/svelte";
	import { page } from "$app/state";
	import { session } from "#lib/session.svelte";

	let { children } = $props();

	const nav = [
		{ href: "/templates", label: "Templates", Icon: LayoutGrid },
		{ href: "/renders", label: "Renders", Icon: List },
		{ href: "/settings", label: "Settings", Icon: Settings }
	];

	const current = $derived(page.url.pathname);
	const active = (href: string) => current === href || current.startsWith(href + "/");

	async function signOut() {
		await session.logout();
		window.location.href = "/";
	}
</script>

{#if session.user}
	<div class="grid min-h-screen grid-cols-[228px_1fr] max-[900px]:grid-cols-1">
		<aside
			class="sticky top-0 hidden h-screen flex-col gap-7 border-r border-line bg-[#fbfbfc] px-3.5 py-6 min-[900px]:flex"
		>
			<a
				href="/templates"
				class="flex items-center gap-2.5 px-2 text-[15px] font-semibold tracking-[-0.02em]"
			>
				<span
					class="size-[17px] rounded-[5px] bg-[linear-gradient(140deg,#8cc8ff_0%,#0a7aff_52%,#0050b8_100%)] ring-1 ring-white/30 ring-inset"
				></span>
				<span>Catalog</span>
			</a>

			<nav class="flex flex-col gap-[3px]">
				{#each nav as item (item.href)}
					{@const Icon = item.Icon}
					<a
						href={item.href}
						class="flex h-[34px] items-center gap-2.5 rounded-[9px] border px-2.5 text-[13.5px] transition-colors {active(
							item.href
						)
							? 'border-line bg-surface font-medium text-body shadow-card'
							: 'border-transparent font-normal text-muted hover:bg-[#f1f1f3] hover:text-body'}"
					>
						<Icon size={15} strokeWidth={1.75} aria-hidden="true" />
						{item.label}
					</a>
				{/each}
			</nav>

			<div class="mt-auto flex flex-col gap-2 px-2.5 text-[12.5px] text-muted">
				<span class="truncate" title={session.user.email}>{session.user.email}</span>
				<button
					class="flex w-fit items-center gap-1.5 text-[12.5px] text-muted underline-offset-2 hover:text-body hover:underline"
					onclick={signOut}
				>
					<LogOut size={13} strokeWidth={1.75} aria-hidden="true" />
					Sign out
				</button>
			</div>
		</aside>

		<main class="min-w-0">
			<div class="mx-auto max-w-[1240px] px-10 pt-9 pb-16 max-[900px]:px-5">
				{@render children()}
			</div>
		</main>
	</div>
{:else}
	<div class="min-h-screen">{@render children()}</div>
{/if}
