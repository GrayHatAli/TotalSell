<script lang="ts">
	import { onMount } from 'svelte';
	import { getExpiryReport, type ExpiryReport } from '#lib/api/reports';
	import { t, locale } from '#lib/i18n';
	import { formatDate } from '#lib/dates';
	import ErrorBanner from '#lib/components/ErrorBanner.svelte';
	import { sortableTable } from '#lib/actions/sortableTable';

	let days = $state(30);
	let data: ExpiryReport | null = $state(null);
	let loading = $state(true);
	let error = $state('');

	onMount(load);

	async function load() {
		loading = true;
		error = '';
		try {
			data = await getExpiryReport(Math.min(Math.max(days || 0, 0), 365));
		} catch (e) {
			error = e instanceof Error ? e.message : t('common.loadFailed');
		} finally {
			loading = false;
		}
	}
</script>

{#key $locale}
<div class="max-w-5xl mx-auto space-y-6">
	<h1 class="text-2xl font-bold">{t('reports.expiryWarning')}</h1>

	<div class="flex flex-wrap items-end gap-4">
		<label class="space-y-1">
			<span class="text-sm font-medium">{t('reports.expiryDays')}</span>
			<input class="input w-24" type="number" min="0" max="365" bind:value={days} />
		</label>
		<button class="btn btn-primary" onclick={load}>{t('reports.run')}</button>
	</div>

	{#if error}
		<ErrorBanner message={error} />
	{:else if loading}
		<p>{t('common.loading')}</p>
	{:else if data}
		<div class="card p-4 flex flex-wrap gap-6">
			<p>{t('reports.expired')} <strong class={data.expired_count > 0 ? 'text-error-700 dark:text-error-300' : ''}>{data.expired_count}</strong></p>
			<p>{t('reports.expiringSoon')} <strong>{data.expiring_count}</strong></p>
		</div>

		<div class="card overflow-x-auto">
			<table class="table" {@attach sortableTable}>
				<thead>
					<tr>
						<th>{t('reports.product')}</th>
						<th>{t('reports.sku')}</th>
						<th>{t('invoice.batchNumber')}</th>
						<th>{t('invoice.expiryDate')}</th>
						<th>{t('reports.daysLeft')}</th>
						<th>{t('reports.stock')}</th>
					</tr>
				</thead>
				<tbody>
					{#each data.items as row (row.lot_id)}
						<tr>
							<td>{row.name}</td>
							<td>{row.sku || '—'}</td>
							<td>{row.batch_number || '—'}</td>
							<td>{formatDate(row.expiry_date.slice(0, 10), $locale)}</td>
							<td class={row.expired ? 'text-error-700 dark:text-error-300 font-semibold' : ''}>
								{row.expired ? t('reports.expired') : Number(row.days_left).toLocaleString()}
							</td>
							<td>{Number(row.remaining_quantity).toLocaleString()}</td>
						</tr>
					{:else}
						<tr>
							<td colspan="6" class="text-muted">{t('reports.noExpiringItems')}</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
	{/if}
</div>
{/key}
