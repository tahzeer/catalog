<script lang="ts">
	import { session } from "#lib/session.svelte";

	const example = `POST /v1/renders
{
  "template": "local/invoice",
  "version": "1.0.0",
  "data": { "lines": [] }
}

422 application/problem+json
{
  "title": "Data does not match template schema",
  "errors": [
    { "pointer": "/lines", "keyword": "minItems",
      "message": "should be non-empty" }
  ]
}`;

	const cta = $derived(session.user ? "/templates" : "/login");
	const ctaLabel = $derived(session.user ? "Open the dashboard" : "Sign in");
</script>

<svelte:head>
	<title>Catalog — deterministic documents from a published contract</title>
	<meta
		name="description"
		content="A self-hosted registry of versioned Typst templates. Every version publishes the JSON Schema it accepts, and the renderer refuses anything that does not match."
	/>
</svelte:head>

<div class="mx-auto max-w-[1120px] px-6">
	<header class="flex h-16 items-center justify-between">
		<span class="flex items-center gap-2.5 text-[15px] font-semibold tracking-[-0.02em]">
			<span
				class="size-[18px] rounded-[5px] bg-[linear-gradient(140deg,#8cc8ff_0%,#0a7aff_52%,#0050b8_100%)] ring-1 ring-white/30 ring-inset"
			></span>
			Catalog
		</span>
		<a
			href={cta}
			class="inline-flex h-9 items-center rounded-[9px] border border-line-strong bg-surface px-3.5 text-[13px] font-medium hover:bg-sunken"
			>{ctaLabel}</a
		>
	</header>

	<main>
		<section class="grid items-center gap-14 py-16 lg:grid-cols-[1.1fr_0.9fr] lg:py-24">
			<div>
				<p class="mb-4 font-mono text-[12px] tracking-[-0.01em] text-subtle">
					self-hosted · typst · json schema
				</p>
				<h1 class="text-[44px] leading-[1.06] font-[560] tracking-[-0.04em] max-[700px]:text-[34px]">
					Send JSON. Get the same PDF, every time.
				</h1>
				<p class="mt-5 max-w-[52ch] text-[15.5px] leading-[1.65] text-muted">
					Catalog is a registry of versioned document templates. Each version publishes the
					schema it accepts, so a missing field comes back as a pointer you can fix, not an
					invoice with a blank where the buyer's name should be.
				</p>
				<div class="mt-8 flex flex-wrap items-center gap-3">
					<a
						href={cta}
						class="inline-flex h-10 items-center rounded-[9px] bg-ink px-4 text-[13.5px] font-medium text-white hover:bg-[#26262c]"
						>{ctaLabel}</a
					>
					<a
						href="/v1/templates/local/invoice/versions/1.0.0/schema"
						class="inline-flex h-10 items-center rounded-[9px] border border-line-strong bg-surface px-4 text-[13.5px] font-medium hover:bg-sunken"
						>Look at a contract</a
					>
				</div>
			</div>

			<div class="rounded-[16px] border border-line bg-surface p-5 shadow-lift">
				<div class="flex items-center justify-between border-b border-line pb-3">
					<span class="font-mono text-[12px] text-muted">local/invoice</span>
					<span class="rounded-[6px] bg-accent-soft px-2 py-px text-[11.5px] text-accent-strong"
						>1.0.0</span
					>
				</div>

				<div class="mt-4 rounded-[10px] border border-line bg-white px-5 py-6">
					<div class="flex items-start justify-between">
						<div>
							<div class="text-[15px] font-semibold tracking-[-0.02em]">Invoice</div>
							<div class="font-mono text-[11.5px] text-subtle">INV-2026-0042</div>
						</div>
						<div class="text-right text-[11px] text-muted">Issued 2026-12-01</div>
					</div>
					<div class="mt-5 grid grid-cols-2 gap-4 text-[11.5px]">
						<div>
							<div class="text-subtle">From</div>
							<div class="mt-0.5 font-medium">Northwind Traders</div>
						</div>
						<div>
							<div class="text-subtle">To</div>
							<div class="mt-0.5 font-medium">Contoso Pvt Ltd</div>
						</div>
					</div>
					<div class="mt-5 border-t border-line pt-3 text-[11.5px]">
						<div class="flex justify-between py-1">
							<span>Document rendering, monthly</span><span class="tabular-nums">45,000.00</span>
						</div>
						<div class="flex justify-between py-1 text-muted">
							<span>Template authoring</span><span class="tabular-nums">3 × 12,000.00</span>
						</div>
						<div class="mt-2 flex justify-between border-t border-line pt-2 font-medium">
							<span>Total</span><span class="tabular-nums">81,000.00 INR</span>
						</div>
					</div>
				</div>

				<dl class="mt-4 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 font-mono text-[11.5px]">
					<dt class="text-subtle">sha256</dt>
					<dd class="m-0 truncate text-muted">0b203ea6b0d2b5d5…</dd>
					<dt class="text-subtle">engine</dt>
					<dd class="m-0 text-muted">typst-0.13.1</dd>
					<dt class="text-subtle">pages</dt>
					<dd class="m-0 text-muted">1</dd>
				</dl>
			</div>
		</section>

		<section class="border-t border-line py-14">
			<div class="grid gap-10 md:grid-cols-3">
				<div>
					<h2 class="text-[15px] font-medium">The contract is the product</h2>
					<p class="mt-2.5 text-[13.5px] leading-[1.65] text-muted">
						<code class="font-mono text-[12.5px]">GET …/schema</code> returns JSON Schema 2020-12.
						Clients, CLIs and agents read the same file, so nobody guesses a field name.
					</p>
				</div>
				<div>
					<h2 class="text-[15px] font-medium">Deterministic by construction</h2>
					<p class="mt-2.5 text-[13.5px] leading-[1.65] text-muted">
						A pinned compiler, pinned fonts, a fixed epoch and no network. Same template, data,
						format and engine produce the same bytes, and the hash proves it.
					</p>
				</div>
				<div>
					<h2 class="text-[15px] font-medium">People sign in, machines use keys</h2>
					<p class="mt-2.5 text-[13.5px] leading-[1.65] text-muted">
						One owner account on first run. API keys are created inside the dashboard, shown
						once, and revoked without a deploy.
					</p>
				</div>
			</div>
		</section>

		<section class="border-t border-line py-14">
			<div class="grid gap-8 lg:grid-cols-[0.9fr_1.1fr] lg:items-start">
				<div>
					<h2 class="text-[22px] leading-[1.2] font-[560] tracking-[-0.03em]">
						Wrong data stops at the door.
					</h2>
					<p class="mt-3 max-w-[44ch] text-[13.5px] leading-[1.65] text-muted">
						Validation runs before anything compiles. The response carries a JSON Pointer for
						every failure, which is what an agent needs to repair its own work.
					</p>
				</div>
				<pre
					class="m-0 overflow-auto rounded-[12px] border border-line bg-[#fbfbfc] p-5 font-mono text-[12px] leading-[1.7] text-body"><code>{example}</code></pre>
			</div>
		</section>
	</main>

	<footer
		class="flex flex-wrap items-center justify-between gap-3 border-t border-line py-8 text-[12px] text-subtle"
	>
		<span>Apache-2.0. Self-hosted. No telemetry.</span>
		<span class="flex gap-4">
			<a class="hover:text-body" href="/setup">Create the owner account</a>
			<a class="hover:text-body" href="/login">Sign in</a>
		</span>
	</footer>
</div>
