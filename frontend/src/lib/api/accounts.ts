import { apiRequest } from '$lib/api/client';

export interface Account {
	id: number;
	code: string;
	name: string;
	account_type: string;
	parent_id?: number;
	is_active: boolean;
}

export async function listAccounts(): Promise<Account[]> {
	const body = await apiRequest<any>('/accounts');
	return (body?.data || []) as Account[];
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
