<script lang="ts">
	// A date filter. Persian readers type and see Solar Hijri days; the bound
	// value is always the Gregorian day the API expects.
	import { createEventDispatcher } from 'svelte';
	import { locale } from '$lib/i18n';
	import { formatDayInput, parseDayInput } from '$lib/dates';

	export let value = '';
	export let id: string | undefined = undefined;
	export let required = false;
	export let fullWidth = false;

	const dispatch = createEventDispatcher<{ change: string }>();
	let text = '';
	let synced = '';
	let syncedLocale = '';
	let invalid = false;

	function show(iso: string): string {
		return formatDayInput(iso, $locale);
	}

	function read(input: string): string | null {
		return parseDayInput(input, $locale);
	}

	// Also refresh on a locale switch, otherwise typed Jalali text outlives English.
	$: if (value !== synced || $locale !== syncedLocale) {
		synced = value;
		syncedLocale = $locale;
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
	class="input"
	class:w-36={!fullWidth}
	class:w-full={fullWidth}
	class:border-error-500={invalid}
	aria-invalid={invalid}
	dir="ltr"
	inputmode="numeric"
	placeholder={$locale === 'fa' ? '1405/01/01' : '2026-03-21'}
	value={text}
	on:input={handleInput}
	on:blur={handleBlur}
/>
