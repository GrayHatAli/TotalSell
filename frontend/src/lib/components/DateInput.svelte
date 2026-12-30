<script lang="ts">
	// A date picker. Persian readers type and see Solar Hijri days; the bound
	// value is always the Gregorian day the API expects.
	import { t, locale } from '#lib/i18n';
	import { formatDayInput, localDay, parseDayInput } from '#lib/dates';
	import { jalaliMonthLength, toGregorian, toJalali } from '#lib/jalali';

	
	interface Props {
		value?: string;
		id?: string | undefined;
		required?: boolean;
		fullWidth?: boolean;
		small?: boolean;
		/** Force the calendar shown to the user; 'auto' follows the UI language. */
		calendar?: 'auto' | 'jalali' | 'gregorian';
		onchange?: (iso: string) => void;
	}

	let {
		value = $bindable(''),
		id = undefined,
		required = false,
		fullWidth = false,
		small = false,
		calendar = 'auto',
		onchange
	}: Props = $props();
	const pad2 = (n: number) => String(n).padStart(2, '0');
	const JALALI_MONTHS = [
		'فروردین', 'اردیبهشت', 'خرداد', 'تیر', 'مرداد', 'شهریور',
		'مهر', 'آبان', 'آذر', 'دی', 'بهمن', 'اسفند'
	];
	const GREGORIAN_MONTHS = [
		'January', 'February', 'March', 'April', 'May', 'June',
		'July', 'August', 'September', 'October', 'November', 'December'
	];
	const JALALI_WEEKDAYS = ['ش', 'ی', 'د', 'س', 'چ', 'پ', 'ج'];
	const GREGORIAN_WEEKDAYS = ['Su', 'Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa'];

	const today = localDay();
	let text = $state('');
	let synced = $state('');
	let syncedLocale = $state('');
	let invalid = $state(false);
	let open = $state(false);
	let viewYear = $state(0);
	let viewMonth = $state(1);
	let viewLocale = $state('');
	let dateLocale = $derived(calendar === 'jalali' ? 'fa' : calendar === 'gregorian' ? 'en' : $locale);

	function read(input: string): string | null {
		return parseDayInput(input, dateLocale);
	}

	// Reformat the text when the value, calendar or locale changes.
	$effect.pre(() => {
		if (value !== synced || dateLocale !== syncedLocale) {
			synced = value;
			syncedLocale = dateLocale;
			text = formatDayInput(value, dateLocale);
			invalid = false;
		}
	});

	function handleInput(event: Event) {
		invalid = false;
		// Keep the bound text in sync with the DOM so a later calendar switch
		// can reformat what the user typed.
		text = (event.currentTarget as HTMLInputElement).value;
		const gregorian = read(text);
		if (gregorian && gregorian !== value) {
			value = gregorian;
			synced = gregorian;
			onchange?.(gregorian);
		}
	}

	function handleBlur() {
		const typed = text.trim() !== '';
		invalid = typed && !read(text);
		text = formatDayInput(value, dateLocale);
	}

	function setViewFromValue(loc: string) {
		const base = value || today;
		if (loc === 'fa') {
			const [y, m] = toJalali(base).split('/').map(Number);
			viewYear = y;
			viewMonth = m;
		} else {
			const [y, m] = base.split('-').map(Number);
			viewYear = y;
			viewMonth = m;
		}
	}

	function togglePicker() {
		open = !open;
		if (open) setViewFromValue(dateLocale);
	}

	// A calendar switch while the picker is open must move the view too.
	$effect.pre(() => {
		if (dateLocale !== viewLocale) {
			viewLocale = dateLocale;
			if (open) setViewFromValue(dateLocale);
		}
	});

	function shiftMonth(step: number) {
		viewMonth += step;
		if (viewMonth < 1) {
			viewMonth = 12;
			viewYear -= 1;
		} else if (viewMonth > 12) {
			viewMonth = 1;
			viewYear += 1;
		}
	}

	function buildDays(loc: string, y: number, m: number) {
		const jalali = loc === 'fa';
		const length = jalali ? jalaliMonthLength(y, m) : new Date(Date.UTC(y, m, 0)).getUTCDate();
		const days: { label: string; iso: string }[] = [];
		for (let d = 1; d <= length; d += 1) {
			const iso = jalali ? toGregorian(`${y}/${pad2(m)}/${pad2(d)}`) : `${y}-${pad2(m)}-${pad2(d)}`;
			if (iso) days.push({ label: String(d), iso });
		}
		return days;
	}

	let days = $derived(open ? buildDays(dateLocale, viewYear, viewMonth) : []);
	let firstDay = $derived(days.length > 0 ? days[0].iso : '');
	let firstWeekday = $derived(firstDay ? new Date(`${firstDay}T00:00:00Z`).getUTCDay() : 0);
	// Persian weeks start on Saturday, English weeks on Sunday.
	let offset = $derived(dateLocale === 'fa' ? (firstWeekday + 1) % 7 : firstWeekday);
	let weekdays = $derived(dateLocale === 'fa' ? JALALI_WEEKDAYS : GREGORIAN_WEEKDAYS);
	let monthLabel = $derived(`${dateLocale === 'fa' ? JALALI_MONTHS[viewMonth - 1] : GREGORIAN_MONTHS[viewMonth - 1]} ${viewYear}`);

	function pick(iso: string) {
		const changed = iso !== value;
		value = iso;
		synced = iso;
		syncedLocale = dateLocale;
		text = formatDayInput(iso, dateLocale);
		invalid = false;
		open = false;
		if (changed) onchange?.(iso);
	}
</script>

<div class="relative {fullWidth ? 'w-full' : 'w-36'}">
	<input
		{id}
		{required}
		class="input pe-8 {small ? 'input-sm' : ''} {invalid ? 'border-error-500' : ''}"
		aria-invalid={invalid}
		dir="ltr"
		inputmode="numeric"
		placeholder={dateLocale === 'fa' ? '1405/01/01' : '2026-03-21'}
		value={text}
		oninput={handleInput}
		onblur={handleBlur}
	/>
	<button
		type="button"
		class="absolute inset-y-0 end-1 flex items-center px-1 text-muted hover:text-[var(--app-ink)]"
		aria-label={t('date.choose')}
		aria-expanded={open}
		onclick={togglePicker}
	>
		<svg class="{small ? 'h-3.5 w-3.5' : 'h-4 w-4'}" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
			<rect x="3" y="4" width="18" height="18" rx="2" />
			<path stroke-linecap="round" d="M16 2v4M8 2v4M3 10h18" />
		</svg>
	</button>
	{#if open}
		<div
			class="absolute top-full start-0 z-40 mt-1 w-60 rounded-lg border p-2 shadow-lg"
			style="border-color: var(--app-border); background: var(--app-panel);"
		>
			<div class="mb-1 flex items-center justify-between gap-1">
				<button
					type="button"
					class="btn btn-ghost btn-sm !min-h-0 !px-2 !py-1"
					aria-label={t('date.prevMonth')}
					onclick={() => shiftMonth(-1)}
				>
					‹
				</button>
				<span class="text-xs font-semibold">{monthLabel}</span>
				<button
					type="button"
					class="btn btn-ghost btn-sm !min-h-0 !px-2 !py-1"
					aria-label={t('date.nextMonth')}
					onclick={() => shiftMonth(1)}
				>
					›
				</button>
			</div>
			<div class="grid grid-cols-7 gap-0.5 text-center">
				{#each weekdays as w}
					<span class="py-1 text-[0.65rem] text-muted">{w}</span>
				{/each}
				{#each Array(offset) as _, i (i)}
					<span></span>
				{/each}
				{#each days as day (day.iso)}
					<button
						type="button"
						class="h-7 w-7 rounded-md text-xs {day.iso === value
							? 'bg-[var(--app-primary)] text-white'
							: day.iso === today
								? 'border border-[var(--app-primary)] text-[var(--app-primary)]'
								: 'hover:bg-[var(--app-panel-muted)]'}"
						onclick={() => pick(day.iso)}
					>
						{day.label}
					</button>
				{/each}
			</div>
			<button
				type="button"
				class="mt-1 w-full rounded-md py-1 text-xs text-muted hover:bg-[var(--app-panel-muted)]"
				onclick={() => pick(today)}
			>
				{t('date.today')}
			</button>
		</div>
	{/if}
</div>
