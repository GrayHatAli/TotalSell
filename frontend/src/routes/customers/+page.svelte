<script lang="ts">
	import { onMount } from 'svelte';
	import { t, locale } from '#lib/i18n';
	import { toast } from '#lib/stores/toast';
	import { listCustomers, createCustomer, updateCustomer, deleteCustomer, type Customer } from '#lib/api/customers';
	import TableSkeleton from '#lib/components/TableSkeleton.svelte';
	import TableEmptyRow from '#lib/components/TableEmptyRow.svelte';
	import Modal from '#lib/components/Modal.svelte';
	import Pagination from '#lib/components/Pagination.svelte';
	import { sortableTable } from '#lib/actions/sortableTable';

	let customers: Customer[] = $state([]);
	let loading = $state(false);
	let search = $state('');
	let page = $state(1);
	let pageSize = $state(20);
	let total = $state(0);
	let showModal = $state(false);
	let saving = $state(false);
	let editingCustomer: Customer | null = $state(null);
	let formData = $state({
		name: '',
		phone: '',
		email: '',
		customer_group: '',
		credit_limit: '',
		active: true
	});

	function errMessage(e: unknown): string {
		return e instanceof Error ? e.message : String(e);
	}

	async function loadCustomers(targetPage = page, targetSize = pageSize) {
		loading = true;
		try {
			if (targetSize === 0) {
				let all: Customer[] = [];
				let p = 1;
				let tot = 0;
				do {
					const res = await listCustomers({ search, page: p, page_size: 100 });
					all = all.concat(res.items);
					tot = res.total;
					p++;
				} while (all.length < tot );
				customers = all;
				total = tot;
				page = 1;
				pageSize = 0;
			} else {
				const response = await listCustomers({ search, page: targetPage, page_size: targetSize });
				customers = response.items;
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

	onMount(loadCustomers);

	function openAddModal() {
		editingCustomer = null;
		formData = { name: '', phone: '', email: '', customer_group: '', credit_limit: '', active: true };
		showModal = true;
	}

	function openEditModal(customer: Customer) {
		editingCustomer = customer;
		formData = {
			name: customer.name,
			phone: customer.phone || '',
			email: customer.email || '',
			customer_group: customer.customer_group || '',
			credit_limit: customer.credit_limit?.toString() || '',
			active: customer.active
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
				phone: formData.phone || undefined,
				email: formData.email || undefined,
				customer_group: formData.customer_group || undefined,
				credit_limit: formData.credit_limit ? parseFloat(formData.credit_limit) : undefined,
				active: formData.active
			};
			if (editingCustomer) {
				await updateCustomer(editingCustomer.id, data);
				toast.success(t('toast.updateSuccess'));
			} else {
				await createCustomer(data);
				toast.success(t('toast.createSuccess'));
			}
			showModal = false;
			await loadCustomers();
		} catch (e) {
			toast.error(errMessage(e), t('common.error'));
		} finally {
			saving = false;
		}
	}

	async function handleDelete(id: number) {
		if (!confirm(t('common.confirmDelete'))) return;
		try {
			await deleteCustomer(id);
			toast.success(t('toast.deleteSuccess'));
			await loadCustomers();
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

	const onSearch = debounce(() => { page = 1; loadCustomers(1, pageSize || 20); }, 300);
</script>

{#key $locale}
<div class="space-y-5">
	<div class="page-header">
		<div>
			<h1 class="text-2xl font-bold tracking-tight">{t('nav.customers')}</h1>
			<p class="mt-0.5 text-sm text-muted">{t('customers.subtitle')}</p>
		</div>
		<div class="flex items-center gap-2">
			<input
				type="text"
				placeholder="{t('common.search')}..."
				class="input !w-56"
				bind:value={search}
				oninput={onSearch}
			/>
			<button class="btn btn-primary" onclick={openAddModal}>
				<svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
					<path stroke-linecap="round" stroke-linejoin="round" d="M12 4v16m8-8H4" />
				</svg>
				{t('common.add')}
			</button>
		</div>
	</div>

	<div class="card overflow-hidden">
		<table class="table" {@attach sortableTable}>
			<thead>
				<tr>
					<th>{t('customers.name')}</th>
					<th>{t('customers.phone')}</th>
					<th>{t('customers.email')}</th>
					<th>{t('customers.group')}</th>
					<th>{t('customers.creditLimit')}</th>
					<th>{t('customers.active')}</th>
					<th class="!text-end">{t('common.actions')}</th>
				</tr>
			</thead>
			<tbody>
				{#if loading}
					<TableSkeleton columns={7} />
				{:else if customers.length === 0}
					<TableEmptyRow columns={7} icon />
				{:else}
					{#each customers as customer}
						<tr>
							<td class="font-semibold">{customer.name}</td>
							<td>{customer.phone || '—'}</td>
							<td>{customer.email || '—'}</td>
							<td>{customer.customer_group || '—'}</td>
							<td>{customer.credit_limit?.toLocaleString() ?? '—'}</td>
							<td>
								<span class="badge {customer.active ? 'variant-filled-success' : 'variant-filled-error'}">
									{customer.active ? t('customers.active') : t('customers.inactive')}
								</span>
							</td>
							<td>
								<div class="flex justify-end gap-2">
									<button class="btn btn-sm" onclick={() => openEditModal(customer)}>
										{t('common.edit')}
									</button>
									<button class="btn btn-sm btn-danger" onclick={() => handleDelete(customer.id)}>
										{t('common.delete')}
									</button>
								</div>
							</td>
						</tr>
					{/each}
				{/if}
			</tbody>
		</table>
	</div>
	<Pagination total={pageSize === 0 ? customers.length : total} page={page} pageSize={pageSize} onChange={(p) => loadCustomers(p, pageSize)} onPageSizeChange={(s) => loadCustomers(1, s)} />
</div>

{#if showModal}
	<Modal
		title={editingCustomer ? t('customers.edit') : t('customers.add')}
		size="max-w-md"
		onCancel={closeModal}
		onConfirm={handleSubmit}
		busy={saving}
	>
		<div>
			<label class="mb-1 block text-sm font-medium" for="cust-name">{t('customers.name')} *</label>
			<input id="cust-name" type="text" class="input" bind:value={formData.name} required />
		</div>
		<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
			<div>
				<label class="mb-1 block text-sm font-medium" for="cust-phone">{t('customers.phone')}</label>
				<input id="cust-phone" type="text" class="input" bind:value={formData.phone} />
			</div>
			<div>
				<label class="mb-1 block text-sm font-medium" for="cust-email">{t('customers.email')}</label>
				<input id="cust-email" type="email" class="input" bind:value={formData.email} />
			</div>
		</div>
		<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
			<div>
				<label class="mb-1 block text-sm font-medium" for="cust-group">{t('customers.group')}</label>
				<input id="cust-group" type="text" class="input" bind:value={formData.customer_group} />
			</div>
			<div>
				<label class="mb-1 block text-sm font-medium" for="cust-credit">{t('customers.creditLimit')}</label>
				<input id="cust-credit" type="number" class="input" bind:value={formData.credit_limit} step="0.01" min="0" />
			</div>
		</div>
		<label class="flex items-center gap-2 text-sm font-medium">
			<input type="checkbox" bind:checked={formData.active} />
			<span>{t('customers.active')}</span>
		</label>
	</Modal>
{/if}
{/key}
