<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { currentUser } from '#lib/stores/auth';
	import { CURRENCY_OPTIONS, saveBusinessProfile, type Currency } from '#lib/api/businessProfile';
	import { createFiscalYear, listFiscalYears } from '#lib/api/periods';
	import { businessProfile } from '#lib/stores/businessProfile';
	import { t, locale } from '#lib/i18n';
	import { defaultFiscalYearEnd, localDay } from '#lib/dates';
	import { toJalali } from '#lib/jalali';
	import DateInput from '#lib/components/DateInput.svelte';
	import ErrorBanner from '#lib/components/ErrorBanner.svelte';

	const today = localDay();
	let storeName = $state('');
	let currency: Currency = $state('IRT');
	let fiscalTitle = $state(toJalali(today).slice(0, 4));
	let fiscalStart = $state(today);
	let fiscalEnd = $state(defaultFiscalYearEnd(today));
	let hasFiscalYear = $state(false);
	let fiscalLoaded = $state(false);
	let phone = $state('');
	let email = $state('');
	let address = $state('');
	let taxId = $state('');
	let invoiceFooter = $state('');
	let error = $state('');
	let saving = $state(false);

	onMount(async () => {
		try {
			hasFiscalYear = (await listFiscalYears()).length > 0;
		} catch {
			// The save call reports a real failure; keep the first-year fields available.
		} finally {
			fiscalLoaded = true;
		}
	});

	// Only an admin can save the store profile.
	$effect.pre(() => {
		if ($currentUser && !$currentUser.is_admin) {
			goto('/dashboard');
		}
	});

	async function handleSubmit() {
		error = '';
		saving = true;
		try {
			const data = await saveBusinessProfile({
				store_name: storeName,
				currency,
				phone: phone || null,
				email: email || null,
				address: address || null,
				tax_id: taxId || null,
				invoice_footer: invoiceFooter || null
			});
			// The first fiscal year is created once, with the store setup.
			if (!hasFiscalYear) {
				await createFiscalYear({ title: fiscalTitle, start_date: fiscalStart, end_date: fiscalEnd });
			}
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

			<form class="grid grid-cols-1 sm:grid-cols-2 gap-4 items-end" onsubmit={(event) => { event.preventDefault(); handleSubmit(); }}>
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
				{#if fiscalLoaded && !hasFiscalYear}
					<label class="space-y-1 sm:col-span-2">
						<span class="text-sm font-medium">{t('settings.fiscalTitle')}</span>
						<input class="input w-full" maxlength="200" bind:value={fiscalTitle} required />
					</label>
					<label class="space-y-1">
						<span class="text-sm font-medium">{t('settings.fiscalStart')}</span>
						<DateInput
							bind:value={fiscalStart}
							onchange={(value) => { fiscalStart = value; fiscalEnd = defaultFiscalYearEnd(value); }}
							required
							fullWidth
						/>
					</label>
					<label class="space-y-1">
						<span class="text-sm font-medium">{t('settings.fiscalEnd')}</span>
						<DateInput bind:value={fiscalEnd} required fullWidth />
					</label>
				{/if}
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
