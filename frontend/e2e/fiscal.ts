import { API_BASE, EMAIL, PASSWORD } from './auth';

export async function adminToken(): Promise<string> {
	const response = await fetch(`${API_BASE}/auth/login`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({ email: EMAIL, password: PASSWORD })
	});
	return (await response.json()).data.access_token;
}

export async function api(token: string, path: string, init: RequestInit = {}): Promise<any> {
	const response = await fetch(`${API_BASE}${path}`, {
		...init,
		headers: {
			'Content-Type': 'application/json',
			Authorization: `Bearer ${token}`,
			...(init.headers || {})
		}
	});
	const body = await response.json();
	if (!response.ok) throw new Error(`${path} -> ${response.status}: ${JSON.stringify(body)}`);
	return body;
}

export function addDaysIso(iso: string, days: number): string {
	const date = new Date(`${iso}T00:00:00Z`);
	date.setUTCDate(date.getUTCDate() + days);
	return date.toISOString().slice(0, 10);
}

export function formatDateEn(iso: string): string {
	return new Intl.DateTimeFormat('en-GB', {
		year: 'numeric',
		month: '2-digit',
		day: '2-digit',
		timeZone: 'UTC'
	}).format(new Date(`${iso}T00:00:00Z`));
}
