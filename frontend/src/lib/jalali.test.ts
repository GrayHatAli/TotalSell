import { describe, expect, it } from 'vitest';
import { toGregorian, toJalali } from './jalali';

describe('toJalali', () => {
	it('maps the first day of the Solar Hijri year', () => {
		expect(toJalali('2026-03-21')).toBe('1405/01/01');
		expect(toJalali('2024-03-20')).toBe('1403/01/01');
	});

	it('maps the last day of the year', () => {
		expect(toJalali('2026-03-20')).toBe('1404/12/29');
	});

	it('returns nothing for a value it cannot read', () => {
		expect(toJalali('')).toBe('');
		expect(toJalali(null)).toBe('');
		expect(toJalali('21/03/2026')).toBe('');
	});
});

describe('toGregorian', () => {
	it('maps a Solar Hijri day back to the stored day', () => {
		expect(toGregorian('1405/01/01')).toBe('2026-03-21');
		expect(toGregorian('1403/12/30')).toBe('2025-03-20');
	});

	it('accepts dashes, single digits and Persian digits', () => {
		expect(toGregorian('1405-01-01')).toBe('2026-03-21');
		expect(toGregorian('1405/1/1')).toBe('2026-03-21');
		expect(toGregorian('۱۴۰۵/۰۱/۰۱')).toBe('2026-03-21');
	});

	it('rejects a day that the month does not have', () => {
		expect(toGregorian('1405/07/31')).toBeNull();
		expect(toGregorian('1405/13/01')).toBeNull();
		expect(toGregorian('by hand')).toBeNull();
		expect(toGregorian('')).toBeNull();
	});

	it('round-trips every day of one year', () => {
		const day = new Date(Date.UTC(2025, 2, 21));
		for (let i = 0; i < 365; i += 1) {
			const iso = day.toISOString().slice(0, 10);
			expect(toGregorian(toJalali(iso))).toBe(iso);
			day.setUTCDate(day.getUTCDate() + 1);
		}
	});
});
