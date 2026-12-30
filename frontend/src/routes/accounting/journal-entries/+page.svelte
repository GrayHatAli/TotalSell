<script lang="ts">
	import { onMount } from 'svelte';
	import { listJournalEntries } from '#lib/api/journalEntries';
	import { t, locale } from '#lib/i18n';
	import { formatDate } from '#lib/dates';
	import ErrorBanner from '#lib/components/ErrorBanner.svelte';
	import Pagination from '#lib/components/Pagination.svelte';
	import { sortableTable } from '#lib/actions/sortableTable';

	let entries: { items: any[]; total: number; page: number; page_size: number } = $state({ items: [], total: 0, page: 1, page_size: 20 });
	let pageSize = $state(20);
	let loading = $state(true);
	let error = $state('');

	async function loadEntries(targetPage = entries.page, targetSize = pageSize) {
		loading = true;
		try {
			if (targetSize === 0) {
				let all: any[] = [];
				let p = 1;
				let tot = 0;
				do {
					const res = await listJournalEntries({ page: p, page_size: 200 });
					all = all.concat(res.items);
					tot = res.total;
					p++;
				} while (all.length < tot );
				entries = { items: all, total: tot, page: 1, page_size: 0 };
				pageSize = 0;
			} else {
				entries = await listJournalEntries({ page: targetPage, page_size: targetSize });
				pageSize = targetSize;
			}
		} catch (e) {
			error = e instanceof Error ? e.message : t('common.loadFailed');
		} finally {
			loading = false;
		}
	}

	onMount(async () => {
		await loadEntries(1, pageSize);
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
	{:else if !entries.items || entries.items.length === 0}
		<p>{t('common.noResults')}</p>
	{:else}
		<div class="card overflow-x-auto">
			<table class="table" {@attach sortableTable}>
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
					{#each entries.items as e}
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
		<Pagination total={entries.total} page={entries.page} pageSize={pageSize} onChange={(p) => loadEntries(p, pageSize)} onPageSizeChange={(s) => loadEntries(1, s)} />
	{/if}
</div>
{/key}