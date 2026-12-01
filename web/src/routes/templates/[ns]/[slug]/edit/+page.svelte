<script lang="ts">
	import { page } from "$app/state";
	import Editor from "#lib/Editor.svelte";

	const namespace = $derived(page.params.ns ?? "local");
	const slug = $derived(page.params.slug ?? "");
</script>

<Editor namespace={namespace} slug={slug} />
