# ADR-0007: The dashboard does not compile

- Status: accepted
- Date: 2026-12-14

## Context

A preview that runs Typst in the browser is faster and wrong. The byte the
user sees would depend on the browser's fonts, the clock, and a different
compiler than the one that publishes the document.

## Decision

The dashboard is a static SvelteKit build (`ssr = false`, `prerender = false`).
The server answers unknown paths with `index.html`. Preview is
`POST /v1/preview`, which compiles with the same engine as a render and returns
SVG. The gallery loads a sample when the card enters the viewport, three at a
time, and caches the sheet for the session.

## Alternatives rejected

- Compile in the browser with a WASM build of Typst. The preview and the
  published PDF would not be the same bytes.
- Server-render the dashboard. The API and the pages would share a process
  lifetime they do not need.

## Consequences

The web tree has no Typst binary. A preview costs a compile on the server.
Page shape comes from the SVG `viewBox`, not from a fixed aspect ratio in CSS.
