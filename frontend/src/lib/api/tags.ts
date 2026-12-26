import { apiRequest, normalizeList, type ListResponse } from './client';

export interface Tag {
	id: number;
	name: string;
	color?: string | null;
}

export type TagPayload = Omit<Tag, 'id'>;

export interface TagParams {
	search?: string;
	page?: number;
	page_size?: number;
}

export async function listTags(params: TagParams = {}): Promise<ListResponse<Tag>> {
	const query = new URLSearchParams();
	Object.entries(params).forEach(([k, v]) => { if (v !== undefined && v !== '') query.set(k, String(v)); });
	const qs = query.toString();
	return normalizeList<Tag>(await apiRequest<Tag[]>(`/tags${qs ? `?${qs}` : ''}`));
}

export async function createTag(data: Partial<TagPayload>): Promise<Tag> {
	const body = await apiRequest<Tag>('/tags', {
		method: 'POST',
		body: JSON.stringify(data)
	});
	if (!body.success || !body.data) throw new Error(body.error?.message || 'Failed to create tag');
	return body.data;
}

export async function updateTag(id: number, data: Partial<TagPayload>): Promise<Tag> {
	const body = await apiRequest<Tag>(`/tags/${id}`, {
		method: 'PATCH',
		body: JSON.stringify(data)
	});
	if (!body.success || !body.data) throw new Error(body.error?.message || 'Failed to update tag');
	return body.data;
}

export async function deleteTag(id: number): Promise<void> {
	const body = await apiRequest(`/tags/${id}`, {
		method: 'DELETE'
	});
	if (!body.success) throw new Error(body.error?.message || 'Failed to delete tag');
}

export interface TagImportResult {
	created: number;
	skipped: number;
	failed: number;
	errors: { row: number; reason: string }[];
}

export async function importTags(file: File): Promise<TagImportResult> {
	const form = new FormData();
	form.append('file', file);
	const body = await apiRequest<any>('/tags/import', {
		method: 'POST',
		body: form
	});
	if (!body.success || !body.data) throw new Error(body.error?.message || 'Failed to import tags');
	return body.data;
}
