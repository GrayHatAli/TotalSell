<script lang="ts">
	import { onMount } from 'svelte';
	import { t, locale } from '#lib/i18n';
	import { toast } from '#lib/stores/toast';
	import {
		listProducts,
		createProduct,
		updateProduct,
		deleteProduct,
		getProductBatches,
		type Product,
		type ProductBatch
	} from '#lib/api/products';
	import { listCategories, type Category } from '#lib/api/categories';
	import { listTags, type Tag } from '#lib/api/tags';
	import { formatDate, localDay } from '#lib/dates';
	import BarcodeScanner from '#lib/components/BarcodeScanner.svelte';
	import DateInput from '#lib/components/DateInput.svelte';
	import TagPicker from '#lib/components/TagPicker.svelte';
	import { onlineBarcodeLookup } from '#lib/api/barcode';
	import TableSkeleton from '#lib/components/TableSkeleton.svelte';
	import TableEmptyRow from '#lib/components/TableEmptyRow.svelte';
	import ErrorBanner from '#lib/components/ErrorBanner.svelte';
	import Modal from '#lib/components/Modal.svelte';
	import Pagination from '#lib/components/Pagination.svelte';
	import { sortableTable } from '#lib/actions/sortableTable';

	let products: Product[] = $state([]);
	let categories: Category[] = $state([]);
	let tags: Tag[] = $state([]);
	let loading = $state(false);
	let search = $state('');
	let page = $state(1);
	let pageSize = $state(20);
	let total = $state(0);
	let showModal = $state(false);
	let saving = $state(false);
	let editingProduct: Product | null = $state(null);
	let scannerOpen = $state(false);
	let scanError = $state('');
	let scanNote = $state('');
	let scanNoteType: 'success' | 'warning' | 'error' | '' = '';

	function scanNoteClass(): string {
		switch (scanNoteType) {
			case 'success':
				return 'bg-success-100 dark:bg-success-900/30 border-success-300 dark:border-success-700 text-success-700 dark:text-success-300';
			case 'warning':
				return 'bg-warning-100 dark:bg-warning-900/30 border-warning-300 dark:border-warning-700 text-warning-700 dark:text-warning-300';
			case 'error':
				return 'bg-error-100 dark:bg-error-900/30 border-error-300 dark:border-error-700 text-error-700 dark:text-error-300';
			default:
				return '';
		}
	}
	type BatchRow = {
		batch_number: string;
		expiry_date: string;
		expiry_enabled: boolean;
		purchase_date: string;
		calendar: 'jalali' | 'gregorian';
		quantity: string;
		unit_cost: string;
	};
	let existingBatches: ProductBatch[] = $state([]);
	let formData = $state({
		name: '',
		brand: '',
		sku: '',
		barcode: '',
		sale_price: '',
		cost_price: '',
		unit: '',
		min_stock: '',
		category_id: '',
		selectedTagIds: [] as number[],
		batches: [] as BatchRow[],
		active: true
	});

	function errMessage(e: unknown): string {
		return e instanceof Error ? e.message : String(e);
	}

	/** Show numbers with a comma every three digits, e.g. 1,234,567.89 */
	function formatMoneyInput(raw: string): string {
		const cleaned = String(raw ?? '').replace(/[^\d.]/g, '');
		const [intRaw, ...rest] = cleaned.split('.');
		const intPart = (intRaw || '').replace(/^0+(?=\d)/, '');
		const intFormatted = intPart.replace(/\B(?=(\d{3})+(?!\d))/g, ',');
		if (rest.length === 0) return intFormatted;
		const decimals = rest.join('').slice(0, 2);
		return `${intFormatted || '0'}.${decimals}`;
	}

	function parseMoneyInput(value: string): number | undefined {
		const n = parseFloat(String(value ?? '').replace(/,/g, ''));
		return Number.isFinite(n) ? n : undefined;
	}

	function buildUnitOptions(_localeValue: string, current: string): string[] {
		const keys = [
			'products.unitPcs',
			'products.unitKg',
			'products.unitG',
			'products.unitL',
			'products.unitM',
			'products.unitPack',
			'products.unitBox',
			'products.unitCarton'
		];
		const base = keys.map((key) => t(key));
		return current && !base.includes(current) ? [current, ...base] : base;
	}

	let unitOptions = $derived(buildUnitOptions($locale, formData.unit));

	function addBatchRow() {
		formData.batches = [
			...formData.batches,
			{
				batch_number: '',
				expiry_date: '',
				expiry_enabled: false,
				purchase_date: localDay(),
				calendar: $locale === 'fa' ? 'jalali' : 'gregorian',
				quantity: '',
				unit_cost: ''
			}
		];
	}

	// Replace the row object so Svelte sees the change and re-renders the row.
	function updateBatch(idx: number, patch: Partial<BatchRow>) {
		formData.batches = formData.batches.map((b, i) => (i === idx ? { ...b, ...patch } : b));
	}

	function toggleBatchExpiry(idx: number) {
		const batch = formData.batches[idx];
		updateBatch(
			idx,
			batch.expiry_enabled ? { expiry_enabled: false, expiry_date: '' } : { expiry_enabled: true }
		);
	}

	function removeBatchRow(idx: number) {
		formData.batches = formData.batches.filter((_, i) => i !== idx);
	}

	async function loadBatches(productId: number) {
		try {
			existingBatches = await getProductBatches(productId);
		} catch {
			existingBatches = [];
		}
	}

	/**
	 * Suggest EXISTING tags related to the product name (typed manually or
	 * auto-filled from the barcode lookup). Matching is smarter than plain
	 * word equality:
	 *  (a) the whole tag name appears inside the product name, or
	 *  (b) any word (>= 3 chars) of the tag appears as a word in the name.
	 * Matching is case-insensitive, ignores ZWNJ and unifies Arabic
	 * look-alikes (ي→ی, ك→ک). Already-selected tags are never suggested.
	 */
	function normalizeForMatch(s: string): string {
		return s
			.toLowerCase()
			.replace(/\u200c/g, '')
			.replace(/ي/g, 'ی')
			.replace(/ك/g, 'ک')
			.replace(/[-_]+/g, ' ')
			.replace(/\s+/g, ' ')
			.trim();
	}

	function computeSuggestions(name: string, allTags: Tag[], selectedIds: number[]): Tag[] {
		const normName = normalizeForMatch(name);
		if (!normName) return [];
		const nameWords = new Set(normName.split(' ').filter((w) => w.length >= 3));
		const suggestions: Tag[] = [];
		for (const tag of allTags) {
			if (selectedIds.includes(tag.id)) continue;
			const normTag = normalizeForMatch(tag.name);
			if (!normTag || normTag.length < 3) continue;
			if (normName.includes(normTag)) {
				suggestions.push(tag);
				continue;
			}
			const tagWords = normTag.split(' ').filter((w) => w.length >= 3);
			if (tagWords.some((w) => nameWords.has(w))) {
				suggestions.push(tag);
			}
		}
		return suggestions;
	}

	let suggestedTags = $derived(computeSuggestions(formData.name, tags, formData.selectedTagIds));

	function addSuggestedTag(id: number) {
		if (!formData.selectedTagIds.includes(id)) {
			formData.selectedTagIds = [...formData.selectedTagIds, id];
		}
	}

	function addCreatedTag(tag: Tag) {
		if (!tags.some((item) => item.id === tag.id)) {
			tags = [...tags, tag];
		}
	}

	async function loadProducts(targetPage = page, targetSize = pageSize) {
		loading = true;
		try {
			if (targetSize === 0) {
				let all: Product[] = [];
				let p = 1;
				let tot = 0;
				do {
					const res = await listProducts({ search, page: p, page_size: 100 });
					all = all.concat(res.items);
					tot = res.total;
					p++;
				} while (all.length < tot );
				products = all;
				total = tot;
				page = 1;
				pageSize = 0;
			} else {
				const response = await listProducts({ search, page: targetPage, page_size: targetSize });
				products = response.items;
				total = response.total;
				page = targetPage;
				pageSize = targetSize;
			}
		} catch (e) {
			toast.error(errMessage(e), t('common.error'));
		} finally {
			loading = false;
		}
	}

	async function loadReferenceData() {
		try {
			const [cats, allTags] = await Promise.all([listCategories(), loadAllTags()]);
			categories = cats.items;
			tags = allTags;
		} catch {
			// Non-critical: dropdowns stay empty
		}
	}

	async function loadAllTags(): Promise<Tag[]> {
		let all: Tag[] = [];
		let pageNo = 1;
		let tot = 0;
		do {
			const res = await listTags({ page: pageNo, page_size: 100 });
			all = all.concat(res.items);
			tot = res.total;
			pageNo++;
		} while (all.length < tot);
		return all;
	}

	onMount(() => {
		loadProducts();
		loadReferenceData();
	});

	function openAddModal() {
		editingProduct = null;
		existingBatches = [];
		formData = {
			name: '',
			brand: '',
			sku: '',
			barcode: '',
			sale_price: '',
			cost_price: '',
			unit: '',
			min_stock: '',
			category_id: '',
			selectedTagIds: [],
			batches: [],
			active: true
		};
		showModal = true;
		scanNote = '';
		scanNoteType = '';
	}

	function openEditModal(product: Product) {
		editingProduct = product;
		existingBatches = [];
		formData = {
			name: product.name,
			brand: product.brand || '',
			sku: product.sku || '',
			barcode: product.barcode || '',
			sale_price: product.sale_price != null ? formatMoneyInput(String(product.sale_price)) : '',
			cost_price: product.cost_price != null ? formatMoneyInput(String(product.cost_price)) : '',
			unit: product.unit || '',
			min_stock: product.min_stock?.toString() || '',
			category_id: product.category_id?.toString() || '',
			selectedTagIds: (product.tags || []).map((t) => t.id),
			batches: [],
			active: product.active
		};
		showModal = true;
		scanNote = '';
		scanNoteType = '';
		loadBatches(product.id);
	}

	function closeModal() {
		showModal = false;
	}

	function openScanner() {
		scanError = '';
		scannerOpen = true;
	}

	function closeScanner() {
		scannerOpen = false;
		scanError = '';
	}

	async function handleScan(code: string) {
		formData.barcode = code;
		closeScanner();
		scanNote = '';
		scanNoteType = '';

		// Only auto-fill when creating a brand-new product, never while editing.
		if (editingProduct) return;

		const barcode = code.trim();
		if (!barcode) return;

		scanNote = t('products.lookupChecking');
		scanNoteType = 'warning';
		try {
			const res = await onlineBarcodeLookup(barcode);
			const p = res.product;
			if (res.found && p) {
				const sourceLabel =
					p.source === 'openfoodfacts'
						? 'Open Food Facts'
						: p.source === 'upcitemdb'
							? 'UPCitemdb'
							: p.source === 'barcodenest'
								? 'BarcodeNest'
							: (res.source || p.source || t('products.sourceOnline'));
				scanNote = t('products.lookupFound').replace('{source}', sourceLabel);
				scanNoteType = 'success';
				if (p.name && !formData.name.trim()) formData.name = p.name;
				if (p.quantity && !formData.unit?.trim()) formData.unit = p.quantity;
				if (p.brand && !formData.brand?.trim()) formData.brand = p.brand;
				if (p.brand) scanNote += ' — ' + t('products.lookupBrand').replace('{brand}', p.brand);
				if (p.category) scanNote += ' — ' + t('products.lookupCategory').replace('{category}', p.category);
			} else {
				scanNote = t('products.lookupNotFound');
				scanNoteType = 'error';
			}
		} catch (e) {
			scanNote = t('products.lookupError').replace('{error}', errMessage(e));
			scanNoteType = 'error';
		}
	}

	async function handleSubmit() {
		if (!formData.name.trim()) {
			toast.error(t('validation.nameRequired'), t('common.error'));
			return;
		}
				const batchesPayload = formData.batches
			.filter((b) => b.quantity.trim() || b.batch_number.trim() || b.unit_cost.trim() || (b.expiry_enabled && b.expiry_date))
			.map((b) => ({
				batch_number: b.batch_number.trim() || undefined,
				expiry_date: b.expiry_enabled && b.expiry_date ? b.expiry_date : undefined,
				purchase_date: b.purchase_date || undefined,
				quantity: parseFloat(b.quantity.replace(/,/g, '')),
				unit_cost: parseMoneyInput(b.unit_cost) ?? 0
			}));
		if (batchesPayload.some((b) => !(b.quantity > 0))) {
			toast.error(t('products.batchQtyRequired'), t('common.error'));
			return;
		}
		saving = true;
		try {
			const data = {
				name: formData.name.trim(),
				brand: formData.brand.trim() || null,
				sku: formData.sku || undefined,
				barcode: formData.barcode || undefined,
				sale_price: parseMoneyInput(formData.sale_price),
				cost_price: parseMoneyInput(formData.cost_price),
				unit: formData.unit || undefined,
				min_stock: formData.min_stock ? parseFloat(formData.min_stock) : undefined,
				category_id: formData.category_id ? parseInt(formData.category_id) : undefined,
				tag_ids: formData.selectedTagIds,
				batches: batchesPayload.length > 0 ? batchesPayload : undefined,
				active: formData.active
			};
			if (editingProduct) {
				await updateProduct(editingProduct.id, data);
				toast.success(t('toast.updateSuccess'));
			} else {
				await createProduct(data);
				toast.success(t('toast.createSuccess'));
			}
			showModal = false;
			await loadProducts();
		} catch (e) {
			toast.error(errMessage(e), t('common.error'));
		} finally {
			saving = false;
		}
	}

	async function handleDelete(id: number) {
		if (!confirm(t('common.confirmDelete'))) return;
		try {
			await deleteProduct(id);
			toast.success(t('toast.deleteSuccess'));
			await loadProducts();
		} catch (e) {
			toast.error(errMessage(e), t('common.error'));
		}
	}

	function debounce<T extends (...args: unknown[]) => void>(fn: T, delay: number) {
		let timeout: ReturnType<typeof setTimeout>;
		return (...args: Parameters<T>) => {
			clearTimeout(timeout);
			timeout = setTimeout(() => fn(...args), delay);
		};
	}

	const onSearch = debounce(() => { page = 1; loadProducts(1, pageSize || 20); }, 300);
</script>

{#key $locale}
<div class="space-y-5">
	<div class="page-header">
		<div>
			<h1 class="text-2xl font-bold tracking-tight">{t('nav.products')}</h1>
			<p class="mt-0.5 text-sm text-muted">{t('products.subtitle')}</p>
		</div>
		<div class="flex items-center gap-2">
			<input
				type="text"
				placeholder={t('products.searchPlaceholder')}
				class="input !w-72"
				aria-label={t('products.searchPlaceholder')}
				bind:value={search}
				oninput={onSearch}
			/>
			<button class="btn btn-primary" onclick={openAddModal}>
				<svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M12 4v16m8-8H4" /></svg>
				{t('common.add')}
			</button>
		</div>
	</div>

	<div class="card overflow-hidden">
		<table class="table" {@attach sortableTable}>
			<thead>
				<tr>
					<th>{t('products.sku')}</th>
					<th>{t('products.name')}</th>
					<th>{t('products.brand')}</th>
					<th>{t('products.price')}</th>
					<th>{t('products.cost')}</th>
					<th>{t('products.category')}</th>
					<th>{t('products.tags')}</th>
					<th>{t('products.active')}</th>
					<th class="!text-end">{t('common.actions')}</th>
				</tr>
			</thead>
			<tbody>
				{#if loading}
					<TableSkeleton columns={9} />
				{:else if products.length === 0}
					<TableEmptyRow columns={9} />
				{:else}
					{#each products as product}
						<tr>
							<td>{product.sku || '—'}</td>
							<td class="font-semibold">{product.name}</td>
							<td>{product.brand || '—'}</td>
							<td>{product.sale_price?.toLocaleString() ?? '—'}</td>
							<td>{product.cost_price?.toLocaleString() ?? '—'}</td>
							<td>{product.category_name || '—'}</td>
							<td>
								{#if product.tags && product.tags.length > 0}
									<div class="flex flex-wrap gap-1">
										{#each product.tags as tag}
											<span class="badge variant-filled-primary">{tag.name}</span>
										{/each}
									</div>
								{:else}
									—
								{/if}
							</td>
							<td>
								<span class="badge {product.active ? 'variant-filled-success' : 'variant-filled-error'}">
									{product.active ? t('products.active') : t('products.inactive')}
								</span>
							</td>
							<td>
								<div class="flex justify-end gap-2">
									<button class="btn btn-sm" onclick={() => openEditModal(product)}>{t('common.edit')}</button>
									<button class="btn btn-sm btn-danger" onclick={() => handleDelete(product.id)}>{t('common.delete')}</button>
								</div>
							</td>
						</tr>
					{/each}
				{/if}
			</tbody>
		</table>
	</div>
	<Pagination
		total={pageSize === 0 ? products.length : total}
		page={page}
		pageSize={pageSize}
		onChange={(p) => loadProducts(p, pageSize)}
		onPageSizeChange={(s) => loadProducts(1, s)}
	/>
</div>

{#if showModal}
	<Modal
		title={editingProduct ? t('products.edit') : t('products.add')}
		size="max-w-lg"
		onCancel={closeModal}
		onConfirm={handleSubmit}
		busy={saving}
	>
		<div>
			<label class="mb-1 block text-sm font-medium" for="prod-name">{t('products.name')} *</label>
			<input id="prod-name" type="text" class="input w-full" bind:value={formData.name} required />
		</div>
		<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
			<div>
				<label class="mb-1 block text-sm font-medium" for="prod-brand">{t('products.brand')}</label>
				<input id="prod-brand" type="text" class="input w-full" bind:value={formData.brand} placeholder={t('products.brandPlaceholder')} />
			</div>
			<div>
				<label class="mb-1 block text-sm font-medium" for="prod-sku">
					<span class="inline-flex items-center gap-1">
						{t('products.sku')}
						<button type="button" class="group relative inline-flex" aria-label={t('products.skuHint')}>
							<svg class="h-4 w-4 text-muted" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
								<circle cx="12" cy="12" r="10" />
								<path stroke-linecap="round" d="M12 16v-4M12 8h.01" />
							</svg>
							<span
								class="pointer-events-none absolute top-full start-0 z-40 mt-1 hidden w-56 rounded-lg border p-2 text-xs font-normal shadow-lg group-hover:block group-focus:block"
								style="border-color: var(--app-border); background: var(--app-panel);"
							>
								{t('products.skuHint')}
							</span>
						</button>
					</span>
				</label>
				<input id="prod-sku" type="text" class="input w-full" bind:value={formData.sku} placeholder={t('products.skuPlaceholder')} />
			</div>
		</div>
		<div>
			<label class="mb-1 block text-sm font-medium" for="prod-barcode">{t('products.barcode')}</label>
			<div class="flex gap-2">
				<input id="prod-barcode" type="text" class="input flex-1" bind:value={formData.barcode} />
				<button class="btn btn-sm" type="button" onclick={openScanner} title={t('products.scanBarcode')}>
					<svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M3 3v3M3 18v3M7 3h2M17 3h2M21 3v3M21 18v3M7 21h2M17 21h2M3 12h18M5 7v10M8 7v10M11 7v10M14 7v10M17 7v10M20 7v10" /></svg>
					{t('products.scanBarcode')}
				</button>
			</div>
		</div>
		{#if scanNote}
			<div
				class="p-2 rounded text-sm border {scanNoteClass()}"
			>
				{scanNote}
			</div>
		{/if}
		<div class="grid grid-cols-1 gap-4 sm:grid-cols-3">
			<div>
				<label class="mb-1 block text-sm font-medium" for="prod-price">{t('products.price')}</label>
				<input
					id="prod-price"
					type="text"
					inputmode="decimal"
					dir="ltr"
					class="input"
					bind:value={formData.sale_price}
					oninput={(e) => (formData.sale_price = formatMoneyInput(e.currentTarget.value))}
				/>
			</div>
			<div>
				<label class="mb-1 block text-sm font-medium" for="prod-cost">{t('products.cost')}</label>
				<input
					id="prod-cost"
					type="text"
					inputmode="decimal"
					dir="ltr"
					class="input"
					bind:value={formData.cost_price}
					oninput={(e) => (formData.cost_price = formatMoneyInput(e.currentTarget.value))}
				/>
			</div>
			<div>
				<label class="mb-1 block text-sm font-medium" for="prod-minstock">{t('products.minStock')}</label>
				<input id="prod-minstock" type="number" class="input" bind:value={formData.min_stock} step="0.01" min="0" />
			</div>
		</div>
		<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
			<div>
				<label class="mb-1 block text-sm font-medium" for="prod-cat">{t('products.category')}</label>
				<select id="prod-cat" class="select" bind:value={formData.category_id}>
					<option value="">{t('categories.none')}</option>
					{#each categories as cat}
						<option value={cat.id.toString()}>{cat.name}</option>
					{/each}
				</select>
			</div>
			<div>
				<label class="mb-1 block text-sm font-medium" for="prod-unit">{t('products.unit')}</label>
				<select id="prod-unit" class="select" bind:value={formData.unit}>
					<option value="">{t('products.unitPlaceholder')}</option>
					{#each unitOptions as option}
						<option value={option}>{option}</option>
					{/each}
				</select>
			</div>
		</div>
		<div class="space-y-3 rounded-xl border p-3" style="border-color: var(--app-border);">
			<div class="flex items-start justify-between gap-2">
				<div>
					<h3 class="text-sm font-semibold">{t('products.batches')}</h3>
					<p class="mt-0.5 text-xs text-muted">{t('products.batchesHint')}</p>
				</div>
				<button type="button" class="btn btn-sm variant-soft shrink-0" onclick={addBatchRow}>
					+ {t('products.addBatch')}
				</button>
			</div>
			{#if editingProduct}
				<div class="space-y-1">
					<span class="text-xs font-medium text-muted">{t('products.existingBatches')}</span>
					{#if existingBatches.length === 0}
						<p class="text-xs text-muted">{t('products.noBatches')}</p>
					{:else}
						<ul class="space-y-1">
							{#each existingBatches as batch (batch.id)}
								<li
									class="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-lg px-2 py-1 text-xs"
									style="background: var(--app-panel-muted);"
								>
									<span class="font-semibold">{batch.batch_number || '—'}</span>
									<span>
										{t('products.expiryDate')}:
										{batch.expiry_date ? formatDate(batch.expiry_date.slice(0, 10), $locale) : '—'}
									</span>
									<span>{t('products.remaining')}: {Number(batch.remaining_quantity).toLocaleString()}</span>
									<span>{Number(batch.unit_cost).toLocaleString()}</span>
								</li>
							{/each}
						</ul>
					{/if}
				</div>
			{/if}
			{#each formData.batches as batch, idx}
				<div class="space-y-2 rounded-lg border p-2" style="border-color: var(--app-border);">
					<div class="flex items-end gap-2">
						<label class="min-w-0 flex-1 space-y-1">
							<span class="text-xs text-muted">{t('products.batchNumber')}</span>
							<input
								class="input input-sm w-full"
								maxlength="100"
								placeholder={t('products.batchNumberAuto')}
								bind:value={batch.batch_number}
							/>
						</label>
						<label class="w-20 shrink-0 space-y-1">
							<span class="text-xs text-muted">{t('products.batchQty')}</span>
							<input
								class="input input-sm w-full"
								type="text"
								inputmode="decimal"
								dir="ltr"
								bind:value={batch.quantity}
								oninput={(e) => (batch.quantity = e.currentTarget.value.replace(/[^\d.]/g, ''))}
							/>
						</label>
						<button
							type="button"
							class="btn btn-sm variant-soft-error"
							title={t('common.delete')}
							aria-label={t('common.delete')}
							onclick={() => removeBatchRow(idx)}>×</button
						>
					</div>
					<div class="flex flex-wrap items-end gap-2">
						<button
							type="button"
							role="switch"
							aria-checked={batch.expiry_enabled}
							class="flex h-8 shrink-0 items-center gap-2"
							onclick={() => toggleBatchExpiry(idx)}
						>
							<span class="switch {batch.expiry_enabled ? 'switch-on' : ''}">
								<span class="switch-thumb"></span>
							</span>
							<span class="text-xs text-muted">{t('products.hasExpiry')}</span>
						</button>
						{#if batch.expiry_enabled}
							<div class="space-y-1">
								<span class="block text-xs text-muted">{t('products.expiryDate')}</span>
								<div class="flex items-end gap-1">
									<div class="w-32">
										<DateInput bind:value={batch.expiry_date} calendar={batch.calendar} small fullWidth />
									</div>
									<div class="inline-flex shrink-0 rounded-lg border p-0.5" style="border-color: var(--app-border);">
										<button
											type="button"
											class="rounded-md px-2 py-0.5 text-xs {batch.calendar === 'jalali' ? 'bg-[var(--app-primary)] text-white' : 'text-muted'}"
											aria-pressed={batch.calendar === 'jalali'}
											onclick={() => updateBatch(idx, { calendar: 'jalali' })}
										>
											{t('products.calendarJalali')}
										</button>
										<button
											type="button"
											class="rounded-md px-2 py-0.5 text-xs {batch.calendar === 'gregorian' ? 'bg-[var(--app-primary)] text-white' : 'text-muted'}"
											aria-pressed={batch.calendar === 'gregorian'}
											onclick={() => updateBatch(idx, { calendar: 'gregorian' })}
										>
											{t('products.calendarGregorian')}
										</button>
									</div>
								</div>
							</div>
						{/if}
						<label class="w-32 space-y-1">
							<span class="text-xs text-muted">{t('products.purchaseDate')}</span>
							<DateInput bind:value={batch.purchase_date} calendar={batch.calendar} small fullWidth />
						</label>
						<label class="w-36 space-y-1">
							<span class="text-xs text-muted">{t('products.batchCost')}</span>
							<input
								class="input input-sm w-full"
								type="text"
								inputmode="decimal"
								dir="ltr"
								bind:value={batch.unit_cost}
								oninput={(e) => (batch.unit_cost = formatMoneyInput(e.currentTarget.value))}
							/>
						</label>
					</div>
				</div>
			{/each}
		</div>
		<div>
			<span class="mb-1 block text-sm font-medium">{t('products.tags')}</span>
			<TagPicker {tags} bind:selectedIds={formData.selectedTagIds} placeholder={t('products.tagsSearch')} oncreated={addCreatedTag} />
			{#if suggestedTags.length > 0}
				<div class="mt-2">
					<span class="mb-1 block text-xs font-medium text-muted">{t('products.suggestedTags')}</span>
					<div class="flex flex-wrap gap-2">
						{#each suggestedTags as tag (tag.id)}
							<button
								type="button"
								class="badge variant-soft-secondary cursor-pointer"
								title={t('products.addSuggestedTag')}
								onclick={() => addSuggestedTag(tag.id)}
							>
								+ {tag.name}
							</button>
						{/each}
					</div>
				</div>
			{/if}
		</div>
		<label class="flex items-center gap-2 text-sm font-medium">
			<input type="checkbox" bind:checked={formData.active} />
			<span>{t('products.active')}</span>
		</label>
	</Modal>
{/if}

{#if scannerOpen}
	<div class="fixed inset-0 bg-black/70 z-50 flex items-center justify-center p-4">
		<div class="card p-4 w-full max-w-md space-y-3">
			<h3 class="text-lg font-semibold">{t('products.scanTitle')}</h3>
			{#if scanError}
				<ErrorBanner message={scanError} compact />
			{/if}
			<BarcodeScanner onscanned={handleScan}></BarcodeScanner>
			<div class="flex justify-end">
				<button class="btn variant-soft" onclick={closeScanner}>{t('products.scanClose')}</button>
			</div>
		</div>
	</div>
{/if}
{/key}
