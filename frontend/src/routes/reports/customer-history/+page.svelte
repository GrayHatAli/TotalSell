<script lang="ts">
	import { onMount } from 'svelte';
	import { getCustomerHistoryReport, type CustomerHistoryReport } from '#lib/api/reports';
	import { listCustomers } from '#lib/api/customers';
	import { t, locale } from '#lib/i18n';
	import { formatDate, localDay } from '#lib/dates';
	import ErrorBanner from '#lib/components/ErrorBanner.svelte';
	import DateInput from '#lib/components/DateInput.svelte';
	import SearchSelect from '#lib/components/SearchSelect.svelte';
	import { sortableTable } from '#lib/actions/sortableTable';

	let customerId: number | null = $state(null);
	let options: { id: number; label: string }[] = $state([]);
	let fromDate = $state('');
	let toDate = $state('');
	let data: CustomerHistoryReport | null = $state(null);
	let loading = $state(false);
	let error = $state('');

	onMount(async () => {
		fromDate = `${new Date().getFullYear()}-01-01`;
		toDate = localDay();
		try {
			const customers = await listCustomers({ page: 1, page_size: 200 });
			options = customers.items.map((customer) => ({ id: customer.id, label: customer.name }));
		} catch (e) {
			error = e instanceof Error ? e.message : t('common.loadFailed');
		}
	});

	async function load() {
		if (customerId === null) return;
		loading = true;
		error = '';
		try {
			data = await getCustomerHistoryReport(customerId, fromDate, toDate);
		} catch (e) {
			data = null;
			error = e instanceof Error ? e.message : t('common.loadFailed');
		} finally {
			loading = false;
		}
	}
</script>

{#key $locale}
<div class="max-w-5xl mx-auto space-y-6">
	<h1 class="text-2xl font-bold">{t('reports.customerHistory')}</h1>

	<div class="flex flex-wrap items-end gap-4">
		<label class="space-y-1 min-w-56">
			<span class="text-sm font-medium">{t('reports.customer')}</span>
			<SearchSelect bind:value={customerId} {options} placeholder={t('reports.selectCustomer')} />
		</label>
		<label class="space-y-1">
			<span class="text-sm font-medium">{t('reports.from')}</span>
			<DateInput bind:value={fromDate} />
		</label>
		<label class="space-y-1">
			<span class="text-sm font-medium">{t('reports.to')}</span>
			<DateInput bind:value={toDate} />
		</label>
		<button class="btn btn-primary" disabled={customerId === null} onclick={load}>{t('reports.run')}</button>
	</div>

	{#if error}
		<ErrorBanner message={error} />
	{:else if loading}
		<p>{t('common.loading')}</p>
	{:else if data}
		<div class="grid grid-cols-1 sm:grid-cols-4 gap-4">
			<div class="card p-4">
				<h3 class="font-semibold mb-2">{t('reports.customer')}</h3>
				<p class="text-lg">{data.customer.name}</p>
			</div>
			<div class="card p-4">
				<h3 class="font-semibold mb-2">{t('reports.invoices')}</h3>
				<p class="text-xl font-mono">{data.invoice_count}</p>
			</div>
			<div class="card p-4">
				<h3 class="font-semibold mb-2">{t('reports.total')}</h3>
				<p class="text-xl font-mono">{data.total.toLocaleString()}</p>
			</div>
			<div class="card p-4">
				<h3 class="font-semibold mb-2">{t('reports.net')}</h3>
				<p class="text-xl font-mono">{data.net.toLocaleString()}</p>
			</div>
		</div>

		{#if data.invoices.length === 0}
			<p>{t('common.noResults')}</p>
		{:else}
			<div class="card overflow-x-auto">
				<table class="table" {@attach sortableTable}>
					<thead>
						<tr>
							<th>{t('invoice.number')}</th>
							<th>{t('invoice.date')}</th>
							<th>{t('reports.total')}</th>
							<th>{t('reports.returned')}</th>
							<th>{t('reports.net')}</th>
						</tr>
					</thead>
					<tbody>
						{#each data.invoices as invoice (invoice.invoice_id)}
							<tr>
								<td>{invoice.number}</td>
								<td>{formatDate(invoice.date, $locale)}</td>
								<td>{invoice.total.toLocaleString()}</td>
								<td>{invoice.returned.toLocaleString()}</td>
								<td class="font-semibold">{invoice.net.toLocaleString()}</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
		{/if}
	{/if}
</div>
{/key}
