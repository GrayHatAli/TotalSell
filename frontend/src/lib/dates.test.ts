import process from 'node:process';
import { describe, expect, it } from 'vitest';
import { addDays, defaultFiscalYearEnd, formatDate, formatDateTime, formatDayInput, localDay, parseDayInput } from './dates';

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

describe('fiscal year dates', () => {
	it('defaults the end to 29 Esfand of the Jalali year', () => {
		expect(defaultFiscalYearEnd('2026-03-21')).toBe('2027-03-20');
	});

	it('moves to the next Jalali year when the start is 30 Esfand of a leap year', () => {
		expect(defaultFiscalYearEnd('2025-03-20')).toBe('2026-03-20');
	});

	it('adds days across month and year boundaries', () => {
		expect(addDays('2026-12-31', 1)).toBe('2027-01-01');
	});
});

describe('localDay', () => {
	it('formats the local calendar day, not the UTC day', () => {
		// 00:30 local time is still the previous day in UTC east of Greenwich.
		expect(localDay(new Date(2026, 2, 21, 0, 30))).toBe('2026-03-21');
	});
});

describe('day input calendar follows the app language', () => {
	it('shows and reads Gregorian days for English', () => {
		expect(formatDayInput('2026-03-21', 'en')).toBe('2026-03-21');
		expect(parseDayInput('2026-03-21', 'en')).toBe('2026-03-21');
	});

	it('rejects a Solar Hijri day typed into an English field', () => {
		expect(parseDayInput('1405/01/01', 'en')).toBeNull();
	});

	it('shows and reads Solar Hijri days for Persian, still returning Gregorian', () => {
		expect(formatDayInput('2026-03-21', 'fa')).toBe('1405/01/01');
		expect(parseDayInput('1405/01/01', 'fa')).toBe('2026-03-21');
	});
});
