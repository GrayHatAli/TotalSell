<script lang="ts">
	export let total = 0;
	export let page = 1;
	export let pageSize = 20;
	export let sizes: number[] = [20, 50, 100];
	export let allowAll = true;
	export let onChange: (page: number) => void = () => {};
	export let onPageSizeChange: (size: number) => void = () => {};

	$: totalPages = pageSize > 0 ? Math.max(1, Math.ceil(total / pageSize)) : 1;
	$: start = total === 0 ? 0 : (page - 1) * pageSize + 1;
	$: end = pageSize > 0 ? Math.min(total, page * pageSize) : total;

	function go(p: number) {
		if (p < 1 || p > totalPages || p === page) return;
		onChange(p);
	}

	function handleSize(e: Event) {
		const v = (e.currentTarget as HTMLSelectElement).value;
		onPageSizeChange(v === 'all' ? 0 : Number(v));
	}
</script>

{#if total > 0}
	<div class="flex flex-wrap items-center justify-between gap-3 py-3 text-sm">
		<div class="text-muted">
			{start}–{end} / {total}
		</div>
		<div class="flex items-center gap-2">
			<select class="select !w-24 !py-1" on:change={handleSize} value={pageSize === 0 ? 'all' : String(pageSize)}>
				{#each sizes as s}
					<option value={s}>{s}</option>
				{/each}
				{#if allowAll}
					<option value="all">All</option>
				{/if}
			</select>
			<button class="btn btn-sm" on:click={() => go(page - 1)} disabled={page <= 1}>‹</button>
			<span class="px-2">{page} / {totalPages}</span>
			<button class="btn btn-sm" on:click={() => go(page + 1)} disabled={page >= totalPages}>›</button>
		</div>
	</div>
{/if}