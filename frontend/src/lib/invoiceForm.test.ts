import { describe, expect, it, vi } from 'vitest';
import {
	createSubmitLock,
	headerError,
	insufficientStock,
	purchaseInvoicePayload,
	purchaseLineErrors,
	saleInvoicePayload,
	saleLineErrors
} from './invoiceForm';

const saleLine = { product_id: 1, quantity: 2, unit_price: 100, discount_pct: 0, tax_pct: 9 };
const purchaseLine = { product_id: 1, quantity: 2, unit_cost: 60, discount_pct: 0, tax_pct: 9 };

describe('invoice form validation', () => {
	it('accepts a complete line', () => {
		expect(saleLineErrors([saleLine])).toEqual([null]);
		expect(purchaseLineErrors([purchaseLine])).toEqual([null]);
	});

	it('requires a product and a positive quantity', () => {
		expect(saleLineErrors([{ ...saleLine, product_id: undefined }])).toEqual(['invoice.productRequired']);
		expect(saleLineErrors([{ ...saleLine, product_id: 0 }])).toEqual(['invoice.productRequired']);
		expect(saleLineErrors([{ ...saleLine, quantity: 0 }])).toEqual(['invoice.qtyInvalid']);
		expect(saleLineErrors([{ ...saleLine, quantity: -2 }])).toEqual(['invoice.qtyInvalid']);
	});

	it('rejects a negative price and out-of-range percentages', () => {
		expect(saleLineErrors([{ ...saleLine, unit_price: -1 }])).toEqual(['invoice.priceInvalid']);
		expect(purchaseLineErrors([{ ...purchaseLine, unit_cost: -1 }])).toEqual(['invoice.priceInvalid']);
		expect(saleLineErrors([{ ...saleLine, discount_pct: 101 }])).toEqual(['invoice.percentInvalid']);
		expect(saleLineErrors([{ ...saleLine, tax_pct: -1 }])).toEqual(['invoice.percentInvalid']);
	});

	it('reports every bad line by index', () => {
		expect(saleLineErrors([saleLine, { ...saleLine, quantity: 0 }])).toEqual([null, 'invoice.qtyInvalid']);
	});

	it('requires a supplier for purchases but not a customer for sales', () => {
		expect(headerError('purchase', null)).toBe('purchases.supplierRequired');
		expect(headerError('purchase', 4)).toBeNull();
		expect(headerError('sale', null)).toBeNull();
	});
});

describe('stock feedback', () => {
	it('flags only lines that ask for more than is on hand', () => {
		const items = [
			{ product_id: 1, quantity: 3 },
			{ product_id: 2, quantity: 2 },
			{ product_id: 3, quantity: 5 }
		];
		expect(insufficientStock(items, { 1: 2, 2: 2 })).toEqual([0]);
	});

	it('does not block products without a stock figure or lines without a product', () => {
		expect(insufficientStock([{ product_id: undefined, quantity: 9 }], {})).toEqual([]);
		expect(insufficientStock([{ product_id: 7, quantity: 9 }], { 8: 1 })).toEqual([]);
	});
});

describe('invoice payloads', () => {
	it('sends the sale form as numeric item values with an optional customer', () => {
		const payload = saleInvoicePayload({
			customer_id: null,
			date: '2026-12-05',
			reference_number: '',
			discount_pct: 0,
			tax_pct: 9,
			payment_method: 'cash',
			payment_status: 'paid',
			notes: '',
			items: [{ product_id: 11, quantity: '2' as any, unit_price: '500' as any, discount_pct: 0, tax_pct: 9 }]
		});

		expect(payload.customer_id).toBeUndefined();
		expect(payload.reference_number).toBeUndefined();
		expect(payload.notes).toBeUndefined();
		expect(payload.items[0]).toEqual({
			product_id: 11,
			quantity: 2,
			unit_price: 500,
			discount_pct: 0,
			tax_pct: 9
		});
	});

	it('sends the purchase form with its supplier, shipping and costs', () => {
		const payload = purchaseInvoicePayload({
			supplier_id: 4,
			date: '2026-12-05',
			reference_number: 'PO-1',
			discount_pct: 0,
			tax_pct: 9,
			shipping: '12.5' as any,
			payment_method: 'credit',
			payment_status: 'unpaid',
			notes: 'deliver early',
			items: [{ product_id: 11, quantity: '3' as any, unit_cost: '60' as any, discount_pct: 0, tax_pct: 9 }]
		});

		expect(payload).toMatchObject({
			supplier_id: 4,
			reference_number: 'PO-1',
			shipping: 12.5,
			notes: 'deliver early'
		});
		expect(payload.items[0]).toEqual({
			product_id: 11,
			quantity: 3,
			unit_cost: 60,
			discount_pct: 0,
			tax_pct: 9
		});
	});
});

describe('submit lock', () => {
	it('posts once when save is clicked twice while the first request is in flight', async () => {
		const lock = createSubmitLock();
		let release: () => void = () => {};
		const action = vi.fn(() => new Promise<void>((resolve) => (release = resolve)));

		const first = lock.run(action);
		const second = lock.run(action);

		expect(await second).toBe(false);
		expect(action).toHaveBeenCalledTimes(1);

		release();
		expect(await first).toBe(true);

		await lock.run(async () => {});
		expect(action).toHaveBeenCalledTimes(1);
	});

	it('releases the lock when the action fails', async () => {
		const lock = createSubmitLock();
		await expect(
			lock.run(async () => {
				throw new Error('insufficient stock');
			})
		).rejects.toThrow('insufficient stock');

		await expect(lock.run(async () => {})).resolves.toBe(true);
	});
});
