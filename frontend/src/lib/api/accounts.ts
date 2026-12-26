import { apiRequest, normalizeList, type ListResponse } from '$lib/api/client';

export interface Account {
	id: number;
	code: string;
	name: string;
	account_type: string;
	parent_id?: number;
	is_active: boolean;
}

export interface AccountParams {
	page?: number;
	page_size?: number;
}

export async function listAccounts(params: AccountParams = {}): Promise<ListResponse<Account>> {
	const query = new URLSearchParams();
	Object.entries(params).forEach(([k, v]) => { if (v !== undefined && v !== '') query.set(k, String(v)); });
	const qs = query.toString();
	return normalizeList<Account>(await apiRequest<Account[]>(`/accounts${qs ? `?${qs}` : ''}`));
}

export async function createAccount(payload: {
	code: string;
	name: string;
	account_type: string;
	parent_id?: number | null;
}): Promise<Account> {
	const body = await apiRequest<any>('/accounts', { method: 'POST', body: JSON.stringify(payload) });
	if (!body?.data) throw new Error('Failed to create account');
	return body.data as Account;
}

export async function updateAccount(
	id: number,
	payload: { name?: string; parent_id?: number; is_active?: boolean }
): Promise<Account> {
	const body = await apiRequest<any>(`/accounts/${id}`, {
		method: 'PATCH',
		body: JSON.stringify(payload)
	});
	if (!body?.data) throw new Error('Failed to update account');
	return body.data as Account;
}
