<script lang="ts">
	import { onMount } from 'svelte';
	import { getStockMovementsReport, type StockMovementsReport } from '#lib/api/reports';
	import { listProducts } from '#lib/api/products';
	import { t, locale } from '#lib/i18n';
	import { formatDateTime, localDay } from '#lib/dates';
	import ErrorBanner from '#lib/components/ErrorBanner.svelte';
	import DateInput from '#lib/components/DateInput.svelte';
	import { sortableTable } from '#lib/actions/sortableTable';

	let fromDate = $state('');
	let toDate = $state('');
	let productId = $state('');
	let products: { id: number; name: string }[] = $state([]);
	let data: StockMovementsReport | null = $state(null);
	let loading = $state(true);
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
		} catch (e) {
			error = e instanceof Error ? e.message : t('common.loadFailed');
		}
		await load();
	});

	async function load() {
		loading = true;
		error = '';
		try {
			data = await getStockMovementsReport(fromDate, toDate, productId ? Number(productId) : undefined);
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
	<h1 class="text-2xl font-bold">{t('reports.stockMovements')}</h1>

	<div class="flex flex-wrap items-end gap-4">
		<label class="space-y-1">
			<span class="text-sm font-medium">{t('reports.product')}</span>
			<select class="select" bind:value={productId}>
				<option value="">{t('reports.allProducts')}</option>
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
		<div class="grid grid-cols-1 sm:grid-cols-4 gap-4">
			<div class="card p-4">
				<h3 class="font-semibold mb-2">{t('reports.count')}</h3>
				<p class="text-xl font-mono">{data.movement_count}</p>
			</div>
			<div class="card p-4">
				<h3 class="font-semibold mb-2">{t('reports.inQuantity')}</h3>
				<p class="text-xl font-mono">{data.in_quantity.toLocaleString()}</p>
			</div>
			<div class="card p-4">
				<h3 class="font-semibold mb-2">{t('reports.outQuantity')}</h3>
				<p class="text-xl font-mono">{data.out_quantity.toLocaleString()}</p>
			</div>
			<div class="card p-4">
				<h3 class="font-semibold mb-2">{t('reports.netQuantity')}</h3>
				<p class="text-xl font-mono">{data.net_quantity.toLocaleString()}</p>
			</div>
		</div>

		{#if data.movements.length === 0}
			<p>{t('common.noResults')}</p>
		{:else}
			<div class="card overflow-x-auto">
				<table class="table" {@attach sortableTable}>
					<thead>
						<tr>
							<th>{t('invoice.date')}</th>
							<th>{t('reports.product')}</th>
							<th>{t('reports.movement')}</th>
							<th>{t('reports.qty')}</th>
							<th>{t('reports.unitCost')}</th>
							<th>{t('reports.value')}</th>
							<th>{t('reports.reference')}</th>
							<th>{t('reports.note')}</th>
						</tr>
					</thead>
					<tbody>
						{#each data.movements as row (row.id)}
							<tr>
								<td class="whitespace-nowrap">{formatDateTime(row.created_at, $locale)}</td>
								<td>{row.product_name}</td>
								<td>{typeLabels[row.movement_type] ? t(typeLabels[row.movement_type]) : row.movement_type}</td>
								<td>{row.quantity.toLocaleString()}</td>
								<td>{row.unit_cost.toLocaleString()}</td>
								<td>{row.value.toLocaleString()}</td>
								<td>{row.reference_type && sourceLabels[row.reference_type] ? t(sourceLabels[row.reference_type]) : row.reference_type || '—'}</td>
								<td>{row.note || '—'}</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
		{/if}
	{/if}
</div>
{/key}
