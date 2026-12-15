import { describe, expect, it, vi } from 'vitest';
import {
	getCashFlowReport,
	getCustomerHistoryReport,
	getInventoryReport,
	getSalesByCategoryReport,
	getStockMovementsReport,
	getTaxSummaryReport
} from './reports';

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

describe('getCustomerHistoryReport', () => {
	it('sends the customer and the Gregorian days', async () => {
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
						customer: { id: 7, name: 'Buyer' },
						invoice_count: 1,
						total: 200,
						returned: 100,
						net: 100,
						invoices: [{ invoice_id: 1, number: 'SINV-0001', date: '2026-03-21T00:00:00', total: 200, returned: 100, net: 100 }]
					}
				});
			})
		);

		const report = await getCustomerHistoryReport(7, '2026-03-21', '2026-04-21');

		expect(urls[0]).toContain(
			'/reports/customer-history?customer_id=7&from_date=2026-03-21&to_date=2026-04-21'
		);
		expect(report.customer.name).toBe('Buyer');
		expect(report.invoices[0].net).toBe(100);
	});

	it('fails when the API sends no data', async () => {
		vi.stubGlobal('fetch', vi.fn(async () => respond({ success: false, data: null })));

		await expect(getCustomerHistoryReport(7, '2026-03-21', '2026-04-21')).rejects.toThrow(
			'Failed to fetch customer purchase history'
		);
	});
});

describe('getStockMovementsReport', () => {
	it('asks for the window and optional product', async () => {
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
						movement_count: 1,
						in_quantity: 5,
						out_quantity: 2,
						net_quantity: 3,
						movements: [{ id: 1, product_id: 3, product_name: 'P1', movement_type: 'IN', quantity: 5, unit_cost: 50, value: 250, reference_type: 'PURCHASE_INVOICE', reference_id: 1, note: null, created_at: '2026-03-21T08:00:00' }]
					}
				});
			})
		);

		const report = await getStockMovementsReport('2026-03-21', '2026-04-21', 3);

		expect(urls[0]).toContain('/reports/stock-movements?from_date=2026-03-21&to_date=2026-04-21&product_id=3');
		expect(report.movements[0].product_name).toBe('P1');
	});

	it('fails when the API sends no data', async () => {
		vi.stubGlobal('fetch', vi.fn(async () => respond({ success: false, data: null })));

		await expect(getStockMovementsReport('2026-03-21', '2026-04-21')).rejects.toThrow(
			'Failed to fetch stock movements'
		);
	});
});

describe('report pagination', () => {
	it('passes page and page_size to the report endpoint', async () => {
		const urls: string[] = [];
		vi.stubGlobal(
			'fetch',
			vi.fn(async (url: string) => {
				urls.push(String(url));
				return respond({ success: true, data: { from_date: '2026-03-21', to_date: '2026-04-21', items: [], low_stock_count: 0, total_stock_value: 0 } });
			})
		);

		await getInventoryReport({ page: 2, page_size: 10 });

		expect(urls[0]).toContain('/reports/inventory?page=2&page_size=10');
	});
});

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
