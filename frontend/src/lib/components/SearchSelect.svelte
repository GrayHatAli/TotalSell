<script lang="ts">
	interface Props {
		options?: { id: number; label: string }[];
		value?: number | null | undefined;
		placeholder?: string;
	}

	let { options = [], value = $bindable(), placeholder = '' }: Props = $props();

	let query = $state('');
	let open = $state(false);

	let selected = $derived(options.find((option) => option.id === value) ?? null);
	let filtered = $derived(query
		? options.filter((option) => option.label.toLowerCase().includes(query.toLowerCase()))
		: options);

	function choose(id: number) {
		value = id;
		query = '';
		open = false;
	}
</script>

<div
	class="relative"
	onfocusout={(event) => {
		if (!event.currentTarget.contains(event.relatedTarget as Node)) open = false;
	}}
>
	<input
		class="input"
		{placeholder}
		bind:value={query}
		onfocus={() => (open = true)}
		oninput={() => (open = true)}
		onkeydown={(event) => event.key === 'Escape' && (open = false)}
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
						onmousedown={(event) => { event.preventDefault(); choose(option.id); }}
					>
						{option.label}
					</button>
				</li>
			{/each}
		</ul>
	{/if}
</div>
