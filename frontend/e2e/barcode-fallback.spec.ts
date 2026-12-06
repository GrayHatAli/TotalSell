import { expect, test } from '@playwright/test';

const API = 'http://127.0.0.1:8000/api/v1';
const EMAIL = 'e2e@example.com';
const PASSWORD = 'E2ePassword123!';
const COST = 75;

let token = '';
let barcode = '';

async function api(path: string, init: RequestInit = {}): Promise<any> {
	const response = await fetch(`${API}${path}`, {
		...init,
		headers: {
			'Content-Type': 'application/json',
			Authorization: `Bearer ${token}`,
			...(init.headers || {})
		}
	});
	const body = await response.json();
	if (!response.ok) throw new Error(`${path} -> ${response.status}: ${JSON.stringify(body)}`);
	return body;
}

test.beforeAll(async () => {
	const login = await fetch(`${API}/auth/login`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({ email: EMAIL, password: PASSWORD })
	});
	token = (await login.json()).data.access_token;

	barcode = `E2E${Date.now().toString(36)}`;
	await api('/products', {
		method: 'POST',
		body: JSON.stringify({
			name: `Scanned ${barcode}`,
			barcode,
			sale_price: 120,
			cost_price: COST
		})
	});
});

test('fills an invoice line from a typed code and reports an unknown code', async ({ page }) => {
	await page.goto('/login');
	await page.locator('#email').fill(EMAIL);
	await page.locator('#password').fill(PASSWORD);
	await page.locator('button[type="submit"]').click();
	await page.waitForURL('**/dashboard');

	await page.goto('/purchases');
	await page.waitForLoadState('networkidle');
	await page.getByRole('button', { name: 'Add', exact: true }).click();
	await page.getByRole('button', { name: 'Add Item' }).click();
	await page.getByRole('button', { name: 'Scan', exact: true }).click();
	await expect(page.getByRole('heading', { name: 'Scan Barcode' })).toBeVisible();

	// Manual entry is the fallback when the camera is denied or unavailable; it
	// must trim the padding scanners and typed input often carry.
	await page.getByPlaceholder('Barcode or SKU').fill(`  ${barcode}  `);
	await page.getByRole('button', { name: 'Use code' }).click();

	await expect(page.getByRole('heading', { name: 'Scan Barcode' })).toHaveCount(0);
	await expect(page.getByPlaceholder('Cost')).toHaveValue(new RegExp(`^${COST}(\\.0+)?$`));

	// An unknown code leaves the scanner open with a message instead of a silent no-op.
	await page.getByRole('button', { name: 'Scan', exact: true }).click();
	await page.getByPlaceholder('Barcode or SKU').fill('NOPE-404');
	await page.getByRole('button', { name: 'Use code' }).click();

	await expect(page.getByText('Product not found')).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Scan Barcode' })).toBeVisible();
});
