<script lang="ts">
	import { onMount } from 'svelte';
	import {
		createStockTransfer,
		createWarehouse,
		deleteStockTransfer,
		deleteWarehouse,
		getStockTransfer,
		listStockTransfers,
		listWarehouses,
		updateStockTransfer,
		updateWarehouse,
		type StockTransfer,
		type Warehouse
	} from '#lib/api/inventory';
	import { listProducts } from '#lib/api/products';
	import { currentUser } from '#lib/stores/auth';
	import { t, locale } from '#lib/i18n';
	import { formatDate, localDay } from '#lib/dates';
	import ErrorBanner from '#lib/components/ErrorBanner.svelte';
	import Pagination from '#lib/components/Pagination.svelte';
	import DateInput from '#lib/components/DateInput.svelte';
	import { sortableTable } from '#lib/actions/sortableTable';

	let tab = $state<'transfers' | 'warehouses'>('transfers');
	let transfers: { items: StockTransfer[]; total: number; page: number; page_size: number } = $state({ items: [], total: 0, page: 1, page_size: 20 });
	let warehouses: Warehouse[] = $state([]);
	let products: { id: number; name: string }[] = $state([]);
	let loading = $state(true);
	let error = $state('');
	let transferError = $state('');
	let pageSize = $state(20);
	let filters = $state({ transfer_type: '', warehouse_id: '', search: '' });

	let showTransferModal = $state(false);
	let editingTransfer: StockTransfer | null = $state(null);
	let transferErrorModal = $state('');
	let savingTransfer = $state(false);
	let transferForm = $state({
		transfer_type: 'IN' as 'IN' | 'OUT',
		warehouse_id: '' as string | number,
		date: localDay(),
		reference_number: '',
		note: '',
		items: [] as { product_id: string | number; quantity: number; unit_cost: number; batch_number: string; note: string }[]
	});

	let showWarehouseModal = $state(false);
	let editingWarehouse: Warehouse | null = $state(null);
	let warehouseError = $state('');
	let savingWarehouse = $state(false);
	let warehouseForm = $state({ name: '', code: '', address: '', note: '', active: true });

	function isAuto(): boolean {
		const transfer = editingTransfer;
		return transfer !== null && transfer.source_type !== 'MANUAL';
	}

	let isAutoTransfer = $derived(isAuto());
	let activeWarehouses = $derived(warehouses.filter((w) => w.active));

	async function loadTransfers(targetPage = transfers.page, targetSize = pageSize) {
		loading = true;
		error = '';
		try {
			const res = await listStockTransfers({
				page: targetPage,
				page_size: targetSize,
				transfer_type: filters.transfer_type || undefined,
				warehouse_id: filters.warehouse_id || undefined,
				search: filters.search || undefined
			});
			transfers = res;
			pageSize = targetSize;
		} catch (e) {
			error = e instanceof Error ? e.message : t('common.loadFailed');
		} finally {
			loading = false;
		}
	}

	async function loadWarehouses() {
		try {
			warehouses = await listWarehouses(true);
		} catch (e) {
			error = e instanceof Error ? e.message : t('common.loadFailed');
		}
	}

	onMount(async () => {
		try {
			const prods = await listProducts({ page: 1, page_size: 200 });
			products = prods.items.map((p: any) => ({ id: p.id, name: p.name }));
		} catch {
			products = [];
		}
		await loadWarehouses();
		await loadTransfers(1, pageSize);
	});

	function openNewTransfer(type: 'IN' | 'OUT') {
		editingTransfer = null;
		transferErrorModal = '';
		transferForm = {
			transfer_type: type,
			warehouse_id: activeWarehouses[0]?.id ?? '',
			date: localDay(),
			reference_number: '',
			note: '',
			items: [{ product_id: '', quantity: 1, unit_cost: 0, batch_number: '', note: '' }]
		};
		showTransferModal = true;
	}

	async function openEditTransfer(transfer: StockTransfer) {
		transferErrorModal = '';
		try {
			const detail = await getStockTransfer(transfer.id);
			editingTransfer = detail;
			transferForm = {
				transfer_type: detail.transfer_type,
				warehouse_id: detail.warehouse_id,
				date: (detail.date || localDay()).slice(0, 10),
				reference_number: detail.reference_number ?? '',
				note: detail.note ?? '',
				items: (detail.items || []).map((item) => ({
					product_id: item.product_id ?? '',
					quantity: Number(item.quantity),
					unit_cost: Number(item.unit_cost),
					batch_number: item.batch_number ?? '',
					note: item.note ?? ''
				}))
			};
			if (transferForm.items.length === 0) {
				transferForm.items = [{ product_id: '', quantity: 1, unit_cost: 0, batch_number: '', note: '' }];
			}
			showTransferModal = true;
		} catch (e) {
			error = e instanceof Error ? e.message : t('common.loadFailed');
		}
	}

	function addTransferItem() {
		transferForm.items = [...transferForm.items, { product_id: '', quantity: 1, unit_cost: 0, batch_number: '', note: '' }];
	}

	function removeTransferItem(index: number) {
		transferForm.items = transferForm.items.filter((_, i) => i !== index);
	}

	function buildItems() {
		return transferForm.items
			.filter((item) => item.product_id !== '' && Number(item.product_id) > 0)
			.map((item) => ({
				product_id: Number(item.product_id),
				quantity: Number(item.quantity),
				unit_cost: Number(item.unit_cost) || 0,
				batch_number: item.batch_number.trim() || null,
				note: item.note.trim() || null
			}));
	}

	async function handleSaveTransfer() {
		transferErrorModal = '';
		const items = buildItems();
		if (!isAutoTransfer && items.length === 0) {
			transferErrorModal = t('inventory.noItems');
			return;
		}
		savingTransfer = true;
		try {
			const common = {
				warehouse_id: transferForm.warehouse_id ? Number(transferForm.warehouse_id) : undefined,
				date: transferForm.date,
				reference_number: transferForm.reference_number.trim() || null,
				note: transferForm.note.trim() || null
			};
			if (editingTransfer) {
				await updateStockTransfer(editingTransfer.id, isAutoTransfer ? common : { ...common, items });
			} else {
				await createStockTransfer({
					...common,
					transfer_type: transferForm.transfer_type,
					items
				});
			}
			showTransferModal = false;
			await loadTransfers(editingTransfer ? transfers.page : 1, pageSize);
		} catch (e) {
			transferErrorModal = e instanceof Error ? e.message : t('inventory.createFailed');
		} finally {
			savingTransfer = false;
		}
	}

	async function handleDeleteTransfer(transfer: StockTransfer) {
		if (!confirm(t('inventory.deleteConfirm'))) return;
		error = '';
		try {
			await deleteStockTransfer(transfer.id);
			await loadTransfers(transfers.page, pageSize);
		} catch (e) {
			error = e instanceof Error ? e.message : t('common.deleteError');
		}
	}

	function openNewWarehouse() {
		editingWarehouse = null;
		warehouseError = '';
		warehouseForm = { name: '', code: '', address: '', note: '', active: true };
		showWarehouseModal = true;
	}

	function openEditWarehouse(warehouse: Warehouse) {
		editingWarehouse = warehouse;
		warehouseError = '';
		warehouseForm = {
			name: warehouse.name,
			code: warehouse.code ?? '',
			address: warehouse.address ?? '',
			note: warehouse.note ?? '',
			active: warehouse.active
		};
		showWarehouseModal = true;
	}

	async function handleSaveWarehouse() {
		warehouseError = '';
		if (!warehouseForm.name.trim()) {
			warehouseError = t('validation.nameRequired');
			return;
		}
		savingWarehouse = true;
		try {
			const payload = {
				name: warehouseForm.name.trim(),
				code: warehouseForm.code.trim() || null,
				address: warehouseForm.address.trim() || null,
				note: warehouseForm.note.trim() || null,
				active: warehouseForm.active
			};
			if (editingWarehouse) {
				await updateWarehouse(editingWarehouse.id, payload);
			} else {
				await createWarehouse(payload);
			}
			showWarehouseModal = false;
			await loadWarehouses();
		} catch (e) {
			warehouseError = e instanceof Error ? e.message : t('inventory.warehouseSaveFailed');
		} finally {
			savingWarehouse = false;
		}
	}

	async function handleDeleteWarehouse(warehouse: Warehouse) {
		if (!confirm(t('inventory.deleteWarehouseConfirm'))) return;
		warehouseError = '';
		try {
			await deleteWarehouse(warehouse.id);
			await loadWarehouses();
		} catch (e) {
			warehouseError = e instanceof Error ? e.message : t('common.deleteError');
		}
	}

	function sourceLabel(source: string) {
		if (source === 'PURCHASE_INVOICE') return t('inventory.sourcePurchase');
		if (source === 'SALE_INVOICE') return t('inventory.sourceSale');
		if (source === 'SALE_RETURN') return t('inventory.sourceSaleReturn');
		if (source === 'PURCHASE_RETURN') return t('inventory.sourcePurchaseReturn');
		return t('inventory.sourceManual');
	}
</script>

{#key $locale}
<div class="max-w-6xl mx-auto space-y-6">
	<div class="flex flex-wrap items-center justify-between gap-4">
		<h1 class="text-2xl font-bold">{t('inventory.title')}</h1>
		<div class="flex gap-2">
			<button class="btn {tab === 'transfers' ? 'btn-primary' : 'variant-soft'}" type="button" onclick={() => (tab = 'transfers')}>
				{t('inventory.transfers')}
			</button>
			<button class="btn {tab === 'warehouses' ? 'btn-primary' : 'variant-soft'}" type="button" onclick={() => (tab = 'warehouses')}>
				{t('inventory.warehouses')}
			</button>
		</div>
	</div>

	{#if error}
		<ErrorBanner message={error} />
	{/if}

	{#if tab === 'transfers'}
		<div class="flex flex-wrap items-end justify-between gap-3">
			<div class="flex flex-wrap items-end gap-3">
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('inventory.filterType')}</span>
					<select class="select" bind:value={filters.transfer_type} onchange={() => loadTransfers(1, pageSize)}>
						<option value="">{t('inventory.allTypes')}</option>
						<option value="IN">{t('inventory.typeIn')}</option>
						<option value="OUT">{t('inventory.typeOut')}</option>
					</select>
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('inventory.warehouse')}</span>
					<select class="select" bind:value={filters.warehouse_id} onchange={() => loadTransfers(1, pageSize)}>
						<option value="">{t('inventory.allWarehouses')}</option>
						{#each warehouses as w (w.id)}
							<option value={w.id}>{w.name}</option>
						{/each}
					</select>
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('inventory.search')}</span>
					<input class="input" type="search" bind:value={filters.search} onkeydown={(event) => event.key === 'Enter' && loadTransfers(1, pageSize)} />
				</label>
				<button class="btn" type="button" onclick={() => loadTransfers(1, pageSize)}>{t('common.search')}</button>
			</div>
			{#if $currentUser?.is_admin}
				<div class="flex flex-wrap gap-2">
					<button class="btn btn-primary" type="button" onclick={() => openNewTransfer('IN')}>{t('inventory.newIn')}</button>
					<button class="btn btn-primary" type="button" onclick={() => openNewTransfer('OUT')}>{t('inventory.newOut')}</button>
				</div>
			{/if}
		</div>

		{#if loading}
			<p>{t('common.loading')}</p>
		{:else if transfers.items.length === 0}
			<p class="text-sm text-muted">{t('inventory.emptyTransfers')}</p>
		{:else}
			<div class="card overflow-x-auto">
				<table class="table" {@attach sortableTable}>
					<thead>
						<tr>
							<th>{t('inventory.number')}</th>
							<th>{t('inventory.type')}</th>
							<th>{t('inventory.warehouse')}</th>
							<th>{t('inventory.source')}</th>
							<th>{t('inventory.reference')}</th>
							<th>{t('inventory.items')}</th>
							<th>{t('inventory.note')}</th>
							<th>{t('inventory.date')}</th>
							<th>{t('common.actions')}</th>
						</tr>
					</thead>
					<tbody>
						{#each transfers.items as tr (tr.id)}
							<tr>
								<td class="font-mono">{tr.number}</td>
								<td>
									<span class="badge {tr.transfer_type === 'IN' ? 'variant-filled-success' : 'variant-filled-error'}">
										{tr.transfer_type === 'IN' ? t('inventory.typeIn') : t('inventory.typeOut')}
									</span>
								</td>
								<td>{tr.warehouse_name || '—'}</td>
								<td>{sourceLabel(tr.source_type)}{tr.reference_number ? ` (${tr.reference_number})` : ''}</td>
								<td>
									{#each tr.items as item (item.id)}
										<div class="text-xs">{item.product_name || item.product_id}: {Number(item.quantity).toLocaleString()}</div>
									{/each}
								</td>
								<td>{tr.note || '—'}</td>
								<td>{formatDate(tr.date, $locale)}</td>
								<td>
									{#if $currentUser?.is_admin}
										<div class="flex gap-2">
											<button class="btn btn-sm" type="button" onclick={() => openEditTransfer(tr)}>{t('common.edit')}</button>
											{#if tr.source_type === 'MANUAL'}
												<button class="btn btn-sm variant-soft-error" type="button" onclick={() => handleDeleteTransfer(tr)}>{t('common.delete')}</button>
											{/if}
										</div>
									{:else}
										—
									{/if}
								</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
			<Pagination total={transfers.total} page={transfers.page} pageSize={pageSize} onChange={(p) => loadTransfers(p, pageSize)} onPageSizeChange={(s) => loadTransfers(1, s)} />
		{/if}
	{:else}
		<div class="flex flex-wrap items-center justify-between gap-3">
			<p class="text-sm text-muted">{t('inventory.warehousesHint')}</p>
			<button class="btn btn-primary" type="button" onclick={openNewWarehouse}>{t('inventory.addWarehouse')}</button>
		</div>
		{#if warehouseError}
			<ErrorBanner message={warehouseError} />
		{/if}
		{#if warehouses.length === 0}
			<p class="text-sm text-muted">{t('inventory.emptyWarehouses')}</p>
		{:else}
			<div class="card overflow-x-auto">
				<table class="table" {@attach sortableTable}>
					<thead>
						<tr>
							<th>{t('inventory.warehouseName')}</th>
							<th>{t('inventory.warehouseCode')}</th>
							<th>{t('inventory.warehouseAddress')}</th>
							<th>{t('inventory.warehouseNote')}</th>
							<th>{t('common.active')}</th>
							<th>{t('common.actions')}</th>
						</tr>
					</thead>
					<tbody>
						{#each warehouses as w (w.id)}
							<tr>
								<td class="font-medium">{w.name}</td>
								<td>{w.code || '—'}</td>
								<td>{w.address || '—'}</td>
								<td>{w.note || '—'}</td>
								<td>{w.active ? t('common.active') : t('common.inactive')}</td>
								<td>
									<div class="flex gap-2">
										<button class="btn btn-sm" type="button" onclick={() => openEditWarehouse(w)}>{t('common.edit')}</button>
										<button class="btn btn-sm variant-soft-error" type="button" onclick={() => handleDeleteWarehouse(w)}>{t('common.delete')}</button>
									</div>
								</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
		{/if}
	{/if}
</div>

{#if showTransferModal}
	<div class="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
		<div class="card w-full max-w-3xl max-h-[90vh] space-y-4 overflow-y-auto p-6">
			<h2 class="text-xl font-semibold">
				{editingTransfer
					? t('inventory.editTransfer')
					: transferForm.transfer_type === 'IN'
						? t('inventory.newIn')
						: t('inventory.newOut')}
			</h2>

			{#if isAutoTransfer}
				<p class="text-sm text-muted">{t('inventory.autoTransferEditHint')}</p>
			{/if}

			<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('inventory.warehouse')}</span>
					<select class="select w-full" bind:value={transferForm.warehouse_id}>
						<option value="">{t('inventory.defaultWarehouse')}</option>
						{#each activeWarehouses as w (w.id)}
							<option value={w.id}>{w.name}</option>
						{/each}
					</select>
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('inventory.date')}</span>
					<DateInput bind:value={transferForm.date} required fullWidth />
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('inventory.referenceNumber')}</span>
					<input class="input w-full" maxlength="100" bind:value={transferForm.reference_number} />
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('inventory.note')}</span>
					<input class="input w-full" bind:value={transferForm.note} />
				</label>
			</div>

			{#if !isAutoTransfer}
				<div class="space-y-2">
					<div class="flex items-center justify-between">
						<h3 class="text-lg font-semibold">{t('inventory.items')}</h3>
						<button class="btn btn-sm" type="button" onclick={addTransferItem}>{t('inventory.addItem')}</button>
					</div>
					{#if transferForm.transfer_type === 'OUT'}
						<p class="text-xs text-muted">{t('inventory.outCostHint')}</p>
					{/if}
					<div class="space-y-2">
						{#each transferForm.items as item, index}
							<div class="grid grid-cols-1 gap-2 rounded-lg border p-3 sm:grid-cols-12 items-end" style="border-color: var(--app-border);">
								<label class="space-y-1 sm:col-span-4">
									<span class="text-xs font-medium">{t('inventory.itemProduct')}</span>
									<select class="select w-full" bind:value={item.product_id}>
										<option value="">{t('invoice.selectProduct')}</option>
										{#each products as product (product.id)}
											<option value={product.id}>{product.name}</option>
										{/each}
									</select>
								</label>
								<label class="space-y-1 sm:col-span-2">
									<span class="text-xs font-medium">{t('inventory.itemQty')}</span>
									<input class="input w-full" type="number" min="0.01" step="0.01" bind:value={item.quantity} />
								</label>
								<label class="space-y-1 sm:col-span-2">
									<span class="text-xs font-medium">{t('inventory.itemUnitCost')}</span>
									<input class="input w-full" type="number" min="0" step="0.01" bind:value={item.unit_cost} />
								</label>
								<label class="space-y-1 sm:col-span-2">
									<span class="text-xs font-medium">{t('inventory.itemBatch')}</span>
									<input class="input w-full" maxlength="100" bind:value={item.batch_number} />
								</label>
								<div class="sm:col-span-2">
									<button class="btn btn-sm variant-soft-error w-full" type="button" onclick={() => removeTransferItem(index)}>
										{t('inventory.remove')}
									</button>
								</div>
							</div>
						{/each}
					</div>
				</div>
			{/if}

			{#if transferErrorModal}
				<ErrorBanner message={transferErrorModal} />
			{/if}

			<div class="flex justify-end gap-2">
				<button class="btn variant-soft" type="button" onclick={() => (showTransferModal = false)}>{t('common.cancel')}</button>
				<button class="btn btn-primary" type="button" disabled={savingTransfer} onclick={handleSaveTransfer}>{t('common.save')}</button>
			</div>
		</div>
	</div>
{/if}

{#if showWarehouseModal}
	<div class="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
		<div class="card w-full max-w-lg space-y-4 p-6">
			<h2 class="text-xl font-semibold">{editingWarehouse ? t('inventory.editWarehouse') : t('inventory.addWarehouse')}</h2>
			<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('inventory.warehouseName')}</span>
					<input class="input w-full" maxlength="200" bind:value={warehouseForm.name} required />
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('inventory.warehouseCode')}</span>
					<input class="input w-full" maxlength="50" bind:value={warehouseForm.code} />
				</label>
				<label class="space-y-1 sm:col-span-2">
					<span class="text-sm font-medium">{t('inventory.warehouseAddress')}</span>
					<textarea class="textarea w-full" rows="2" bind:value={warehouseForm.address}></textarea>
				</label>
				<label class="space-y-1 sm:col-span-2">
					<span class="text-sm font-medium">{t('inventory.warehouseNote')}</span>
					<input class="input w-full" bind:value={warehouseForm.note} />
				</label>
				<label class="flex items-center gap-2">
					<input class="checkbox" type="checkbox" bind:checked={warehouseForm.active} />
					<span class="text-sm font-medium">{t('inventory.warehouseActive')}</span>
				</label>
			</div>
			{#if warehouseError}
				<ErrorBanner message={warehouseError} />
			{/if}
			<div class="flex justify-end gap-2">
				<button class="btn variant-soft" type="button" onclick={() => (showWarehouseModal = false)}>{t('common.cancel')}</button>
				<button class="btn btn-primary" type="button" disabled={savingWarehouse} onclick={handleSaveWarehouse}>{t('common.save')}</button>
			</div>
		</div>
	</div>
{/if}
{/key}
