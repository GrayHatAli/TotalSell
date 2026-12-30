import { expect, test } from '@playwright/test';
import { login } from './auth';
import { addDaysIso, adminToken, api, formatDateEn } from './fiscal';

test('settings creates the next contiguous fiscal year and closes it', async ({ page }) => {
	await login(page);
	const token = await adminToken();
	const before = (await api(token, '/accounting/fiscal-years')).data as any[];
	const latest = before[before.length - 1];
	const nextStart = addDaysIso(latest.end_date, 1);

	await page.goto('/settings');
	await page.waitForLoadState('networkidle');
	const card = page.locator('.card').filter({ has: page.getByRole('heading', { name: 'Fiscal years' }) });
	await expect(card).toBeVisible();
	await expect(card.locator('li').filter({ hasText: latest.title })).toBeVisible();

	// The start of a later year is fixed to the day after the previous end.
	await expect(card.getByText(formatDateEn(nextStart), { exact: true })).toBeVisible();
	await expect(card.getByLabel('Start date')).toHaveCount(0);

	const overflow = await page.evaluate(
		() => document.documentElement.scrollWidth - document.documentElement.clientWidth
	);
	expect(overflow).toBeLessThanOrEqual(1);

	const title = `E2E FY ${Date.now().toString(36)}`;
	await card.getByLabel('Title').fill(title);
	const endValue = await card.getByLabel('End date').inputValue();
	expect(endValue).toMatch(/^\d{4}-\d{2}-\d{2}$/);
	await card.getByRole('button', { name: 'Add fiscal year' }).click();

	const row = card.locator('li').filter({ hasText: title });
	await expect(row).toBeVisible();
	const after = (await api(token, '/accounting/fiscal-years')).data as any[];
	const created = after.find((year) => year.title === title);
	expect(created).toBeTruthy();
	expect(created.start_date).toBe(nextStart);
	expect(created.end_date).toBe(endValue);
	expect(created.lock_date).toBeNull();

	page.once('dialog', (dialog) => dialog.accept());
	await row.getByRole('button', { name: 'Close year' }).click();
	await expect(row.getByText(/Closed/)).toBeVisible();
	await expect(row.getByRole('button', { name: 'Close year' })).toHaveCount(0);
	const closed = (await api(token, '/accounting/fiscal-years')).data.find((year: any) => year.id === created.id);
	expect(closed.lock_date).toBeTruthy();
});
