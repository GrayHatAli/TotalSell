import { defineConfig, devices } from '@playwright/test';

const API = 'http://127.0.0.1:8000';
const WEB = 'http://127.0.0.1:5173';
const DB = 'sqlite:////tmp/totalsell-e2e.db';
const EMAIL = 'e2e@example.com';
const PASSWORD = 'E2ePassword123!';
const SUITE_ENV =
	`DATABASE_URL=${DB} ENVIRONMENT=test JWT_SECRET_KEY=e2e-secret-key-not-for-production ` +
	`ADMIN_EMAIL=${EMAIL} ADMIN_PASSWORD=${PASSWORD}`;

export default defineConfig({
	testDir: './e2e',
	fullyParallel: false,
	workers: 1,
	timeout: 90_000,
	expect: { timeout: 10_000 },
	use: { baseURL: WEB, trace: 'retain-on-failure' },
	projects: [
		{ name: 'desktop', use: { ...devices['Desktop Chrome'], viewport: { width: 1280, height: 800 } } },
		{ name: 'laptop', use: { ...devices['Desktop Chrome'], viewport: { width: 1024, height: 768 } } },
		{ name: 'tablet', use: { ...devices['Desktop Chrome'], viewport: { width: 768, height: 1024 } } },
		{ name: 'mobile', use: { ...devices['Desktop Chrome'], viewport: { width: 375, height: 812 } } }
	],
	webServer: [
		{
			// A throwaway SQLite file keeps the developer's database untouched.
			command:
				`rm -f /tmp/totalsell-e2e.db && cd ../backend && ` +
				`${SUITE_ENV} .venv/bin/python -m alembic upgrade head && ` +
				`${SUITE_ENV} .venv/bin/python -m app.seed && ` +
				`exec env ${SUITE_ENV} .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`,
			url: `${API}/api/v1/health`,
			reuseExistingServer: false,
			timeout: 120_000
		},
		{
			command: `exec env PUBLIC_API_BASE_URL=${API}/api/v1 ./node_modules/.bin/vite dev --host 127.0.0.1 --port 5173`,
			url: WEB,
			reuseExistingServer: false,
			timeout: 120_000
		}
	]
});
