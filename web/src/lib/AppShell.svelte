<script lang="ts">
  import { page } from "$app/state";

  let { children } = $props();

  const nav = [
    { href: "/", label: "Templates" },
    { href: "/renders", label: "Renders" },
    { href: "/settings", label: "Settings" }
  ];

  const titles: Record<string, string> = {
    "/": "Templates",
    "/renders": "Renders",
    "/settings": "Settings"
  };

  const current = $derived(page.url.pathname);
  const title = $derived(titles[current] ?? "Template");
</script>

<div class="shell">
  <aside class="sidebar">
    <a class="brand" href="/">
      <span class="mark"></span>
      <span>Catalog</span>
    </a>

    <nav>
      {#each nav as item}
        <a
          class="nav-item"
          class:active={item.href === "/"
            ? current === "/" || current.startsWith("/templates")
            : current.startsWith(item.href)}
          href={item.href}
        >
          {item.label}
        </a>
      {/each}
    </nav>

    <div class="footer">
      <span class="label">Instance</span>
      <span class="row" style="gap: 8px">
        <span class="dot"></span>
        <span>Local</span>
      </span>
    </div>
  </aside>

  <main>
    <header class="topbar">
      <h1 class="page-title">{title}</h1>
    </header>
    <div class="page">{@render children()}</div>
  </main>
</div>

<style>
  .shell {
    display: grid;
    grid-template-columns: var(--sidebar) 1fr;
    min-height: 100vh;
  }

  .sidebar {
    display: flex;
    flex-direction: column;
    gap: 24px;
    padding: 20px 14px;
    background: var(--surface);
    border-right: 1px solid var(--border);
    position: sticky;
    top: 0;
    height: 100vh;
  }

  .brand {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 2px 6px;
    font-weight: 580;
    font-size: 15px;
    letter-spacing: -0.015em;
  }

  .mark {
    width: 16px;
    height: 16px;
    border-radius: 5px;
    background: linear-gradient(140deg, #8cc8ff 0%, #0a7aff 52%, #0050b8 100%);
    box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.3);
  }

  nav {
    display: flex;
    flex-direction: column;
    gap: 1px;
  }

  .nav-item {
    position: relative;
    display: flex;
    align-items: center;
    height: 33px;
    padding: 0 10px;
    border-radius: var(--radius);
    color: var(--text-muted);
    font-size: 13.5px;
    font-weight: 470;
    transition: background 0.12s ease, color 0.12s ease;
  }

  .nav-item:hover {
    background: var(--surface-sunken);
    color: var(--text);
  }

  .nav-item.active {
    background: #f1f2f4;
    color: var(--text);
    font-weight: 530;
  }

  .nav-item.active::before {
    content: "";
    position: absolute;
    left: -14px;
    top: 9px;
    bottom: 9px;
    width: 2px;
    border-radius: 0 2px 2px 0;
    background: var(--accent);
  }

  .footer {
    margin-top: auto;
    display: flex;
    flex-direction: column;
    gap: 8px;
    padding: 0 10px 4px;
    font-size: 13px;
    color: var(--text-muted);
  }

  .label {
    font-size: 12px;
    color: var(--text-subtle);
  }

  .dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: #63c78f;
  }

  main {
    min-width: 0;
  }

  .topbar {
    display: flex;
    align-items: center;
    height: 60px;
    padding: 0 32px;
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    position: sticky;
    top: 0;
    z-index: 10;
  }

  @media (max-width: 860px) {
    .shell {
      grid-template-columns: 1fr;
    }

    .sidebar {
      display: none;
    }
  }
</style>
