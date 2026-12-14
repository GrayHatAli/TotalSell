import { apiRequest } from './client';

export interface FiscalYearLock {
	year: number;
	locked_by: number | null;
	locked_at: string | null;
}

export async function listFiscalYearLocks(): Promise<FiscalYearLock[]> {
	const body = await apiRequest<any>('/accounting/fiscal-years');
	return (body?.data || []) as FiscalYearLock[];
}

export async function lockFiscalYear(year: number): Promise<void> {
	await apiRequest(`/accounting/fiscal-years/${year}/lock`, { method: 'POST' });
}

export async function unlockFiscalYear(year: number): Promise<void> {
	await apiRequest(`/accounting/fiscal-years/${year}/lock`, { method: 'DELETE' });
}
