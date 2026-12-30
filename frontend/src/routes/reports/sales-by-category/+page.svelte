<script lang="ts">
	import { onMount } from 'svelte';
	import { localDay } from '#lib/dates';
	import { getSalesByCategoryReport, type SalesByCategoryReport } from '#lib/api/reports';
	import { t, locale } from '#lib/i18n';
	import ErrorBanner from '#lib/components/ErrorBanner.svelte';
	import DateInput from '#lib/components/DateInput.svelte';
	import { sortableTable } from '#lib/actions/sortableTable';

	let fromDate = $state('');
	let toDate = $state('');
	let data: SalesByCategoryReport | null = $state(null);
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
			data = await getSalesByCategoryReport(fromDate, toDate);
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
	<h1 class="text-2xl font-bold">{t('reports.salesByCategory')}</h1>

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
		<div class="card p-4 max-w-sm">
			<h3 class="font-semibold mb-2">{t('reports.totalRevenue')}</h3>
			<p class="text-xl font-mono">{data.total_revenue.toLocaleString()}</p>
		</div>

		{#if data.by_category.length === 0}
			<p>{t('common.noResults')}</p>
		{:else}
			<div class="card overflow-x-auto">
				<table class="table" {@attach sortableTable}>
					<thead>
						<tr>
							<th>{t('reports.category')}</th>
							<th>{t('reports.total')}</th>
							<th>{t('reports.qty')}</th>
						</tr>
					</thead>
					<tbody>
						{#each data.by_category as row (row.category_id)}
							<tr>
								<td>{row.name}</td>
								<td>{row.total.toLocaleString()}</td>
								<td>{row.quantity.toLocaleString()}</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
		{/if}
	{/if}
</div>
{/key}
