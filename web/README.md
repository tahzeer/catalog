# Dashboard

SvelteKit 3, Tailwind v4, static adapter. The build is served by the FastAPI app
from `/app/web`, so the image has no Node runtime.

```bash
npm install
npm run dev      # http://localhost:5173, proxies /v1 and /mcp to :8080
npm run build    # writes build/, copied into the image
npm run check    # svelte-check
```

## Routes

| Path | Screen |
|---|---|
| `/` | Sign in, or the owner setup on a fresh instance |
| `/templates` | Gallery |
| `/templates/:ns/:slug/:version` | Contract, versions, edit |
| `/templates/:ns/:slug/edit` | Editor: sources, schema, sample, live preview, publish |
| `/new` | New template from a starter package |
| `/renders` | Render log |
| `/settings` | Instance facts, agent guide, API keys |

## Notes

- The layout guards every route except sign-in and setup. The API is protected on
  the server; the SPA is only a convenience.
- The editor previews through `POST /v1/preview`, which compiles with the pinned
  Typst binary, so what you see matches what publishing produces.
- `static/mcp.txt` is the connection guide, served at `/mcp.txt` without auth.
- Icons come from Lucide. The wordmark is an inline SVG. The favicon is a
  hotlinked Pixelarticons file, not a vendored asset.
- Type is Allo, subset and shipped in `static/fonts` under the OFL. Monospace is
  the system stack. No font or icon CDN is requested at runtime.
- The gallery compiles each visible template's sample through `POST /v1/preview`
  and caches the result per session.
