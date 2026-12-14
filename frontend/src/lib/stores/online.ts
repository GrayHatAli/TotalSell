import { browser } from '$app/environment';
import { writable } from 'svelte/store';

// The service worker caches the app shell only. When the network drops, the
// UI must say so instead of looking ready and failing every save.
export const online = writable(true);

if (browser) {
	online.set(navigator.onLine);
	window.addEventListener('online', () => online.set(true));
	window.addEventListener('offline', () => online.set(false));
}
