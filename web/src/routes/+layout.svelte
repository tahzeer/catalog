<script lang="ts">
	import "../app.css";
	import type { LayoutProps } from "./$types";
	import Shell from "#lib/Shell.svelte";

	let { children }: LayoutProps = $props();
</script>

<Shell>
	{@render children()}
</Shell>
