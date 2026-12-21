import type { SaleInvoiceCreate } from './api/saleInvoices';
import type { PurchaseInvoiceCreate } from './api/purchaseInvoices';

export interface SaleLineValues {
	product_id?: number | null;
	quantity: number;
	unit_price: number;
	discount_pct: number;
	tax_pct: number;
}

export interface PurchaseLineValues {
	product_id?: number | null;
	quantity: number;
	unit_cost: number;
	discount_pct: number;
	tax_pct: number;
	batch_number?: string;
	expiry_date?: string;
}

interface LineRates {
	product_id?: number | null;
	quantity: number;
	rate: number;
	discount_pct: number;
	tax_pct: number;
}

// Returns the first i18n key describing what is wrong with a line, or null.
export function lineError(line: LineRates): string | null {
	if (!line.product_id) return 'invoice.productRequired';
	if (!(line.quantity >= 1)) return 'invoice.qtyInvalid';
	if (!(line.rate >= 0)) return 'invoice.priceInvalid';
	const percentInvalid =
		line.discount_pct < 0 || line.discount_pct > 100 || line.tax_pct < 0 || line.tax_pct > 100;
	return percentInvalid ? 'invoice.percentInvalid' : null;
}

export function saleLineErrors(items: SaleLineValues[]): (string | null)[] {
	return items.map((item) => lineError({ ...item, rate: item.unit_price }));
}

export function purchaseLineErrors(items: PurchaseLineValues[]): (string | null)[] {
	return items.map((item) => lineError({ ...item, rate: item.unit_cost }));
}

export function headerError(kind: 'sale' | 'purchase', partyId: number | null | undefined): string | null {
	return kind === 'purchase' && !partyId ? 'purchases.supplierRequired' : null;
}

// Indexes of lines that ask for more than the product has on hand. Products
// without a stock figure (services, or a stale report) are not blocked here;
// the backend still enforces stock on write.
export function insufficientStock(
	items: { product_id?: number | null; quantity: number }[],
	stock: Record<number, number>
): number[] {
	const result: number[] = [];
	items.forEach((item, index) => {
		const available = item.product_id ? stock[item.product_id] : undefined;
		if (available !== undefined && item.quantity > available) result.push(index);
	});
	return result;
}

export interface SaleFormState {
	customer_id: number | null;
	date: string;
	reference_number: string;
	discount_pct: number;
	tax_pct: number;
	payment_method: string;
	payment_status: string;
	notes: string;
	items: SaleLineValues[];
}

export interface PurchaseFormState {
	supplier_id: number | null;
	date: string;
	reference_number: string;
	discount_pct: number;
	tax_pct: number;
	shipping: number;
	payment_method: string;
	payment_status: string;
	notes: string;
	items: PurchaseLineValues[];
}

export function saleInvoicePayload(form: SaleFormState): SaleInvoiceCreate {
	return {
		customer_id: form.customer_id ? Number(form.customer_id) : undefined,
		date: form.date,
		reference_number: form.reference_number || undefined,
		discount_pct: Number(form.discount_pct),
		tax_pct: Number(form.tax_pct),
		payment_method: form.payment_method,
		payment_status: form.payment_status,
		notes: form.notes || undefined,
		items: form.items.map((item) => ({
			product_id: item.product_id ? Number(item.product_id) : undefined,
			quantity: Number(item.quantity),
			unit_price: Number(item.unit_price),
			discount_pct: Number(item.discount_pct),
			tax_pct: Number(item.tax_pct)
		}))
	};
}

export function purchaseInvoicePayload(form: PurchaseFormState): PurchaseInvoiceCreate {
	return {
		supplier_id: Number(form.supplier_id),
		date: form.date,
		reference_number: form.reference_number || undefined,
		discount_pct: Number(form.discount_pct),
		tax_pct: Number(form.tax_pct),
		shipping: Number(form.shipping),
		payment_method: form.payment_method,
		payment_status: form.payment_status,
		notes: form.notes || undefined,
		items: form.items.map((item) => ({
			product_id: item.product_id ? Number(item.product_id) : undefined,
			quantity: Number(item.quantity),
			unit_cost: Number(item.unit_cost),
			discount_pct: Number(item.discount_pct),
			tax_pct: Number(item.tax_pct),
			...(item.batch_number?.trim() ? { batch_number: item.batch_number.trim() } : {}),
			...(item.expiry_date ? { expiry_date: item.expiry_date } : {})
		}))
	};
}

// Runs one submit at a time: a double-click on Save cannot post the invoice twice.
export function createSubmitLock() {
	let busy = false;
	return {
		async run(action: () => Promise<void>): Promise<boolean> {
			if (busy) return false;
			busy = true;
			try {
				await action();
				return true;
			} finally {
				busy = false;
			}
		}
	};
}
