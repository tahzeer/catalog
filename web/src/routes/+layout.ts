// Client-side only. The app talks to /v1 with a key the user pastes in.
// No SSR, because there is no session and nothing to render on the server.
export const ssr = false;
export const prerender = false;
