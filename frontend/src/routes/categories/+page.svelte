<script lang="ts">
	import { onMount } from 'svelte';
	import { t, locale } from '#lib/i18n';
	import { toast } from '#lib/stores/toast';
	import { listCategories, createCategory, updateCategory, deleteCategory, importCategories, type Category } from '#lib/api/categories';
	import TableSkeleton from '#lib/components/TableSkeleton.svelte';
	import TableEmptyRow from '#lib/components/TableEmptyRow.svelte';
	import ErrorBanner from '#lib/components/ErrorBanner.svelte';
	import Modal from '#lib/components/Modal.svelte';
	import Pagination from '#lib/components/Pagination.svelte';
	import { sortableTable } from '#lib/actions/sortableTable';

	let categories: Category[] = $state([]);
	let loading = $state(false);
	let search = $state('');
	let page = $state(1);
	let pageSize = $state(20);
	let total = $state(0);
	let showModal = $state(false);
	let saving = $state(false);
	let editingCategory: Category | null = $state(null);
	let showImport = $state(false);
	let importing = $state(false);
	let importFile: File | null = $state(null);
	let importError = $state('');
	let importResult: { created: number; skipped: number; failed: number; errors: { row: number; reason: string }[] } | null = $state(null);
	let formData = $state({
		name: '',
		slug: '',
		code: '',
		parent_id: '',
		active: true
	});
	let selected: number[] = $state([]);

	function toggleSelected(id: number) {
		selected = selected.includes(id) ? selected.filter((s) => s !== id) : [...selected, id];
	}

	function allFilteredSelected(): boolean {
		return categories.length > 0 && categories.every((c) => selected.includes(c.id));
	}

	function toggleSelectAll() {
		if (allFilteredSelected()) {
			selected = selected.filter((id) => !categories.some((c) => c.id === id));
		} else {
			selected = [...new Set([...selected, ...categories.map((c) => c.id)])];
		}
	}

	async function deleteSelected() {
		if (selected.length === 0) return;
		if (!confirm(t('common.confirmDelete'))) return;
		const ids = [...selected];
		const results = await Promise.allSettled(ids.map((id) => deleteCategory(id)));
		const failedCount = results.filter((r) => r.status === 'rejected').length;
		if (failedCount === 0) {
			toast.success(t('toast.deleteSuccess'));
		} else {
			toast.error(t('common.deleteFailed'), t('common.error'));
		}
		selected = [];
		await loadCategories();
	}

	function errMessage(e: unknown): string {
		return e instanceof Error ? e.message : String(e);
	}

	async function loadCategories(targetPage = page, targetSize = pageSize) {
		loading = true;
		try {
			if (targetSize === 0) {
				let all: Category[] = [];
				let p = 1;
				let tot = 0;
				do {
					const res = await listCategories({ search, page: p, page_size: 100 });
					all = all.concat(res.items);
					tot = res.total;
					p++;
				} while (all.length < tot );
				categories = all;
				total = tot;
				page = 1;
				pageSize = 0;
			} else {
				const response = await listCategories({ search, page: targetPage, page_size: targetSize });
				categories = response.items;
				total = response.total;
				page = targetPage;
				pageSize = targetSize;
			}
			selected = [];
		} catch (e) {
			toast.error(errMessage(e), t('common.error'));
		} finally {
			loading = false;
		}
	}

	onMount(loadCategories);

	function openAddModal() {
		editingCategory = null;
		formData = { name: '', slug: '', code: '', parent_id: '', active: true };
		showModal = true;
	}

	function openEditModal(category: Category) {
		editingCategory = category;
		formData = {
			name: category.name,
			slug: category.slug || '',
			code: category.code || '',
			parent_id: category.parent_id?.toString() || '',
			active: category.active
		};
		showModal = true;
	}

	function closeModal() {
		showModal = false;
	}

	async function handleSubmit() {
		if (!formData.name.trim()) {
			toast.error(t('validation.nameRequired'), t('common.error'));
			return;
		}
		saving = true;
		try {
			const data = {
				name: formData.name.trim(),
				slug: formData.slug || undefined,
				code: formData.code || undefined,
				parent_id: formData.parent_id ? parseInt(formData.parent_id) : undefined,
				active: formData.active
			};
			if (editingCategory) {
				await updateCategory(editingCategory.id, data);
				toast.success(t('toast.updateSuccess'));
			} else {
				await createCategory(data);
				toast.success(t('toast.createSuccess'));
			}
			showModal = false;
			await loadCategories();
		} catch (e) {
			toast.error(errMessage(e), t('common.error'));
		} finally {
			saving = false;
		}
	}

	async function handleDelete(id: number) {
		if (!confirm(t('common.confirmDelete'))) return;
		try {
			await deleteCategory(id);
			toast.success(t('toast.deleteSuccess'));
			await loadCategories();
		} catch (e) {
			toast.error(errMessage(e), t('common.error'));
		}
	}

	function openImportModal() {
		importResult = null;
		importError = '';
		importFile = null;
		showImport = true;
	}

	function closeImportModal() {
		showImport = false;
	}

	function onImportFileSelected(file: File | null) {
		importFile = file;
		importResult = null;
		importError = '';
	}

	async function handleImport() {
		if (!importFile) {
			importError = t('categories.selectedFile');
			return;
		}
		importing = true;
		importError = '';
		try {
			importResult = await importCategories(importFile);
			await loadCategories();
		} catch (e) {
			importError = errMessage(e);
		} finally {
			importing = false;
		}
	}

	function debounce<T extends (...args: unknown[]) => void>(fn: T, delay: number) {
		let timeout: ReturnType<typeof setTimeout>;
		return (...args: Parameters<T>) => {
			clearTimeout(timeout);
			timeout = setTimeout(() => fn(...args), delay);
		};
	}

	const onSearch = debounce(() => { page = 1; loadCategories(1, pageSize || 20); }, 300);
</script>

{#key $locale}
<div class="space-y-5">
	<div class="page-header">
		<div>
			<h1 class="text-2xl font-bold tracking-tight">{t('nav.categories')}</h1>
			<p class="mt-0.5 text-sm text-muted">{t('categories.subtitle')}</p>
		</div>
		<div class="flex items-center gap-2">
			<input type="text" placeholder="{t('common.search')}..." class="input !w-56" bind:value={search} oninput={onSearch} />
			{#if selected.length > 0}
				<button class="btn btn-danger" onclick={deleteSelected}>
					{t('common.deleteSelected')} ({selected.length})
				</button>
			{/if}
			<button class="btn" onclick={openImportModal}>
				<svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M9 6l4 0v-4l3 4v4l3-4v-4l3 4v4l4 0M9 6h2l2 6h2M13 14h1M14 14v-4" /></svg>
				{t('categories.importExcel')}
			</button>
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
					<th class="w-10">
						<input type="checkbox" checked={allFilteredSelected()} onchange={toggleSelectAll} aria-label={t('common.selectPage')} />
					</th>
					<th>{t('categories.code')}</th>
					<th>{t('categories.name')}</th>
					<th>{t('categories.slug')}</th>
					<th>{t('categories.parent')}</th>
					<th>{t('categories.active')}</th>
					<th class="!text-end">{t('common.actions')}</th>
				</tr>
			</thead>
			<tbody>
				{#if loading}
					<TableSkeleton columns={7} />
				{:else if categories.length === 0}
					<TableEmptyRow columns={7} />
				{:else}
					{#each categories as category}
						<tr>
							<td>
								<input
									type="checkbox"
									checked={selected.includes(category.id)}
									onchange={() => toggleSelected(category.id)}
									aria-label={t('common.deleteSelected')}
								/>
							</td>
							<td class="font-mono">{category.code || '—'}</td>
							<td class="font-semibold">{category.name}</td>
							<td>{category.slug || '—'}</td>
							<td>{category.parent_name || t('categories.none')}</td>
							<td>
								<span class="badge {category.active ? 'variant-filled-success' : 'variant-filled-error'}">
									{category.active ? t('categories.active') : t('categories.inactive')}
								</span>
							</td>
							<td>
								<div class="flex justify-end gap-2">
									<button class="btn btn-sm" onclick={() => openEditModal(category)}>{t('common.edit')}</button>
									<button class="btn btn-sm btn-danger" onclick={() => handleDelete(category.id)}>{t('common.delete')}</button>
								</div>
							</td>
						</tr>
					{/each}
				{/if}
			</tbody>
		</table>
	</div>
	<Pagination total={pageSize === 0 ? categories.length : total} page={page} pageSize={pageSize} onChange={(p) => loadCategories(p, pageSize)} onPageSizeChange={(s) => loadCategories(1, s)} />
</div>

{#if showModal}
	<Modal
		title={editingCategory ? t('categories.edit') : t('categories.add')}
		size="max-w-md"
		onCancel={closeModal}
		onConfirm={handleSubmit}
		busy={saving}
	>
		<div>
			<label class="mb-1 block text-sm font-medium" for="cat-name">{t('categories.name')} *</label>
			<input id="cat-name" type="text" class="input" bind:value={formData.name} required />
		</div>
		<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
			<div>
				<label class="mb-1 block text-sm font-medium" for="cat-code">{t('categories.code')}</label>
				<input id="cat-code" type="text" class="input font-mono" bind:value={formData.code} placeholder="1210" />
				<p class="mt-1 text-xs text-muted">{t('categories.codeHint')}</p>
			</div>
			<div>
				<label class="mb-1 block text-sm font-medium" for="cat-slug">{t('categories.slug')}</label>
				<input id="cat-slug" type="text" class="input" bind:value={formData.slug} />
			</div>
			<div>
				<label class="mb-1 block text-sm font-medium" for="cat-parent">{t('categories.parent')}</label>
				<select id="cat-parent" class="select" bind:value={formData.parent_id}>
					<option value="">{t('categories.none')}</option>
					{#each categories as cat}
						{#if !editingCategory || cat.id !== editingCategory.id}
							<option value={cat.id}>{cat.name}</option>
						{/if}
					{/each}
				</select>
			</div>
		</div>
		<label class="flex items-center gap-2 text-sm font-medium">
			<input type="checkbox" bind:checked={formData.active} />
			<span>{t('categories.active')}</span>
		</label>
	</Modal>
{/if}

{#if showImport}
	<div class="modal-overlay">
		<div class="modal-panel max-w-md p-6" role="dialog" aria-modal="true">
			<h2 class="text-lg font-bold">{t('categories.importTitle')}</h2>
			<p class="mt-1 text-sm text-muted">{t('categories.importDescription')}</p>
			<div class="mt-4 space-y-4">
				{#if !importResult}
					<label class="mb-1 block text-sm font-medium" for="cat-import-file">{t('categories.chooseFile')}</label>
					<input
						id="cat-import-file"
						type="file"
						accept=".xlsx,.xlsm"
						class="input"
						onchange={(e) => {
							const target = e.currentTarget as HTMLInputElement;
							onImportFileSelected(target.files?.[0] ?? null);
						}}
					/>
					<p class="text-sm text-muted">
						{importFile ? importFile.name : t('categories.selectedFile')}
					</p>
				{/if}
				{#if importError}
					<ErrorBanner message={importError} compact />
				{/if}
				{#if importResult}
					<div class="p-3 rounded border text-sm space-y-1" style="border-color: var(--app-border);">
						<p class="font-semibold">{t('categories.importDone')}</p>
						<p class="text-success-700 dark:text-success-300">{t('categories.importCreated')}: {importResult.created}</p>
						<p class="text-muted">{t('categories.importSkipped')}: {importResult.skipped}</p>
						{#if importResult.failed > 0}
							<p class="text-error-700 dark:text-error-300">{t('categories.importFailed')}: {importResult.failed}</p>
							<ul class="list-disc ps-5 text-xs">
								{#each importResult.errors as err}
									<li>{t('common.row').replace('{row}', String(err.row))}: {err.reason}</li>
								{/each}
							</ul>
						{/if}
					</div>
				{/if}
			</div>
			<div class="mt-6 flex justify-end gap-2">
				{#if importResult}
					<button class="btn btn-primary" onclick={closeImportModal}>{t('common.close')}</button>
				{:else}
					<button class="btn" onclick={closeImportModal} disabled={importing}>{t('common.cancel')}</button>
					<button class="btn btn-primary" onclick={handleImport} disabled={importing || !importFile}>
						{importing ? t('categories.importing') : t('common.save')}
					</button>
				{/if}
			</div>
		</div>
	</div>
{/if}
{/key}
