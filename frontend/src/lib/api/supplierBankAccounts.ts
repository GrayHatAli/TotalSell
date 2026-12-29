import { apiRequest } from '#lib/api/client';

export interface SupplierBankAccount {
	id: number;
	supplier_id: number;
	supplier_name?: string | null;
	name: string;
	bank_name?: string | null;
	account_number?: string | null;
	iban?: string | null;
	card_number?: string | null;
	notes?: string | null;
	active: boolean;
	created_at?: string;
	updated_at?: string;
}

export type SupplierBankAccountPayload = {
	name: string;
	bank_name?: string | null;
	account_number?: string | null;
	iban?: string | null;
	card_number?: string | null;
	notes?: string | null;
	active?: boolean;
};

export async function listSupplierBankAccounts(params: { supplier_id?: number } = {}): Promise<SupplierBankAccount[]> {
	const qs = params.supplier_id ? `?supplier_id=${params.supplier_id}` : '';
	const body = await apiRequest<SupplierBankAccount[]>(`/supplier-bank-accounts${qs}`);
	return body?.data ?? [];
}

export async function createSupplierBankAccount(
	data: SupplierBankAccountPayload & { supplier_id: number }
): Promise<SupplierBankAccount> {
	const body = await apiRequest<SupplierBankAccount>('/supplier-bank-accounts', {
		method: 'POST',
		body: JSON.stringify(data)
	});
	if (!body.success || !body.data) throw new Error(body.error?.message || 'Failed to create supplier bank account');
	return body.data;
}

export async function updateSupplierBankAccount(
	id: number,
	data: Partial<SupplierBankAccountPayload>
): Promise<SupplierBankAccount> {
	const body = await apiRequest<SupplierBankAccount>(`/supplier-bank-accounts/${id}`, {
		method: 'PATCH',
		body: JSON.stringify(data)
	});
	if (!body.success || !body.data) throw new Error(body.error?.message || 'Failed to update supplier bank account');
	return body.data;
}

export async function deleteSupplierBankAccount(id: number): Promise<void> {
	const body = await apiRequest(`/supplier-bank-accounts/${id}`, { method: 'DELETE' });
	if (!body.success) throw new Error(body.error?.message || 'Failed to delete supplier bank account');
}
