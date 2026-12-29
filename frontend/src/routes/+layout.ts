import type { LayoutLoad } from './$types';

// Every screen runs in the browser and talks to the API directly.
export const ssr = false;
export const prerender = true;

export const load: LayoutLoad = async () => {
	return {};
};
