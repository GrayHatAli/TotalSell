<script lang="ts">
	import { onMount } from 'svelte';
	import { listAccounts, type Account } from '$lib/api/accounts';
	import { createOpeningBalance } from '$lib/api/journalEntries';
	import { t, locale } from '$lib/i18n';
	import ErrorBanner from '$lib/components/ErrorBanner.svelte';

	let accounts: Account[] = [];
	let year = new Date().getFullYear();
	let values: Record<number, { debit: number; credit: number }> = {};
	let error = '';
	let saved = false;

	$: totalDebit = accounts.reduce((sum, a) => sum + (Number(values[a.id]?.debit) || 0), 0);
	$: totalCredit = accounts.reduce((sum, a) => sum + (Number(values[a.id]?.credit) || 0), 0);
	$: balanced = totalDebit > 0 && totalDebit === totalCredit;

	onMount(async () => {
		accounts = await listAccounts();
		values = Object.fromEntries(accounts.map((a) => [a.id, { debit: 0, credit: 0 }]));
	});

	async function handleSave() {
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
			await createOpeningBalance({ year, lines });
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
		<label class="space-y-1 max-w-40">
			<span class="text-sm font-medium">{t('openingBalances.year')}</span>
			<input class="input w-full" type="number" min="2000" max="2100" bind:value={year} />
		</label>

		<div class="overflow-x-auto">
			<table class="table">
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
							<td>{account.code} — {account.name}</td>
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
			<button class="btn btn-primary" disabled={!balanced} on:click={handleSave}>
				{t('openingBalances.save')}
			</button>
		</div>
	</div>
</div>
{/key}
