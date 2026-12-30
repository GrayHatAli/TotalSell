<script lang="ts">
	import { onMount } from 'svelte';
	import { createJournalEntry } from '#lib/api/journalEntries';
	import { listAccounts } from '#lib/api/accounts';
	import { t, locale } from '#lib/i18n';
	import { accountName } from '#lib/accountLabels';
	import ErrorBanner from '#lib/components/ErrorBanner.svelte';

	let accounts: { id: number; code: string; name: string }[] = $state([]);
	let description = $state('');
	let lines: { account_id: number; debit: number; credit: number; note?: string }[] = $state([]);
	let error = $state('');

	function addLine() {
		lines = [...lines, { account_id: 0, debit: 0, credit: 0 }];
	}

	function removeLine(idx: number) {
		lines = lines.filter((_, i) => i !== idx);
	}

	let totalDebit = $derived(lines.reduce((s, l) => s + (Number(l.debit) || 0), 0));
	let totalCredit = $derived(lines.reduce((s, l) => s + (Number(l.credit) || 0), 0));
	let balanced = $derived(lines.length > 0 && totalDebit === totalCredit);

	onMount(async () => {
		const _accs = await listAccounts({ page: 1, page_size: 100 });
		let _all = _accs.items;
		let _p = 2;
		while (_all.length < _accs.total) {
			const _r = await listAccounts({ page: _p, page_size: 100 });
			_all = _all.concat(_r.items);
			_p++;
			if (_r.items.length === 0) break;
		}
		accounts = _all;
	});

	async function handleSave() {
		try {
			await createJournalEntry({
				date: new Date().toISOString(),
				description: description || undefined,
				lines,
			});
			lines = [];
			description = '';
			error = '';
			alert(t('accounting.entrySaved'));
		} catch (e) {
			error = e instanceof Error ? e.message : t('common.saveFailed');
		}
	}
</script>

{#key $locale}
<div class="max-w-3xl mx-auto space-y-6">
	<h1 class="text-2xl font-bold">{t('accounting.manualEntryTitle')}</h1>

	{#if error}
		<ErrorBanner message={error} />
	{/if}

	<div class="card p-6 space-y-4">
		<label class="space-y-1">
			<span class="text-sm font-medium">{t('accounting.description')}</span>
			<input class="input w-full" bind:value={description} />
		</label>

		<div class="space-y-2">
			<div class="flex items-center justify-between">
				<h3 class="font-semibold">{t('accounting.lines')}</h3>
				<button class="btn btn-sm variant-soft" onclick={addLine}>{t('accounting.addLine')}</button>
			</div>
			{#each lines as line, idx}
				<div class="grid grid-cols-12 gap-2 items-end p-3 bg-surface-100 dark:bg-surface-800 rounded">
					<label class="col-span-5 space-y-1">
						<span class="text-xs font-medium">{t('accounting.account')}</span>
						<select class="select w-full" bind:value={line.account_id}>
							<option value={0}>{t('accounting.selectAccount')}</option>
							{#each accounts as a}
								<option value={a.id}>{a.code} — {accountName(a)}</option>
							{/each}
						</select>
					</label>
					<label class="col-span-3 space-y-1">
						<span class="text-xs font-medium">{t('accounting.debit')}</span>
						<input class="input w-full" type="number" bind:value={line.debit} min="0" />
					</label>
					<label class="col-span-3 space-y-1">
						<span class="text-xs font-medium">{t('accounting.credit')}</span>
						<input class="input w-full" type="number" bind:value={line.credit} min="0" />
					</label>
					<button class="col-span-1 btn btn-sm variant-soft-error" onclick={() => removeLine(idx)}>×</button>
				</div>
			{/each}
		</div>

		<div class="flex items-center justify-between text-sm">
			<div>{t('accounting.totalDebit')}: {totalDebit.toLocaleString()}</div>
			<div>{t('accounting.totalCredit')}: {totalCredit.toLocaleString()}</div>
			<div class={balanced ? 'text-success-700 dark:text-success-300' : 'text-error-700 dark:text-error-300'}>
				{balanced ? t('accounting.balanced') : t('accounting.notBalanced')}
			</div>
		</div>

		<div class="flex justify-end">
			<button class="btn btn-primary" disabled={!balanced} onclick={handleSave}>{t('accounting.saveEntry')}</button>
		</div>
	</div>
</div>
{/key}