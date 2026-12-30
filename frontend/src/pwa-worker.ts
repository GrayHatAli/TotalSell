/// <reference lib="webworker" />

// Service worker for TotalSell. It caches the app shell and the static build
// files, so the UI opens offline. API calls always go to the network: a stale
// cached balance is worse than no page.

declare let self: ServiceWorkerGlobalScope & {
	__WB_MANIFEST: Array<{ url: string; revision: string | null }>;
};

const SHELL_URL = '/200.html';
const CACHE = 'total-sell-precache';

const entries = self.__WB_MANIFEST.map((entry) => new URL(entry.url, self.location.href).pathname);

self.addEventListener('install', (event) => {
	event.waitUntil(
		caches.open(CACHE).then((cache) => cache.addAll([...entries, SHELL_URL]))
	);
});

self.addEventListener('activate', (event) => {
	event.waitUntil(
		(async () => {
			const cache = await caches.open(CACHE);
			const keep = new Set([...entries, SHELL_URL]);
			const stale = (await cache.keys()).filter((request) => !keep.has(new URL(request.url).pathname));
			await Promise.all(stale.map((request) => cache.delete(request)));
			const names = await caches.keys();
			await Promise.all(
				names.filter((name) => name !== CACHE).map((name) => caches.delete(name))
			);
			await self.clients.claim();
		})()
	);
});

self.addEventListener('message', (event) => {
	if ((event.data as { type?: string } | null)?.type === 'SKIP_WAITING') {
		void self.skipWaiting();
	}
});

self.addEventListener('fetch', (event) => {
	const request = event.request;
	if (request.method !== 'GET') return;
	const url = new URL(request.url);
	if (url.origin !== self.location.origin) return;
	if (url.pathname.startsWith('/api/')) return;

	if (request.mode === 'navigate') {
		event.respondWith(
			fetch(request).catch(async () => {
				const cache = await caches.open(CACHE);
				return (await cache.match(SHELL_URL)) ?? Response.error();
			})
		);
		return;
	}

	event.respondWith(
		(async () => {
			const cache = await caches.open(CACHE);
			return (await cache.match(request)) ?? fetch(request);
		})()
	);
});
