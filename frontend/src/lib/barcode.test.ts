import { describe, expect, it } from 'vitest';
import { cameraErrorKey, normalizeBarcode } from './barcode';

describe('normalizeBarcode', () => {
	it('trims the padding scanners add', () => {
		expect(normalizeBarcode('  1234567890128 ')).toBe('1234567890128');
	});

	it('treats blank and missing input as empty', () => {
		expect(normalizeBarcode('   ')).toBe('');
		expect(normalizeBarcode(undefined)).toBe('');
		expect(normalizeBarcode(null)).toBe('');
	});
});

describe('cameraErrorKey', () => {
	it('reports a denied permission prompt', () => {
		expect(cameraErrorKey(new DOMException('denied', 'NotAllowedError'))).toBe('permissionDenied');
	});

	it('reports a missing or unusable camera', () => {
		expect(cameraErrorKey(new DOMException('none', 'NotFoundError'))).toBe('noCamera');
		expect(cameraErrorKey(new DOMException('constraints', 'OverconstrainedError'))).toBe('noCamera');
	});

	it('falls back to a generic start failure', () => {
		expect(cameraErrorKey(new Error('boom'))).toBe('startFailed');
		expect(cameraErrorKey('nope')).toBe('startFailed');
	});
});
