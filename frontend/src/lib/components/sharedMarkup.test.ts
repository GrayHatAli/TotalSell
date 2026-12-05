import { describe, expect, it } from 'vitest';

// Load Svelte sources as text, like the i18n catalog guard, so a re-inlined
// copy of the shared markup fails the suite.
const sources = import.meta.glob('../../**/*.svelte', {
	query: '?raw',
	import: 'default',
	eager: true
}) as Record<string, string>;

const pages = Object.entries(sources).filter(([path]) => path.includes('/routes/'));

describe('shared page markup', () => {
	it('renders table loading, empty and error states through the shared components', () => {
		const inline = [
			{ marker: 'skeleton h-5 w-full', what: 'table skeleton' },
			{ marker: 'class="empty-state"', what: 'empty state' },
			{ marker: 'text-error-700 dark:text-error-300 rounded', what: 'error banner' }
		];
		const offenders: string[] = [];
		for (const [path, source] of pages) {
			for (const { marker, what } of inline) {
				if (source.includes(marker)) offenders.push(`${path}: inline ${what}`);
			}
		}
		expect(offenders).toEqual([]);
	});

	it('uses the shared table states on every paged master-data page', () => {
		const expected = ['customers', 'suppliers', 'categories', 'tags', 'products'];
		for (const name of expected) {
			const entry = pages.find(([path]) => path.endsWith(`/routes/${name}/+page.svelte`));
			expect(entry, name).toBeDefined();
			expect(entry![1], `${name} skeleton`).toContain('<TableSkeleton');
			expect(entry![1], `${name} empty row`).toContain('<TableEmptyRow');
		}
	});
});
