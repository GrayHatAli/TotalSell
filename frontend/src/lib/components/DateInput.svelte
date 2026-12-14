<script lang="ts">
	// A date filter. Persian readers type and see Solar Hijri days; the bound
	// value is always the Gregorian day the API expects.
	import { createEventDispatcher } from 'svelte';
	import { locale } from '$lib/i18n';
	import { toGregorian, toJalali } from '$lib/jalali';

	export let value = '';
	export let id: string | undefined = undefined;
	export let required = false;

	const dispatch = createEventDispatcher<{ change: string }>();
	let text = '';
	let synced = '';
	let invalid = false;

	function show(iso: string): string {
		if (!iso) return '';
		return $locale === 'fa' ? toJalali(iso) : iso;
	}

	function read(input: string): string | null {
		const trimmed = input.trim();
		if (!trimmed) return null;
		if ($locale === 'fa') return toGregorian(trimmed);
		return /^\d{4}-\d{2}-\d{2}$/.test(trimmed) ? trimmed : null;
	}

	$: if (value !== synced) {
		synced = value;
		text = show(value);
		invalid = false;
	}

	function handleInput() {
		invalid = false;
		const gregorian = read(text);
		if (gregorian && gregorian !== value) {
			value = gregorian;
			synced = gregorian;
			dispatch('change', gregorian);
		}
	}

	function handleBlur() {
		const typed = text.trim() !== '';
		invalid = typed && !read(text);
		text = show(value);
	}
</script>

<input
	{id}
	{required}
	class="input w-36"
	class:border-error-500={invalid}
	aria-invalid={invalid}
	dir="ltr"
	inputmode="numeric"
	placeholder={$locale === 'fa' ? '1405/01/01' : '2026-03-21'}
	value={text}
	on:input={handleInput}
	on:blur={handleBlur}
/>
