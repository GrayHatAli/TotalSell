import { apiRequest } from '#lib/api/client';

export interface InventoryMovement {
	id: number;
	product_id: number;
	movement_type: string;
	quantity: number;
	unit_cost: number;
	reference_type?: string;
	reference_id?: number;
	note?: string;
	created_at: string;
}

export async function listInventoryMovements(params: Record<string, string | number | undefined>): Promise<{ items: InventoryMovement[]; total: number; page: number; page_size: number }> {
	const qs = new URLSearchParams();
	Object.entries(params).forEach(([k, v]) => { if (v !== undefined && v !== '') qs.set(k, String(v)); });
	const body = await apiRequest<any>(`/inventory-movements?${qs.toString()}`);
	return {
		items: (body?.data || []) as InventoryMovement[],
		total: (body?.meta?.total as number) || 0,
		page: (body?.meta?.page as number) || 1,
		page_size: (body?.meta?.page_size as number) || 20,
	};
}

export interface Warehouse {
	id: number;
	name: string;
	code?: string | null;
	address?: string | null;
	note?: string | null;
	active: boolean;
}

export interface WarehousePayload {
	name: string;
	code?: string | null;
	address?: string | null;
	note?: string | null;
	active: boolean;
}

export async function listWarehouses(includeInactive = false): Promise<Warehouse[]> {
	const body = await apiRequest<Warehouse[]>(`/warehouses?include_inactive=${includeInactive}`);
	if (!body.success || !body.data) throw new Error(body.error?.message || 'Failed to load warehouses');
	return body.data;
}

export async function createWarehouse(payload: WarehousePayload): Promise<Warehouse> {
	const body = await apiRequest<Warehouse>('/warehouses', { method: 'POST', body: JSON.stringify(payload) });
	if (!body.success || !body.data) throw new Error(body.error?.message || 'Failed to create warehouse');
	return body.data;
}

export async function updateWarehouse(id: number, payload: Partial<WarehousePayload>): Promise<Warehouse> {
	const body = await apiRequest<Warehouse>(`/warehouses/${id}`, { method: 'PATCH', body: JSON.stringify(payload) });
	if (!body.success || !body.data) throw new Error(body.error?.message || 'Failed to update warehouse');
	return body.data;
}

export async function deleteWarehouse(id: number): Promise<void> {
	await apiRequest(`/warehouses/${id}`, { method: 'DELETE' });
}

export interface StockTransferItem {
	id?: number;
	product_id: number | null;
	product_name?: string | null;
	quantity: number;
	unit_cost: number;
	batch_number?: string | null;
	expiry_date?: string | null;
	note?: string | null;
}

export interface StockTransfer {
	id: number;
	number: string;
	transfer_type: 'IN' | 'OUT';
	date: string;
	warehouse_id: number;
	warehouse_name?: string | null;
	source_type: string;
	source_id?: number | null;
	reference_number?: string | null;
	note?: string | null;
	journal_entry_id?: number | null;
	created_at?: string | null;
	updated_at?: string | null;
	items: StockTransferItem[];
}

export interface StockTransferItemPayload {
	product_id: number;
	quantity: number;
	unit_cost?: number;
	batch_number?: string | null;
	expiry_date?: string | null;
	note?: string | null;
}

export interface StockTransferPayload {
	transfer_type: 'IN' | 'OUT';
	warehouse_id?: number;
	date?: string;
	reference_number?: string | null;
	note?: string | null;
	items: StockTransferItemPayload[];
}

export interface StockTransferUpdatePayload {
	warehouse_id?: number;
	date?: string;
	reference_number?: string | null;
	note?: string | null;
	items?: StockTransferItemPayload[];
}

export async function listStockTransfers(params: Record<string, string | number | undefined>): Promise<{ items: StockTransfer[]; total: number; page: number; page_size: number }> {
	const qs = new URLSearchParams();
	Object.entries(params).forEach(([k, v]) => { if (v !== undefined && v !== '') qs.set(k, String(v)); });
	const body = await apiRequest<StockTransfer[]>(`/stock-transfers?${qs.toString()}`);
	return {
		items: (body?.data || []) as StockTransfer[],
		total: (body?.meta?.total as number) || 0,
		page: (body?.meta?.page as number) || 1,
		page_size: (body?.meta?.page_size as number) || 20,
	};
}

export async function getStockTransfer(id: number): Promise<StockTransfer> {
	const body = await apiRequest<StockTransfer>(`/stock-transfers/${id}`);
	if (!body.success || !body.data) throw new Error(body.error?.message || 'Failed to load transfer');
	return body.data;
}

export async function createStockTransfer(payload: StockTransferPayload): Promise<StockTransfer> {
	const body = await apiRequest<StockTransfer>('/stock-transfers', { method: 'POST', body: JSON.stringify(payload) });
	if (!body.success || !body.data) throw new Error(body.error?.message || 'Failed to create transfer');
	return body.data;
}

export async function updateStockTransfer(id: number, payload: StockTransferUpdatePayload): Promise<StockTransfer> {
	const body = await apiRequest<StockTransfer>(`/stock-transfers/${id}`, { method: 'PUT', body: JSON.stringify(payload) });
	if (!body.success || !body.data) throw new Error(body.error?.message || 'Failed to update transfer');
	return body.data;
}

export async function deleteStockTransfer(id: number): Promise<void> {
	await apiRequest(`/stock-transfers/${id}`, { method: 'DELETE' });
}
