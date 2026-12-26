import { apiRequest } from './client';

export type Currency = 'IRR' | 'IRT' | 'USD' | 'AED';

export interface BusinessProfile {
	id: number;
	store_name: string;
	currency: Currency;
	fiscal_year: number;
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
