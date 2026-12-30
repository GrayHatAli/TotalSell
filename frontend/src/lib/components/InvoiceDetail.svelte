<script lang="ts">
	import { t, locale } from '#lib/i18n';
	import { formatDate } from '#lib/dates';
	import { loadInvoiceDetail, detailErrorMessage, type InvoiceDetail, type InvoiceKind } from '#lib/invoiceDetail';
	import { downloadInvoicePdf } from '#lib/api/reports';
	import { methodLabel, movementLabel, statusLabel } from '#lib/invoiceLabels';
	import ErrorBanner from '#lib/components/ErrorBanner.svelte';
	import Modal from '#lib/components/Modal.svelte';
	import TableEmptyRow from '#lib/components/TableEmptyRow.svelte';
	import { createInvoiceReturn, listInvoiceReturns, type InvoiceReturn } from '#lib/api/returns';
	import { sortableTable } from '#lib/actions/sortableTable';

	interface Props {
		kind: InvoiceKind;
		id: number;
	}

	let { kind, id }: Props = $props();

	let detail: InvoiceDetail | null = $state(null);
	let returns: InvoiceReturn[] = $state([]);
	let loading = $state(true);
	let error = $state('');
	let pdfError = $state('');
	let request = 0;
	let showReturn = $state(false);
	let returnQty: Record<number, string> = $state({});
	let returnReason = $state('');
	let returnError = $state('');
	let returning = $state(false);

	async function load(invoiceId: number) {
		const token = ++request;
		loading = true;
		error = '';
		try {
			const [result, returnList] = await Promise.all([
				loadInvoiceDetail(kind, invoiceId),
				listInvoiceReturns(kind, invoiceId)
			]);
			if (token === request) {
				detail = result;
				returns = returnList;
			}
		} catch (e) {
			if (token === request) {
				detail = null;
				error = detailErrorMessage(e);
			}
		} finally {
			if (token === request) loading = false;
		}
	}

	// Re-runs when the route moves from one invoice to another.
	$effect.pre(() => {
		if (id) load(id);
	});

	function openReturn() {
		returnQty = Object.fromEntries(
			(detail?.items ?? []).filter((item) => item.product_id).map((item) => [item.product_id, '0'])
		);
		returnReason = '';
		returnError = '';
		showReturn = true;
	}

	async function submitReturn() {
		if (!detail) return;
		const items = detail.items
			.filter((item) => item.product_id)
			.map((item) => ({ product_id: item.product_id as number, quantity: Number(returnQty[item.product_id as number] || 0) }))
			.filter((item) => item.quantity > 0);
		if (items.length === 0) {
			returnError = t('invoice.returnEmpty');
			return;
		}
		returning = true;
		returnError = '';
		try {
			await createInvoiceReturn(kind, detail.invoice.id, { reason: returnReason || undefined, items });
			showReturn = false;
			await load(detail.invoice.id);
		} catch (e) {
			returnError = e instanceof Error ? e.message : t('invoice.returnFailed');
		} finally {
			returning = false;
		}
	}

	async function exportPdf() {
		if (!detail) return;
		pdfError = '';
		try {
			await downloadInvoicePdf(detail.invoice.id, kind, `${detail.invoice.number}.pdf`, $locale);
		} catch (e) {
			pdfError = e instanceof Error ? e.message : t('invoice.pdfFailed');
		}
	}
</script>

{#key $locale}
	<div class="mx-auto max-w-5xl space-y-6">
		<div class="flex flex-wrap items-start justify-between gap-3">
			<div>
				<a class="text-sm text-muted hover:underline" href={kind === 'sale' ? '/sales' : '/purchases'}>
					← {t('common.back')}
				</a>
				<h1 class="mt-1 text-2xl font-bold">{t('invoice.detail')} {detail?.invoice.number ?? ''}</h1>
			</div>
			{#if detail}
				<div class="flex gap-2">
					<button class="btn" onclick={() => window.print()}>{t('invoice.print')}</button>
					<button class="btn btn-primary" onclick={exportPdf}>{t('invoice.pdf')}</button>
				</div>
			{/if}
		</div>

		{#if error}
			<ErrorBanner message={error} />
		{/if}
		{#if pdfError}
			<ErrorBanner message={pdfError} />
		{/if}

		{#if loading}
			<p>{t('common.loading')}</p>
		{:else if detail}
			<div class="card grid grid-cols-1 gap-4 p-4 text-sm sm:grid-cols-3">
				<div>
					<span class="text-muted">{t('invoice.date')}</span>
					<p>{formatDate(detail.invoice.date, $locale)}</p>
				</div>
				<div>
					<span class="text-muted">{kind === 'sale' ? t('sales.customer') : t('purchases.supplier')}</span>
					<p>{detail.party}</p>
				</div>
				<div>
					<span class="text-muted">{t('invoice.status')}</span>
					<p>
						<span
							class="badge {detail.invoice.payment_status === 'paid'
								? 'variant-filled-success'
								: detail.invoice.payment_status === 'partial'
									? 'variant-filled-warning'
									: 'variant-filled-error'}"
						>
							{statusLabel(detail.invoice.payment_status)}
						</span>
					</p>
				</div>
				<div>
					<span class="text-muted">{t('invoice.method')}</span>
					<p>{methodLabel(detail.invoice.payment_method)}</p>
				</div>
				<div>
					<span class="text-muted">{t('invoice.reference')}</span>
					<p>{detail.invoice.reference_number || '—'}</p>
				</div>
				{#if detail.invoice.notes}
					<div>
						<span class="text-muted">{t('payments.note')}</span>
						<p>{detail.invoice.notes}</p>
					</div>
				{/if}
			</div>

			<div class="card overflow-x-auto">
				<table class="table" {@attach sortableTable}>
					<thead>
						<tr>
							<th>{t('inventory.product')}</th>
							<th>{t('invoice.batchNumber')}</th>
							<th>{t('invoice.expiryDate')}</th>
							<th>{t('invoice.qty')}</th>
							<th>{t('invoice.rate')}</th>
							<th>{t('invoice.discPct')}</th>
							<th>{t('invoice.taxPct')}</th>
							<th>{t('invoice.lineTotal')}</th>
						</tr>
					</thead>
					<tbody>
						{#each detail.items as item}
							<tr>
								<td class="font-semibold">{item.name}</td>
								<td>
									{item.lots.map((lot) => lot.batch_number).filter(Boolean).join('، ') || '—'}
								</td>
								<td>
									{item.lots
										.filter((lot) => lot.expiry_date)
										.map((lot) => formatDate((lot.expiry_date as string).slice(0, 10), $locale))
										.join('، ') || '—'}
								</td>
								<td>{item.quantity.toLocaleString()}</td>
								<td>{item.rate.toLocaleString()}</td>
								<td>{item.discount_pct.toLocaleString()}</td>
								<td>{item.tax_pct.toLocaleString()}</td>
								<td>{item.line_total.toLocaleString()}</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>

			<div class="card flex justify-end p-4">
				<dl class="w-full max-w-xs space-y-1 text-sm">
					<div class="flex justify-between">
						<dt>{t('invoice.subtotal')}</dt>
						<dd>{detail.invoice.subtotal.toLocaleString()}</dd>
					</div>
					<div class="flex justify-between">
						<dt>{t('invoice.discount')}</dt>
						<dd>-{detail.invoice.discount_amount.toLocaleString()}</dd>
					</div>
					<div class="flex justify-between">
						<dt>{t('invoice.tax')}</dt>
						<dd>{detail.invoice.tax_amount.toLocaleString()}</dd>
					</div>
					{#if kind === 'purchase'}
						<div class="flex justify-between">
							<dt>{t('invoice.shipping')}</dt>
							<dd>{detail.invoice.shipping.toLocaleString()}</dd>
						</div>
					{/if}
					<div class="flex justify-between border-t pt-1 font-semibold">
						<dt>{t('invoice.total')}</dt>
						<dd>{detail.invoice.total.toLocaleString()}</dd>
					</div>
				</dl>
			</div>

			<div class="space-y-2">
				<h2 class="text-lg font-semibold">{t('payments.title')}</h2>
				<div class="card overflow-x-auto">
					<table class="table" {@attach sortableTable}>
						<thead>
							<tr>
								<th>{t('payments.date')}</th>
								<th>{t('payments.method')}</th>
								<th>{t('payments.amount')}</th>
							</tr>
						</thead>
						<tbody>
							{#if detail.payments.length === 0}
								<TableEmptyRow columns={3} />
							{:else}
								{#each detail.payments as payment}
									<tr>
										<td>{formatDate(payment.date, $locale)}</td>
										<td>{methodLabel(payment.method)}</td>
										<td>{Number(payment.amount).toLocaleString()}</td>
									</tr>
								{/each}
							{/if}
						</tbody>
					</table>
				</div>
			</div>

			<div class="space-y-2">
				<div class="flex flex-wrap items-center justify-between gap-2">
					<h2 class="text-lg font-semibold">{t('invoice.returns')}</h2>
					<button class="btn" onclick={openReturn}>{t('invoice.newReturn')}</button>
				</div>
				<div class="card overflow-x-auto">
					<table class="table" {@attach sortableTable}>
						<thead>
							<tr>
								<th>{t('invoice.number')}</th>
								<th>{t('invoice.date')}</th>
								<th>{t('invoice.total')}</th>
							</tr>
						</thead>
						<tbody>
							{#if returns.length === 0}
								<TableEmptyRow columns={3} />
							{:else}
								{#each returns as entry}
									<tr>
										<td class="font-semibold">{entry.number}</td>
										<td>{formatDate(entry.date, $locale)}</td>
										<td>{Number(entry.total).toLocaleString()}</td>
									</tr>
								{/each}
							{/if}
						</tbody>
					</table>
				</div>
			</div>

			{#if showReturn}
				<Modal
					title={t('invoice.newReturn')}
					busy={returning}
					onCancel={() => (showReturn = false)}
					onConfirm={submitReturn}
				>
					{#if returnError}
						<ErrorBanner message={returnError} />
					{/if}
					{#each detail.items as item}
						{#if item.product_id}
							<label class="flex items-center justify-between gap-3 text-sm">
								<span>{item.name} <span class="text-muted">({item.quantity.toLocaleString()})</span></span>
								<input
									class="input w-24"
									type="number"
									min="0"
									max={item.quantity}
									step="0.01"
									bind:value={returnQty[item.product_id]}
								/>
							</label>
						{/if}
					{/each}
					<label class="block space-y-1 text-sm">
						<span>{t('invoice.returnReason')}</span>
						<textarea class="input" rows="2" bind:value={returnReason}></textarea>
					</label>
				</Modal>
			{/if}

			<div class="space-y-2">
				<h2 class="text-lg font-semibold">{t('invoice.stockEffects')}</h2>
				<div class="card overflow-x-auto">
					<table class="table" {@attach sortableTable}>
						<thead>
							<tr>
								<th>{t('inventory.product')}</th>
								<th>{t('inventory.type')}</th>
								<th>{t('inventory.qty')}</th>
								<th>{t('inventory.unitCost')}</th>
							</tr>
						</thead>
						<tbody>
							{#if detail.movements.length === 0}
								<TableEmptyRow columns={4} />
							{:else}
								{#each detail.movements as movement}
									<tr>
										<td>{movement.product_name}</td>
										<td>{movementLabel(movement.movement_type)}</td>
										<td>{Number(movement.quantity).toLocaleString()}</td>
										<td>{Number(movement.unit_cost).toLocaleString()}</td>
									</tr>
								{/each}
							{/if}
						</tbody>
					</table>
				</div>
			</div>

			<div class="space-y-2">
				<h2 class="text-lg font-semibold">{t('accounting.journalEntries')}</h2>
				<div class="card overflow-x-auto">
					<table class="table" {@attach sortableTable}>
						<thead>
							<tr>
								<th>{t('accounting.account')}</th>
								<th>{t('accounting.debit')}</th>
								<th>{t('accounting.credit')}</th>
							</tr>
						</thead>
						<tbody>
							{#if detail.journal.length === 0}
								<TableEmptyRow columns={3} />
							{:else}
								{#each detail.journal as line}
									<tr>
										<td>{line.account_code} — {line.account_name}</td>
										<td>{line.debit.toLocaleString()}</td>
										<td>{line.credit.toLocaleString()}</td>
									</tr>
								{/each}
							{/if}
						</tbody>
					</table>
				</div>
			</div>
		{/if}
	</div>
{/key}
