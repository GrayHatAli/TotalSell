<script lang="ts">
	import { onMount } from 'svelte';
	import { listAccounts, type Account } from '#lib/api/accounts';
	import { createOpeningBalance } from '#lib/api/journalEntries';
	import { t, locale } from '#lib/i18n';
	import { accountName } from '#lib/accountLabels';
	import { formatDate } from '#lib/dates';
	import { listFiscalYears, type FiscalYear } from '#lib/api/periods';
	import ErrorBanner from '#lib/components/ErrorBanner.svelte';
	import { sortableTable } from '#lib/actions/sortableTable';

	let accounts: Account[] = $state([]);
	let fiscalYears: FiscalYear[] = $state([]);
	let fiscalYearId: number | null = $state(null);
	let values: Record<number, { debit: number; credit: number }> = $state({});
	let error = $state('');
	let saved = $state(false);

	let totalDebit = $derived(accounts.reduce((sum, a) => sum + (Number(values[a.id]?.debit) || 0), 0));
	let totalCredit = $derived(accounts.reduce((sum, a) => sum + (Number(values[a.id]?.credit) || 0), 0));
	let balanced = $derived(totalDebit > 0 && totalDebit === totalCredit);

	onMount(async () => {
		const _accs = await listAccounts({ page: 1, page_size: 100 });
		let _all = _accs.items;
		let _p = 2;
		while (_all.length < _accs.total) {
			const _r = await listAccounts({ page: _p, page_size: 100 });
			_all = _all.concat(_r.items);
			_p++;
			if (_r.items.length === 0) break;
		}
		accounts = _all;
		values = Object.fromEntries(accounts.map((a) => [a.id, { debit: 0, credit: 0 }]));
		const years = await listFiscalYears();
		fiscalYears = years;
		fiscalYearId = years.length > 0 ? (years.find((y) => !y.lock_date)?.id ?? years[years.length - 1].id) : null;
	});

	async function handleSave() {
		if (fiscalYearId === null) return;
		error = '';
		saved = false;
		const lines = accounts
			.map((a) => ({
				account_id: a.id,
				debit: Number(values[a.id]?.debit) || 0,
				credit: Number(values[a.id]?.credit) || 0
			}))
			.filter((line) => line.debit !== 0 || line.credit !== 0);
		try {
			await createOpeningBalance({ fiscal_year_id: fiscalYearId, lines });
			values = Object.fromEntries(accounts.map((a) => [a.id, { debit: 0, credit: 0 }]));
			saved = true;
		} catch (e) {
			error = e instanceof Error ? e.message : t('common.saveFailed');
		}
	}
</script>

{#key $locale}
<div class="max-w-5xl mx-auto space-y-6">
	<h1 class="text-2xl font-bold">{t('openingBalances.title')}</h1>
	<p class="text-sm text-muted">{t('openingBalances.description')}</p>

	{#if error}
		<ErrorBanner message={error} />
	{:else if saved}
		<p class="text-sm font-medium text-emerald-700">{t('openingBalances.saved')}</p>
	{/if}

	<div class="card p-6 space-y-4">
		<label class="space-y-1 max-w-80">
			<span class="text-sm font-medium">{t('openingBalances.year')}</span>
			<select class="select w-full" bind:value={fiscalYearId} disabled={fiscalYears.length === 0}>
				{#each fiscalYears as fy (fy.id)}
					<option value={fy.id}>{fy.title} ({formatDate(fy.start_date, $locale)} — {formatDate(fy.end_date, $locale)})</option>
				{/each}
			</select>
		</label>

		<div class="overflow-x-auto">
			<table class="table" {@attach sortableTable}>
				<thead>
					<tr>
						<th>{t('accounting.account')}</th>
						<th>{t('accounting.debit')}</th>
						<th>{t('accounting.credit')}</th>
					</tr>
				</thead>
				<tbody>
					{#each accounts as account (account.id)}
						<tr>
							<td>{account.code} — {accountName(account)}</td>
							<td>
								<input
									class="input w-32"
									type="number"
									min="0"
									bind:value={values[account.id].debit}
								/>
							</td>
							<td>
								<input
									class="input w-32"
									type="number"
									min="0"
									bind:value={values[account.id].credit}
								/>
							</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>

		<div class="flex flex-wrap items-center justify-between gap-4 text-sm">
			<div>{t('accounting.totalDebit')}: {totalDebit.toLocaleString()}</div>
			<div>{t('accounting.totalCredit')}: {totalCredit.toLocaleString()}</div>
			<div class={balanced ? 'text-success-700 dark:text-success-300' : 'text-error-700 dark:text-error-300'}>
				{balanced ? t('accounting.balanced') : t('accounting.notBalanced')}
			</div>
		</div>

		<div class="flex justify-end">
			<button class="btn btn-primary" disabled={!balanced || fiscalYearId === null} onclick={handleSave}>
				{t('openingBalances.save')}
			</button>
		</div>
	</div>
</div>
{/key}
