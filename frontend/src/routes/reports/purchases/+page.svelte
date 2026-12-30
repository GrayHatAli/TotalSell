<script lang="ts">
	import { onMount } from 'svelte';
	import { localDay } from '#lib/dates';
	import { getPurchaseReport, downloadExcel, downloadCsv } from '#lib/api/reports';
	import { t, locale } from '#lib/i18n';
	import DateInput from '#lib/components/DateInput.svelte';
	import { sortableTable } from '#lib/actions/sortableTable';

	let fromDate = $state('');
	let toDate = $state('');
	let data: any = $state(null);
	let loading = $state(true);
	let exportError = $state('');

	onMount(async () => {
		const today = localDay();
		fromDate = `${new Date().getFullYear()}-01-01`;
		toDate = today;
		await load();
	});

	async function load() {
		loading = true;
		try {
			data = await getPurchaseReport(fromDate, toDate);
		} catch (e) {
			data = null;
		} finally {
			loading = false;
		}
	}

	async function exportExcel() {
		exportError = '';
		try {
			const endpoint = `/reports/purchases/excel?from_date=${encodeURIComponent(fromDate)}&to_date=${encodeURIComponent(toDate)}`;
			await downloadExcel(endpoint, 'purchase-report.xlsx');
		} catch (e) {
			exportError = e instanceof Error ? e.message : t('reports.exportFailed');
		}
	}

	async function exportCsv() {
		exportError = '';
		try {
			const endpoint = `/reports/purchases/csv?from_date=${encodeURIComponent(fromDate)}&to_date=${encodeURIComponent(toDate)}`;
			await downloadCsv(endpoint, 'purchase-report.csv');
		} catch (e) {
			exportError = e instanceof Error ? e.message : t('reports.exportFailed');
		}
	}
</script>

{#key $locale}
<div class="max-w-5xl mx-auto space-y-6">
	<h1 class="text-2xl font-bold">{t('reports.purchases')}</h1>
	<div class="flex gap-4">
		<label class="space-y-1">
			<span class="text-sm font-medium">{t('reports.from')}</span>
			<DateInput bind:value={fromDate} />
		</label>
		<label class="space-y-1">
			<span class="text-sm font-medium">{t('reports.to')}</span>
			<DateInput bind:value={toDate} />
		</label>
		<button class="btn btn-primary mt-5" onclick={load}>{t('reports.run')}</button>
		<button class="btn btn-primary mt-5" onclick={exportExcel}>{t('reports.exportExcel')}</button>
		<button class="btn btn-primary mt-5" onclick={exportCsv}>{t('reports.exportCsv')}</button>
	</div>

	{#if exportError}
		<p class="text-sm text-error-700 dark:text-error-300">{exportError}</p>
	{/if}

	{#if loading}
		<p>{t('common.loading')}</p>
	{:else if data}
		<div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
			<div class="card p-4">
				<h3 class="font-semibold mb-2">{t('reports.totalPurchases')}</h3>
				<p class="text-xl font-mono">{Number(data.total_purchases).toLocaleString()}</p>
			</div>
			<div class="card p-4">
				<h3 class="font-semibold mb-2">{t('reports.invoices')}</h3>
				<p class="text-xl font-mono">{data.invoice_count}</p>
			</div>
		</div>

		<div class="card overflow-x-auto mt-6">
			<h3 class="font-semibold mb-4">{t('reports.bySupplier')}</h3>
			<table class="table" {@attach sortableTable}>
				<thead><tr><th>{t('purchases.supplier')}</th><th>{t('reports.total')}</th><th>{t('reports.count')}</th></tr></thead>
				<tbody>
					{#each data.by_supplier as row}
						<tr><td>{row.name}</td><td>{Number(row.total).toLocaleString()}</td><td>{row.count}</td></tr>
					{/each}
				</tbody>
			</table>
		</div>
	{/if}
</div>
{/key}