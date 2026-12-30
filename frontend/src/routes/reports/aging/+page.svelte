<script lang="ts">
	import { onMount } from 'svelte';
	import { localDay } from '#lib/dates';
	import { getAgingReport, type AgingReport } from '#lib/api/reports';
	import { t, locale } from '#lib/i18n';
	import ErrorBanner from '#lib/components/ErrorBanner.svelte';
	import DateInput from '#lib/components/DateInput.svelte';
	import { sortableTable } from '#lib/actions/sortableTable';

	let asOf = $state(localDay());
	let data: AgingReport | null = $state(null);
	let loading = $state(true);
	let error = $state('');

	onMount(load);

	async function load() {
		loading = true;
		error = '';
		try {
			data = await getAgingReport(asOf);
		} catch (e) {
			error = e instanceof Error ? e.message : t('common.loadFailed');
		} finally {
			loading = false;
		}
	}

	let sides = $derived.by(() => data
		? [
				{ key: 'receivable', title: t('reports.receivable'), side: data.receivable },
				{ key: 'payable', title: t('reports.payable'), side: data.payable }
			]
		: []);

	const buckets = [
		['current', 'reports.current'],
		['days_1_30', 'reports.days1to30'],
		['days_31_60', 'reports.days31to60'],
		['days_61_90', 'reports.days61to90'],
		['days_over_90', 'reports.over90']
	] as const;
</script>

{#key $locale}
<div class="max-w-5xl mx-auto space-y-6">
	<h1 class="text-2xl font-bold">{t('reports.aging')}</h1>

	<div class="flex flex-wrap items-end gap-4">
		<label class="space-y-1">
			<span class="text-sm font-medium">{t('reports.asOfDate')}</span>
			<DateInput bind:value={asOf} />
		</label>
		<button class="btn btn-primary" onclick={load}>{t('reports.run')}</button>
	</div>

	{#if error}
		<ErrorBanner message={error} />
	{:else if loading}
		<p>{t('common.loading')}</p>
	{:else if data}
		{#each sides as item (item.key)}
			<div class="card overflow-x-auto">
				<h2 class="px-4 pt-4 text-lg font-semibold">{item.title}</h2>
				<table class="table" {@attach sortableTable}>
					<thead>
						<tr>
							<th>{t('reports.party')}</th>
							{#each buckets as [, label]}
								<th>{t(label)}</th>
							{/each}
							<th>{t('reports.total')}</th>
						</tr>
					</thead>
					<tbody>
						{#each item.side.parties as party (item.key + party.party_id)}
							<tr>
								<td>{party.name}</td>
								{#each buckets as [field]}
									<td>{Number(party[field]).toLocaleString()}</td>
								{/each}
								<td class="font-semibold">{Number(party.total).toLocaleString()}</td>
							</tr>
						{/each}
						<tr class="font-bold">
							<td>{t('reports.total')}</td>
							{#each buckets as [field]}
								<td>{Number(item.side.buckets[field]).toLocaleString()}</td>
							{/each}
							<td>{Number(item.side.total).toLocaleString()}</td>
						</tr>
					</tbody>
				</table>
			</div>
		{/each}
	{/if}
</div>
{/key}
