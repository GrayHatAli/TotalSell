import adapter from '@sveltejs/adapter-static';
import { vitePreprocess } from '@sveltejs/vite-plugin-svelte';

/** @type {import('@sveltejs/kit').Config} */
const config = {
	preprocess: vitePreprocess(),
	kit: {
		// Static build for any web server. `200.html` is the SPA fallback that
		// handles client-side routes such as /sales/12 that are not prerendered.
		adapter: adapter({ fallback: '200.html' })
	}
};

export default config;
