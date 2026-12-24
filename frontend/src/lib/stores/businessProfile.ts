import { writable } from 'svelte/store';
import { getBusinessProfile, type BusinessProfile } from '$lib/api/businessProfile';

export const businessProfile = writable<BusinessProfile | null>(null);

export function hasStoreName(profile: BusinessProfile | null): boolean {
	return !!profile?.store_name?.trim();
}

export async function loadBusinessProfile(): Promise<BusinessProfile | null> {
	try {
		const profile = await getBusinessProfile();
		businessProfile.set(profile);
		return profile;
	} catch {
		businessProfile.set(null);
		return null;
	}
}
