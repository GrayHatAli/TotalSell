import { apiRequest } from './client';

export interface FiscalYear {
	id: number;
	title: string;
	start_date: string;
	end_date: string;
	lock_date: string | null;
	locked_by: number | null;
}

export async function listFiscalYears(): Promise<FiscalYear[]> {
	const body = await apiRequest<any>('/accounting/fiscal-years');
	return (body?.data || []) as FiscalYear[];
}

export async function createFiscalYear(payload: {
	title: string;
	start_date?: string;
	end_date?: string;
}): Promise<FiscalYear> {
	const body = await apiRequest<any>('/accounting/fiscal-years', {
		method: 'POST',
		body: JSON.stringify(payload)
	});
	if (!body?.data) throw new Error('Failed to create fiscal year');
	return body.data as FiscalYear;
}

export async function closeFiscalYear(id: number): Promise<FiscalYear> {
	const body = await apiRequest<any>(`/accounting/fiscal-years/${id}/close`, { method: 'POST' });
	if (!body?.data) throw new Error('Failed to close fiscal year');
	return body.data as FiscalYear;
}
