import { describe, expect, it } from 'vitest';
import en from './en.json';
import fa from './fa.json';
import { setLocale, t } from './index';

const placeholders = (value: string): string[] =>
	[...value.matchAll(/\{(\w+)\}/g)].map((match) => match[1]).sort();

// Every .svelte/.ts source under src/, loaded as text by Vite so the test can
// scan for t('literal.key') calls. The i18n module itself is skipped: it defines
// t() and has no call sites of its own.
const sources = import.meta.glob('../../**/*.{svelte,ts}', {
	query: '?raw',
	import: 'default',
	eager: true
}) as Record<string, string>;

const keysInUse = (): { path: string; key: string }[] => {
	const uses: { path: string; key: string }[] = [];
	for (const [path, source] of Object.entries(sources)) {
		if (path.includes('/i18n/')) continue;
		for (const match of source.matchAll(/\bt\(\s*'([^']+)'/g)) {
			uses.push({ path, key: match[1] });
		}
	}
	return uses;
};

describe('i18n catalog', () => {
	it('keeps English and Persian key-for-key aligned', () => {
		expect(Object.keys(fa).sort()).toEqual(Object.keys(en).sort());
	});

	it('has a non-empty translation for every key in both locales', () => {
		for (const [key, value] of Object.entries(en)) {
			expect(value.trim(), `en.${key}`).not.toBe('');
		}
		for (const [key, value] of Object.entries(fa)) {
			expect(value.trim(), `fa.${key}`).not.toBe('');
		}
	});

	it('uses the same placeholders in both translations', () => {
		for (const [key, value] of Object.entries(en)) {
			expect(placeholders(fa[key as keyof typeof fa] ?? ''), key).toEqual(placeholders(value));
		}
	});

	it('gives every Persian value real Persian text, except acronym-only labels', () => {
		// Only labels whose Persian form is the acronym itself may stay ASCII.
		const acronymOnly = new Set(['invoice.pdf']);
		for (const [key, value] of Object.entries(fa)) {
			if (acronymOnly.has(key)) continue;
			expect(/[\u0600-\u06FF]/.test(value), `fa.${key} = ${value}`).toBe(true);
		}
	});

	it('only references keys that exist in the catalogs', () => {
		const uses = keysInUse();
		expect(uses.length).toBeGreaterThan(0);
		const missing = uses.filter(({ key }) => !(key in en)).map(({ path, key }) => `${path}: ${key}`);
		expect(missing).toEqual([]);
	});

	it('looks up the active locale and falls back to the key', () => {
		setLocale('fa');
		expect(t('payments.amount')).toBe('مبلغ');
		setLocale('en');
		expect(t('payments.amount')).toBe('Amount');
		expect(t('payments.missingKey')).toBe('payments.missingKey');
	});
});
