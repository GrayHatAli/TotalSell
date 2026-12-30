<script lang="ts">
	import { onMount } from 'svelte';
	import { listPayments, createPayment } from '#lib/api/payments';
	import { listBankAccounts } from '#lib/api/bankAccounts';
	import { listSupplierBankAccounts, type SupplierBankAccount } from '#lib/api/supplierBankAccounts';
	import { t, locale } from '#lib/i18n';
	import { formatDate } from '#lib/dates';
	import ErrorBanner from '#lib/components/ErrorBanner.svelte';
	import Pagination from '#lib/components/Pagination.svelte';
	import DateInput from '#lib/components/DateInput.svelte';
	import { sortableTable } from '#lib/actions/sortableTable';

	let payments: { items: any[]; total: number; page: number; page_size: number } = $state({ items: [], total: 0, page: 1, page_size: 20 });
	let pageSize = $state(20);
	let accounts: any[] = $state([]);
	let supplierAccounts: SupplierBankAccount[] = $state([]);
	let activeSupplierAccounts = $derived(supplierAccounts.filter((acc) => acc.active));

	async function loadPayments(targetPage = payments.page, targetSize = pageSize) {
		loading = true;
		try {
			if (targetSize === 0) {
				let all: any[] = [];
				let p = 1;
				let tot = 0;
				do {
					const res = await listPayments({ page: p, page_size: 100 });
					all = all.concat(res.items);
					tot = res.total;
					p++;
				} while (all.length < tot );
				payments = { items: all, total: tot, page: 1, page_size: 0 };
				pageSize = 0;
			} else {
				const res = await listPayments({ page: targetPage, page_size: targetSize });
				payments = res;
				pageSize = targetSize;
			}
		} catch (e) {
			error = e instanceof Error ? e.message : t('common.loadFailed');
		} finally {
			loading = false;
		}
	}
	let loading = $state(true);
	let error = $state('');
	let page = 1;

	let showModal = $state(false);
	let form = $state({
		reference_type: 'SALE',
		reference_id: 0,
		amount: 0,
		method: 'cash',
		bank_account_id: undefined as number | undefined,
		supplier_bank_account_id: undefined as number | undefined,
		date: new Date().toISOString().slice(0, 10),
		note: '',
	});

	onMount(async () => {
		await loadPayments(1, pageSize);
		accounts = (await listBankAccounts()).items;
		try {
			supplierAccounts = await listSupplierBankAccounts();
		} catch {
			supplierAccounts = [];
		}
		loading = false;
	});

	async function handleSave() {
		try {
			await createPayment({
				reference_type: form.reference_type,
				reference_id: Number(form.reference_id),
				amount: Number(form.amount),
				method: form.method,
				bank_account_id: form.bank_account_id,
				supplier_bank_account_id: form.supplier_bank_account_id || undefined,
				date: form.date,
				note: form.note || undefined,
			});
			showModal = false;
			await loadPayments(payments.page, pageSize);
		} catch (e) {
			error = e instanceof Error ? e.message : t('payments.createFailed');
		}
	}
</script>

{#key $locale}
<div class="max-w-5xl mx-auto space-y-6">
	<div class="flex items-center justify-between">
		<h1 class="text-2xl font-bold">{t('nav.payments')}</h1>
		<button class="btn btn-primary" onclick={() => (showModal = true)}>{t('common.add')}</button>
	</div>

	{#if error}
		<ErrorBanner message={error} />
	{/if}

	{#if loading}
		<p>{t('common.loading')}</p>
	{:else}
		<div class="card overflow-x-auto">
			<table class="table" {@attach sortableTable}>
				<thead>
					<tr>
						<th>#</th>
						<th>{t('payments.refType')}</th>
						<th>{t('payments.refId')}</th>
						<th>{t('payments.amount')}</th>
						<th>{t('payments.method')}</th>
						<th>{t('payments.account')}</th>
						<th>{t('payments.supplierAccount')}</th>
						<th>{t('payments.date')}</th>
					</tr>
				</thead>
				<tbody>
				{#each payments.items as p}
					<tr>
						<td>{p.id}</td>
						<td>{p.reference_type}</td>
						<td>{p.reference_id}</td>
						<td>{Number(p.amount).toLocaleString()}</td>
						<td>{p.method}</td>
						<td>{accounts.find((a) => a.id === p.bank_account_id)?.name || '—'}</td>
						<td>{(() => {
							const sa = supplierAccounts.find((a) => a.id === p.supplier_bank_account_id);
							if (!sa) return '—';
							return `${sa.name}${sa.card_number ? ' — ' + sa.card_number : sa.account_number ? ' — ' + sa.account_number : ''}`;
						})()}</td>
						<td>{formatDate(p.date, $locale)}</td>
					</tr>
				{/each}
				</tbody>
			</table>
		</div>
		<Pagination total={payments.total} page={payments.page} pageSize={pageSize} onChange={(p) => loadPayments(p, pageSize)} onPageSizeChange={(s) => loadPayments(1, s)} />
	{/if}
</div>

{#if showModal}
	<div class="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
		<div class="card p-6 w-full max-w-lg space-y-4">
			<h2 class="text-xl font-semibold">{t('payments.add')}</h2>
			<div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('payments.refType')}</span>
					<select class="select w-full" bind:value={form.reference_type}>
						<option value="SALE">{t('payments.sale')}</option>
						<option value="PURCHASE">{t('payments.purchase')}</option>
					</select>
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('payments.refId')}</span>
					<input class="input w-full" type="number" bind:value={form.reference_id} min="1" />
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('payments.amount')}</span>
					<input class="input w-full" type="number" bind:value={form.amount} min="0" step="1000" />
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('payments.method')}</span>
					<select class="select w-full" bind:value={form.method}>
						<option value="cash">{t('payments.cash')}</option>
						<option value="bank">{t('payments.bank')}</option>
					</select>
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('payments.bankAccount')}</span>
					<select class="select w-full" bind:value={form.bank_account_id}>
						<option value={undefined}>{t('payments.none')}</option>
						{#each accounts as a}
							<option value={a.id}>{a.name}</option>
						{/each}
					</select>
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('payments.supplierAccount')}</span>
					<select class="select w-full" bind:value={form.supplier_bank_account_id}>
						<option value={undefined}>{t('payments.none')}</option>
						{#each activeSupplierAccounts as acc}
							<option value={acc.id}>
								{acc.supplier_name ? acc.supplier_name + ' — ' : ''}{acc.name}{acc.card_number ? ` (${acc.card_number})` : acc.account_number ? ` (${acc.account_number})` : ''}
							</option>
						{/each}
					</select>
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('payments.date')}</span>
					<DateInput bind:value={form.date} required fullWidth />
				</label>
			</div>
			<label class="space-y-1">
				<span class="text-sm font-medium">{t('payments.note')}</span>
				<textarea class="textarea w-full" bind:value={form.note}></textarea>
			</label>
			<div class="flex justify-end gap-2">
				<button class="btn variant-soft" onclick={() => (showModal = false)}>{t('common.cancel')}</button>
				<button class="btn btn-primary" onclick={handleSave}>{t('common.save')}</button>
			</div>
		</div>
	</div>
{/if}
{/key}
