import { expect, test } from '@playwright/test';
import { EMAIL, PASSWORD } from './auth';
import { adminToken, api } from './fiscal';

test('onboarding creates the first dated fiscal year with default dates', async ({ page }, testInfo) => {
	test.skip(testInfo.project.name !== 'desktop', 'Fresh setup runs once in the desktop project');

	await page.addInitScript(() => {
		if (!localStorage.getItem('locale')) localStorage.setItem('locale', 'en');
	});
	await page.goto('/login');
	await page.locator('#email').fill(EMAIL);
	await page.locator('#password').fill(PASSWORD);
	await page.locator('button[type="submit"]').click();
	await page.waitForURL('**/onboarding');

	await expect(page.getByRole('heading', { name: 'Store information' })).toBeVisible();
	const title = 'E2E First Year';
	await page.getByLabel('Store name').fill('E2E Store');
	await page.getByLabel('Title').fill(title);

	const startInput = page.getByLabel('Start date');
	const endInput = page.getByLabel('End date');
	const startValue = await startInput.inputValue();
	const endValue = await endInput.inputValue();
	expect(startValue).toMatch(/^\d{4}-\d{2}-\d{2}$/);
	expect(endValue).toMatch(/^\d{4}-\d{2}-\d{2}$/);
	expect(endValue >= startValue).toBe(true);

	await page.locator('form button[type="submit"]').click();
	await page.waitForURL('**/dashboard');

	const token = await adminToken();
	const body = await api(token, '/accounting/fiscal-years');
	expect(body.data).toHaveLength(1);
	expect(body.data[0].title).toBe(title);
	expect(body.data[0].start_date).toBe(startValue);
	expect(body.data[0].end_date).toBe(endValue);
	expect(body.data[0].lock_date).toBeNull();
});
