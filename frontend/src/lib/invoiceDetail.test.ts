import { beforeEach, describe, expect, it, vi } from 'vitest';
import { getSaleInvoice } from './api/saleInvoices';
import { getPurchaseInvoice } from './api/purchaseInvoices';
import { listPayments } from './api/payments';
import { listInventoryMovements } from './api/inventory';
import { listJournalEntries } from './api/journalEntries';
import { listProducts } from './api/products';
import { listCustomers } from './api/customers';
import { listSuppliers } from './api/suppliers';
import { detailErrorMessage, loadInvoiceDetail } from './invoiceDetail';
import { setLocale } from './i18n';

vi.mock('./api/saleInvoices', () => ({ getSaleInvoice: vi.fn() }));
vi.mock('./api/purchaseInvoices', () => ({ getPurchaseInvoice: vi.fn() }));
vi.mock('./api/payments', () => ({ listPayments: vi.fn() }));
vi.mock('./api/inventory', () => ({ listInventoryMovements: vi.fn() }));
vi.mock('./api/journalEntries', () => ({ listJournalEntries: vi.fn() }));
vi.mock('./api/products', () => ({ listProducts: vi.fn() }));
vi.mock('./api/customers', () => ({ listCustomers: vi.fn() }));
vi.mock('./api/suppliers', () => ({ listSuppliers: vi.fn() }));

const saleInvoice = {
	id: 7,
	number: 'S-7',
	date: '2026-12-01T00:00:00',
	customer_id: 3,
	reference_number: 'REF-1',
	subtotal: 1000,
	discount_amount: 0,
	tax_amount: 90,
	total: 1090,
	payment_method: 'credit',
	payment_status: 'partial',
	notes: 'Ring the bell',
	items: [
		{
			id: 1,
			product_id: 11,
			quantity: 2,
			unit_price: 500,
			discount_pct: 0,
			tax_pct: 9,
			line_total: 1000
		}
	]
};

const purchaseInvoice = {
	id: 9,
	number: 'P-9',
	date: '2026-12-02T00:00:00',
	supplier_id: 4,
	subtotal: 2000,
	discount_amount: 100,
	tax_amount: 171,
	shipping: 50,
	total: 2121,
	payment_method: 'cash',
	payment_status: 'paid',
	items: [
		{
			id: 2,
			product_id: 11,
			quantity: 4,
			unit_cost: 500,
			discount_pct: 0,
			tax_pct: 9,
			line_total: 2000
		}
	]
};

const page = <T>(items: T[]) => ({ items, total: items.length, page: 1, page_size: 20 });

beforeEach(() => {
	vi.clearAllMocks();
	vi.mocked(listProducts).mockResolvedValue(page([{ id: 11, name: 'Widget' }] as any));
	vi.mocked(listPayments).mockResolvedValue(
		page([{ id: 1, date: '2026-12-01', method: 'cash', amount: 500 }] as any)
	);
	vi.mocked(listInventoryMovements).mockResolvedValue(
		page([
			{
				id: 5,
				product_id: 11,
				movement_type: 'OUT',
				quantity: 2,
				unit_cost: 250,
				created_at: '2026-12-01'
			}
		] as any)
	);
	vi.mocked(listJournalEntries).mockResolvedValue(
		page([
			{
				entry_id: 3,
				account_code: '1130',
				account_name: 'Accounts Receivable',
				debit: 1090,
				credit: 0
			}
		] as any)
	);
	vi.mocked(listCustomers).mockResolvedValue(page([{ id: 3, name: 'Ada' }] as any));
	vi.mocked(listSuppliers).mockResolvedValue(page([{ id: 4, name: 'Acme' }] as any));
});

describe('invoice detail loader', () => {
	it('loads a sale invoice with the customer, product names and its own records', async () => {
		vi.mocked(getSaleInvoice).mockResolvedValue(saleInvoice as any);

		const detail = await loadInvoiceDetail('sale', 7);

		expect(vi.mocked(getSaleInvoice)).toHaveBeenCalledWith(7);
		expect(vi.mocked(listPayments)).toHaveBeenCalledWith({
			reference_type: 'SALE',
			reference_id: 7,
			page_size: 100
		});
		expect(vi.mocked(listInventoryMovements)).toHaveBeenCalledWith({
			reference_type: 'SALE_INVOICE',
			reference_id: 7,
			page_size: 100
		});
		expect(vi.mocked(listJournalEntries)).toHaveBeenCalledWith({
			reference_type: 'SALE_INVOICE',
			reference_id: 7
		});
		expect(vi.mocked(listSuppliers)).not.toHaveBeenCalled();

		expect(detail.party).toBe('Ada');
		expect(detail.invoice).toMatchObject({ number: 'S-7', shipping: 0, total: 1090 });
		expect(detail.items).toEqual([
			{
				product_id: 11,
				name: 'Widget',
				quantity: 2,
				rate: 500,
				discount_pct: 0,
				tax_pct: 9,
				line_total: 1000,
				lots: []
			}
		]);
		expect(detail.movements[0]).toMatchObject({ product_name: 'Widget', movement_type: 'OUT' });
		expect(detail.journal).toEqual([
			{ account_code: '1130', account_name: 'Accounts Receivable', debit: 1090, credit: 0 }
		]);
	});

	it('loads a purchase invoice from the supplier side and keeps its shipping', async () => {
		vi.mocked(getPurchaseInvoice).mockResolvedValue(purchaseInvoice as any);

		const detail = await loadInvoiceDetail('purchase', 9);

		expect(vi.mocked(getPurchaseInvoice)).toHaveBeenCalledWith(9);
		expect(vi.mocked(listPayments)).toHaveBeenCalledWith({
			reference_type: 'PURCHASE',
			reference_id: 9,
			page_size: 100
		});
		expect(vi.mocked(listInventoryMovements)).toHaveBeenCalledWith({
			reference_type: 'PURCHASE_INVOICE',
			reference_id: 9,
			page_size: 100
		});
		expect(vi.mocked(listCustomers)).not.toHaveBeenCalled();
		expect(detail.party).toBe('Acme');
		expect(detail.invoice.shipping).toBe(50);
		expect(detail.items[0].rate).toBe(500);
	});

	it('falls back to the product id and dash when reference names are missing', async () => {
		vi.mocked(getSaleInvoice).mockResolvedValue({
			...saleInvoice,
			customer_id: 99,
			items: [{ ...saleInvoice.items[0], product_id: 42 }]
		} as any);
		vi.mocked(listProducts).mockResolvedValue(page([]));

		const detail = await loadInvoiceDetail('sale', 7);

		expect(detail.party).toBe('—');
		expect(detail.items[0].name).toBe('#42');
	});

	it('translates a missing invoice and passes other errors through', async () => {
		setLocale('en');
		expect(detailErrorMessage(new Error('Sale invoice not found'))).toBe('Invoice not found');
		expect(detailErrorMessage(new Error('Network down'))).toBe('Network down');
		setLocale('fa');
		expect(detailErrorMessage(new Error('Purchase invoice not found'))).toBe('فاکتور یافت نشد');
		setLocale('en');

		vi.mocked(getSaleInvoice).mockRejectedValue(new Error('Sale invoice not found'));
		await expect(loadInvoiceDetail('sale', 404)).rejects.toThrow('Sale invoice not found');
	});
});
