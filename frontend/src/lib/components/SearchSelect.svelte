<script lang="ts">
	export let options: { id: number; label: string }[] = [];
	export let value: number | null | undefined = null;
	export let placeholder = '';

	let query = '';
	let open = false;

	$: selected = options.find((option) => option.id === value) ?? null;
	$: filtered = query
		? options.filter((option) => option.label.toLowerCase().includes(query.toLowerCase()))
		: options;

	function choose(id: number) {
		value = id;
		query = '';
		open = false;
	}
</script>

<div
	class="relative"
	on:focusout={(event) => {
		if (!event.currentTarget.contains(event.relatedTarget as Node)) open = false;
	}}
>
	<input
		class="input"
		{placeholder}
		bind:value={query}
		on:focus={() => (open = true)}
		on:input={() => (open = true)}
		on:keydown={(event) => event.key === 'Escape' && (open = false)}
	/>
	{#if selected && !open}
		<p class="mt-1 truncate text-xs text-muted">{selected.label}</p>
	{/if}
	{#if open && filtered.length > 0}
		<ul
			class="absolute z-20 mt-1 max-h-56 w-full overflow-y-auto rounded-xl border p-1 shadow-lg"
			style="border-color: var(--app-border); background: var(--app-panel);"
		>
			{#each filtered.slice(0, 50) as option}
				<li>
					<button
						type="button"
						class="w-full rounded px-2 py-1.5 text-start text-sm hover:bg-[var(--app-panel-muted)]"
						on:mousedown|preventDefault={() => choose(option.id)}
					>
						{option.label}
					</button>
				</li>
			{/each}
		</ul>
	{/if}
</div>
