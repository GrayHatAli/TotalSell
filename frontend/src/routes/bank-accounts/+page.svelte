<script lang="ts">
	import { onMount } from 'svelte';
	import { listBankAccounts, createBankAccount, updateBankAccount, deleteBankAccount } from '#lib/api/bankAccounts';
	import { t, locale } from '#lib/i18n';
	import { goto } from '$app/navigation';
	import ErrorBanner from '#lib/components/ErrorBanner.svelte';
	import Pagination from '#lib/components/Pagination.svelte';
	import { sortableTable } from '#lib/actions/sortableTable';

	let accounts: { id: number; name: string; account_type: string; bank_name?: string; account_number?: string; card_number?: string; iban?: string; current_balance: number; active: boolean }[] = $state([]);
	let loading = $state(true);
	let page = $state(1);
	let pageSize = $state(20);
	let total = $state(0);
	let error = $state('');
	let showModal = $state(false);
	let editingId: number | null = $state(null);
	let form = $state({ name: '', account_type: 'bank', iban: '', account_number: '', card_number: '', bank_name: '', opening_balance: 0, notes: '', active: true });

	onMount(async () => {
		await load();
	});

	async function load(targetPage = page, targetSize = pageSize) {
		loading = true;
		error = '';
		try {
			if (targetSize === 0) {
				let all: any[] = [];
				let p = 1;
				let tot = 0;
				do {
					const res = await listBankAccounts({ page: p, page_size: 100 });
					all = all.concat(res.items);
					tot = res.total;
					p++;
				} while (all.length < tot );
				accounts = all;
				total = tot;
				page = 1;
				pageSize = 0;
			} else {
				const res = await listBankAccounts({ page: targetPage, page_size: targetSize });
				accounts = res.items;
				total = res.total;
				page = targetPage;
				pageSize = targetSize;
			}
		} catch (e) {
			error = e instanceof Error ? e.message : t('common.loadFailed');
		} finally {
			loading = false;
		}
	}

	function openCreate() {
		editingId = null;
		form = { name: '', account_type: 'bank', iban: '', account_number: '', card_number: '', bank_name: '', opening_balance: 0, notes: '', active: true };
		showModal = true;
	}

	function openEdit(row: any) {
		editingId = row.id;
		form = {
			name: row.name ?? '',
			account_type: row.account_type ?? 'bank',
			iban: row.iban ?? '',
			account_number: row.account_number ?? '',
			card_number: row.card_number ?? '',
			bank_name: row.bank_name ?? '',
			opening_balance: row.opening_balance ?? 0,
			notes: row.notes ?? '',
			active: row.active ?? true
		};
		showModal = true;
	}

	async function handleSave() {
		try {
			if (editingId) {
				await updateBankAccount(editingId, form);
			} else {
				await createBankAccount(form);
			}
			showModal = false;
			await load();
		} catch (e) {
			error = e instanceof Error ? e.message : t('common.saveFailed');
		}
	}

	async function handleDelete(id: number) {
		if (!confirm(t('bankAccounts.confirmDelete'))) return;
		try {
			await deleteBankAccount(id);
			await load();
		} catch (e) {
			error = e instanceof Error ? e.message : t('common.deleteError');
		}
	}

</script>

{#key $locale}
<div class="max-w-5xl mx-auto space-y-6">
	<div class="flex items-center justify-between">
		<h1 class="text-2xl font-bold">{t('nav.bankAccounts')}</h1>
		<button class="btn btn-primary" onclick={openCreate}>{t('common.add')}</button>
	</div>

	{#if error}
		<ErrorBanner message={error} />
	{/if}

	{#if loading}
		<p>{t('common.loading')}</p>
	{:else if !accounts || accounts.length === 0}
		<p>{t('common.noResults')}</p>
	{:else}
		<div class="card overflow-x-auto">
			<table class="table" {@attach sortableTable}>
				<thead>
					<tr>
						<th>{t('bankAccounts.name')}</th>
						<th>{t('bankAccounts.type')}</th>
						<th>{t('bankAccounts.bank')}</th>
						<th>{t('bankAccounts.cardNumber')}</th>
						<th>{t('bankAccounts.balance')}</th>
						<th>{t('common.active')}</th>
						<th class="text-end">{t('common.actions')}</th>
					</tr>
				</thead>
				<tbody>
					{#each accounts as acc}
						<tr>
							<td class="font-medium">{acc.name}</td>
							<td>{acc.account_type}</td>
							<td>{acc.bank_name || '—'}</td>
							<td dir="ltr">{acc.card_number || '—'}</td>
							<td>{Number(acc.current_balance).toLocaleString()}</td>
							<td>
								<span class="badge {acc.active ? 'variant-filled-success' : 'variant-filled-error'}">{acc.active ? t('common.active') : t('common.inactive')}</span>
							</td>
							<td class="text-end space-x-2 rtl:space-x-reverse">
								<button class="btn btn-sm variant-soft" onclick={() => openEdit(acc)}>{t('common.edit')}</button>
								<button class="btn btn-sm variant-soft-error" onclick={() => handleDelete(acc.id)}>{t('common.delete')}</button>
							</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
		<Pagination total={pageSize === 0 ? accounts.length : total} page={page} pageSize={pageSize} onChange={(p) => load(p, pageSize)} onPageSizeChange={(s) => load(1, s)} />
	{/if}
</div>

{#if showModal}
	<div class="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
		<div class="card p-6 w-full max-w-lg space-y-4">
			<h2 class="text-xl font-semibold">{editingId ? t('bankAccounts.editTitle') : t('bankAccounts.addTitle')}</h2>
			<div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('bankAccounts.name')}</span>
					<input class="input w-full" bind:value={form.name} required />
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('bankAccounts.type')}</span>
					<select class="select w-full" bind:value={form.account_type}>
						<option value="bank">{t('bankAccounts.typeBank')}</option>
						<option value="cash">{t('bankAccounts.typeCash')}</option>
						<option value="wallet">{t('bankAccounts.typeWallet')}</option>
					</select>
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('bankAccounts.bankName')}</span>
					<input class="input w-full" bind:value={form.bank_name} />
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('bankAccounts.accountNumber')}</span>
					<input class="input w-full" bind:value={form.account_number} />
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('bankAccounts.iban')}</span>
					<input class="input w-full" bind:value={form.iban} />
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('bankAccounts.cardNumber')}</span>
					<input class="input w-full" dir="ltr" bind:value={form.card_number} />
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('bankAccounts.openingBalance')}</span>
					<input class="input w-full" type="number" bind:value={form.opening_balance} />
				</label>
			</div>
			<label class="space-y-1">
				<span class="text-sm font-medium">{t('bankAccounts.notes')}</span>
				<textarea class="textarea w-full" bind:value={form.notes}></textarea>
			</label>
			<div class="flex justify-end gap-2">
				<button class="btn variant-soft" onclick={() => (showModal = false)}>{t('common.cancel')}</button>
				<button class="btn btn-primary" onclick={handleSave}>{t('common.save')}</button>
			</div>
		</div>
	</div>
{/if}
{/key}
