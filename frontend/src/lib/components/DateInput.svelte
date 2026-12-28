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
	/** Force the calendar shown to the user; 'auto' follows the UI language. */
	export let calendar: 'auto' | 'jalali' | 'gregorian' = 'auto';

	const dispatch = createEventDispatcher<{ change: string }>();
	let text = '';
	let synced = '';
	let syncedLocale = '';
	let invalid = false;
	$: dateLocale = calendar === 'jalali' ? 'fa' : calendar === 'gregorian' ? 'en' : $locale;

	function show(iso: string): string {
		return formatDayInput(iso, dateLocale);
	}

	function read(input: string): string | null {
		return parseDayInput(input, dateLocale);
	}

	// Also refresh on a calendar or locale switch, otherwise typed text goes stale.
	$: if (value !== synced || dateLocale !== syncedLocale) {
		synced = value;
		syncedLocale = dateLocale;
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
	placeholder={dateLocale === 'fa' ? '1405/01/01' : '2026-03-21'}
	value={text}
	on:input={handleInput}
	on:blur={handleBlur}
/>
