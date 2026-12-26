import { expect, type Page } from '@playwright/test';

// Set by playwright.config.ts so tests follow the API port override.
export const API_BASE = process.env.E2E_API_BASE_URL || 'http://127.0.0.1:8000/api/v1';
export const EMAIL = 'e2e@example.com';
export const PASSWORD = 'E2ePassword123!';
export const STORE_NAME = 'E2E Store';

/**
 * Logs in and finishes first-run store setup if the onboarding gate appears.
 * Leaves the page on /dashboard.
 */
export async function login(page: Page): Promise<void> {
	await page.addInitScript(() => {
		if (!localStorage.getItem('locale')) localStorage.setItem('locale', 'en');
	});
	await page.goto('/login');
	await page.locator('#email').fill(EMAIL);
	await page.locator('#password').fill(PASSWORD);
	await page.locator('button[type="submit"]').click();
	await page.waitForURL(/\/(dashboard|onboarding)(\/|$)/);

	// The layout gate redirects to /onboarding only after the profile loads, so
	// the URL alone does not tell us which page will settle. Wait for the setup
	// form or the app shell before deciding.
	const setupForm = page.locator('form button[type="submit"]');
	const shell = page.locator('.app-shell');
	await expect(setupForm.or(shell).first()).toBeVisible();

	if (new URL(page.url()).pathname === '/onboarding') {
		await page.locator('form input').first().fill(STORE_NAME);
		await page.locator('form button[type="submit"]').click();
	}

	await page.waitForURL('**/dashboard');
	await expect(shell).toBeVisible();
}
