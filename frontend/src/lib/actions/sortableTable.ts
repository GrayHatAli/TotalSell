// Client-side column sorting for any `<table class="table">` with `use:sortableTable`.
// Clicking a header sorts rows by that column; clicking again reverses it.
// A MutationObserver re-applies the active sort after Svelte updates rows.

type SortValue = number | string | null;

const collator = new Intl.Collator('fa', { numeric: true, sensitivity: 'base' });

function normalizeDigits(text: string): string {
	return text
		.replace(/[\u06F0-\u06F9]/g, (ch) => String(ch.charCodeAt(0) - 0x06f0))
		.replace(/[\u0660-\u0669]/g, (ch) => String(ch.charCodeAt(0) - 0x0660));
}

function stamp(year: string, month: string, day: string, hour?: string, minute?: string): number {
	return Number(
		`${year}${month.padStart(2, '0')}${day.padStart(2, '0')}${(hour ?? '0').padStart(2, '0')}${minute ?? '00'}`
	);
}

function parseValue(raw: string): SortValue {
	const text = raw.replace(/[\u200e\u200f]/g, '').trim();
	if (!text || text === '—' || text === '-') return null;
	const numeric = text.replace(/[,٬\s]/g, '').replace(/[%٪]/g, '');
	if (/^[+-]?(?:\d+\.?\d*|\.\d+)$/.test(numeric)) return Number(numeric);
	// Jalali/ISO dates are YYYY/MM/DD; English dates are DD/MM/YYYY. Turn both
	// into one number so calendar order beats day-of-month order.
	let m = text.match(/^(\d{4})[/-](\d{1,2})[/-](\d{1,2})(?:[,،\s]+(\d{1,2}):(\d{2}))?/);
	if (m) return stamp(m[1], m[2], m[3], m[4], m[5]);
	m = text.match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})(?:[,،\s]+(\d{1,2}):(\d{2}))?/);
	if (m) return stamp(m[3], m[2], m[1], m[4], m[5]);
	return text;
}

function cellValue(row: HTMLTableRowElement, index: number): SortValue {
	const cell = row.cells[index] as HTMLElement | undefined;
	if (!cell) return null;
	const explicit = cell.dataset.sort;
	if (explicit !== undefined) return parseValue(normalizeDigits(explicit));
	return parseValue(normalizeDigits(cell.textContent ?? ''));
}

function isSortableHeader(th: HTMLTableCellElement): boolean {
	if (!(th.textContent ?? '').trim()) return false;
	if (th.querySelector('input, select, textarea, button')) return false;
	if (th.classList.contains('text-end') || th.classList.contains('!text-end')) return false;
	return true;
}

export function sortableTable(table: HTMLTableElement) {
	const thead = table.tHead;
	const tbody = table.tBodies[0];
	if (!thead || !tbody || !thead.rows.length) return;

	const headers = Array.from(thead.rows[0].cells);
	const controller = new AbortController();
	let sortIndex = -1;
	let sortDir: 1 | -1 = 1;

	initColumnResize(table, headers, controller);

	function applySort() {
		const rows = Array.from(tbody.rows);
		if (sortIndex >= 0 && rows.length > 1) {
			const ordered = rows
				.map((row, index) => ({ row, index, value: cellValue(row, sortIndex) }))
				.sort((a, b) => {
					if (a.value === null || b.value === null) {
						if (a.value === b.value) return a.index - b.index;
						return a.value === null ? 1 : -1;
					}
					const cmp =
						typeof a.value === 'number' && typeof b.value === 'number'
							? a.value - b.value
							: collator.compare(String(a.value), String(b.value));
					return (cmp || a.index - b.index) * sortDir;
				});
			const fragment = document.createDocumentFragment();
			for (const item of ordered) fragment.appendChild(item.row);
			tbody.appendChild(fragment);
		}
		observer.takeRecords();
	}

	function sortBy(index: number) {
		if (sortIndex === index) {
			sortDir = sortDir === 1 ? -1 : 1;
		} else {
			sortIndex = index;
			sortDir = 1;
		}
		headers.forEach((th, i) => {
			th.setAttribute('aria-sort', i === sortIndex ? (sortDir === 1 ? 'ascending' : 'descending') : 'none');
		});
		applySort();
	}

	const observer = new MutationObserver(() => {
		if (sortIndex >= 0) applySort();
	});
	observer.observe(tbody, { childList: true, subtree: true, characterData: true });

	headers.forEach((th, index) => {
		if (!isSortableHeader(th)) return;
		th.dataset.sortable = '';
		th.setAttribute('aria-sort', 'none');
		th.addEventListener('click', () => sortBy(index), { signal: controller.signal });
	});

	return {
		destroy() {
			controller.abort();
			observer.disconnect();
		}
	};
}

// ---------- Manual column width ----------
// Every table with `use:sortableTable` also gets a drag handle on each header
// edge. Dragging moves the border between two columns, so the table keeps its
// total width. Widths are saved per page + header titles in localStorage, so
// tables on the same page (e.g. Settings) keep separate widths.

const STORAGE_PREFIX = 'table-col-widths:';
const MIN_COL_WIDTH = 48;

function storageKey(table: HTMLTableElement, headers: HTMLTableCellElement[]): string {
	const labels = headers.map((th, i) => (th.textContent ?? '').trim().replace(/\s+/g, ' ') || `#${i}`);
	return `${STORAGE_PREFIX}${location.pathname}:${labels.join('|')}`;
}

function applySavedWidths(table: HTMLTableElement, headers: HTMLTableCellElement[]) {
	try {
		const raw = localStorage.getItem(storageKey(table, headers));
		if (!raw) return;
		const fractions = JSON.parse(raw) as number[];
		if (!Array.isArray(fractions) || fractions.length !== headers.length) return;
		const total = fractions.reduce((sum, f) => sum + f, 0);
		if (!(total > 0)) return;
		table.dataset.fixedLayout = '';
		table.style.tableLayout = 'fixed';
		headers.forEach((th, i) => {
			th.style.width = `${(fractions[i] / total) * 100}%`;
		});
	} catch {
		// Saved widths are optional: ignore bad or unavailable storage.
	}
}

function saveWidths(table: HTMLTableElement, headers: HTMLTableCellElement[]) {
	try {
		const widths = headers.map((th) => th.getBoundingClientRect().width);
		const total = widths.reduce((sum, w) => sum + w, 0);
		if (!(total > 0)) return;
		localStorage.setItem(storageKey(table, headers), JSON.stringify(widths.map((w) => w / total)));
	} catch {
		// Storage may be full or disabled; resizing still works this session.
	}
}

function initColumnResize(
	table: HTMLTableElement,
	headers: HTMLTableCellElement[],
	controller: AbortController
) {
	if (headers.length < 2) return;
	applySavedWidths(table, headers);

	headers.forEach((th, index) => {
		if (index === headers.length - 1) return; // last column has no border to drag
		const handle = document.createElement('span');
		handle.className = 'col-resize-handle';
		handle.setAttribute('aria-hidden', 'true');
		handle.addEventListener('click', (e) => e.stopPropagation(), { signal: controller.signal });
		handle.addEventListener('pointerdown', (e) => startDrag(e, th, index), { signal: controller.signal });
		th.appendChild(handle);
	});

	function startDrag(e: PointerEvent, th: HTMLTableCellElement, index: number) {
		if (e.button !== 0) return;
		e.preventDefault();
		e.stopPropagation();
		const handle = e.currentTarget as HTMLElement;
		const next = headers[index + 1];
		const startX = e.clientX;
		const startWidths = headers.map((h) => h.getBoundingClientRect().width);
		const total = startWidths.reduce((sum, w) => sum + w, 0);
		table.dataset.fixedLayout = '';
		table.style.tableLayout = 'fixed';
		table.style.width = `${total}px`;
		headers.forEach((h, i) => {
			h.style.width = `${startWidths[i]}px`;
		});
		const rtl = getComputedStyle(table).direction === 'rtl';
		const sign = rtl ? -1 : 1;
		const minDelta = -(startWidths[index] - MIN_COL_WIDTH);
		const maxDelta = startWidths[index + 1] - MIN_COL_WIDTH;
		let delta = 0;
		handle.classList.add('dragging');
		try {
			handle.setPointerCapture(e.pointerId);
		} catch {
			// Pointer capture is a nice-to-have; window listeners still track the drag.
		}

		const onMove = (ev: PointerEvent) => {
			delta = Math.min(Math.max((ev.clientX - startX) * sign, minDelta), maxDelta);
			th.style.width = `${startWidths[index] + delta}px`;
			next.style.width = `${startWidths[index + 1] - delta}px`;
		};
		const onUp = () => {
			window.removeEventListener('pointermove', onMove);
			window.removeEventListener('pointerup', onUp);
			window.removeEventListener('pointercancel', onUp);
			handle.classList.remove('dragging');
			saveWidths(table, headers);
			// Store widths as percentages so the table still fits its container
			// when the window is resized.
			const widths = headers.map((h) => h.getBoundingClientRect().width);
			const totalNow = widths.reduce((sum, w) => sum + w, 0) || 1;
			table.style.width = '';
			headers.forEach((h, i) => {
				h.style.width = `${(widths[i] / totalNow) * 100}%`;
			});
		};
		window.addEventListener('pointermove', onMove);
		window.addEventListener('pointerup', onUp);
		window.addEventListener('pointercancel', onUp);
	}
}
