import { describe, expect, it, vi } from 'vitest';
import { getCashFlowReport, getSalesByCategoryReport, getTaxSummaryReport } from './reports';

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

describe('getSalesByCategoryReport', () => {
	it('asks for the Gregorian days and returns the category rows', async () => {
		const urls: string[] = [];
		vi.stubGlobal(
			'fetch',
			vi.fn(async (url: string) => {
				urls.push(String(url));
				return respond({
					success: true,
					data: {
						from_date: '2026-03-21',
						to_date: '2026-04-21',
						total_revenue: 150,
						by_category: [{ category_id: 1, name: 'CatA', total: 100, quantity: 1 }]
					}
				});
			})
		);

		const report = await getSalesByCategoryReport('2026-03-21', '2026-04-21');

		expect(urls[0]).toContain('/reports/sales-by-category?from_date=2026-03-21&to_date=2026-04-21');
		expect(report.total_revenue).toBe(150);
		expect(report.by_category[0].name).toBe('CatA');
	});

	it('fails when the API sends no data', async () => {
		vi.stubGlobal('fetch', vi.fn(async () => respond({ success: false, data: null })));

		await expect(getSalesByCategoryReport('2026-03-21', '2026-04-21')).rejects.toThrow(
			'Failed to fetch sales by category report'
		);
	});
});

describe('getTaxSummaryReport', () => {
	it('asks for the Gregorian days and returns the totals', async () => {
		const urls: string[] = [];
		vi.stubGlobal(
			'fetch',
			vi.fn(async (url: string) => {
				urls.push(String(url));
				return respond({
					success: true,
					data: { from_date: '2026-03-21', to_date: '2026-04-21', tax_collected: 18, tax_paid: 45, net_payable: -27, accounts: [] }
				});
			})
		);

		const report = await getTaxSummaryReport('2026-03-21', '2026-04-21');

		expect(urls[0]).toContain('/reports/tax-summary?from_date=2026-03-21&to_date=2026-04-21');
		expect(report).toMatchObject({ tax_collected: 18, tax_paid: 45, net_payable: -27 });
	});

	it('fails when the API sends no data', async () => {
		vi.stubGlobal('fetch', vi.fn(async () => respond({ success: false, data: null })));

		await expect(getTaxSummaryReport('2026-03-21', '2026-04-21')).rejects.toThrow(
			'Failed to fetch tax summary report'
		);
	});
});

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
