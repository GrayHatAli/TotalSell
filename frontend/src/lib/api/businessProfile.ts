import { apiRequest } from './client';

export type Currency = 'IRR' | 'IRT' | 'USD' | 'AED';

export interface BusinessProfile {
	id: number;
	store_name: string;
	currency: Currency;
	phone?: string | null;
	email?: string | null;
	address?: string | null;
	tax_id?: string | null;
	invoice_footer?: string | null;
}

export type BusinessProfilePayload = Omit<BusinessProfile, 'id'>;

export const CURRENCY_OPTIONS: { value: Currency; label: string }[] = [
	{ value: 'IRR', label: 'settings.currencyIRR' },
	{ value: 'IRT', label: 'settings.currencyIRT' },
	{ value: 'USD', label: 'settings.currencyUSD' },
	{ value: 'AED', label: 'settings.currencyAED' }
];

export async function getBusinessProfile(): Promise<BusinessProfile> {
	const body = await apiRequest<BusinessProfile>('/business-profile');
	if (!body.success || !body.data) throw new Error(body.error?.message || 'Failed to load business profile');
	return body.data;
}

export async function saveBusinessProfile(payload: BusinessProfilePayload): Promise<BusinessProfile> {
	const body = await apiRequest<BusinessProfile>('/business-profile', {
		method: 'PUT',
		body: JSON.stringify(payload)
	});
	if (!body.success || !body.data) throw new Error(body.error?.message || 'Failed to save business profile');
	return body.data;
}

export interface BarcodeIntegration {
	barcodenest_api_key_set: boolean;
}

export async function getBarcodeIntegration(): Promise<BarcodeIntegration> {
	const body = await apiRequest<BarcodeIntegration>('/business-profile/integrations');
	if (!body.success || !body.data) throw new Error(body.error?.message || 'Failed to load barcode integration');
	return body.data;
}

export async function saveBarcodeIntegration(barcodenest_api_key: string | null): Promise<BarcodeIntegration> {
	const body = await apiRequest<BarcodeIntegration>('/business-profile/integrations', {
		method: 'PUT',
		body: JSON.stringify({ barcodenest_api_key })
	});
	if (!body.success || !body.data) throw new Error(body.error?.message || 'Failed to save barcode integration');
	return body.data;
}

export interface InventorySettings {
	auto_stock_in_from_purchases: boolean;
	auto_stock_out_from_sales: boolean;
	auto_stock_in_from_sale_returns: boolean;
	auto_stock_out_from_purchase_returns: boolean;
}

export async function getInventorySettings(): Promise<InventorySettings> {
	const body = await apiRequest<InventorySettings>('/business-profile/inventory-settings');
	if (!body.success || !body.data) throw new Error(body.error?.message || 'Failed to load inventory settings');
	return body.data;
}

export async function saveInventorySettings(payload: InventorySettings): Promise<InventorySettings> {
	const body = await apiRequest<InventorySettings>('/business-profile/inventory-settings', {
		method: 'PUT',
		body: JSON.stringify(payload)
	});
	if (!body.success || !body.data) throw new Error(body.error?.message || 'Failed to save inventory settings');
	return body.data;
}
