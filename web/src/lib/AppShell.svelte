<script lang="ts">
  import { page } from "$app/state";

  let { children } = $props();

  const nav = [
    { href: "/", label: "Templates", icon: "grid" },
    { href: "/renders", label: "Renders", icon: "list" },
    { href: "/settings", label: "Settings", icon: "cog" }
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
    <div class="brand">
      <span class="mark"></span>
      <span>Catalog</span>
    </div>

    <nav>
      {#each nav as item}
        <a
          class="nav-item"
          class:active={item.href === "/"
            ? current === "/" || current.startsWith("/templates")
            : current.startsWith(item.href)}
          href={item.href}
        >
          <span class="icon" data-icon={item.icon}></span>
          {item.label}
        </a>
      {/each}
    </nav>

    <div class="sidebar-footer">
      <span class="section-label">Instance</span>
      <a class="nav-item" href="/settings">
        <span class="dot"></span>
        Local
      </a>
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
    gap: 20px;
    padding: 18px 12px;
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
    padding: 4px 10px 10px;
    font-weight: 580;
    font-size: 14.5px;
    letter-spacing: -0.01em;
  }

  .mark {
    width: 18px;
    height: 18px;
    border-radius: 6px;
    background: linear-gradient(135deg, #7cc4ff, #0a7aff 65%, #0057c2);
    box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.25);
  }

  nav {
    display: flex;
    flex-direction: column;
    gap: 2px;
  }

  .nav-item {
    display: flex;
    align-items: center;
    gap: 10px;
    height: 34px;
    padding: 0 10px;
    border-radius: var(--radius);
    color: var(--text-muted);
    font-size: 13.5px;
    font-weight: 480;
  }

  .nav-item:hover {
    background: var(--surface-sunken);
    color: var(--text);
  }

  .nav-item.active {
    background: #f1f2f4;
    color: var(--text);
    font-weight: 520;
  }

  .icon {
    width: 16px;
    height: 16px;
    background: currentColor;
    opacity: 0.55;
    mask-size: 16px;
    mask-repeat: no-repeat;
    mask-position: center;
  }

  .nav-item.active .icon {
    opacity: 0.85;
  }

  .icon[data-icon="grid"] {
    mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Crect x='1.5' y='1.5' width='5.5' height='5.5' rx='1.5'/%3E%3Crect x='9' y='1.5' width='5.5' height='5.5' rx='1.5'/%3E%3Crect x='1.5' y='9' width='5.5' height='5.5' rx='1.5'/%3E%3Crect x='9' y='9' width='5.5' height='5.5' rx='1.5'/%3E%3C/svg%3E");
  }

  .icon[data-icon="list"] {
    mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Crect x='1.5' y='2.5' width='13' height='2' rx='1'/%3E%3Crect x='1.5' y='7' width='13' height='2' rx='1'/%3E%3Crect x='1.5' y='11.5' width='13' height='2' rx='1'/%3E%3C/svg%3E");
  }

  .icon[data-icon="cog"] {
    mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Cpath d='M8 5.2a2.8 2.8 0 1 0 0 5.6 2.8 2.8 0 0 0 0-5.6Zm0 1.6a1.2 1.2 0 1 1 0 2.4 1.2 1.2 0 0 1 0-2.4Z'/%3E%3Cpath d='M7.1 1.2h1.8l.3 1.6c.4.1.8.3 1.2.6l1.5-.7 1.3 1.3-.7 1.5c.3.4.4.8.6 1.2l1.6.3v1.8l-1.6.3c-.1.4-.3.8-.6 1.2l.7 1.5-1.3 1.3-1.5-.7c-.4.3-.8.4-1.2.6l-.3 1.6H7.1l-.3-1.6c-.4-.1-.8-.3-1.2-.6l-1.5.7-1.3-1.3.7-1.5c-.3-.4-.4-.8-.6-1.2l-1.6-.3V7.1l1.6-.3c.1-.4.3-.8.6-1.2l-.7-1.5 1.3-1.3 1.5.7c.4-.3.8-.4 1.2-.6l.3-1.6Z'/%3E%3C/svg%3E");
  }

  .sidebar-footer {
    margin-top: auto;
    display: flex;
    flex-direction: column;
    gap: 6px;
    padding: 0 10px 4px;
  }

  .dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: #7bd3a4;
  }

  main {
    min-width: 0;
  }

  .topbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    height: 64px;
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
