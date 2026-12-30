<script lang="ts">
	import { onMount } from 'svelte';
	import { localDay } from '#lib/dates';
	import { getTaxSummaryReport, type TaxSummaryReport } from '#lib/api/reports';
	import { t, locale } from '#lib/i18n';
	import { accountName } from '#lib/accountLabels';
	import ErrorBanner from '#lib/components/ErrorBanner.svelte';
	import DateInput from '#lib/components/DateInput.svelte';
	import { sortableTable } from '#lib/actions/sortableTable';

	let fromDate = $state('');
	let toDate = $state('');
	let data: TaxSummaryReport | null = $state(null);
	let loading = $state(true);
	let error = $state('');

	onMount(async () => {
		fromDate = `${new Date().getFullYear()}-01-01`;
		toDate = localDay();
		await load();
	});

	async function load() {
		loading = true;
		error = '';
		try {
			data = await getTaxSummaryReport(fromDate, toDate);
		} catch (e) {
			data = null;
			error = e instanceof Error ? e.message : t('common.loadFailed');
		} finally {
			loading = false;
		}
	}

	let cards = $derived.by(() => data
		? [
				{ label: 'reports.taxCollected', value: data.tax_collected },
				{ label: 'reports.taxPaid', value: data.tax_paid },
				{ label: 'reports.netTax', value: data.net_payable }
			]
		: []);
</script>

{#key $locale}
<div class="max-w-5xl mx-auto space-y-6">
	<h1 class="text-2xl font-bold">{t('reports.taxSummary')}</h1>

	<div class="flex flex-wrap items-end gap-4">
		<label class="space-y-1">
			<span class="text-sm font-medium">{t('reports.from')}</span>
			<DateInput bind:value={fromDate} />
		</label>
		<label class="space-y-1">
			<span class="text-sm font-medium">{t('reports.to')}</span>
			<DateInput bind:value={toDate} />
		</label>
		<button class="btn btn-primary" onclick={load}>{t('reports.run')}</button>
	</div>

	{#if error}
		<ErrorBanner message={error} />
	{:else if loading}
		<p>{t('common.loading')}</p>
	{:else if data}
		<div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
			{#each cards as card}
				<div class="card p-4">
					<h3 class="font-semibold mb-2">{t(card.label)}</h3>
					<p class="text-xl font-mono">{card.value.toLocaleString()}</p>
				</div>
			{/each}
		</div>

		{#if data.accounts.length === 0}
			<p>{t('common.noResults')}</p>
		{:else}
			<div class="card overflow-x-auto">
				<h2 class="px-4 pt-4 text-lg font-semibold">{t('reports.account')}</h2>
				<table class="table" {@attach sortableTable}>
					<thead>
						<tr>
							<th>{t('reports.account')}</th>
							<th>{t('accounting.debit')}</th>
							<th>{t('accounting.credit')}</th>
						</tr>
					</thead>
					<tbody>
						{#each data.accounts as account (account.code)}
							<tr>
								<td>{account.code} — {accountName(account)}</td>
								<td>{account.debit.toLocaleString()}</td>
								<td>{account.credit.toLocaleString()}</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
		{/if}
	{/if}
</div>
{/key}
