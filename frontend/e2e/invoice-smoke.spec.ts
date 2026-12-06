import { expect, test } from '@playwright/test';

const API = 'http://127.0.0.1:8000/api/v1';
const EMAIL = 'e2e@example.com';
const PASSWORD = 'E2ePassword123!';

let token = '';
let supplierId = 0;
let supplierName = '';
let productName = '';
let customerName = '';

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

	const suffix = `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
	supplierName = `Supplier ${suffix}`;
	productName = `Widget ${suffix}`;
	customerName = `Customer ${suffix}`;
	const supplier = await api('/suppliers', { method: 'POST', body: JSON.stringify({ name: supplierName }) });
	supplierId = supplier.meta.id;
	await api('/products', {
		method: 'POST',
		body: JSON.stringify({ name: productName, sale_price: 100, cost_price: 50 })
	});
});

test('creates a purchase invoice through the form and opens its detail', async ({ page }) => {
	// One long workflow: login, purchase, payment, return and reports.
	test.setTimeout(150_000);
	await page.goto('/login');
	await page.locator('#email').fill(EMAIL);
	await page.locator('#password').fill(PASSWORD);
	await page.locator('button[type="submit"]').click();
	await page.waitForURL('**/dashboard');

	await page.goto('/purchases');
	await page.waitForLoadState('networkidle');
	await page.getByRole('button', { name: 'Add', exact: true }).click();

	// Searchable supplier picker.
	await page.getByPlaceholder('Select supplier').fill(supplierName);
	await page.getByRole('button', { name: supplierName }).click();

	await page.getByRole('button', { name: 'Add Item' }).click();
	await page.getByPlaceholder('Select product').fill(productName);
	await page.getByRole('button', { name: productName }).click();
	await page.getByPlaceholder('Qty').fill('2');
	await page.getByPlaceholder('Cost').fill('250');

	// The form (and its modal) must not make the page scroll sideways.
	const overflow = await page.evaluate(
		() => document.documentElement.scrollWidth - document.documentElement.clientWidth
	);
	expect(overflow).toBeLessThanOrEqual(1);

	await page.getByRole('button', { name: 'Save', exact: true }).click();
	await expect(page.getByRole('button', { name: 'Add Item' })).toHaveCount(0);

	// The posted invoice carries the values entered in the form.
	const list = await api('/purchase-invoices?page=1&page_size=50');
	const invoice = list.data.find(
		(row: any) =>
			row.supplier_id === supplierId &&
			row.items.some((item: any) => item.quantity === 2 && item.unit_cost === 250)
	);
	expect(invoice, 'purchase invoice with the posted line').toBeTruthy();
	expect(invoice.items[0].product_id).toBeTruthy();

	const detail = await api(`/purchase-invoices/${invoice.id}`);
	expect(detail.data.total).toBeGreaterThan(500);

	// The list links to the detail view, which shows the party and the line.
	await expect(page.getByRole('link', { name: invoice.number })).toBeVisible();
	await page.goto(`/purchases/${invoice.id}`);
	await expect(page.getByRole('heading', { name: /Invoice details/ })).toBeVisible();
	await expect(page.getByText(supplierName)).toBeVisible();
	await expect(page.getByText(productName).first()).toBeVisible();

	const detailOverflow = await page.evaluate(
		() => document.documentElement.scrollWidth - document.documentElement.clientWidth
	);
	expect(detailOverflow).toBeLessThanOrEqual(1);

	// Master data: create a customer through the shared add modal.
	await page.goto('/customers');
	await page.waitForLoadState('networkidle');
	await page.getByRole('button', { name: 'Add', exact: true }).click();
	await page.locator('#cust-name').fill(customerName);
	await page.getByRole('button', { name: 'Save', exact: true }).click();
	await expect(page.getByRole('cell', { name: customerName })).toBeVisible();

	// Payment against the purchase invoice created above.
	await page.goto('/payments');
	await page.waitForLoadState('networkidle');
	await page.getByRole('button', { name: 'Add', exact: true }).click();
	await page.locator('select').first().selectOption('PURCHASE');
	await page.getByRole('spinbutton').nth(0).fill(String(invoice.id));
	await page.getByRole('spinbutton').nth(1).fill('100');
	const paymentOverflow = await page.evaluate(
		() => document.documentElement.scrollWidth - document.documentElement.clientWidth
	);
	expect(paymentOverflow).toBeLessThanOrEqual(1);
	await page.getByRole('button', { name: 'Save', exact: true }).click();
	await expect(page.getByRole('button', { name: 'Save', exact: true })).toHaveCount(0);
	const payments = await api(`/payments?reference_type=PURCHASE&reference_id=${invoice.id}`);
	expect(payments.data.some((row: any) => row.amount === 100)).toBe(true);

	// Returning one unit posts a supplier credit note and reduces stock.
	await page.goto(`/purchases/${invoice.id}`);
	await page.waitForLoadState('networkidle');
	await page.getByRole('button', { name: 'New return' }).click();
	await page.locator('.modal-panel input[type="number"]').first().fill('1');
	await page.getByRole('button', { name: 'Save', exact: true }).click();
	// The modal closes only after the return posts and the detail reloads.
	await expect(page.getByRole('cell', { name: /^RET-P-/ })).toBeVisible();
	await expect(page.locator('.modal-panel')).toHaveCount(0);
	const returns = await api(`/purchase-invoices/${invoice.id}/returns`);
	expect(returns.data).toHaveLength(1);
	expect(returns.data[0].number.startsWith('RET-P')).toBe(true);

	// Sell the remaining unit through the sales form, then return it.
	await page.goto('/sales');
	await page.waitForLoadState('networkidle');
	await page.getByRole('button', { name: 'Add', exact: true }).click();
	await page.getByPlaceholder('Walk-in').fill(customerName);
	await page.getByRole('button', { name: customerName }).click();
	await page.getByRole('button', { name: 'Add Item' }).click();
	await page.getByPlaceholder('Select product').fill(productName);
	await page.getByRole('button', { name: productName }).click();
	await page.getByPlaceholder('Qty').fill('1');
	await page.getByPlaceholder('Price').fill('400');
	await page.getByRole('button', { name: 'Save', exact: true }).click();
	await expect(page.getByRole('button', { name: 'Add Item' })).toHaveCount(0);

	const sales = await api('/sale-invoices?page=1&page_size=50');
	const sale = sales.data.find((row: any) =>
		row.items?.some((item: any) => item.quantity === 1 && item.unit_price === 400)
	);
	expect(sale, 'sale invoice with the posted line').toBeTruthy();

	await page.goto(`/sales/${sale.id}`);
	await page.getByRole('button', { name: 'New return' }).click();
	await page.locator('.modal-panel input[type="number"]').first().fill('1');
	await page.getByRole('button', { name: 'Save', exact: true }).click();
	await expect(page.getByRole('cell', { name: /^RET-S-/ })).toBeVisible();

	const saleReturns = await api(`/sale-invoices/${sale.id}/returns`);
	expect(saleReturns.data).toHaveLength(1);

	// Reports render against the same data.
	await page.goto('/reports/sales');
	await page.waitForLoadState('networkidle');
	await expect(page.locator('h1')).toContainText(/Sales/i);
	await expect(page.locator('table')).toBeVisible();
	const reportOverflow = await page.evaluate(
		() => document.documentElement.scrollWidth - document.documentElement.clientWidth
	);
	expect(reportOverflow).toBeLessThanOrEqual(1);
});
