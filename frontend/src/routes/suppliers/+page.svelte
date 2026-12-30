<script lang="ts">
	import { onMount } from 'svelte';
	import { t, locale } from '#lib/i18n';
	import { toast } from '#lib/stores/toast';
	import { listSuppliers, createSupplier, updateSupplier, deleteSupplier, type Supplier } from '#lib/api/suppliers';
	import {
		listSupplierBankAccounts,
		createSupplierBankAccount,
		updateSupplierBankAccount,
		deleteSupplierBankAccount,
		type SupplierBankAccount
	} from '#lib/api/supplierBankAccounts';
	import ErrorBanner from '#lib/components/ErrorBanner.svelte';
	import TableSkeleton from '#lib/components/TableSkeleton.svelte';
	import TableEmptyRow from '#lib/components/TableEmptyRow.svelte';
	import Modal from '#lib/components/Modal.svelte';
	import Pagination from '#lib/components/Pagination.svelte';
	import { sortableTable } from '#lib/actions/sortableTable';

	let suppliers: Supplier[] = $state([]);
	let loading = $state(false);
	let search = $state('');
	let page = $state(1);
	let pageSize = $state(20);
	let total = $state(0);
	let showModal = $state(false);
	let saving = $state(false);
	let editingSupplier: Supplier | null = $state(null);
	type LocalSupplierBankAccount = SupplierBankAccount & { _temp?: boolean };
	let bankAccounts: LocalSupplierBankAccount[] = $state([]);
	let bankModalOpen = $state(false);
	let bankSaving = $state(false);
	let editingBankId: number | null = $state(null);
	let bankError = $state('');
	let bankForm = $state({ name: '', bank_name: '', account_number: '', iban: '', card_number: '', notes: '', active: true });
	let formData = $state({
		name: '',
		contact_person: '',
		phone: '',
		email: '',
		tax_id: '',
		bank_account: '',
		payment_terms: '',
		active: true
	});

	function errMessage(e: unknown): string {
		return e instanceof Error ? e.message : String(e);
	}

	async function loadSuppliers(targetPage = page, targetSize = pageSize) {
		loading = true;
		try {
			if (targetSize === 0) {
				let all: Supplier[] = [];
				let p = 1;
				let tot = 0;
				do {
					const res = await listSuppliers({ search, page: p, page_size: 100 });
					all = all.concat(res.items);
					tot = res.total;
					p++;
				} while (all.length < tot );
				suppliers = all;
				total = tot;
				page = 1;
				pageSize = 0;
			} else {
				const response = await listSuppliers({ search, page: targetPage, page_size: targetSize });
				suppliers = response.items;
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

	onMount(loadSuppliers);

	function openAddModal() {
		editingSupplier = null;
		bankAccounts = [];
		bankModalOpen = false;
		formData = { name: '', contact_person: '', phone: '', email: '', tax_id: '', bank_account: '', payment_terms: '', active: true };
		showModal = true;
	}

	function openEditModal(supplier: Supplier) {
		editingSupplier = supplier;
		bankAccounts = [];
		bankModalOpen = false;
		formData = {
			name: supplier.name,
			contact_person: supplier.contact_person || '',
			phone: supplier.phone || '',
			email: supplier.email || '',
			tax_id: supplier.tax_id || '',
			bank_account: supplier.bank_account || '',
			payment_terms: supplier.payment_terms || '',
			active: supplier.active
		};
		showModal = true;
		loadBankAccounts(supplier.id);
	}

	async function loadBankAccounts(supplierId: number) {
		try {
			bankAccounts = await listSupplierBankAccounts({ supplier_id: supplierId });
		} catch (e) {
			bankAccounts = [];
			toast.error(errMessage(e), t('common.error'));
		}
	}

	function openBankForm(account: LocalSupplierBankAccount | null) {
		bankError = '';
		editingBankId = account ? account.id : null;
		bankForm = account
			? {
					name: account.name || '',
					bank_name: account.bank_name || '',
					account_number: account.account_number || '',
					iban: account.iban || '',
					card_number: account.card_number || '',
					notes: account.notes || '',
					active: account.active ?? true
				}
			: { name: '', bank_name: '', account_number: '', iban: '', card_number: '', notes: '', active: true };
		bankModalOpen = true;
	}

	async function saveBankAccount() {
		bankError = '';
		if (!bankForm.name.trim()) {
			bankError = t('validation.nameRequired');
			return;
		}
		const payload = {
			name: bankForm.name.trim(),
			bank_name: bankForm.bank_name.trim() || null,
			account_number: bankForm.account_number.trim() || null,
			iban: bankForm.iban.trim() || null,
			card_number: bankForm.card_number.trim() || null,
			notes: bankForm.notes.trim() || null,
			active: bankForm.active
		};
		bankSaving = true;
		try {
			if (editingBankId !== null && editingBankId < 0) {
				bankAccounts = bankAccounts.map((a) => (a.id === editingBankId ? { ...a, ...payload } : a));
			} else if (editingBankId !== null) {
				const updated = await updateSupplierBankAccount(editingBankId, payload);
				bankAccounts = bankAccounts.map((a) => (a.id === updated.id ? updated : a));
			} else if (editingSupplier) {
				const created = await createSupplierBankAccount({ supplier_id: editingSupplier.id, ...payload });
				bankAccounts = [...bankAccounts, created];
			} else {
				bankAccounts = [
					...bankAccounts,
					{ id: -Date.now(), supplier_id: 0, ...payload, _temp: true }
				];
			}
			bankModalOpen = false;
		} catch (e) {
			bankError = errMessage(e);
		} finally {
			bankSaving = false;
		}
	}

	async function removeBankAccount(account: LocalSupplierBankAccount) {
		if (account._temp || account.id < 0) {
			bankAccounts = bankAccounts.filter((a) => a.id !== account.id);
			return;
		}
		if (!confirm(t('bankAccounts.confirmDelete'))) return;
		try {
			await deleteSupplierBankAccount(account.id);
			bankAccounts = bankAccounts.filter((a) => a.id !== account.id);
		} catch (e) {
			toast.error(errMessage(e), t('common.error'));
		}
	}

	function closeModal() {
		showModal = false;
		bankModalOpen = false;
	}

	async function handleSubmit() {
		if (!formData.name.trim()) {
			toast.error(t('validation.nameRequired'), t('common.error'));
			return;
		}
		saving = true;
		try {
			const data: any = {
				name: formData.name.trim(),
				contact_person: formData.contact_person || undefined,
				phone: formData.phone || undefined,
				email: formData.email || undefined,
				tax_id: formData.tax_id || undefined,
				bank_account: formData.bank_account || undefined,
				payment_terms: formData.payment_terms || undefined,
				active: formData.active
			};
			if (!editingSupplier) {
				data.bank_accounts = bankAccounts.map((a) => ({
					name: a.name,
					bank_name: a.bank_name || null,
					account_number: a.account_number || null,
					iban: a.iban || null,
					card_number: a.card_number || null,
					notes: a.notes || null,
					active: a.active
				}));
			}
			if (editingSupplier) {
				await updateSupplier(editingSupplier.id, data);
				toast.success(t('toast.updateSuccess'));
			} else {
				await createSupplier(data);
				toast.success(t('toast.createSuccess'));
			}
			showModal = false;
			await loadSuppliers();
		} catch (e) {
			toast.error(errMessage(e), t('common.error'));
		} finally {
			saving = false;
		}
	}

	async function handleDelete(id: number) {
		if (!confirm(t('common.confirmDelete'))) return;
		try {
			await deleteSupplier(id);
			toast.success(t('toast.deleteSuccess'));
			await loadSuppliers();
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

	const onSearch = debounce(() => { page = 1; loadSuppliers(1, pageSize || 20); }, 300);
</script>

{#key $locale}
<div class="space-y-5">
	<div class="page-header">
		<div>
			<h1 class="text-2xl font-bold tracking-tight">{t('nav.suppliers')}</h1>
			<p class="mt-0.5 text-sm text-muted">{t('suppliers.subtitle')}</p>
		</div>
		<div class="flex items-center gap-2">
			<input type="text" placeholder="{t('common.search')}..." class="input !w-56" bind:value={search} oninput={onSearch} />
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
					<th>{t('suppliers.name')}</th>
					<th>{t('suppliers.contactPerson')}</th>
					<th>{t('suppliers.phone')}</th>
					<th>{t('suppliers.email')}</th>
					<th>{t('suppliers.active')}</th>
					<th class="!text-end">{t('common.actions')}</th>
				</tr>
			</thead>
			<tbody>
				{#if loading}
					<TableSkeleton columns={6} />
				{:else if suppliers.length === 0}
					<TableEmptyRow columns={6} />
				{:else}
					{#each suppliers as supplier}
						<tr>
							<td class="font-semibold">{supplier.name}</td>
							<td>{supplier.contact_person || '—'}</td>
							<td>{supplier.phone || '—'}</td>
							<td>{supplier.email || '—'}</td>
							<td>
								<span class="badge {supplier.active ? 'variant-filled-success' : 'variant-filled-error'}">
									{supplier.active ? t('suppliers.active') : t('suppliers.inactive')}
								</span>
							</td>
							<td>
								<div class="flex justify-end gap-2">
									<button class="btn btn-sm" onclick={() => openEditModal(supplier)}>{t('common.edit')}</button>
									<button class="btn btn-sm btn-danger" onclick={() => handleDelete(supplier.id)}>{t('common.delete')}</button>
								</div>
							</td>
						</tr>
					{/each}
				{/if}
			</tbody>
		</table>
	</div>
	<Pagination total={pageSize === 0 ? suppliers.length : total} page={page} pageSize={pageSize} onChange={(p) => loadSuppliers(p, pageSize)} onPageSizeChange={(s) => loadSuppliers(1, s)} />
</div>

{#if showModal}
	<Modal
		title={editingSupplier ? t('suppliers.edit') : t('suppliers.add')}
		size="max-w-lg"
		onCancel={closeModal}
		onConfirm={handleSubmit}
		busy={saving}
	>
		<div>
			<label class="mb-1 block text-sm font-medium" for="sup-name">{t('suppliers.name')} *</label>
			<input id="sup-name" type="text" class="input" bind:value={formData.name} required />
		</div>
		<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
			<div>
				<label class="mb-1 block text-sm font-medium" for="sup-contact">{t('suppliers.contactPerson')}</label>
				<input id="sup-contact" type="text" class="input" bind:value={formData.contact_person} />
			</div>
			<div>
				<label class="mb-1 block text-sm font-medium" for="sup-phone">{t('suppliers.phone')}</label>
				<input id="sup-phone" type="text" class="input" bind:value={formData.phone} />
			</div>
		</div>
		<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
			<div>
				<label class="mb-1 block text-sm font-medium" for="sup-email">{t('suppliers.email')}</label>
				<input id="sup-email" type="email" class="input" bind:value={formData.email} />
			</div>
			<div>
				<label class="mb-1 block text-sm font-medium" for="sup-tax">{t('suppliers.taxId')}</label>
				<input id="sup-tax" type="text" class="input" bind:value={formData.tax_id} />
			</div>
		</div>
		<div>
			<label class="mb-1 block text-sm font-medium" for="sup-terms">{t('suppliers.paymentTerms')}</label>
			<input id="sup-terms" type="text" class="input" bind:value={formData.payment_terms} />
		</div>
		<div class="space-y-2 rounded-lg border p-3" style="border-color: var(--app-border);">
			<div class="flex items-center justify-between gap-2">
				<span class="text-sm font-medium">{t('suppliers.bankAccounts')}</span>
				<button type="button" class="btn btn-sm variant-soft" onclick={() => openBankForm(null)}>
					+ {t('bankAccounts.add')}
				</button>
			</div>
			{#if bankAccounts.length === 0}
				<p class="text-xs text-muted">{t('suppliers.noBankAccounts')}</p>
			{:else}
				<ul class="space-y-2">
					{#each bankAccounts as acc (acc.id)}
						<li class="flex items-start justify-between gap-2 rounded-lg p-2 text-xs" style="background: var(--app-panel-muted);">
							<div class="min-w-0 space-y-0.5">
								<p class="font-semibold">{acc.name}{#if acc.bank_name} — {acc.bank_name}{/if}</p>
								{#if acc.account_number}
									<p>{t('bankAccounts.accountNumber')}: <span dir="ltr">{acc.account_number}</span></p>
								{/if}
								{#if acc.iban}
									<p>{t('bankAccounts.iban')}: <span dir="ltr">{acc.iban}</span></p>
								{/if}
								{#if acc.card_number}
									<p>{t('bankAccounts.cardNumber')}: <span dir="ltr">{acc.card_number}</span></p>
								{/if}
							</div>
							<div class="flex shrink-0 gap-1">
								<button type="button" class="btn btn-sm variant-soft" onclick={() => openBankForm(acc)}>{t('common.edit')}</button>
								<button type="button" class="btn btn-sm variant-soft-error" onclick={() => removeBankAccount(acc)}>{t('common.delete')}</button>
							</div>
						</li>
					{/each}
				</ul>
			{/if}
		</div>
		<label class="flex items-center gap-2 text-sm font-medium">
			<input type="checkbox" bind:checked={formData.active} />
			<span>{t('suppliers.active')}</span>
		</label>
	</Modal>
{/if}

{#if bankModalOpen}
	<div class="fixed inset-0 z-[70] flex items-center justify-center bg-black/50 p-4">
		<div class="card w-full max-w-lg space-y-4 p-6">
			<h2 class="text-xl font-semibold">{editingBankId ? t('bankAccounts.editTitle') : t('bankAccounts.addTitle')}</h2>
			{#if bankError}
				<ErrorBanner message={bankError} />
			{/if}
			<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('bankAccounts.name')} *</span>
					<input class="input w-full" bind:value={bankForm.name} required />
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('bankAccounts.bankName')}</span>
					<input class="input w-full" bind:value={bankForm.bank_name} />
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('bankAccounts.accountNumber')}</span>
					<input class="input w-full" dir="ltr" bind:value={bankForm.account_number} />
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('bankAccounts.iban')}</span>
					<input class="input w-full" dir="ltr" bind:value={bankForm.iban} />
				</label>
				<label class="space-y-1">
					<span class="text-sm font-medium">{t('bankAccounts.cardNumber')}</span>
					<input class="input w-full" dir="ltr" bind:value={bankForm.card_number} />
				</label>
				<label class="flex items-center gap-2 text-sm font-medium sm:pt-6">
					<input type="checkbox" bind:checked={bankForm.active} />
					<span>{t('common.active')}</span>
				</label>
			</div>
			<label class="block space-y-1">
				<span class="text-sm font-medium">{t('bankAccounts.notes')}</span>
				<textarea class="textarea w-full" bind:value={bankForm.notes}></textarea>
			</label>
			<div class="flex justify-end gap-2">
				<button type="button" class="btn variant-soft" disabled={bankSaving} onclick={() => (bankModalOpen = false)}>{t('common.cancel')}</button>
				<button type="button" class="btn btn-primary" disabled={bankSaving} onclick={saveBankAccount}>
					{bankSaving ? t('common.saving') : t('common.save')}
				</button>
			</div>
		</div>
	</div>
{/if}
{/key}
