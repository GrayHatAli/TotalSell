// Display-only calendar: storage and every API stay Gregorian. Persian shops
// read dates in the Solar Hijri calendar, so format at the edge, never convert.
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
