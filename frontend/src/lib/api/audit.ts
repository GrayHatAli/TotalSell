import { apiRequest } from './client';

export interface AuditLogRow {
	id: number;
	action: string;
	actor_user_id: number | null;
	actor_email: string | null;
	details: string | null;
	created_at: string | null;
}

export interface AuditLogFilters {
	search?: string;
	from_date?: string;
	to_date?: string;
	page?: number;
	page_size?: number;
}

export async function listAuditLogs(
	filters: AuditLogFilters = {}
): Promise<{ items: AuditLogRow[]; total: number }> {
	const qs = new URLSearchParams();
	Object.entries(filters).forEach(([key, value]) => {
		if (value !== undefined && value !== '') qs.set(key, String(value));
	});
	const body = await apiRequest<any>(`/audit/logs?${qs.toString()}`);
	return { items: (body?.data || []) as AuditLogRow[], total: (body?.meta?.total as number) || 0 };
}
