<script lang="ts">
	interface Props {
		total?: number;
		page?: number;
		pageSize?: number;
		sizes?: number[];
		allowAll?: boolean;
		onChange?: (page: number) => void;
		onPageSizeChange?: (size: number) => void;
	}

	let {
		total = 0,
		page = 1,
		pageSize = 20,
		sizes = [20, 50, 100],
		allowAll = true,
		onChange = () => {},
		onPageSizeChange = () => {}
	}: Props = $props();

	let totalPages = $derived(pageSize > 0 ? Math.max(1, Math.ceil(total / pageSize)) : 1);
	let start = $derived(total === 0 ? 0 : (page - 1) * pageSize + 1);
	let end = $derived(pageSize > 0 ? Math.min(total, page * pageSize) : total);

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
			<select class="select !w-24 !py-1" onchange={handleSize} value={pageSize === 0 ? 'all' : String(pageSize)}>
				{#each sizes as s}
					<option value={s}>{s}</option>
				{/each}
				{#if allowAll}
					<option value="all">All</option>
				{/if}
			</select>
			<button class="btn btn-sm" onclick={() => go(page - 1)} disabled={page <= 1}>‹</button>
			<span class="px-2">{page} / {totalPages}</span>
			<button class="btn btn-sm" onclick={() => go(page + 1)} disabled={page >= totalPages}>›</button>
		</div>
	</div>
{/if}