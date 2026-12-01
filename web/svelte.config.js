import adapter from '@sveltejs/adapter-static';
import { vitePreprocess } from '@sveltejs/vite-plugin-svelte';

/** @type {import('@sveltejs/kit').Config} */
export default {
  preprocess: vitePreprocess(),
  kit: {
    // Static output, served by FastAPI from /web/build.
    // fallback + ssr:false in +layout.ts make dynamic routes work without a node server.
    adapter: adapter({ fallback: 'index.html', strict: false }),
    paths: { relative: false }
  }
};
