<script lang="ts">
  import { page } from "$app/state";

  let { children } = $props();

  const nav = [
    { href: "/", label: "Templates" },
    { href: "/renders", label: "Renders" },
    { href: "/settings", label: "Settings" }
  ];

  const current = $derived(page.url.pathname);
  const isActive = (href: string) =>
    href === "/" ? current === "/" || current.startsWith("/templates") : current.startsWith(href);
</script>

<div class="grid min-h-screen grid-cols-[232px_1fr] max-[900px]:grid-cols-1">
  <aside
    class="sticky top-0 flex h-screen flex-col gap-7 border-r border-line bg-[#fbfbfc] px-3.5 py-6 max-[900px]:hidden"
  >
    <a href="/" class="flex items-center gap-2.5 px-2 text-[15px] font-semibold tracking-[-0.02em]">
      <span
        class="size-[17px] rounded-[5px] bg-[linear-gradient(140deg,#8cc8ff_0%,#0a7aff_52%,#0050b8_100%)] ring-1 ring-white/30 ring-inset"
      ></span>
      <span>Catalog</span>
    </a>

    <nav class="flex flex-col gap-[3px]">
      {#each nav as item}
        <a
          href={item.href}
          class="flex h-[34px] items-center rounded-[9px] border px-2.5 text-[13.5px] transition-colors {isActive(
            item.href
          )
            ? 'border-line bg-surface font-medium text-body shadow-lift'
            : 'border-transparent font-normal text-muted hover:bg-[#f1f1f3] hover:text-body'}"
        >
          {item.label}
        </a>
      {/each}
    </nav>

    <div class="mt-auto flex flex-col gap-2 px-2.5 text-[13px] text-muted">
      <span class="text-xs text-subtle">Instance</span>
      <span class="flex items-center gap-2">
        <span class="size-1.5 rounded-full bg-[#4fbf85]"></span>
        <span>Local</span>
      </span>
    </div>
  </aside>

  <main class="min-w-0">
    <div class="mx-auto max-w-[1240px] px-10 pt-9 pb-16 max-[900px]:px-5">
      {@render children()}
    </div>
  </main>
</div>
