<script lang="ts">
	import { goto } from '$app/navigation';
	import { currentUser } from '$lib/stores/auth';
	import { CURRENCY_OPTIONS, saveBusinessProfile, type Currency } from '$lib/api/businessProfile';
	import { businessProfile } from '$lib/stores/businessProfile';
	import { t, locale } from '$lib/i18n';
	import { fromDisplayYear, toDisplayYear } from '$lib/dates';
	import ErrorBanner from '$lib/components/ErrorBanner.svelte';

	let storeName = '';
	let currency: Currency = 'IRT';
	let fiscalYear = toDisplayYear(new Date().getFullYear(), $locale);
	let phone = '';
	let email = '';
	let address = '';
	let taxId = '';
	let invoiceFooter = '';
	let error = '';
	let saving = false;

	// Only an admin can save the store profile.
	$: if ($currentUser && !$currentUser.is_admin) {
		goto('/dashboard');
	}

	async function handleSubmit() {
		error = '';
		saving = true;
		try {
			const data = await saveBusinessProfile({
				store_name: storeName,
				currency,
				fiscal_year: fromDisplayYear(Number(fiscalYear), $locale),
				phone: phone || null,
				email: email || null,
				address: address || null,
				tax_id: taxId || null,
				invoice_footer: invoiceFooter || null
			});
			businessProfile.set(data);
			goto('/dashboard');
		} catch (e) {
			error = e instanceof Error ? e.message : t('common.saveFailed');
		} finally {
			saving = false;
		}
	}
</script>

<div class="min-h-screen flex items-center justify-center px-4 py-8">
	<div class="w-full max-w-xl">
		<div class="card p-6 space-y-6">
			<div class="space-y-1">
				<h1 class="text-2xl font-bold">{t('onboarding.title')}</h1>
				<p class="text-sm text-muted">{t('onboarding.subtitle')}</p>
			</div>

			<form class="grid grid-cols-1 sm:grid-cols-2 gap-4 items-end" on:submit|preventDefault={handleSubmit}>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('settings.storeName')}</span>
					<input class="input w-full" maxlength="200" bind:value={storeName} required />
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('settings.currency')}</span>
					<select class="select w-full" bind:value={currency}>
						{#each CURRENCY_OPTIONS as option (option.value)}
							<option value={option.value}>{t(option.label)}</option>
						{/each}
					</select>
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('onboarding.fiscalYear')}</span>
					<input
						class="input w-full"
						type="number"
						min={$locale === 'fa' ? 1300 : 2000}
						max={$locale === 'fa' ? 1500 : 2100}
						bind:value={fiscalYear}
						required
					/>
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('settings.phone')}</span>
					<input class="input w-full" maxlength="50" bind:value={phone} />
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('auth.email')}</span>
					<input class="input w-full" type="email" maxlength="200" bind:value={email} />
				</label>
				<label class="space-y-1 sm:col-span-2">
					<span class="text-sm font-medium">{t('settings.address')}</span>
					<textarea class="input w-full" rows="2" bind:value={address}></textarea>
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('settings.taxId')}</span>
					<input class="input w-full" maxlength="100" bind:value={taxId} />
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('settings.invoiceFooter')}</span>
					<input class="input w-full" bind:value={invoiceFooter} />
				</label>
				<div class="sm:col-span-2 space-y-2">
					{#if error}
						<ErrorBanner message={error} />
					{/if}
					<button class="btn btn-primary w-full" type="submit" disabled={saving}>
						{t('common.save')}
					</button>
				</div>
			</form>
		</div>
	</div>
</div>
