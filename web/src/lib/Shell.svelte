<script lang="ts">
	import { LayoutGrid, List, LogOut, Settings } from "@lucide/svelte";
	import { page } from "$app/state";
	import { session } from "#lib/session.svelte";
	import Mark from "#lib/Mark.svelte";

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
	<div class="min-h-screen min-[900px]:grid min-[900px]:grid-cols-[248px_1fr]">
		<aside
			class="sticky top-0 hidden h-screen flex-col border-r border-line px-3 py-5 min-[900px]:flex"
		>
			<a
				href="/templates"
				class="flex items-center gap-2.5 px-2 text-ui-lg font-medium tracking-[-0.01em] text-ink"
			>
				<Mark />
				Catalog
			</a>

			<nav class="mt-7 flex flex-col gap-0.5" aria-label="Sections">
				{#each nav as item (item.href)}
					{@const Icon = item.Icon}
					<a
						href={item.href}
						aria-current={active(item.href) ? "page" : undefined}
						class="flex h-8 items-center gap-2.5 rounded-control border px-2 text-ui transition-colors duration-150 {active(
							item.href
						)
							? 'border-line bg-surface text-ink shadow-card'
							: 'border-transparent text-muted hover:bg-sunken hover:text-ink'}"
					>
						<Icon size={16} strokeWidth={1.75} aria-hidden="true" />
						{item.label}
					</a>
				{/each}
			</nav>

			<div class="mt-auto flex flex-col gap-1.5 px-2 pt-6">
				<span class="truncate text-ui-xs text-muted" title={session.user.email}>
					{session.user.email}
				</span>
				<button
					class="flex w-fit items-center gap-1.5 text-ui-xs text-muted transition-colors duration-150 hover:text-ink"
					onclick={signOut}
				>
					<LogOut size={13} strokeWidth={1.75} aria-hidden="true" />
					Sign out
				</button>
			</div>
		</aside>

		<header
			class="sticky top-0 z-10 flex items-center justify-between border-b border-line bg-canvas px-4 py-2.5 min-[900px]:hidden"
		>
			<a href="/templates" class="flex items-center gap-2 text-ui-lg font-medium text-ink">
				<Mark size={16} />
				Catalog
			</a>
			<nav class="flex items-center gap-0.5" aria-label="Sections">
				{#each nav as item (item.href)}
					{@const Icon = item.Icon}
					<a
						href={item.href}
						aria-label={item.label}
						aria-current={active(item.href) ? "page" : undefined}
						class="grid size-8 place-items-center rounded-control transition-colors duration-150 {active(
							item.href
						)
							? 'bg-surface text-ink shadow-card'
							: 'text-muted hover:text-ink'}"
					>
						<Icon size={16} strokeWidth={1.75} aria-hidden="true" />
					</a>
				{/each}
				<button
					class="grid size-8 place-items-center rounded-control text-muted transition-colors duration-150 hover:text-ink"
					aria-label="Sign out"
					onclick={signOut}
				>
					<LogOut size={16} strokeWidth={1.75} aria-hidden="true" />
				</button>
			</nav>
		</header>

		<main class="min-w-0">
			<div class="mx-auto max-w-[1240px] px-8 pt-8 pb-20 max-[900px]:px-4 max-[900px]:pt-5">
				{@render children()}
			</div>
		</main>
	</div>
{:else}
	<div class="min-h-screen">{@render children()}</div>
{/if}
