import { beforeEach, describe, expect, it, vi } from 'vitest';
import { apiRequest, clearTokens, getAccessToken, getRefreshToken, setTokens } from './client';

const store = new Map<string, string>();

vi.stubGlobal('window', globalThis);
vi.stubGlobal('localStorage', {
	getItem: (key: string) => store.get(key) ?? null,
	setItem: (key: string, value: string) => void store.set(key, value),
	removeItem: (key: string) => void store.delete(key)
});

function json(body: unknown, status = 200) {
	return { ok: status < 400, status, json: async () => body } as unknown as Response;
}

function header(init: RequestInit | undefined, name: string): string {
	const headers = (init?.headers as Record<string, string> | undefined) ?? {};
	return headers[name] ?? '';
}

describe('apiRequest token refresh', () => {
	beforeEach(() => {
		store.clear();
		vi.restoreAllMocks();
	});

	it('refreshes once when parallel requests all see a 401', async () => {
		setTokens({ access_token: 'old-access', refresh_token: 'old-refresh', token_type: 'bearer' });

		let refreshCalls = 0;
		const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
			if (url.endsWith('/auth/refresh')) {
				refreshCalls += 1;
				return json({
					success: true,
					data: { access_token: 'new-access', refresh_token: 'new-refresh', token_type: 'bearer' }
				});
			}
			if (header(init, 'Authorization') === 'Bearer old-access') {
				return json({ success: false, data: null, error: { message: 'Token expired' } }, 401);
			}
			return json({ success: true, data: 'ok' });
		});
		vi.stubGlobal('fetch', fetchMock);

		const [first, second] = await Promise.all([apiRequest('/a'), apiRequest('/b')]);

		expect(refreshCalls).toBe(1);
		expect(first.success).toBe(true);
		expect(second.success).toBe(true);
		// The winner's tokens survive: the loser must not clear them.
		expect(getAccessToken()).toBe('new-access');
		expect(getRefreshToken()).toBe('new-refresh');
	});

	it('clears tokens and fails when the refresh is rejected', async () => {
		setTokens({ access_token: 'old-access', refresh_token: 'old-refresh', token_type: 'bearer' });

		let refreshCalls = 0;
		vi.stubGlobal(
			'fetch',
			vi.fn(async (url: string) => {
				if (url.endsWith('/auth/refresh')) {
					refreshCalls += 1;
					return json({ success: false, data: null, error: { message: 'Invalid refresh token' } }, 401);
				}
				return json({ success: false, data: null, error: { message: 'Token expired' } }, 401);
			})
		);

		await expect(apiRequest('/a')).rejects.toThrow('Token expired');
		expect(refreshCalls).toBe(1);
		expect(getAccessToken()).toBeNull();
		expect(getRefreshToken()).toBeNull();

		clearTokens();
	});
});
