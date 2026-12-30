<script lang="ts">
	import { onMount } from 'svelte';
	import { localDay } from '#lib/dates';
	import { getBalanceSheet } from '#lib/api/reports';
	import { t, locale } from '#lib/i18n';
	import DateInput from '#lib/components/DateInput.svelte';

	let date = $state('');
	let data: any = $state(null);
	let loading = $state(true);

	onMount(async () => {
		date = localDay();
		await load();
	});

	async function load() {
		loading = true;
		try {
			data = await getBalanceSheet(date || undefined);
		} catch (e) {
			data = null;
		} finally {
			loading = false;
		}
	}
</script>

{#key $locale}
<div class="max-w-5xl mx-auto space-y-6">
	<h1 class="text-2xl font-bold">{t('reports.balanceSheet')}</h1>
	<label class="space-y-1">
		<span class="text-sm font-medium">{t('reports.asOfDate')}</span>
		<DateInput bind:value={date} onchange={load} />
	</label>

	{#if loading}
		<p>{t('common.loading')}</p>
	{:else if data}
		<div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
			<div class="card p-4">
				<h3 class="font-semibold mb-2">{t('reports.assets')}</h3>
				<p class="text-xl font-mono">{Number(data.total_assets).toLocaleString()}</p>
			</div>
			<div class="card p-4">
				<h3 class="font-semibold mb-2">{t('reports.liabilities')}</h3>
				<p class="text-xl font-mono">{Number(data.total_liabilities).toLocaleString()}</p>
			</div>
			<div class="card p-4">
				<h3 class="font-semibold mb-2">{t('reports.equity')}</h3>
				<p class="text-xl font-mono">{Number(data.total_equity).toLocaleString()}</p>
			</div>
		</div>
		<div class="card p-4 mt-4">
			<div class="flex justify-between">
				<span>{t('reports.liabilitiesPlusEquity')}</span>
				<span class="font-mono">{Number(data.liabilities_plus_equity).toLocaleString()}</span>
			</div>
			<div class="flex justify-between mt-2">
				<span>{t('reports.balanced')}</span>
				<span class={data.is_balanced ? 'text-success-700 dark:text-success-300' : 'text-error-700 dark:text-error-300'}>
					{data.is_balanced ? t('reports.yes') : t('reports.no')}
				</span>
			</div>
		</div>
	{/if}
</div>
{/key}