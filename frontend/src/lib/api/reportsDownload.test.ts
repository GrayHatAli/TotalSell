import { describe, expect, it, vi } from 'vitest';

vi.mock('./client', () => ({ apiDownload: vi.fn(async () => {}) }));

import { apiDownload } from './client';
import { downloadInvoicePdf } from './reports';

describe('downloadInvoicePdf', () => {
	it('passes the active locale so the PDF language matches the UI', async () => {
		await downloadInvoicePdf(5, 'sale', 'S-5.pdf', 'fa');

		expect(apiDownload).toHaveBeenCalledWith(
			'/reports/invoices/5/pdf?type=sale&locale=fa',
			'S-5.pdf'
		);
	});
});
