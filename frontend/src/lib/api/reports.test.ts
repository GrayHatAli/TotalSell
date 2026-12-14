import { describe, expect, it, vi } from 'vitest';
import { getCashFlowReport } from './reports';

vi.stubGlobal('window', globalThis);
vi.stubGlobal('localStorage', {
	getItem: () => null,
	setItem: () => {},
	removeItem: () => {}
});

const report = {
	from_date: '2026-03-21',
	to_date: '2026-04-21',
	opening_balance: 0,
	inflows: 100,
	outflows: 40,
	net_change: 60,
	closing_balance: 60,
	accounts: [],
	by_source: []
};

function respond(body: unknown) {
	return { ok: true, status: 200, json: async () => body } as unknown as Response;
}

describe('getCashFlowReport', () => {
	it('asks the API for the Gregorian days behind the shown Jalali dates', async () => {
		const urls: string[] = [];
		vi.stubGlobal(
			'fetch',
			vi.fn(async (url: string) => {
				urls.push(String(url));
				return respond({ success: true, data: report });
			})
		);

		await getCashFlowReport('2026-03-21', '2026-04-21');

		expect(urls[0]).toContain('/reports/cash-flow?from_date=2026-03-21&to_date=2026-04-21');
	});

	it('returns the report body', async () => {
		vi.stubGlobal('fetch', vi.fn(async () => respond({ success: true, data: report })));

		await expect(getCashFlowReport('2026-03-21', '2026-04-21')).resolves.toMatchObject({
			inflows: 100,
			closing_balance: 60
		});
	});

	it('fails when the API sends no data', async () => {
		vi.stubGlobal('fetch', vi.fn(async () => respond({ success: false, data: null })));

		await expect(getCashFlowReport('2026-03-21', '2026-04-21')).rejects.toThrow(
			'Failed to fetch cash flow report'
		);
	});
});
