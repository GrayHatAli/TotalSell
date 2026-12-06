import { t } from '$lib/i18n';
import { apiRequest } from './client';

export interface InvoiceReturn {
	id: number;
	number: string;
	date: string;
	reason?: string | null;
	total: number;
	items: { id: number; product_id?: number | null; quantity: number; line_total: number }[];
}

export interface InvoiceReturnCreate {
	reason?: string;
	items: { product_id: number; quantity: number }[];
}

function endpoint(kind: 'sale' | 'purchase', invoiceId: number): string {
	return kind === 'sale'
		? `/sale-invoices/${invoiceId}/returns`
		: `/purchase-invoices/${invoiceId}/returns`;
}

export async function listInvoiceReturns(
	kind: 'sale' | 'purchase',
	invoiceId: number
): Promise<InvoiceReturn[]> {
	const body = await apiRequest<any>(endpoint(kind, invoiceId));
	return (body?.data || []) as InvoiceReturn[];
}

export async function createInvoiceReturn(
	kind: 'sale' | 'purchase',
	invoiceId: number,
	payload: InvoiceReturnCreate
): Promise<InvoiceReturn> {
	const body = await apiRequest<any>(endpoint(kind, invoiceId), {
		method: 'POST',
		body: JSON.stringify(payload)
	});
	if (!body?.data) throw new Error(t('invoice.returnFailed'));
	return body.data as InvoiceReturn;
}
