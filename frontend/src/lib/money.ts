// Mirrors the backend's canonical invoice calculation
// (backend/app/services/invoice.py: _compute_line and the posting totals), so a
// form preview cannot show a different total from the one the API posts.
//
// Amounts are carried in integer cent / thousandth units because the backend
// rounds with Decimal ROUND_HALF_UP; plain float math disagrees by a cent on
// ties such as 0.005.

const CENT = 100;
const QTY_MILLI = 1000;
const UNITS_PER_MONEY = CENT * QTY_MILLI; // a line amount is carried in 1/1000 cents
// Percentage of a line amount, in cents: units * basis points / this divisor.
const PCT_DIVISOR = QTY_MILLI * 10000;

// shortcut: a single line above roughly $4M approaches the JS safe-integer limit
// in the intermediate products; move to BigInt before that is a real line value.
function divRoundHalfUp(numerator: number, denominator: number): number {
	const sign = numerator < 0 ? -1 : 1;
	return sign * Math.floor((Math.abs(numerator) + denominator / 2) / denominator);
}

function cents(value: number | undefined): number {
	return Math.round((value ?? 0) * CENT);
}

function basisPoints(pct: number | undefined): number {
	return Math.round((pct ?? 0) * 100);
}

export interface InvoiceLineInput {
	quantity: number;
	rate: number;
	discount_pct?: number;
	tax_pct?: number;
}

export interface LineTotals {
	/** Line amount after its own discount, before tax. */
	net: number;
	tax: number;
	total: number;
}

export interface InvoiceTotalsOptions {
	discount_pct?: number;
	tax_pct?: number;
	shipping?: number;
}

export interface InvoiceTotals {
	lines: LineTotals[];
	subtotal: number;
	discount_amount: number;
	tax_amount: number;
	shipping: number;
	total: number;
}

export function invoiceTotals(
	lines: InvoiceLineInput[],
	options: InvoiceTotalsOptions = {}
): InvoiceTotals {
	let netSum = 0; // thousandths of a cent
	let lineTaxSum = 0; // thousandths of a cent

	const lineTotals = lines.map((line) => {
		const before = Math.round((line.quantity ?? 0) * QTY_MILLI) * cents(line.rate);
		const discountCents = divRoundHalfUp(before * basisPoints(line.discount_pct), PCT_DIVISOR);
		const net = before - discountCents * QTY_MILLI;
		const totalCents = divRoundHalfUp(net * (10000 + basisPoints(line.tax_pct)), PCT_DIVISOR);
		const tax = totalCents * QTY_MILLI - net;
		netSum += net;
		lineTaxSum += tax;
		return { net: net / UNITS_PER_MONEY, tax: tax / UNITS_PER_MONEY, total: totalCents / CENT };
	});

	const subtotalCents = divRoundHalfUp(netSum, QTY_MILLI);
	const discountCents = divRoundHalfUp(subtotalCents * basisPoints(options.discount_pct), 10000);
	const netRevenueCents = subtotalCents - discountCents;
	// The header rate is only a fallback, exactly as on the backend: applying it
	// on top of line tax would tax the invoice twice.
	const headerTax = basisPoints(options.tax_pct);
	const taxCents =
		lineTaxSum === 0 && headerTax > 0
			? divRoundHalfUp(netRevenueCents * headerTax, 10000)
			: divRoundHalfUp(lineTaxSum, QTY_MILLI);
	const shippingCents = cents(options.shipping);

	return {
		lines: lineTotals,
		subtotal: subtotalCents / CENT,
		discount_amount: discountCents / CENT,
		tax_amount: taxCents / CENT,
		shipping: shippingCents / CENT,
		total: (netRevenueCents + taxCents + shippingCents) / CENT
	};
}
