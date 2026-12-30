<script lang="ts">
	import { onMount } from 'svelte';
	import { localDay } from '#lib/dates';
	import { getProfitLoss } from '#lib/api/reports';
	import { t, locale } from '#lib/i18n';
	import DateInput from '#lib/components/DateInput.svelte';

	let fromDate = $state('');
	let toDate = $state('');
	let result: any = $state(null);
	let loading = $state(true);

	onMount(async () => {
		const today = localDay();
		fromDate = `${new Date().getFullYear()}-01-01`;
		toDate = today;
		await load();
	});

	async function load() {
		loading = true;
		try {
			result = await getProfitLoss(fromDate, toDate);
		} catch (e) {
			result = null;
		} finally {
			loading = false;
		}
	}
</script>

{#key $locale}
<div class="max-w-5xl mx-auto space-y-6">
	<h1 class="text-2xl font-bold">{t('reports.profitLoss')}</h1>
	<div class="flex gap-4">
		<label class="space-y-1">
			<span class="text-sm font-medium">{t('reports.from')}</span>
			<DateInput bind:value={fromDate} />
		</label>
		<label class="space-y-1">
			<span class="text-sm font-medium">{t('reports.to')}</span>
			<DateInput bind:value={toDate} />
		</label>
		<button class="btn btn-primary mt-5" onclick={load}>{t('reports.run')}</button>
	</div>

	{#if loading}
		<p>{t('common.loading')}</p>
	{:else if result}
		<div class="card p-6 space-y-4">
			<div class="flex justify-between">
				<span>{t('reports.totalRevenue')}</span>
				<span class="font-mono">{Number(result.total_revenue).toLocaleString()}</span>
			</div>
			<div class="flex justify-between">
				<span>{t('reports.totalExpenses')}</span>
				<span class="font-mono">{Number(result.total_expenses).toLocaleString()}</span>
			</div>
			<div class="flex justify-between text-lg font-bold border-t pt-2">
				<span>{t('reports.netProfit')}</span>
				<span class="font-mono">{Number(result.net_profit).toLocaleString()}</span>
			</div>
		</div>
	{/if}
</div>
{/key}