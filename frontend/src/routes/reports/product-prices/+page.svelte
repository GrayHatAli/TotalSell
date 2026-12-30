<script lang="ts">
	import { onMount } from 'svelte';
	import {
		getProductPriceHistoryReport,
		type ProductPriceHistoryReport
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
	let data: ProductPriceHistoryReport | null = $state(null);
	let loading = $state(false);
	let error = $state('');

	const sourceLabels: Record<string, string> = {
		PRODUCT_CREATE: 'reports.sourceProductCreate',
		PRODUCT_UPDATE: 'reports.sourceProductUpdate',
		PURCHASE_INVOICE: 'reports.sourcePurchaseInvoice',
		SALE_INVOICE: 'reports.sourceSaleInvoice'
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
			data = await getProductPriceHistoryReport(Number(productId), fromDate, toDate);
		} catch (e) {
			data = null;
			error = e instanceof Error ? e.message : t('common.loadFailed');
		} finally {
			loading = false;
		}
	}

	let purchaseSeries = $derived.by(() => data
		? [{ name: t('reports.purchasePrice'), color: '#2563eb', points: data.purchase_history.map((p) => ({ x: p.date || '', y: p.price })) }]
		: []);
	let saleSeries = $derived.by(() => data
		? [{ name: t('reports.salePrice'), color: '#16a34a', points: data.sale_history.map((p) => ({ x: p.date || '', y: p.price })) }]
		: []);
	let chartSeries = $derived([...purchaseSeries, ...saleSeries].filter((s) => s.points.length > 0));
	let events = $derived.by(() => data
		? [
				...data.purchase_history.map((p) => ({ ...p, type: 'purchase' as const })),
				...data.sale_history.map((p) => ({ ...p, type: 'sale' as const }))
			].sort((a, b) => (b.date || '').localeCompare(a.date || ''))
		: []);
</script>

{#key $locale}
<div class="max-w-5xl mx-auto space-y-6">
	<h1 class="text-2xl font-bold">{t('reports.productPriceHistory')}</h1>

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
		<div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
			<div class="card p-4">
				<h3 class="font-semibold mb-2">{t('reports.currentCost')}</h3>
				<p class="text-xl font-mono">{data.product.cost_price.toLocaleString()}</p>
			</div>
			<div class="card p-4">
				<h3 class="font-semibold mb-2">{t('reports.currentSale')}</h3>
				<p class="text-xl font-mono">{data.product.sale_price.toLocaleString()}</p>
			</div>
		</div>

		<div class="card p-4">
			<h2 class="font-semibold mb-2">{t('reports.chart')}</h2>
			{#if chartSeries.length === 0}
				<p class="text-sm text-gray-500 dark:text-gray-400">{t('reports.noPriceHistory')}</p>
			{:else}
				<LineChart series={chartSeries} xLabel={(iso) => formatDate(iso, $locale)} />
			{/if}
		</div>

		{#if events.length > 0}
			<div class="card overflow-x-auto">
				<table class="table" {@attach sortableTable}>
					<thead>
						<tr>
							<th>{t('invoice.date')}</th>
							<th>{t('reports.priceType')}</th>
							<th>{t('reports.priceChange')}</th>
							<th>{t('reports.source')}</th>
						</tr>
					</thead>
					<tbody>
						{#each events as ev (ev.type + '-' + ev.id)}
							<tr>
								<td class="whitespace-nowrap">{formatDateTime(ev.date, $locale)}</td>
								<td>{ev.type === 'purchase' ? t('reports.priceTypePurchase') : t('reports.priceTypeSale')}</td>
								<td class="font-mono">{ev.price.toLocaleString()}</td>
								<td>{sourceLabels[ev.source_type] ? t(sourceLabels[ev.source_type]) : ev.source_type}</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
		{:else}
			<p>{t('reports.noPriceHistory')}</p>
		{/if}
	{:else}
		<p>{t('reports.selectProductFirst')}</p>
	{/if}
</div>
{/key}
