<script lang="ts">
	import { currentUser } from '#lib/stores/auth';
	import { changePassword, createUser, listUsers, updateProfile, type UserResponse } from '#lib/api/auth';
	import { listAuditLogs, type AuditLogRow } from '#lib/api/audit';
	import { closeFiscalYear, createFiscalYear, listFiscalYears, type FiscalYear } from '#lib/api/periods';
	import { createAccount, listAccounts, type Account } from '#lib/api/accounts';
	import { CURRENCY_OPTIONS, getBarcodeIntegration, getBusinessProfile, getInventorySettings, saveBarcodeIntegration, saveBusinessProfile, saveInventorySettings, type BusinessProfile } from '#lib/api/businessProfile';
	import { businessProfile } from '#lib/stores/businessProfile';
	import { t, locale } from '#lib/i18n';
	import { accountName, accountTypeLabel } from '#lib/accountLabels';
	import { addDays, defaultFiscalYearEnd, formatDate, formatDateTime, localDay } from '#lib/dates';
	import ErrorBanner from '#lib/components/ErrorBanner.svelte';
	import DateInput from '#lib/components/DateInput.svelte';
	import Pagination from '#lib/components/Pagination.svelte';
	import { sortableTable } from '#lib/actions/sortableTable';

	let accountNameValue = $state($currentUser?.full_name ?? '');
	let accountEmail = $state($currentUser?.email ?? '');
	let myAccountError = $state('');
	let myAccountSaved = $state(false);
	let savingAccount = $state(false);
	let users: { items: UserResponse[]; total: number; page: number; page_size: number } = $state({ items: [], total: 0, page: 1, page_size: 20 });
	let userPageSize = $state(20);
	let usersLoaded = $state(false);
	let usersError = $state('');
	let createError = $state('');
	let createdEmail = $state('');
	let passwordError = $state('');
	let passwordSaved = $state(false);
	let saving = $state(false);
	let newUser = $state({ email: '', password: '', is_admin: false });
	let passwords = $state({ current: '', next: '' });
	let auditLogs: AuditLogRow[] = $state([]);
	let auditTotal = $state(0);
	let auditPage = $state(1);
	let auditPageSize = $state(20);
	let auditError = $state('');
	let auditFilters = $state({ search: '', from_date: '', to_date: '' });
	let fiscalYears: FiscalYear[] = $state([]);
	let fiscalTitle = $state('');
	let fiscalStart = $state(localDay());
	let fiscalEnd = $state(defaultFiscalYearEnd(localDay()));
	let fiscalError = $state('');
	let accounts: Account[] = $state([]);
	let accountPage = $state(1);
	let accountPageSize = $state(20);
	let accountError = $state('');
	let accountCreated = $state('');
	let newAccount = $state({ code: '', name: '', account_type: 'EXPENSE', parent_id: null as number | null });
	let profile: BusinessProfile = $state({
		id: 1,
		store_name: '',
		currency: 'IRT',
		phone: '',
		email: '',
		address: '',
		tax_id: '',
		invoice_footer: ''
	});
	let profileLoaded = $state(false);
	let profileError = $state('');
	let profileSaved = $state(false);
	let savingProfile = $state(false);
	let barcodeKey = $state('');
	let barcodeKeySet = $state(false);
	let barcodeError = $state('');
	let barcodeSaved = $state(false);
	let savingBarcode = $state(false);
	let inventorySettings = $state({
		auto_stock_in_from_purchases: true,
		auto_stock_out_from_sales: true,
		auto_stock_in_from_sale_returns: true,
		auto_stock_out_from_purchase_returns: true
	});
	let inventorySettingsError = $state('');
	let inventorySettingsSaved = $state(false);
	let savingInventorySettings = $state(false);

	// Nullable API fields are shown as empty inputs.
	function toFormProfile(data: BusinessProfile): BusinessProfile {
		return {
			...data,
			phone: data.phone ?? '',
			email: data.email ?? '',
			address: data.address ?? '',
			tax_id: data.tax_id ?? '',
			invoice_footer: data.invoice_footer ?? ''
		};
	}


	async function loadProfile() {
		profileError = '';
		try {
			profile = toFormProfile(await getBusinessProfile());
		} catch (e) {
			profileError = e instanceof Error ? e.message : t('common.loadFailed');
		} finally {
			profileLoaded = true;
		}
	}

	async function loadBarcodeIntegration() {
		barcodeError = '';
		try {
			const res = await getBarcodeIntegration();
			barcodeKeySet = res.barcodenest_api_key_set;
		} catch (e) {
			barcodeError = e instanceof Error ? e.message : t('common.loadFailed');
		}
	}

	async function loadInventorySettings() {
		inventorySettingsError = '';
		try {
			inventorySettings = await getInventorySettings();
		} catch (e) {
			inventorySettingsError = e instanceof Error ? e.message : t('common.loadFailed');
		}
	}

	async function handleSaveInventorySettings() {
		inventorySettingsError = '';
		inventorySettingsSaved = false;
		savingInventorySettings = true;
		try {
			inventorySettings = await saveInventorySettings(inventorySettings);
			inventorySettingsSaved = true;
		} catch (e) {
			inventorySettingsError = e instanceof Error ? e.message : t('common.saveFailed');
		} finally {
			savingInventorySettings = false;
		}
	}

	async function handleSaveBarcodeKey(remove = false) {
		barcodeError = '';
		barcodeSaved = false;
		const value = barcodeKey.trim();
		if (!remove && !value) return;
		savingBarcode = true;
		try {
			const res = await saveBarcodeIntegration(remove ? null : value);
			barcodeKeySet = res.barcodenest_api_key_set;
			barcodeKey = '';
			barcodeSaved = true;
		} catch (e) {
			barcodeError = e instanceof Error ? e.message : t('common.saveFailed');
		} finally {
			savingBarcode = false;
		}
	}

	async function handleSaveProfile() {
		profileError = '';
		profileSaved = false;
		savingProfile = true;
		try {
			const data = await saveBusinessProfile({
				store_name: profile.store_name,
				currency: profile.currency,
				phone: profile.phone || null,
				email: profile.email || null,
				address: profile.address || null,
				tax_id: profile.tax_id || null,
				invoice_footer: profile.invoice_footer || null
			});
			profile = toFormProfile(data);
			profileSaved = true;
			businessProfile.set(data);
		} catch (e) {
			profileError = e instanceof Error ? e.message : t('common.saveFailed');
		} finally {
			savingProfile = false;
		}
	}

	async function loadUsers(targetPage = users.page, targetSize = userPageSize) {
		usersError = '';
		try {
			if (targetSize === 0) {
				let all: UserResponse[] = [];
				let p = 1;
				let tot = 0;
				do {
					const res = await listUsers({ page: p, page_size: 100 });
					all = all.concat(res.items);
					tot = res.total;
					p++;
				} while (all.length < tot );
				users = { items: all, total: tot, page: 1, page_size: 0 };
				userPageSize = 0;
			} else {
				users = await listUsers({ page: targetPage, page_size: targetSize });
				userPageSize = targetSize;
			}
		} catch (e) {
			usersError = e instanceof Error ? e.message : t('common.loadFailed');
		}
	}

	async function loadAudit(targetPage = auditPage, targetSize = auditPageSize) {
		auditError = '';
		try {
			if (targetSize === 0) {
				let all: AuditLogRow[] = [];
				let p = 1;
				let tot = 0;
				do {
					const result = await listAuditLogs({ ...auditFilters, page: p, page_size: 100 });
					all = all.concat(result.items);
					tot = result.total;
					p++;
				} while (all.length < tot );
				auditLogs = all;
				auditTotal = tot;
				auditPage = 1;
				auditPageSize = 0;
			} else {
				const result = await listAuditLogs({ ...auditFilters, page: targetPage, page_size: targetSize });
				auditLogs = result.items;
				auditTotal = result.total;
				auditPage = targetPage;
				auditPageSize = targetSize;
			}
		} catch (e) {
			auditError = e instanceof Error ? e.message : t('common.loadFailed');
		}
	}

	async function loadFiscalYears() {
		fiscalError = '';
		try {
			fiscalYears = await listFiscalYears();
			const last = fiscalYears.at(-1);
			const start = last ? addDays(last.end_date, 1) : localDay();
			fiscalStart = start;
			fiscalEnd = defaultFiscalYearEnd(start);
		} catch (e) {
			fiscalError = e instanceof Error ? e.message : t('common.loadFailed');
		}
	}

	async function handleCreateYear() {
		fiscalError = '';
		try {
			await createFiscalYear({ title: fiscalTitle, start_date: fiscalStart, end_date: fiscalEnd });
			fiscalTitle = '';
			await loadFiscalYears();
		} catch (e) {
			fiscalError = e instanceof Error ? e.message : t('common.saveFailed');
		}
	}

	async function handleCloseYear(id: number) {
		if (!confirm(t('settings.fiscalCloseConfirm'))) return;
		fiscalError = '';
		try {
			await closeFiscalYear(id);
			await loadFiscalYears();
		} catch (e) {
			fiscalError = e instanceof Error ? e.message : t('common.saveFailed');
		}
	}

	async function loadAccounts() {
		accountError = '';
		try {
			let all: Account[] = [];
			let p = 1;
			let tot = 0;
			do {
				const res = await listAccounts({ page: p, page_size: 100 });
				all = all.concat(res.items);
				tot = res.total;
				p++;
			} while (all.length < tot );
			accounts = all;
		} catch (e) {
			accountError = e instanceof Error ? e.message : t('common.loadFailed');
		}
	}

	async function handleCreateAccount() {
		accountError = '';
		accountCreated = '';
		try {
			const account = await createAccount({
				code: newAccount.code,
				name: newAccount.name,
				account_type: newAccount.account_type,
				parent_id: newAccount.parent_id || null
			});
			accountCreated = account.code;
			newAccount = { code: '', name: '', account_type: 'EXPENSE', parent_id: null };
			await loadAccounts();
		} catch (e) {
			accountError = e instanceof Error ? e.message : t('common.saveFailed');
		}
	}

	async function handleCreateUser() {
		createError = '';
		createdEmail = '';
		saving = true;
		try {
			const user = await createUser(newUser);
			createdEmail = user.email;
			newUser = { email: '', password: '', is_admin: false };
			await loadUsers();
		} catch (e) {
			createError = e instanceof Error ? e.message : t('common.saveFailed');
		} finally {
			saving = false;
		}
	}

	// Fill the account form once the layout has loaded the user.
	let accountPrefilled = $state(false);

	async function handleSaveAccount() {
		myAccountError = '';
		myAccountSaved = false;
		savingAccount = true;
		try {
			const user = await updateProfile({
				full_name: accountNameValue.trim() || null,
				email: accountEmail.trim()
			});
			$currentUser = user;
			accountNameValue = user.full_name ?? '';
			accountEmail = user.email;
			myAccountSaved = true;
			if (user.is_admin && usersLoaded) loadUsers();
		} catch (e) {
			myAccountError = e instanceof Error ? e.message : t('common.saveFailed');
		} finally {
			savingAccount = false;
		}
	}

	async function handleChangePassword() {
		passwordError = '';
		passwordSaved = false;
		saving = true;
		try {
			await changePassword(passwords.current, passwords.next);
			passwords = { current: '', next: '' };
			passwordSaved = true;
		} catch (e) {
			passwordError = e instanceof Error ? e.message : t('common.saveFailed');
		} finally {
			saving = false;
		}
	}
	let pagedAccounts = $derived(accountPageSize === 0 ? accounts : accounts.slice((accountPage - 1) * accountPageSize, accountPage * accountPageSize));
	let parentOptions = $derived(accounts.filter(
		(a) => !a.parent_id && a.account_type === newAccount.account_type
	));
	// The layout fills currentUser after mount, so wait for it before the admin call.
	// The list request itself is admin-only; staff never sends it.
	$effect.pre(() => {
		if ($currentUser && !usersLoaded) {
			usersLoaded = true;
			if ($currentUser.is_admin) {
				loadProfile();
				loadUsers();
				loadAudit();
				loadFiscalYears();
				loadAccounts();
				loadBarcodeIntegration();
				loadInventorySettings();
			}
		}
	});
	$effect.pre(() => {
		if ($currentUser && !accountPrefilled) {
			accountPrefilled = true;
			accountNameValue = $currentUser.full_name ?? '';
			accountEmail = $currentUser.email;
		}
	});
</script>

<div class="max-w-5xl mx-auto space-y-6">
	<h1 class="text-2xl font-bold">{t('settings.title')}</h1>

	{#if $currentUser?.is_admin && profileLoaded}
		<div class="card p-6 space-y-4">
			<h2 class="text-xl font-semibold">{t('settings.businessInfo')}</h2>
			<p class="text-sm text-muted">{t('settings.businessHint')}</p>

			<form class="grid grid-cols-1 sm:grid-cols-2 gap-4 items-end" onsubmit={(event) => { event.preventDefault(); handleSaveProfile(); }}>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('settings.storeName')}</span>
					<input class="input w-full" maxlength="200" bind:value={profile.store_name} required />
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('settings.currency')}</span>
					<select class="select w-full" bind:value={profile.currency}>
						{#each CURRENCY_OPTIONS as option (option.value)}
							<option value={option.value}>{t(option.label)}</option>
						{/each}
					</select>
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('settings.phone')}</span>
					<input class="input w-full" maxlength="50" bind:value={profile.phone} />
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('auth.email')}</span>
					<input class="input w-full" type="email" maxlength="200" bind:value={profile.email} />
				</label>
				<label class="space-y-1 sm:col-span-2">
					<span class="text-sm font-medium">{t('settings.address')}</span>
					<textarea class="input w-full" rows="2" bind:value={profile.address}></textarea>
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('settings.taxId')}</span>
					<input class="input w-full" maxlength="100" bind:value={profile.tax_id} />
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('settings.invoiceFooter')}</span>
					<input class="input w-full" bind:value={profile.invoice_footer} />
				</label>
				<div class="sm:col-span-2 space-y-2">
					{#if profileError}
						<ErrorBanner message={profileError} />
					{:else if profileSaved}
						<p class="text-sm font-medium text-emerald-700">{t('settings.businessSaved')}</p>
					{/if}
					<button class="btn btn-primary" type="submit" disabled={savingProfile}>{t('common.save')}</button>
				</div>
			</form>
		</div>
	{/if}

	{#if $currentUser?.is_admin}
		<div id="inventory-settings" class="card p-6 space-y-4">
			<h2 class="text-xl font-semibold">{t('settings.inventoryTransfers')}</h2>
			<p class="text-sm text-muted">{t('settings.inventoryTransfersHint')}</p>

			<div class="space-y-3">
				<label class="flex items-start gap-3">
					<input class="checkbox mt-1" type="checkbox" bind:checked={inventorySettings.auto_stock_in_from_purchases} />
					<span>
						<span class="block text-sm font-medium">{t('settings.autoStockIn')}</span>
						<span class="block text-xs text-muted">{t('settings.autoStockInHint')}</span>
					</span>
				</label>
				<label class="flex items-start gap-3">
					<input class="checkbox mt-1" type="checkbox" bind:checked={inventorySettings.auto_stock_out_from_sales} />
					<span>
						<span class="block text-sm font-medium">{t('settings.autoStockOut')}</span>
						<span class="block text-xs text-muted">{t('settings.autoStockOutHint')}</span>
					</span>
				</label>
				<label class="flex items-start gap-3">
					<input class="checkbox mt-1" type="checkbox" bind:checked={inventorySettings.auto_stock_in_from_sale_returns} />
					<span>
						<span class="block text-sm font-medium">{t('settings.autoStockInSaleReturn')}</span>
						<span class="block text-xs text-muted">{t('settings.autoStockInSaleReturnHint')}</span>
					</span>
				</label>
				<label class="flex items-start gap-3">
					<input class="checkbox mt-1" type="checkbox" bind:checked={inventorySettings.auto_stock_out_from_purchase_returns} />
					<span>
						<span class="block text-sm font-medium">{t('settings.autoStockOutPurchaseReturn')}</span>
						<span class="block text-xs text-muted">{t('settings.autoStockOutPurchaseReturnHint')}</span>
					</span>
				</label>
			</div>

			{#if inventorySettingsError}
				<ErrorBanner message={inventorySettingsError} />
			{:else if inventorySettingsSaved}
				<p class="text-sm font-medium text-emerald-700">{t('settings.inventorySettingsSaved')}</p>
			{/if}

			<div>
				<button class="btn btn-primary" type="button" disabled={savingInventorySettings} onclick={handleSaveInventorySettings}>
					{t('common.save')}
				</button>
			</div>
		</div>
	{/if}

	{#if $currentUser?.is_admin}
		<div id="integrations" class="card p-6 space-y-4">
			<h2 class="text-xl font-semibold">{t('settings.integrations')}</h2>
			<p class="text-sm text-muted">{t('settings.integrationsHint')}</p>

			<form class="grid grid-cols-1 sm:grid-cols-2 gap-4 items-end" onsubmit={(event) => { event.preventDefault(); handleSaveBarcodeKey(false); }}>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('settings.barcodeNestKey')}</span>
					<input
						class="input w-full"
						type="password"
						autocomplete="off"
						dir="ltr"
						bind:value={barcodeKey}
						placeholder={barcodeKeySet ? t('settings.barcodeKeySetHint') : t('settings.barcodeKeyPlaceholder')}
					/>
				</label>
				<div class="flex flex-wrap gap-2">
					<button class="btn btn-primary" type="submit" disabled={savingBarcode || !barcodeKey.trim()}>
						{t('common.save')}
					</button>
					{#if barcodeKeySet}
						<button class="btn variant-soft-error" type="button" disabled={savingBarcode} onclick={() => handleSaveBarcodeKey(true)}>
							{t('settings.removeKey')}
						</button>
					{/if}
				</div>
			</form>

			{#if barcodeError}
				<ErrorBanner message={barcodeError} />
			{:else if barcodeSaved}
				<p class="text-sm font-medium text-emerald-700">{t('settings.barcodeKeySaved')}</p>
			{:else if barcodeKeySet}
				<p class="text-xs text-muted">{t('settings.barcodeKeySavedHint')}</p>
			{/if}
		</div>
	{/if}

	<div id="account" class="card p-6 space-y-6 scroll-mt-24">
		<div class="space-y-1">
			<h2 class="text-xl font-semibold">{t('settings.account')}</h2>
			<p class="text-sm text-muted">{t('settings.accountSectionHint')}</p>
		</div>

		<form class="grid grid-cols-1 sm:grid-cols-2 gap-4 items-end" onsubmit={(event) => { event.preventDefault(); handleSaveAccount(); }}>
			<label class="space-y-1">
				<span class="text-sm font-medium">{t('settings.name')}</span>
				<input class="input w-full" maxlength="200" bind:value={accountNameValue} />
			</label>
			<label class="space-y-1">
				<span class="text-sm font-medium">{t('auth.email')}</span>
				<input class="input w-full" type="email" maxlength="320" autocomplete="email" bind:value={accountEmail} required />
			</label>
			<div class="sm:col-span-2 space-y-2">
				{#if myAccountError}
					<ErrorBanner message={myAccountError} />
				{:else if myAccountSaved}
					<p class="text-sm font-medium text-emerald-700">{t('settings.accountSaved')}</p>
				{/if}
				<button class="btn btn-primary" type="submit" disabled={savingAccount}>{t('common.save')}</button>
			</div>
		</form>

		<div class="border-t pt-5" style="border-color: var(--app-border);">
			<h3 class="text-lg font-semibold">{t('settings.changePassword')}</h3>
			<form class="mt-4 grid grid-cols-1 sm:grid-cols-2 gap-4 items-end" onsubmit={(event) => { event.preventDefault(); handleChangePassword(); }}>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('settings.currentPassword')}</span>
					<input class="input w-full" type="password" autocomplete="current-password" bind:value={passwords.current} required />
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('settings.newPassword')}</span>
					<input class="input w-full" type="password" autocomplete="new-password" minlength="8" bind:value={passwords.next} required />
				</label>
				<div class="sm:col-span-2">
					{#if passwordError}
						<ErrorBanner message={passwordError} />
					{:else if passwordSaved}
						<p class="text-sm font-medium text-emerald-700">{t('settings.passwordChanged')}</p>
					{/if}
				</div>
				<div>
					<button class="btn btn-primary" type="submit" disabled={saving}>{t('common.save')}</button>
				</div>
			</form>
		</div>
	</div>

	{#if $currentUser?.is_admin}
		<div class="card p-6 space-y-4">
			<h2 class="text-xl font-semibold">{t('settings.users')}</h2>

			{#if usersError}
				<ErrorBanner message={usersError} />
			{/if}

			<div class="overflow-x-auto">
				<table class="table" {@attach sortableTable}>
					<thead>
						<tr>
							<th>{t('auth.email')}</th>
							<th>{t('settings.role')}</th>
						</tr>
					</thead>
					<tbody>
						{#each users.items as user (user.id)}
							<tr>
								<td class="font-medium">{user.email}</td>
								<td>{user.is_admin ? t('settings.roleAdmin') : t('settings.roleStaff')}</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
			<Pagination total={users.total} page={users.page} pageSize={userPageSize} onChange={(p) => loadUsers(p, userPageSize)} onPageSizeChange={(s) => loadUsers(1, s)} />

			<form class="grid grid-cols-1 sm:grid-cols-3 gap-4 items-end" onsubmit={(event) => { event.preventDefault(); handleCreateUser(); }}>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('auth.email')}</span>
					<input class="input w-full" type="email" autocomplete="off" bind:value={newUser.email} required />
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('auth.password')}</span>
					<input class="input w-full" type="password" autocomplete="new-password" minlength="8" bind:value={newUser.password} required />
				</label>
				<label class="flex items-center gap-2 pb-3">
					<input class="checkbox" type="checkbox" bind:checked={newUser.is_admin} />
					<span class="text-sm font-medium">{t('settings.roleAdmin')}</span>
				</label>
				<div class="sm:col-span-3 space-y-2">
					{#if createError}
						<ErrorBanner message={createError} />
					{:else if createdEmail}
						<p class="text-sm font-medium text-emerald-700">{t('settings.userCreated')}: {createdEmail}</p>
					{/if}
					<button class="btn btn-primary" type="submit" disabled={saving}>{t('settings.addUser')}</button>
				</div>
			</form>
		</div>

		<div class="card p-6 space-y-4">
			<h2 class="text-xl font-semibold">{t('settings.auditLog')}</h2>
			<p class="text-sm text-muted">{t('settings.auditRetention')}</p>

			{#if auditError}
				<ErrorBanner message={auditError} />
			{/if}

			<form class="grid grid-cols-1 sm:grid-cols-3 gap-4 items-end" onsubmit={(event) => { event.preventDefault(); loadAudit(1, auditPageSize || 20); }}>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('settings.auditSearch')}</span>
					<input class="input w-full" type="search" bind:value={auditFilters.search} />
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('settings.auditFrom')}</span>
					<DateInput bind:value={auditFilters.from_date} />
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('settings.auditTo')}</span>
					<DateInput bind:value={auditFilters.to_date} />
				</label>
				<div class="sm:col-span-3">
					<button class="btn btn-primary" type="submit">{t('settings.auditFilter')}</button>
				</div>
			</form>

			<div class="overflow-x-auto">
				<table class="table" {@attach sortableTable}>
					<thead>
						<tr>
							<th>{t('settings.auditTime')}</th>
							<th>{t('settings.auditAction')}</th>
							<th>{t('settings.auditActor')}</th>
							<th>{t('settings.auditDetails')}</th>
						</tr>
					</thead>
					<tbody>
						{#each auditLogs as row (row.id)}
							<tr>
								<td class="whitespace-nowrap">{formatDateTime(row.created_at, $locale)}</td>
								<td>{row.action}</td>
								<td>{row.actor_email || t('settings.auditSystem')}</td>
								<td class="text-sm">{row.details || '—'}</td>
							</tr>
						{/each}
					</tbody>
				</table>
				{#if auditLogs.length === 0}
					<p class="py-3 text-sm text-muted">{t('settings.auditEmpty')}</p>
				{:else}
					<Pagination total={auditTotal} page={auditPage} pageSize={auditPageSize} onChange={(p) => loadAudit(p, auditPageSize)} onPageSizeChange={(s) => loadAudit(1, s)} />
				{/if}
			</div>
		</div>

		<div class="card p-6 space-y-4">
			<h2 class="text-xl font-semibold">{t('settings.fiscalYears')}</h2>
			<p class="text-sm text-muted">{t('settings.fiscalHint')}</p>

			{#if fiscalError}
				<ErrorBanner message={fiscalError} />
			{/if}

			<form class="flex flex-wrap items-end gap-4" onsubmit={(event) => { event.preventDefault(); handleCreateYear(); }}>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('settings.fiscalTitle')}</span>
					<input class="input w-44" maxlength="200" bind:value={fiscalTitle} required />
				</label>
				{#if fiscalYears.length === 0}
					<label class="space-y-1">
						<span class="text-sm font-medium">{t('settings.fiscalStart')}</span>
						<DateInput
							bind:value={fiscalStart}
							onchange={(value) => { fiscalStart = value; fiscalEnd = defaultFiscalYearEnd(value); }}
							required
							fullWidth
						/>
					</label>
				{:else}
					<div class="space-y-1">
						<span class="text-sm font-medium">{t('settings.fiscalStart')}</span>
						<p class="input flex items-center" dir="ltr">{formatDate(fiscalStart, $locale)}</p>
					</div>
				{/if}
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('settings.fiscalEnd')}</span>
					<DateInput bind:value={fiscalEnd} required fullWidth />
				</label>
				<button class="btn btn-primary" type="submit">{t('settings.fiscalCreate')}</button>
			</form>

			{#if fiscalYears.length === 0}
				<p class="text-sm text-muted">{t('settings.fiscalEmpty')}</p>
			{:else}
				<ul class="space-y-2">
					{#each fiscalYears as fy (fy.id)}
						<li class="flex flex-wrap items-center justify-between gap-4">
							<span>
								<strong>{fy.title}</strong>
								<span class="text-muted" dir="ltr">{formatDate(fy.start_date, $locale)} — {formatDate(fy.end_date, $locale)}</span>
							</span>
							{#if fy.lock_date}
								<span class="text-sm text-muted">{t('settings.fiscalClosed')} · {formatDateTime(fy.lock_date, $locale)}</span>
							{:else}
								<button class="btn" type="button" onclick={() => handleCloseYear(fy.id)}>{t('settings.fiscalClose')}</button>
							{/if}
						</li>
					{/each}
				</ul>
			{/if}
		</div>

		<div class="card p-6 space-y-4">
			<h2 class="text-xl font-semibold">{t('settings.chartOfAccounts')}</h2>
			<p class="text-sm text-muted">{t('settings.accountHint')}</p>

			{#if accountError}
				<ErrorBanner message={accountError} />
			{:else if accountCreated}
				<p class="text-sm font-medium text-emerald-700">{t('settings.accountCreated')}: {accountCreated}</p>
			{/if}

			<div class="overflow-x-auto">
				<table class="table" {@attach sortableTable}>
					<thead>
						<tr>
							<th>{t('settings.accountCode')}</th>
							<th>{t('settings.accountName')}</th>
							<th>{t('settings.accountType')}</th>
							<th>{t('settings.accountParent')}</th>
						</tr>
					</thead>
					<tbody>
						{#each pagedAccounts as account (account.id)}
							<tr>
								<td class="font-mono">{account.code}</td>
								<td>{account.parent_id ? '↳ ' : ''}{accountName(account)}</td>
								<td>{accountTypeLabel(account.account_type)}</td>
								<td>
									{#if account.parent_id}
										{accountName(accounts.find((a) => a.id === account.parent_id) ?? { code: '', name: '—' })}
									{:else}
										—
									{/if}
								</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
			<Pagination total={accounts.length} page={accountPage} pageSize={accountPageSize} onChange={(p) => (accountPage = p)} onPageSizeChange={(s) => { accountPage = 1; accountPageSize = s; }} />

			<form class="grid grid-cols-1 sm:grid-cols-4 gap-4 items-end" onsubmit={(event) => { event.preventDefault(); handleCreateAccount(); }}>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('settings.accountCode')}</span>
					<input class="input w-full" bind:value={newAccount.code} required />
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('settings.accountName')}</span>
					<input class="input w-full" bind:value={newAccount.name} required />
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('settings.accountType')}</span>
											<select class="select w-full" bind:value={newAccount.account_type}>
							{#each ['ASSET', 'LIABILITY', 'EQUITY', 'REVENUE', 'EXPENSE'] as type}
								<option value={type}>{accountTypeLabel(type)}</option>
							{/each}
						</select>
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('settings.accountParent')}</span>
					<select class="select w-full" bind:value={newAccount.parent_id}>
						<option value={null}>{t('settings.noParent')}</option>
						{#each parentOptions as parent (parent.id)}
							<option value={parent.id}>{parent.code} — {accountName(parent)}</option>
						{/each}
					</select>
				</label>
				<div class="sm:col-span-4">
					<button class="btn btn-primary" type="submit">{t('settings.addAccount')}</button>
				</div>
			</form>
		</div>
	{/if}
</div>
