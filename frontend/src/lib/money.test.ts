import { describe, expect, it } from 'vitest';
import { invoiceTotals } from './money';

// Expected values come from the backend's Decimal implementation of
// _compute_line and the invoice posting totals, so these tests pin the UI to
// what the API actually stores.
describe('invoiceTotals', () => {
	it('applies line tax and adds up line nets', () => {
		const totals = invoiceTotals([{ quantity: 2, rate: 100000, tax_pct: 9 }]);
		expect(totals.subtotal).toBe(200000);
		expect(totals.tax_amount).toBe(18000);
		expect(totals.total).toBe(218000);
		expect(totals.lines[0].total).toBe(218000);
	});

	it('falls back to the header tax only when no line carries tax', () => {
		const totals = invoiceTotals([{ quantity: 2, rate: 100000 }], {
			discount_pct: 10,
			tax_pct: 9
		});
		expect(totals.subtotal).toBe(200000);
		expect(totals.discount_amount).toBe(20000);
		expect(totals.tax_amount).toBe(16200);
		expect(totals.total).toBe(196200);
	});

	it('ignores the header tax when a line already carries tax', () => {
		const totals = invoiceTotals([{ quantity: 1, rate: 100, tax_pct: 9 }], { tax_pct: 20 });
		expect(totals.tax_amount).toBe(9);
		expect(totals.total).toBe(109);
	});

	it('rounds halves up, as Decimal.quantize does', () => {
		// 5% of 1 x 0.05 is exactly half a cent: the backend stores 0.01.
		const totals = invoiceTotals([{ quantity: 1, rate: 0.05, discount_pct: 10 }]);
		expect(totals.lines[0].net).toBe(0.04);
		expect(totals.subtotal).toBe(0.04);
		expect(totals.total).toBe(0.04);
	});

	it('keeps fractional quantities and per-line discounts exact', () => {
		const totals = invoiceTotals([{ quantity: 3, rate: 33.33, discount_pct: 12.5, tax_pct: 9 }]);
		expect(totals.subtotal).toBe(87.49);
		expect(totals.tax_amount).toBe(7.87);
		expect(totals.total).toBe(95.36);
	});

	it('adds shipping for purchase invoices', () => {
		const totals = invoiceTotals([{ quantity: 1, rate: 100 }], { shipping: 5 });
		expect(totals.total).toBe(105);
		expect(totals.shipping).toBe(5);
	});

	it('combines several lines, header discount and mixed rates', () => {
		const totals = invoiceTotals(
			[
				{ quantity: 1, rate: 19.99, discount_pct: 7.5, tax_pct: 2.5 },
				{ quantity: 2, rate: 4.05 }
			],
			{ discount_pct: 5, tax_pct: 9 }
		);
		expect(totals.subtotal).toBe(26.59);
		expect(totals.discount_amount).toBe(1.33);
		expect(totals.tax_amount).toBe(0.46);
		expect(totals.total).toBe(25.72);
		// The parts reconcile to the total, as they must in the posted journal.
		expect(totals.subtotal - totals.discount_amount + totals.tax_amount).toBeCloseTo(totals.total, 10);
	});

	it('returns zeros for an empty invoice', () => {
		const totals = invoiceTotals([], { tax_pct: 9, shipping: 4 });
		expect(totals).toMatchObject({ subtotal: 0, discount_amount: 0, tax_amount: 0, total: 4 });
	});
});
