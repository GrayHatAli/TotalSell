// Display-only calendar: storage and every API stay Gregorian. Persian shops
// read dates in the Solar Hijri calendar, so format at the edge, never convert.
import { toGregorian, toJalali } from './jalali';

// Today's calendar day in the user's local time zone, not UTC.
export function localDay(date = new Date()): string {
	const year = date.getFullYear();
	const month = String(date.getMonth() + 1).padStart(2, '0');
	const day = String(date.getDate()).padStart(2, '0');
	return `${year}-${month}-${day}`;
}

// Text form of a day input; English keeps the plain Gregorian YYYY-MM-DD.
export function formatDayInput(iso: string | null | undefined, locale: string): string {
	if (!iso) return '';
	return locale === 'fa' ? toJalali(iso) : iso;
}

// Parses typed day text back to the Gregorian day the API expects.
export function parseDayInput(text: string, locale: string): string | null {
	const trimmed = text.trim();
	if (!trimmed) return null;
	if (locale === 'fa') return toGregorian(trimmed);
	return /^\d{4}-\d{2}-\d{2}$/.test(trimmed) ? trimmed : null;
}

// Fiscal years are stored as Gregorian years. Persian users see and type the
// Solar Hijri year for the same start year (1404 <-> 2025).
export function toDisplayYear(gregorianYear: number, locale: string): number {
	return locale === 'fa' ? gregorianYear - 621 : gregorianYear;
}

export function fromDisplayYear(displayYear: number, locale: string): number {
	return locale === 'fa' ? displayYear + 621 : displayYear;
}

export function formatDate(iso: string | null | undefined, locale: string): string {
	if (!iso) return '—';
	// A bare YYYY-MM-DD is a calendar day, not an instant; parse it as UTC
	// midnight so a negative time zone cannot shift it to the day before.
	const isDay = iso.length === 10;
	const date = new Date(isDay ? `${iso}T00:00:00Z` : iso);
	if (Number.isNaN(date.getTime())) return iso;
	return new Intl.DateTimeFormat(locale === 'fa' ? 'fa-IR-u-ca-persian' : 'en-GB', {
		year: 'numeric',
		month: '2-digit',
		day: '2-digit',
		timeZone: isDay ? 'UTC' : undefined
	}).format(date);
}

export function formatDateTime(iso: string | null | undefined, locale: string): string {
	if (!iso) return '—';
	const date = new Date(iso);
	if (Number.isNaN(date.getTime())) return iso;
	return new Intl.DateTimeFormat(locale === 'fa' ? 'fa-IR-u-ca-persian' : 'en-GB', {
		year: 'numeric',
		month: '2-digit',
		day: '2-digit',
		hour: '2-digit',
		minute: '2-digit'
	}).format(date);
}
