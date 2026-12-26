import { apiDownload, apiRequest } from './client';

export interface TrialBalanceRow {
	account_id: number;
	code: string;
	name: string;
	debit: number;
	credit: number;
	balance: number;
}

export interface ProfitLossResult {
	total_revenue: number;
	total_expenses: number;
	net_profit: number;
	from_date: string;
	to_date: string;
}

export interface BalanceSheetResult {
	total_assets: number;
	total_liabilities: number;
	total_equity: number;
	liabilities_plus_equity: number;
	is_balanced: boolean;
	as_of_date: string;
}

export interface SalesReport {
	total_revenue: number;
	invoice_count: number;
	from_date: string;
	to_date: string;
	by_customer: { customer_id: number; name: string; total: number; count: number }[];
	by_product: { product_id: number; name: string; total: number; quantity: number }[];
}

export interface PurchaseReport {
	total_purchases: number;
	invoice_count: number;
	from_date: string;
	to_date: string;
	by_supplier: { supplier_id: number; name: string; total: number; count: number }[];
}

export interface InventoryReport {
	items: {
		product_id: number;
		name: string;
		sku: string;
		category: string | null;
		stock: number;
		min_stock: number;
		cost_price: number;
		sale_price: number;
		stock_value: number;
		low_stock: boolean;
		lots: {
			id: number;
			source_type: string;
			source_id: number | null;
			batch_number: string | null;
			expiry_date: string | null;
			received_quantity: number;
			remaining_quantity: number;
			unit_cost: number;
		}[];
	}[];
	low_stock_count: number;
	total_stock_value: number;
}

export interface ExpiryReport {
	days: number;
	expired_count: number;
	expiring_count: number;
	items: {
		lot_id: number;
		name: string;
		sku: string;
		batch_number: string | null;
		expiry_date: string;
		remaining_quantity: number;
		days_left: number;
		expired: boolean;
	}[];
}

export interface AgingSide {
	total: number;
	buckets: {
		current: number;
		days_1_30: number;
		days_31_60: number;
		days_61_90: number;
		days_over_90: number;
	};
	parties: {
		party_id: number | null;
		name: string;
		total: number;
		current: number;
		days_1_30: number;
		days_31_60: number;
		days_61_90: number;
		days_over_90: number;
	}[];
}

export interface CashFlowReport {
	from_date: string;
	to_date: string;
	opening_balance: number;
	inflows: number;
	outflows: number;
	net_change: number;
	closing_balance: number;
	accounts: {
		account_id: number;
		code: string;
		name: string;
		opening: number;
		inflows: number;
		outflows: number;
		closing: number;
	}[];
	by_source: { reference_type: string; inflow: number; outflow: number }[];
}

export interface CustomerHistoryReport {
	from_date: string;
	to_date: string;
	customer: { id: number; name: string };
	invoice_count: number;
	total: number;
	returned: number;
	net: number;
	invoices: { invoice_id: number; number: string; date: string; total: number; returned: number; net: number }[];
}

export interface StockMovementsReport {
	from_date: string;
	to_date: string;
	movement_count: number;
	in_quantity: number;
	out_quantity: number;
	net_quantity: number;
	movements: {
		id: number;
		product_id: number;
		product_name: string;
		movement_type: string;
		quantity: number;
		unit_cost: number;
		value: number;
		reference_type: string | null;
		reference_id: number | null;
		note: string | null;
		created_at: string | null;
	}[];
}

export interface PriceHistoryEvent {
	id: number;
	date: string | null;
	price: number;
	source_type: string;
	source_id: number | null;
}

export interface ProductPriceHistoryReport {
	from_date: string | null;
	to_date: string | null;
	product: {
		id: number;
		name: string;
		sku: string | null;
		unit: string | null;
		cost_price: number;
		sale_price: number;
	};
	purchase_history: PriceHistoryEvent[];
	sale_history: PriceHistoryEvent[];
}

export interface StockHistoryPoint {
	id: number;
	date: string | null;
	movement_type: string;
	quantity_change: number;
	quantity: number;
	balance: number;
	unit_cost: number;
	reference_type: string | null;
	reference_id: number | null;
	note: string | null;
}

export interface ProductStockHistoryReport {
	from_date: string | null;
	to_date: string | null;
	product: { id: number; name: string; sku: string | null; unit: string | null };
	opening_quantity: number;
	closing_quantity: number;
	net_change: number;
	movement_count: number;
	points: StockHistoryPoint[];
}

export interface SalesByCategoryReport {
	from_date: string;
	to_date: string;
	total_revenue: number;
	by_category: { category_id: number; name: string; total: number; quantity: number }[];
}

export interface TaxSummaryReport {
	from_date: string;
	to_date: string;
	tax_collected: number;
	tax_paid: number;
	net_payable: number;
	accounts: { code: string; name: string; debit: number; credit: number }[];
}

export interface AgingReport {
	as_of: string;
	receivable: AgingSide;
	payable: AgingSide;
}

export async function getTrialBalance(date?: string): Promise<TrialBalanceRow[]> {
	const qs = date ? `?date=${encodeURIComponent(date)}` : '';
	const body = await apiRequest<any>(`/accounting/trial-balance${qs}`);
	return (body?.data || []) as TrialBalanceRow[];
}

export async function getProfitLoss(fromDate: string, toDate: string): Promise<ProfitLossResult> {
	const qs = `?from_date=${encodeURIComponent(fromDate)}&to_date=${encodeURIComponent(toDate)}`;
	const body = await apiRequest<any>(`/accounting/profit-loss${qs}`);
	if (!body?.data) throw new Error('Failed to fetch profit/loss');
	return body.data;
}

export async function getBalanceSheet(date?: string): Promise<BalanceSheetResult> {
	const qs = date ? `?date=${encodeURIComponent(date)}` : '';
	const body = await apiRequest<any>(`/accounting/balance-sheet${qs}`);
	if (!body?.data) throw new Error('Failed to fetch balance sheet');
	return body.data;
}

export interface ReportPage {
	page?: number;
	page_size?: number;
}

function withPage(qs: string, page?: ReportPage): string {
	if (!page) return qs;
	const extra = new URLSearchParams();
	if (page.page !== undefined) extra.set('page', String(page.page));
	if (page.page_size !== undefined) extra.set('page_size', String(page.page_size));
	const suffix = extra.toString();
	return suffix ? `${qs}${qs ? '&' : '?'}${suffix}` : qs;
}

export async function getSalesReport(fromDate: string, toDate: string, page?: ReportPage): Promise<SalesReport> {
	const qs = `?from_date=${encodeURIComponent(fromDate)}&to_date=${encodeURIComponent(toDate)}`;
	const body = await apiRequest<any>(`/reports/sales${withPage(qs, page)}`);
	if (!body?.data) throw new Error('Failed to fetch sales report');
	return body.data;
}

export async function getPurchaseReport(fromDate: string, toDate: string, page?: ReportPage): Promise<PurchaseReport> {
	const qs = `?from_date=${encodeURIComponent(fromDate)}&to_date=${encodeURIComponent(toDate)}`;
	const body = await apiRequest<any>(`/reports/purchases${withPage(qs, page)}`);
	if (!body?.data) throw new Error('Failed to fetch purchases report');
	return body.data;
}

export async function getAgingReport(asOf: string, page?: ReportPage): Promise<AgingReport> {
	const qs = `?as_of=${encodeURIComponent(asOf)}`;
	const body = await apiRequest<any>(`/reports/aging${withPage(qs, page)}`);
	if (!body?.data) throw new Error('Failed to fetch aging report');
	return body.data;
}

export async function getCashFlowReport(fromDate: string, toDate: string, page?: ReportPage): Promise<CashFlowReport> {
	const qs = `?from_date=${encodeURIComponent(fromDate)}&to_date=${encodeURIComponent(toDate)}`;
	const body = await apiRequest<any>(`/reports/cash-flow${withPage(qs, page)}`);
	if (!body?.data) throw new Error('Failed to fetch cash flow report');
	return body.data;
}

export async function getCustomerHistoryReport(
	customerId: number,
	fromDate: string,
	toDate: string,
	page?: ReportPage
): Promise<CustomerHistoryReport> {
	const qs = `?customer_id=${customerId}&from_date=${encodeURIComponent(fromDate)}&to_date=${encodeURIComponent(toDate)}`;
	const body = await apiRequest<any>(`/reports/customer-history${withPage(qs, page)}`);
	if (!body?.data) throw new Error('Failed to fetch customer purchase history');
	return body.data;
}

export async function getStockMovementsReport(
	fromDate: string,
	toDate: string,
	productId?: number,
	page?: ReportPage
): Promise<StockMovementsReport> {
	let qs = `?from_date=${encodeURIComponent(fromDate)}&to_date=${encodeURIComponent(toDate)}`;
	if (productId) qs += `&product_id=${productId}`;
	const body = await apiRequest<any>(`/reports/stock-movements${withPage(qs, page)}`);
	if (!body?.data) throw new Error('Failed to fetch stock movements');
	return body.data;
}

function historyQuery(productId: number, fromDate?: string, toDate?: string): string {
	const parts = [`product_id=${productId}`];
	if (fromDate) parts.push(`from_date=${encodeURIComponent(fromDate)}`);
	if (toDate) parts.push(`to_date=${encodeURIComponent(toDate)}`);
	return `?${parts.join('&')}`;
}

export async function getProductPriceHistoryReport(
	productId: number,
	fromDate?: string,
	toDate?: string
): Promise<ProductPriceHistoryReport> {
	const body = await apiRequest<any>(`/reports/product-prices${historyQuery(productId, fromDate, toDate)}`);
	if (!body?.data) throw new Error('Failed to fetch product price history');
	return body.data;
}

export async function getProductStockHistoryReport(
	productId: number,
	fromDate?: string,
	toDate?: string
): Promise<ProductStockHistoryReport> {
	const body = await apiRequest<any>(
		`/reports/product-inventory-history${historyQuery(productId, fromDate, toDate)}`
	);
	if (!body?.data) throw new Error('Failed to fetch product inventory history');
	return body.data;
}

export async function getSalesByCategoryReport(fromDate: string, toDate: string, page?: ReportPage): Promise<SalesByCategoryReport> {
	const qs = `?from_date=${encodeURIComponent(fromDate)}&to_date=${encodeURIComponent(toDate)}`;
	const body = await apiRequest<any>(`/reports/sales-by-category${withPage(qs, page)}`);
	if (!body?.data) throw new Error('Failed to fetch sales by category report');
	return body.data;
}

export async function getTaxSummaryReport(fromDate: string, toDate: string, page?: ReportPage): Promise<TaxSummaryReport> {
	const qs = `?from_date=${encodeURIComponent(fromDate)}&to_date=${encodeURIComponent(toDate)}`;
	const body = await apiRequest<any>(`/reports/tax-summary${withPage(qs, page)}`);
	if (!body?.data) throw new Error('Failed to fetch tax summary report');
	return body.data;
}

export async function getInventoryReport(page?: ReportPage): Promise<InventoryReport> {
	const body = await apiRequest<any>(`/reports/inventory${withPage('', page)}`);
	if (!body?.data) throw new Error('Failed to fetch inventory report');
	return body.data;
}

export async function getExpiryReport(days = 30, page?: ReportPage): Promise<ExpiryReport> {
	const body = await apiRequest<any>(`/reports/expiry${withPage(`?days=${days}`, page)}`);
	if (!body?.data) throw new Error('Failed to fetch expiry report');
	return body.data;
}

export async function downloadPdf(endpoint: string, filename = 'document.pdf'): Promise<void> {
	await apiDownload(endpoint, filename);
}

export async function downloadExcel(endpoint: string, filename = 'report.xlsx'): Promise<void> {
	await apiDownload(endpoint, filename);
}

export async function downloadCsv(endpoint: string, filename = 'report.csv'): Promise<void> {
	await apiDownload(endpoint, filename);
}

export async function downloadInvoicePdf(
	invoiceId: number,
	type: 'sale' | 'purchase',
	filename?: string,
	locale: string = 'en'
): Promise<void> {
	await apiDownload(
		`/reports/invoices/${invoiceId}/pdf?type=${type}&locale=${encodeURIComponent(locale)}`,
		filename || `${type}-invoice-${invoiceId}.pdf`
	);
}
