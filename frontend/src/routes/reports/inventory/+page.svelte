<script lang="ts">
	import { onMount } from 'svelte';
	import { getInventoryReport, downloadExcel, downloadCsv } from '#lib/api/reports';
	import { t, locale } from '#lib/i18n';
	import { formatDate } from '#lib/dates';
	import { sortableTable } from '#lib/actions/sortableTable';

	let data: any = $state(null);
	let loading = $state(true);
	let exportError = $state('');

	onMount(async () => {
		try {
			data = await getInventoryReport();
		} catch (e) {
			data = null;
		} finally {
			loading = false;
		}
	});

	async function exportExcel() {
		exportError = '';
		try {
			await downloadExcel('/reports/inventory/excel', 'inventory-report.xlsx');
		} catch (e) {
			exportError = e instanceof Error ? e.message : t('reports.exportFailed');
		}
	}

	async function exportCsv() {
		exportError = '';
		try {
			await downloadCsv('/reports/inventory/csv', 'inventory-report.csv');
		} catch (e) {
			exportError = e instanceof Error ? e.message : t('reports.exportFailed');
		}
	}
</script>

{#key $locale}
<div class="max-w-5xl mx-auto space-y-6">
	<h1 class="text-2xl font-bold">{t('reports.inventory')}</h1>

	{#if loading}
		<p>{t('common.loading')}</p>
	{:else if data}
		<div class="card p-4 mb-4 flex flex-wrap gap-6">
			<p>{t('reports.lowStockItems')} <strong class={data.low_stock_count > 0 ? 'text-error-700 dark:text-error-300' : ''}>{data.low_stock_count}</strong></p>
			<p>{t('reports.totalStockValue')} <strong>{Number(data.total_stock_value).toLocaleString()}</strong></p>
		</div>

		<div class="card overflow-x-auto">
			<table class="table" {@attach sortableTable}>
				<thead>
					<tr>
						<th>{t('reports.product')}</th>
						<th>{t('reports.sku')}</th>
						<th>{t('reports.stock')}</th>
						<th>{t('reports.stockValue')}</th>
						<th>{t('reports.minStock')}</th>
						<th>{t('reports.lots')}</th>
						<th>{t('reports.lowStock')}</th>
					</tr>
				</thead>
				<tbody>
					{#each data.items as item}
						<tr>
							<td>{item.name}</td>
							<td>{item.sku || '—'}</td>
							<td>{Number(item.stock).toLocaleString()}</td>
							<td>{Number(item.stock_value).toLocaleString()}</td>
							<td>{Number(item.min_stock).toLocaleString()}</td>
							<td>
								{#if item.lots && item.lots.length > 0}
									<div class="space-y-0.5 text-xs">
										{#each item.lots as lot}
											<div>
												{Number(lot.remaining_quantity).toLocaleString()} × {Number(lot.unit_cost).toLocaleString()}{#if lot.batch_number}<span class="text-muted"> ({lot.batch_number})</span>{/if}{#if lot.expiry_date}<span class="text-muted"> — {t('invoice.expiryDate')}: {formatDate(lot.expiry_date.slice(0, 10), $locale)}</span>{/if}
											</div>
										{/each}
									</div>
								{:else}
									—
								{/if}
							</td>
							<td>
								<span class="badge {item.low_stock ? 'variant-filled-error' : 'variant-filled-success'}">
									{item.low_stock ? t('reports.yes') : t('reports.no')}
								</span>
							</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>

		<div class="mt-4">
			<button class="btn btn-primary" onclick={exportExcel}>{t('reports.exportExcel')}</button>
			<button class="btn btn-primary" onclick={exportCsv}>{t('reports.exportCsv')}</button>
			{#if exportError}
				<p class="mt-2 text-sm text-error-700 dark:text-error-300">{exportError}</p>
			{/if}
		</div>
	{/if}
</div>
{/key}