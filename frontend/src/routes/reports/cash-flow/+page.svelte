<script lang="ts">
	import { onMount } from 'svelte';
	import { localDay } from '#lib/dates';
	import { getCashFlowReport, type CashFlowReport } from '#lib/api/reports';
	import { t, locale } from '#lib/i18n';
	import { accountName } from '#lib/accountLabels';
	import ErrorBanner from '#lib/components/ErrorBanner.svelte';
	import DateInput from '#lib/components/DateInput.svelte';
	import { sortableTable } from '#lib/actions/sortableTable';

	let fromDate = $state('');
	let toDate = $state('');
	let data: CashFlowReport | null = $state(null);
	let loading = $state(true);
	let error = $state('');

	const sourceLabels: Record<string, string> = {
		SALE_INVOICE: 'reports.sourceSaleInvoice',
		PURCHASE_INVOICE: 'reports.sourcePurchaseInvoice',
		SALE_RETURN: 'reports.sourceSaleReturn',
		PURCHASE_RETURN: 'reports.sourcePurchaseReturn',
		PAYMENT: 'reports.sourcePayment',
		OPENING: 'reports.sourceOpening',
		REVERSAL: 'reports.sourceReversal',
		ADJUSTMENT: 'reports.sourceAdjustment',
		INVENTORY_ADJUSTMENT: 'reports.sourceAdjustment',
		MANUAL: 'reports.sourceManual'
	};

	onMount(async () => {
		fromDate = `${new Date().getFullYear()}-01-01`;
		toDate = localDay();
		await load();
	});

	async function load() {
		loading = true;
		error = '';
		try {
			data = await getCashFlowReport(fromDate, toDate);
		} catch (e) {
			data = null;
			error = e instanceof Error ? e.message : t('common.loadFailed');
		} finally {
			loading = false;
		}
	}

	let cards = $derived.by(() => data
		? [
				{ label: 'reports.openingBalance', value: data.opening_balance },
				{ label: 'reports.moneyIn', value: data.inflows },
				{ label: 'reports.moneyOut', value: data.outflows },
				{ label: 'reports.closingBalance', value: data.closing_balance }
			]
		: []);
</script>

{#key $locale}
<div class="max-w-5xl mx-auto space-y-6">
	<h1 class="text-2xl font-bold">{t('reports.cashFlow')}</h1>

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
		<div class="grid grid-cols-1 sm:grid-cols-4 gap-4">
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
							<th>{t('reports.openingBalance')}</th>
							<th>{t('reports.moneyIn')}</th>
							<th>{t('reports.moneyOut')}</th>
							<th>{t('reports.closingBalance')}</th>
						</tr>
					</thead>
					<tbody>
						{#each data.accounts as account (account.account_id)}
							<tr>
								<td>{account.code} — {accountName(account)}</td>
								<td>{account.opening.toLocaleString()}</td>
								<td>{account.inflows.toLocaleString()}</td>
								<td>{account.outflows.toLocaleString()}</td>
								<td class="font-semibold">{account.closing.toLocaleString()}</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>

			<div class="card overflow-x-auto">
				<h2 class="px-4 pt-4 text-lg font-semibold">{t('reports.source')}</h2>
				<table class="table" {@attach sortableTable}>
					<thead>
						<tr>
							<th>{t('reports.source')}</th>
							<th>{t('reports.moneyIn')}</th>
							<th>{t('reports.moneyOut')}</th>
						</tr>
					</thead>
					<tbody>
						{#each data.by_source as source (source.reference_type)}
							<tr>
								<td>{sourceLabels[source.reference_type] ? t(sourceLabels[source.reference_type]) : source.reference_type}</td>
								<td>{source.inflow.toLocaleString()}</td>
								<td>{source.outflow.toLocaleString()}</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
		{/if}
	{/if}
</div>
{/key}
