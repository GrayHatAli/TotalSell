<script lang="ts">
	import { onMount } from 'svelte';
	import { listJournalEntries } from '$lib/api/journalEntries';
	import { t, locale } from '$lib/i18n';
	import { formatDate } from '$lib/dates';
	import ErrorBanner from '$lib/components/ErrorBanner.svelte';

	let entries: any[] = [];
	let loading = true;
	let error = '';

	onMount(async () => {
		try {
			const resp = await listJournalEntries({ page: 1, page_size: 200 });
			entries = resp.items;
		} catch (e) {
			error = e instanceof Error ? e.message : t('common.loadFailed');
		} finally {
			loading = false;
		}
	});
</script>

{#key $locale}
<div class="max-w-5xl mx-auto space-y-6">
	<div class="flex flex-wrap items-center justify-between gap-3">
		<h1 class="text-2xl font-bold">{t('nav.accounting')}</h1>
		<a class="btn" href="/accounting/opening-balances">{t('openingBalances.title')}</a>
	</div>

	{#if error}
		<ErrorBanner message={error} />
	{/if}

	{#if loading}
		<p>{t('common.loading')}</p>
	{:else if !entries || entries.length === 0}
		<p>{t('common.noResults')}</p>
	{:else}
		<div class="card overflow-x-auto">
			<table class="table">
				<thead>
					<tr>
						<th>#</th>
						<th>{t('accounting.date')}</th>
						<th>{t('accounting.description')}</th>
						<th>{t('accounting.refType')}</th>
						<th>{t('accounting.refId')}</th>
					</tr>
				</thead>
				<tbody>
					{#each entries as e}
						<tr>
							<td>{e.entry_id || e.id}</td>
							<td>{formatDate(e.date, $locale)}</td>
							<td>{e.description || '—'}</td>
							<td>{e.reference_type || '—'}</td>
							<td>{e.reference_id || '—'}</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
	{/if}
</div>
{/key}