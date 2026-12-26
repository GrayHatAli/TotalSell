// Exposed to Vite through `envPrefix: ['VITE_', 'PUBLIC_']` in vite.config.ts.
// The value is inlined at build time, so changing it requires a rebuild/redeploy.
const configuredBase = import.meta.env.PUBLIC_API_BASE_URL as string | undefined;
// In production the browser calls the API on the same origin; on Vercel the
// `/api/(.*)` rewrite in vercel.json sends it to the backend service. In local
// dev the API runs on port 8000.
const defaultBase = import.meta.env.DEV ? 'http://localhost:8000/api/v1' : '/api/v1';
export const API_BASE = (configuredBase || defaultBase).replace(/\/+$/, '');

export interface ErrorInfo {
	code: string;
	message: string;
	details: Record<string, unknown> | null;
}

export interface ApiResponse<T = unknown> {
	success: boolean;
	data: T | null;
	meta: Record<string, unknown> | null;
	error: ErrorInfo | null;
}

export interface TokenPair {
	access_token: string;
	refresh_token: string;
	token_type: string;
}

function getAccessToken(): string | null {
	if (typeof window === 'undefined') return null;
	return localStorage.getItem('access_token');
}

function getRefreshToken(): string | null {
	if (typeof window === 'undefined') return null;
	return localStorage.getItem('refresh_token');
}

function setTokens(pair: TokenPair): void {
	localStorage.setItem('access_token', pair.access_token);
	localStorage.setItem('refresh_token', pair.refresh_token);
}

function clearTokens(): void {
	localStorage.removeItem('access_token');
	localStorage.removeItem('refresh_token');
}

// One shared refresh call. The backend revokes a refresh token on first use, so
// parallel 401s must not each POST it: the loser would 401 and clear the tokens
// the winner just saved, logging the user out mid-invoice.
let refreshInFlight: Promise<string | null> | null = null;

async function refreshAccessToken(): Promise<string | null> {
	refreshInFlight ??= performRefresh().finally(() => {
		refreshInFlight = null;
	});
	return refreshInFlight;
}

async function performRefresh(): Promise<string | null> {
	const refresh = getRefreshToken();
	if (!refresh) return null;

	try {
		const res = await fetch(`${API_BASE}/auth/refresh`, {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({ refresh_token: refresh })
		});
		if (!res.ok) {
			clearTokens();
			return null;
		}
		const body: ApiResponse<TokenPair> = await res.json();
		if (body.success && body.data) {
			setTokens(body.data);
			return body.data.access_token;
		}
		clearTokens();
		return null;
	} catch {
		clearTokens();
		return null;
	}
}

export interface ListResponse<T> {
	items: T[];
	total: number;
	page: number;
	page_size: number;
}

/**
 * Normalize a backend list response. Backend list endpoints return
 * `{ success, data: [...], meta: { page, page_size, total } }`.
 */
export function normalizeList<T>(body: ApiResponse<T[]>): ListResponse<T> {
	if (!body.success || !body.data) {
		throw new Error(body.error?.message || 'Request failed');
	}
	return {
		items: body.data,
		total: (body.meta?.total as number) ?? body.data.length,
		page: (body.meta?.page as number) ?? 1,
		page_size: (body.meta?.page_size as number) ?? body.data.length
	};
}

async function fetchWithAuth(endpoint: string, options: RequestInit = {}): Promise<Response> {
	const headers: Record<string, string> = {
		...((options.headers as Record<string, string>) || {})
	};
	const token = getAccessToken();
	if (token) {
		headers['Authorization'] = `Bearer ${token}`;
	}

	let res = await fetch(`${API_BASE}${endpoint}`, {
		...options,
		headers
	});

	// If 401, try refreshing the token and replay the request once.
	if (res.status === 401 && getRefreshToken()) {
		const newToken = await refreshAccessToken();
		if (newToken) {
			headers['Authorization'] = `Bearer ${newToken}`;
			res = await fetch(`${API_BASE}${endpoint}`, {
				...options,
				headers
			});
		}
	}

	return res;
}

export async function apiRequest<T>(
	endpoint: string,
	options: RequestInit = {}
): Promise<ApiResponse<T>> {
	const isFormData = typeof FormData !== 'undefined' && options.body instanceof FormData;
	const headers: Record<string, string> = {
		...((options.headers as Record<string, string>) || {})
	};

	// For FormData bodies the browser sets the multipart Content-Type + boundary;
	// forcing application/json would break file uploads.
	if (!isFormData && !headers['Content-Type']) {
		headers['Content-Type'] = 'application/json';
	}

	const res = await fetchWithAuth(endpoint, { ...options, headers });

	const body: ApiResponse<T> = await res.json();

	if (!res.ok && !body.success) {
		throw new Error(body.error?.message || `Request failed with status ${res.status}`);
	}

	if (!res.ok) {
		throw new Error(`Request failed with status ${res.status}`);
	}

	return body;
}

/**
 * Download a protected endpoint as a file.
 *
 * Plain `window.open`/anchor downloads cannot send the Authorization header,
 * so authenticated PDF/Excel endpoints must be fetched as a blob first.
 */
export async function apiDownload(endpoint: string, filename: string): Promise<void> {
	const res = await fetchWithAuth(endpoint);

	if (!res.ok) {
		let message = `Download failed with status ${res.status}`;
		try {
			const body: ApiResponse<unknown> = await res.json();
			if (body.error?.message) {
				message = body.error.message;
			}
		} catch {
			// Non-JSON error body (proxy page, empty response): keep the status message.
		}
		throw new Error(message);
	}

	const blob = await res.blob();
	const objectUrl = URL.createObjectURL(blob);
	const anchor = document.createElement('a');
	anchor.href = objectUrl;
	anchor.download = filename;
	document.body.appendChild(anchor);
	anchor.click();
	anchor.remove();
	// Revoke on the next tick so Firefox has time to start the download.
	setTimeout(() => URL.revokeObjectURL(objectUrl), 0);
}

export async function apiLogin(accessToken: string, refreshToken: string): Promise<void> {
	localStorage.setItem('access_token', accessToken);
	localStorage.setItem('refresh_token', refreshToken);
}

export function apiLogout(): void {
	clearTokens();
}

export function isAuthenticated(): boolean {
	return !!getAccessToken();
}

export { getAccessToken, getRefreshToken, setTokens, clearTokens, refreshAccessToken };
