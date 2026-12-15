import { expect, test } from '@playwright/test';

const EMAIL = 'e2e@example.com';
const PASSWORD = 'E2ePassword123!';

test('Persian layout stays RTL and fits the viewport', async ({ page }) => {
	await page.addInitScript(() => localStorage.setItem('locale', 'fa'));
	await page.goto('/login');
	await page.locator('#email').fill(EMAIL);
	await page.locator('#password').fill(PASSWORD);
	await page.locator('button[type="submit"]').click();
	await page.waitForURL('**/dashboard');

	const width = page.viewportSize()?.width ?? 1280;
	if (width < 1024) {
		await page.locator('header button').first().click();
		await expect(page.locator('.app-sidebar')).toBeInViewport();
		await page.locator('.app-sidebar nav a').first().click();
		await page.waitForLoadState('networkidle');
	}

	for (const path of [
		'/dashboard',
		'/sales',
		'/purchases',
		'/payments',
		'/customers',
		'/suppliers',
		'/products',
		'/reports',
		'/reports/sales',
		'/settings'
	]) {
		await page.goto(path);
		await page.waitForLoadState('networkidle');
		await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
		const overflow = await page.evaluate(
			() => document.documentElement.scrollWidth - document.documentElement.clientWidth
		);
		expect(overflow, `${path} overflows sideways at ${width}px`).toBeLessThanOrEqual(1);
	}
});
