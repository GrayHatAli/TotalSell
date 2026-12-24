<script lang="ts">
	import { currentUser } from '$lib/stores/auth';
	import { changePassword, createUser, listUsers, type UserResponse } from '$lib/api/auth';
	import { listAuditLogs, type AuditLogRow } from '$lib/api/audit';
	import { listFiscalYearLocks, lockFiscalYear, unlockFiscalYear, type FiscalYearLock } from '$lib/api/periods';
	import { createAccount, listAccounts, type Account } from '$lib/api/accounts';
	import { CURRENCY_OPTIONS, getBusinessProfile, saveBusinessProfile, type BusinessProfile } from '$lib/api/businessProfile';
	import { businessProfile } from '$lib/stores/businessProfile';
	import { t, locale } from '$lib/i18n';
	import { formatDateTime } from '$lib/dates';
	import ErrorBanner from '$lib/components/ErrorBanner.svelte';
	import DateInput from '$lib/components/DateInput.svelte';

	let users: UserResponse[] = [];
	let usersLoaded = false;
	let usersError = '';
	let createError = '';
	let createdEmail = '';
	let passwordError = '';
	let passwordSaved = false;
	let saving = false;
	let newUser = { email: '', password: '', is_admin: false };
	let passwords = { current: '', next: '' };
	let auditLogs: AuditLogRow[] = [];
	let auditTotal = 0;
	let auditError = '';
	let auditFilters = { search: '', from_date: '', to_date: '' };
	let fiscalYears: FiscalYearLock[] = [];
	let fiscalYear = new Date().getFullYear();
	let fiscalError = '';
	let accounts: Account[] = [];
	let accountError = '';
	let accountCreated = '';
	let newAccount = { code: '', name: '', account_type: 'EXPENSE', parent_id: null as number | null };
	let profile: BusinessProfile = {
		id: 1,
		store_name: '',
		currency: 'IRT',
		phone: '',
		email: '',
		address: '',
		tax_id: '',
		invoice_footer: ''
	};
	let profileLoaded = false;
	let profileError = '';
	let profileSaved = false;
	let savingProfile = false;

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
	$: parentOptions = accounts.filter(
		(a) => !a.parent_id && a.account_type === newAccount.account_type
	);

	// The layout fills currentUser after mount, so wait for it before the admin call.
	// The list request itself is admin-only; staff never sends it.
	$: if ($currentUser && !usersLoaded) {
		usersLoaded = true;
		if ($currentUser.is_admin) {
			loadProfile();
			loadUsers();
			loadAudit();
			loadFiscalYears();
			loadAccounts();
		}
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

	async function loadUsers() {
		usersError = '';
		try {
			users = await listUsers();
		} catch (e) {
			usersError = e instanceof Error ? e.message : t('common.loadFailed');
		}
	}

	async function loadAudit() {
		auditError = '';
		try {
			const result = await listAuditLogs({ ...auditFilters, page: 1, page_size: 100 });
			auditLogs = result.items;
			auditTotal = result.total;
		} catch (e) {
			auditError = e instanceof Error ? e.message : t('common.loadFailed');
		}
	}

	async function loadFiscalYears() {
		fiscalError = '';
		try {
			fiscalYears = await listFiscalYearLocks();
		} catch (e) {
			fiscalError = e instanceof Error ? e.message : t('common.loadFailed');
		}
	}

	async function handleLockYear() {
		fiscalError = '';
		try {
			await lockFiscalYear(fiscalYear);
			await loadFiscalYears();
		} catch (e) {
			fiscalError = e instanceof Error ? e.message : t('common.saveFailed');
		}
	}

	async function handleUnlockYear(year: number) {
		fiscalError = '';
		try {
			await unlockFiscalYear(year);
			await loadFiscalYears();
		} catch (e) {
			fiscalError = e instanceof Error ? e.message : t('common.saveFailed');
		}
	}

	async function loadAccounts() {
		accountError = '';
		try {
			accounts = await listAccounts();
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
</script>

<div class="max-w-5xl mx-auto space-y-6">
	<h1 class="text-2xl font-bold">{t('settings.title')}</h1>

	{#if $currentUser?.is_admin && profileLoaded}
		<div class="card p-6 space-y-4">
			<h2 class="text-xl font-semibold">{t('settings.businessInfo')}</h2>
			<p class="text-sm text-muted">{t('settings.businessHint')}</p>

			<form class="grid grid-cols-1 sm:grid-cols-2 gap-4 items-end" on:submit|preventDefault={handleSaveProfile}>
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

	<div class="card p-6 space-y-4">
		<h2 class="text-xl font-semibold">{t('settings.changePassword')}</h2>
		<form class="grid grid-cols-1 sm:grid-cols-2 gap-4 items-end" on:submit|preventDefault={handleChangePassword}>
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

	{#if $currentUser?.is_admin}
		<div class="card p-6 space-y-4">
			<h2 class="text-xl font-semibold">{t('settings.users')}</h2>

			{#if usersError}
				<ErrorBanner message={usersError} />
			{/if}

			<div class="overflow-x-auto">
				<table class="table">
					<thead>
						<tr>
							<th>{t('auth.email')}</th>
							<th>{t('settings.role')}</th>
						</tr>
					</thead>
					<tbody>
						{#each users as user (user.id)}
							<tr>
								<td class="font-medium">{user.email}</td>
								<td>{user.is_admin ? t('settings.roleAdmin') : t('settings.roleStaff')}</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>

			<form class="grid grid-cols-1 sm:grid-cols-3 gap-4 items-end" on:submit|preventDefault={handleCreateUser}>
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

			<form class="grid grid-cols-1 sm:grid-cols-3 gap-4 items-end" on:submit|preventDefault={loadAudit}>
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
				<table class="table">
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
					<p class="py-3 text-xs text-muted">{auditTotal}</p>
				{/if}
			</div>
		</div>

		<div class="card p-6 space-y-4">
			<h2 class="text-xl font-semibold">{t('settings.fiscalYears')}</h2>
			<p class="text-sm text-muted">{t('settings.fiscalHint')}</p>

			{#if fiscalError}
				<ErrorBanner message={fiscalError} />
			{/if}

			<form class="flex flex-wrap items-end gap-4" on:submit|preventDefault={handleLockYear}>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('settings.fiscalYear')}</span>
					<input class="input w-32" type="number" min="2000" max="2100" bind:value={fiscalYear} required />
				</label>
				<button class="btn btn-primary" type="submit">{t('settings.fiscalLock')}</button>
			</form>

			{#if fiscalYears.length === 0}
				<p class="text-sm text-muted">{t('settings.fiscalEmpty')}</p>
			{:else}
				<ul class="space-y-2">
					{#each fiscalYears as lock (lock.year)}
						<li class="flex items-center justify-between gap-4">
							<span class="font-mono">{lock.year}</span>
							<button class="btn" type="button" on:click={() => handleUnlockYear(lock.year)}>{t('settings.fiscalUnlock')}</button>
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
				<table class="table">
					<thead>
						<tr>
							<th>{t('settings.accountCode')}</th>
							<th>{t('settings.accountName')}</th>
							<th>{t('settings.accountType')}</th>
							<th>{t('settings.accountParent')}</th>
						</tr>
					</thead>
					<tbody>
						{#each accounts as account (account.id)}
							<tr>
								<td class="font-mono">{account.code}</td>
								<td>{account.parent_id ? '↳ ' : ''}{account.name}</td>
								<td>{account.account_type}</td>
								<td>{accounts.find((a) => a.id === account.parent_id)?.name || '—'}</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>

			<form class="grid grid-cols-1 sm:grid-cols-4 gap-4 items-end" on:submit|preventDefault={handleCreateAccount}>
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
							<option value={type}>{type}</option>
						{/each}
					</select>
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('settings.accountParent')}</span>
					<select class="select w-full" bind:value={newAccount.parent_id}>
						<option value={null}>{t('settings.noParent')}</option>
						{#each parentOptions as parent (parent.id)}
							<option value={parent.id}>{parent.code} — {parent.name}</option>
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
