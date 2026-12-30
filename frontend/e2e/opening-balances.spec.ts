import { expect, test } from '@playwright/test';
import { login } from './auth';
import { addDaysIso, adminToken, api, formatDateEn } from './fiscal';

test('opening balances post for the selected dated fiscal year', async ({ page }) => {
	await login(page);
	const token = await adminToken();
	const years = (await api(token, '/accounting/fiscal-years')).data as any[];
	const last = years[years.length - 1];
	const title = `E2E Opening ${Date.now().toString(36)}`;
	const created = (
		await api(token, '/accounting/fiscal-years', {
			method: 'POST',
			body: JSON.stringify({ title, start_date: addDaysIso(last.end_date, 1) })
		})
	).data;

	await page.goto('/accounting/opening-balances');
	await page.waitForLoadState('networkidle');
	await expect(page.getByRole('heading', { name: 'Opening balances' })).toBeVisible();

	const select = page.getByLabel('Fiscal year');
	const option = select.locator(`option[value="${created.id}"]`);
	await expect(option).toHaveText(
		`${title} (${formatDateEn(created.start_date)} — ${formatDateEn(created.end_date)})`
	);
	await select.selectOption(String(created.id));

	const debitRow = page.locator('tbody tr').filter({ hasText: '1110' });
	const creditRow = page.locator('tbody tr').filter({ hasText: '3100' });
	await debitRow.locator('input[type="number"]').nth(0).fill('250');
	await creditRow.locator('input[type="number"]').nth(1).fill('250');

	const overflow = await page.evaluate(
		() => document.documentElement.scrollWidth - document.documentElement.clientWidth
	);
	expect(overflow).toBeLessThanOrEqual(1);

	const save = page.getByRole('button', { name: 'Post opening balances' });
	await expect(save).toBeEnabled();
	await save.click();
	await expect(page.getByText('Opening balances posted')).toBeVisible();

	const ledger = await api(token, '/accounting/journal-entries?reference_type=OPENING&page_size=200');
	const rows = ledger.data.filter(
		(row: any) =>
			row.date.slice(0, 10) >= created.start_date &&
			row.date.slice(0, 10) <= created.end_date &&
			row.description?.includes(title)
	);
	expect(rows.length).toBeGreaterThanOrEqual(2);
	expect(new Set(rows.map((row: any) => row.entry_id)).size).toBe(1);
	expect(rows.find((row: any) => row.account_code === '1110')?.debit).toBe(250);
	expect(rows.find((row: any) => row.account_code === '3100')?.credit).toBe(250);

	// A second opening entry for the same fiscal year is rejected.
	await debitRow.locator('input[type="number"]').nth(0).fill('100');
	await creditRow.locator('input[type="number"]').nth(1).fill('100');
	await expect(save).toBeEnabled();
	await save.click();
	await expect(page.getByText(/already has an opening balance entry/)).toBeVisible();
});
