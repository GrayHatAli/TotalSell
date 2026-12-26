<script lang="ts">
	import { onMount } from 'svelte';
	import { listInventoryMovements } from '$lib/api/inventory';
	import { listProducts } from '$lib/api/products';
	import { t, locale } from '$lib/i18n';
	import ErrorBanner from '$lib/components/ErrorBanner.svelte';
	import Pagination from '$lib/components/Pagination.svelte';
	import { movementLabel } from '$lib/invoiceLabels';
	import { sortableTable } from '$lib/actions/sortableTable';

	let movements: { items: any[]; total: number; page: number; page_size: number } = { items: [], total: 0, page: 1, page_size: 20 };
	let productsMap: Record<number, string> = {};
	let loading = true;
	let error = '';
	let productId = '';
	let pageSize = 20;

	async function loadMovements(targetPage = movements.page, targetSize = pageSize, pid = productId) {
		loading = true;
		try {
			if (targetSize === 0) {
				let all: any[] = [];
				let p = 1;
				let tot = 0;
				do {
					const res = await listInventoryMovements({ product_id: pid ? Number(pid) : undefined, page: p, page_size: 100 });
					all = all.concat(res.items);
					tot = res.total;
					p++;
				} while (all.length < tot );
				movements = { items: all, total: tot, page: 1, page_size: 0 };
				pageSize = 0;
			} else {
				const res = await listInventoryMovements({ product_id: pid ? Number(pid) : undefined, page: targetPage, page_size: targetSize });
				movements = res;
				pageSize = targetSize;
			}
		} catch (e) {
			error = e instanceof Error ? e.message : t('common.loadFailed');
		} finally {
			loading = false;
		}
	}

	onMount(async () => {
		const prods = await listProducts({ page: 1, page_size: 100 });
		prods.items.forEach((p: any) => (productsMap[p.id] = p.name));
		await loadMovements(1, pageSize, '');
	});

	$: if (productId !== undefined) {
		// reload when filter changes
	}
</script>

{#key $locale}
<div class="max-w-5xl mx-auto space-y-6">
	<h1 class="text-2xl font-bold">{t('inventory.title')}</h1>

	{#if error}
		<ErrorBanner message={error} />
	{/if}

	<div class="flex items-center gap-4">
		<label class="space-y-1">
			<span class="text-sm font-medium">{t('inventory.filterProduct')}</span>
			<select class="select" bind:value={productId} on:change={() => loadMovements(1, pageSize, productId)}>
				<option value="">{t('inventory.allProducts')}</option>
				{#each Object.entries(productsMap) as [id, name]}
					<option value={id}>{name}</option>
				{/each}
			</select>
		</label>
	</div>

	{#if loading}
		<p>{t('common.loading')}</p>
	{:else}
		<div class="card overflow-x-auto">
			<table class="table" use:sortableTable>
				<thead>
					<tr>
						<th>#</th>
						<th>{t('inventory.product')}</th>
						<th>{t('inventory.type')}</th>
						<th>{t('inventory.qty')}</th>
						<th>{t('inventory.unitCost')}</th>
						<th>{t('inventory.reference')}</th>
						<th>{t('inventory.note')}</th>
						<th>{t('inventory.date')}</th>
					</tr>
				</thead>
				<tbody>
					{#each movements.items as m}
						<tr>
							<td>{m.id}</td>
							<td>{productsMap[m.product_id] || m.product_id}</td>
							<td>
								<span class="badge {m.movement_type === 'IN' ? 'variant-filled-success' : m.movement_type === 'OUT' ? 'variant-filled-error' : 'variant-filled-warning'}">
									{movementLabel(m.movement_type)}
								</span>
							</td>
							<td>{Number(m.quantity).toLocaleString()}</td>
							<td>{Number(m.unit_cost).toLocaleString()}</td>
							<td>{m.reference_type || '—'} #{m.reference_id || '—'}</td>
							<td>{m.note || '—'}</td>
							<td>{m.created_at?.slice(0, 10)}</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
		<Pagination total={movements.total} page={movements.page} pageSize={pageSize} onChange={(p) => loadMovements(p, pageSize, productId)} onPageSizeChange={(s) => loadMovements(1, s, productId)} />
	{/if}
</div>
{/key}