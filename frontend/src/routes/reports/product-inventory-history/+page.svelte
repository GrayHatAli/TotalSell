<script lang="ts">
	import { onMount } from 'svelte';
	import {
		getProductStockHistoryReport,
		type ProductStockHistoryReport
	} from '#lib/api/reports';
	import { listProducts } from '#lib/api/products';
	import { t, locale } from '#lib/i18n';
	import { formatDate, formatDateTime, localDay } from '#lib/dates';
	import ErrorBanner from '#lib/components/ErrorBanner.svelte';
	import DateInput from '#lib/components/DateInput.svelte';
	import LineChart from '#lib/components/LineChart.svelte';
	import { sortableTable } from '#lib/actions/sortableTable';

	let fromDate = $state('');
	let toDate = $state('');
	let productId = $state('');
	let products: { id: number; name: string }[] = $state([]);
	let data: ProductStockHistoryReport | null = $state(null);
	let loading = $state(false);
	let error = $state('');

	const sourceLabels: Record<string, string> = {
		SALE_INVOICE: 'reports.sourceSaleInvoice',
		PURCHASE_INVOICE: 'reports.sourcePurchaseInvoice',
		SALE_RETURN: 'reports.sourceSaleReturn',
		PURCHASE_RETURN: 'reports.sourcePurchaseReturn',
		ADJUSTMENT: 'reports.sourceAdjustment'
	};

	const typeLabels: Record<string, string> = {
		IN: 'reports.movementIn',
		OUT: 'reports.movementOut',
		ADJ: 'reports.movementAdj'
	};

	onMount(async () => {
		fromDate = `${new Date().getFullYear()}-01-01`;
		toDate = localDay();
		try {
			const list = await listProducts({ page: 1, page_size: 200 });
			products = list.items;
			if (products.length && !productId) {
				productId = String(products[0].id);
				await load();
			}
		} catch (e) {
			error = e instanceof Error ? e.message : t('common.loadFailed');
		}
	});

	async function load() {
		if (!productId) {
			data = null;
			return;
		}
		loading = true;
		error = '';
		try {
			data = await getProductStockHistoryReport(Number(productId), fromDate, toDate);
		} catch (e) {
			data = null;
			error = e instanceof Error ? e.message : t('common.loadFailed');
		} finally {
			loading = false;
		}
	}

	let chartPoints =
		$derived.by(() => data && data.points.length > 0
			? [
					...(data.from_date
						? [{ x: data.from_date, y: data.opening_quantity }]
						: []),
					...data.points.map((p) => ({ x: p.date || '', y: p.balance }))
				]
			: []);
	let chartSeries = $derived([
		{ name: t('reports.stockLevel'), color: '#7c3aed', points: chartPoints }
	]);
</script>

{#key $locale}
<div class="max-w-5xl mx-auto space-y-6">
	<h1 class="text-2xl font-bold">{t('reports.productInventoryHistory')}</h1>

	<div class="flex flex-wrap items-end gap-4">
		<label class="space-y-1">
			<span class="text-sm font-medium">{t('reports.product')}</span>
			<select class="select" bind:value={productId} onchange={load}>
				{#each products as product (product.id)}
					<option value={product.id}>{product.name}</option>
				{/each}
			</select>
		</label>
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
			<div class="card p-4">
				<h3 class="font-semibold mb-2">{t('reports.openingQuantity')}</h3>
				<p class="text-xl font-mono">{data.opening_quantity.toLocaleString()}</p>
			</div>
			<div class="card p-4">
				<h3 class="font-semibold mb-2">{t('reports.netQuantity')}</h3>
				<p class="text-xl font-mono">{data.net_change.toLocaleString()}</p>
			</div>
			<div class="card p-4">
				<h3 class="font-semibold mb-2">{t('reports.closingQuantity')}</h3>
				<p class="text-xl font-mono">{data.closing_quantity.toLocaleString()}</p>
			</div>
		</div>

		<div class="card p-4">
			<h2 class="font-semibold mb-2">{t('reports.chart')}</h2>
			{#if chartPoints.length === 0}
				<p class="text-sm text-gray-500 dark:text-gray-400">{t('reports.noStockHistory')}</p>
			{:else}
				<LineChart series={chartSeries} xLabel={(iso) => formatDate(iso, $locale)} />
			{/if}
		</div>

		{#if data.points.length === 0}
			<p>{t('reports.noStockHistory')}</p>
		{:else}
			<div class="card overflow-x-auto">
				<table class="table" {@attach sortableTable}>
					<thead>
						<tr>
							<th>{t('invoice.date')}</th>
							<th>{t('reports.movement')}</th>
							<th>{t('reports.quantityChange')}</th>
							<th>{t('reports.balance')}</th>
							<th>{t('reports.source')}</th>
							<th>{t('reports.note')}</th>
						</tr>
					</thead>
					<tbody>
						{#each data.points as row (row.id)}
							<tr>
								<td class="whitespace-nowrap">{formatDateTime(row.date, $locale)}</td>
								<td>{typeLabels[row.movement_type] ? t(typeLabels[row.movement_type]) : row.movement_type}</td>
								<td class="font-mono" dir="ltr">{row.quantity_change > 0 ? '+' : ''}{row.quantity_change.toLocaleString()}</td>
								<td class="font-mono">{row.balance.toLocaleString()}</td>
								<td>{row.reference_type && sourceLabels[row.reference_type] ? t(sourceLabels[row.reference_type]) : row.reference_type || '—'}</td>
								<td>{row.note || '—'}</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
		{/if}
	{:else}
		<p>{t('reports.selectProductFirst')}</p>
	{/if}
</div>
{/key}
