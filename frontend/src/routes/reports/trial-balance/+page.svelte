<script lang="ts">
	import { onMount } from 'svelte';
	import { getTrialBalance } from '#lib/api/reports';
	import { t, locale } from '#lib/i18n';
	import { accountName } from '#lib/accountLabels';
	import DateInput from '#lib/components/DateInput.svelte';
	import Pagination from '#lib/components/Pagination.svelte';
	import { sortableTable } from '#lib/actions/sortableTable';

	let rows: any[] = $state([]);
	let page = $state(1);
	let pageSize = $state(20);
	let loading = $state(true);
	let date = $state('');

	onMount(load);

	async function load() {
		loading = true;
		rows = await getTrialBalance(date || undefined);
		page = 1;
		loading = false;
	}
</script>

{#key $locale}
<div class="max-w-5xl mx-auto space-y-6">
	<h1 class="text-2xl font-bold">{t('reports.trialBalance')}</h1>
	<label class="space-y-1">
		<span class="text-sm font-medium">{t('reports.asOfDate')}</span>
		<DateInput bind:value={date} onchange={load} />
	</label>

	{#if loading}
		<p>{t('common.loading')}</p>
	{:else}
		<div class="card overflow-x-auto">
			<table class="table" {@attach sortableTable}>
				<thead>
					<tr>
						<th>{t('reports.code')}</th>
						<th>{t('reports.name')}</th>
						<th>{t('accounting.debit')}</th>
						<th>{t('accounting.credit')}</th>
						<th>{t('reports.balance')}</th>
					</tr>
				</thead>
				<tbody>
					{#each (pageSize === 0 ? rows : rows.slice((page-1)*pageSize, page*pageSize)) as r}
						<tr>
							<td>{r.code}</td>
							<td>{accountName(r)}</td>
							<td>{Number(r.debit).toLocaleString()}</td>
							<td>{Number(r.credit).toLocaleString()}</td>
							<td>{Number(r.balance).toLocaleString()}</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
		<Pagination total={rows.length} page={page} pageSize={pageSize} onChange={(p) => (page = p)} onPageSizeChange={(s) => { page = 1; pageSize = s; }} />
	{/if}
</div>
{/key}