import { describe, expect, it } from 'vitest';
import { formatDate, formatDateTime } from './dates';

describe('formatDate', () => {
	it('shows a Gregorian day for English', () => {
		expect(formatDate('2026-03-21', 'en')).toBe('21/03/2026');
	});

	it('shows the Solar Hijri day for Persian', () => {
		const formatted = formatDate('2026-03-21', 'fa');
		expect(formatted).toContain('۱۴۰۵');
		expect(formatted).toMatch(/[۰-۹]/);
	});

	it('keeps the calendar day when the time zone is behind UTC', () => {
		const previousTz = process.env.TZ;
		process.env.TZ = 'America/New_York';
		try {
			expect(formatDate('2026-03-21', 'en')).toBe('21/03/2026');
		} finally {
			process.env.TZ = previousTz;
		}
	});

	it('passes through a missing value', () => {
		expect(formatDate(null, 'en')).toBe('—');
		expect(formatDate('not-a-date', 'en')).toBe('not-a-date');
	});

	it('formats a timestamp with a time in the display calendar', () => {
		expect(formatDateTime('2026-03-21T08:30:00Z', 'fa')).toContain('۱۴۰۵');
	});
});
