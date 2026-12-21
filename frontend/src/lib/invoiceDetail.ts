import { t } from './i18n';
import { getSaleInvoice, type SaleInvoice } from './api/saleInvoices';
import { getPurchaseInvoice, type PurchaseInvoice } from './api/purchaseInvoices';
import { listPayments, type Payment } from './api/payments';
import { listInventoryMovements, type InventoryMovement } from './api/inventory';
import { listJournalEntries } from './api/journalEntries';
import { listProducts } from './api/products';
import { listCustomers } from './api/customers';
import { listSuppliers } from './api/suppliers';

export type InvoiceKind = 'sale' | 'purchase';

export interface InvoiceHeader {
	id: number;
	number: string;
	date: string;
	reference_number?: string | null;
	payment_method?: string | null;
	payment_status: string;
	notes?: string | null;
	subtotal: number;
	discount_amount: number;
	tax_amount: number;
	shipping: number;
	total: number;
	journal_entry_id?: number | null;
}

export interface InvoiceLine {
	product_id?: number;
	name: string;
	quantity: number;
	rate: number;
	discount_pct: number;
	tax_pct: number;
	line_total: number;
	lots: { batch_number: string | null; expiry_date: string | null }[];
}

export interface InvoiceMovement extends InventoryMovement {
	product_name: string;
}

export interface JournalReference {
	account_code: string;
	account_name: string;
	debit: number;
	credit: number;
}

export interface InvoiceDetail {
	kind: InvoiceKind;
	invoice: InvoiceHeader;
	party: string;
	items: InvoiceLine[];
	payments: Payment[];
	movements: InvoiceMovement[];
	journal: JournalReference[];
}

// List endpoints keep their page-size cap, so a very large catalog can leave a
// line showing its product id instead of its name.
const REFERENCE_PAGE_SIZE = 100;

export async function loadInvoiceDetail(kind: InvoiceKind, id: number): Promise<InvoiceDetail> {
	const sale = kind === 'sale';
	const referenceType = sale ? 'SALE' : 'PURCHASE';
	const parties = sale
		? listCustomers({ page_size: REFERENCE_PAGE_SIZE })
		: listSuppliers({ page_size: REFERENCE_PAGE_SIZE });

	const [invoice, payments, movements, journal, products, partyList] = await Promise.all([
		sale ? getSaleInvoice(id) : getPurchaseInvoice(id),
		listPayments({ reference_type: referenceType, reference_id: id, page_size: REFERENCE_PAGE_SIZE }),
		listInventoryMovements({
			reference_type: `${referenceType}_INVOICE`,
			reference_id: id,
			page_size: REFERENCE_PAGE_SIZE
		}),
		listJournalEntries({ reference_type: `${referenceType}_INVOICE`, reference_id: id }),
		listProducts({ page_size: REFERENCE_PAGE_SIZE }),
		parties
	]);

	const raw = invoice as any;
	const productNames = new Map<number, string>(products.items.map((p) => [p.id, p.name]));
	const partyId = sale ? (invoice as SaleInvoice).customer_id : (invoice as PurchaseInvoice).supplier_id;
	const partyItems: { id: number; name: string }[] = partyList.items;

	return {
		kind,
		invoice: {
			id: raw.id,
			number: raw.number,
			date: raw.date,
			reference_number: raw.reference_number,
			payment_method: raw.payment_method,
			payment_status: raw.payment_status,
			notes: raw.notes,
			subtotal: Number(raw.subtotal),
			discount_amount: Number(raw.discount_amount),
			tax_amount: Number(raw.tax_amount),
			shipping: Number(raw.shipping ?? 0),
			total: Number(raw.total),
			journal_entry_id: raw.journal_entry_id
		},
		party: partyItems.find((p) => p.id === partyId)?.name || '—',
		items: (raw.items as any[]).map((item) => ({
			product_id: item.product_id,
			name: productNames.get(item.product_id) || (item.product_id ? `#${item.product_id}` : '—'),
			quantity: Number(item.quantity),
			rate: Number(item.unit_price ?? item.unit_cost),
			discount_pct: Number(item.discount_pct),
			tax_pct: Number(item.tax_pct),
			line_total: Number(item.line_total),
			lots: sale
				? (item.lots ?? [])
				: item.batch_number || item.expiry_date
					? [{ batch_number: item.batch_number ?? null, expiry_date: item.expiry_date ?? null }]
					: []
		})),
		payments: payments.items,
		movements: movements.items.map((movement) => ({
			...movement,
			product_name: productNames.get(movement.product_id) || `#${movement.product_id}`
		})),
		journal: journal.items.map((line: any) => ({
			account_code: line.account_code,
			account_name: line.account_name,
			debit: Number(line.debit),
			credit: Number(line.credit)
		}))
	};
}

// The API reports a missing invoice in English; translate that one case.
export function detailErrorMessage(error: unknown): string {
	const message = error instanceof Error ? error.message : String(error);
	if (/not found/i.test(message)) return t('invoice.notFound');
	return message || t('common.loadFailed');
}
