import { describe, expect, it } from 'vitest';
import { methodLabel, movementLabel, statusLabel } from './invoiceLabels';
import { setLocale } from './i18n';

describe('invoice labels', () => {
	it('translates payment status and method for the active locale', () => {
		setLocale('fa');
		expect(statusLabel('paid')).toBe('پرداخت شده');
		expect(methodLabel('credit')).toBe('اعتباری');
		setLocale('en');
		expect(statusLabel('partial')).toBe('Partial');
		expect(methodLabel('bank')).toBe('Bank');
		expect(movementLabel('IN')).toBe('In');
		expect(movementLabel('ADJ')).toBe('Adjustment');
		expect(movementLabel('MOVE')).toBe('MOVE');
	});

	it('passes unknown codes through and shows a dash for empty values', () => {
		expect(statusLabel('refunded')).toBe('refunded');
		expect(statusLabel(null)).toBe('—');
		expect(methodLabel(undefined)).toBe('—');
	});
});
