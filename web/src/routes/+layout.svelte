<script lang="ts">
	import { onMount } from "svelte";
	import { goto } from "$app/navigation";
	import { page } from "$app/state";
	import "../app.css";
	import type { LayoutProps } from "./$types";
	import Shell from "#lib/Shell.svelte";
	import { session } from "#lib/session.svelte";

	let { children }: LayoutProps = $props();

	const OPEN = new Set(["/", "/login", "/setup"]);

	onMount(() => {
		const url = new URL(window.location.href);
		const provided = url.searchParams.get("key");
		if (provided) {
			localStorage.setItem("catalog.key", provided);
			url.searchParams.delete("key");
			history.replaceState({}, "", url.pathname + url.search + url.hash);
		}
		void session.refresh();
	});

	$effect(() => {
		if (!session.loaded) return;
		const path = page.url.pathname;
		if (session.setupRequired && path !== "/setup") {
			void goto("/setup");
			return;
		}
		if (!session.setupRequired && !session.user && !OPEN.has(path)) {
			void goto("/login");
			return;
		}
		if (session.user && (path === "/" || path === "/login" || path === "/setup")) {
			void goto("/templates");
		}
	});
</script>

<Shell>
	{@render children()}
</Shell>
