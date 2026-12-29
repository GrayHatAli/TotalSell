<script lang="ts">
	import { createEventDispatcher } from 'svelte';
	import { t } from '#lib/i18n';
	import { createTag, type Tag } from '#lib/api/tags';

	export let tags: Tag[] = [];
	export let selectedIds: number[] = [];
	export let placeholder = '';

	const dispatch = createEventDispatcher<{ created: Tag }>();

	let query = '';
	let open = false;
	let newColor = '#64748b';
	let creating = false;
	let createError = '';

	$: selectedTags = selectedIds
		.map((id) => tags.find((tag) => tag.id === id))
		.filter((tag): tag is Tag => !!tag);
	$: trimmedQuery = query.trim();
	$: filtered = tags.filter(
		(tag) => !selectedIds.includes(tag.id) && tag.name.toLowerCase().includes(trimmedQuery.toLowerCase())
	);
	$: canCreate =
		trimmedQuery.length > 0 &&
		!tags.some((tag) => tag.name.toLowerCase() === trimmedQuery.toLowerCase());

	function addTag(id: number) {
		if (!selectedIds.includes(id)) selectedIds = [...selectedIds, id];
		query = '';
		open = false;
	}

	function removeTag(id: number) {
		selectedIds = selectedIds.filter((x) => x !== id);
	}

	async function createNewTag() {
		const name = trimmedQuery;
		if (!name || creating) return;
		creating = true;
		createError = '';
		try {
			const tag = await createTag({ name, color: newColor });
			tags = [...tags, tag];
			selectedIds = [...selectedIds, tag.id];
			dispatch('created', tag);
			query = '';
			open = false;
		} catch (e) {
			createError = e instanceof Error ? e.message : t('common.error');
		} finally {
			creating = false;
		}
	}

	function tagColor(tag: { color?: string | null }): string {
		const color = (tag.color || '').trim();
		return /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.test(color) ? color : '#64748b';
	}

	function textColor(hex: string): string {
		let value = hex.slice(1);
		if (value.length === 3) value = value.split('').map((c) => c + c).join('');
		const r = parseInt(value.slice(0, 2), 16);
		const g = parseInt(value.slice(2, 4), 16);
		const b = parseInt(value.slice(4, 6), 16);
		const luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255;
		return luminance > 0.6 ? '#111827' : '#ffffff';
	}
</script>

<div
	class="relative"
	on:focusout={(event) => {
		if (!event.currentTarget.contains(event.relatedTarget as Node)) open = false;
	}}
>
	<input
		class="input w-full"
		{placeholder}
		bind:value={query}
		on:focus={() => (open = true)}
		on:input={() => (open = true)}
		on:keydown={(event) => event.key === 'Escape' && (open = false)}
	/>

	{#if open}
		<ul
			class="absolute z-30 mt-1 max-h-56 w-full overflow-y-auto rounded-xl border p-1 shadow-lg"
			style="border-color: var(--app-border); background: var(--app-panel);"
		>
			{#each filtered.slice(0, 100) as tag (tag.id)}
				<li>
					<button
						type="button"
						class="flex w-full items-center gap-2 rounded px-2 py-1.5 text-start text-sm hover:bg-[var(--app-panel-muted)]"
						on:mousedown|preventDefault={() => addTag(tag.id)}
					>
						<span class="h-3 w-3 shrink-0 rounded" style="background: {tagColor(tag)}"></span>
						{tag.name}
					</button>
				</li>
			{/each}
			{#if filtered.length === 0 && !canCreate}
				<li class="px-2 py-1.5 text-xs text-muted">{t('products.noTagsFound')}</li>
			{/if}
			{#if canCreate}
				<li class="flex items-center gap-2 border-t px-2 py-1.5" style="border-color: var(--app-border);">
					<input
						type="color"
						class="h-6 w-6 shrink-0 cursor-pointer rounded border-0 bg-transparent p-0"
						bind:value={newColor}
						title={t('products.createTagColor')}
						aria-label={t('products.createTagColor')}
					/>
					<button
						type="button"
						class="flex-1 text-start text-sm font-medium text-[var(--app-primary)]"
						disabled={creating}
						on:mousedown|preventDefault={createNewTag}
					>
						{creating ? t('products.creatingTag') : t('products.createTag').replace('{name}', trimmedQuery)}
					</button>
				</li>
			{/if}
		</ul>
	{/if}
	{#if createError}
		<p class="mt-1 text-xs text-error-700 dark:text-error-300">{createError}</p>
	{/if}

	{#if selectedTags.length > 0}
		<div class="mt-2 flex flex-wrap gap-1.5">
			{#each selectedTags as tag (tag.id)}
				<span
					class="inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-xs font-medium"
					style="background: {tagColor(tag)}; color: {textColor(tagColor(tag))}"
				>
					{tag.name}
					<button
						type="button"
						class="leading-none opacity-80 hover:opacity-100"
						title={t('products.removeTag')}
						aria-label={t('products.removeTag')}
						on:click={() => removeTag(tag.id)}
					>
						×
					</button>
				</span>
			{/each}
		</div>
	{/if}
</div>
