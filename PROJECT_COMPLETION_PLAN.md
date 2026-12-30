# TotalSell Project Completion Plan

**Date:** 2026-08-24  
**Last updated:** 2026-12-15  
**Purpose:** Reconcile the repository with its existing implementation plans and define the shortest safe path to a production-ready MVP.

## Executive summary

TotalSell is no longer at the Phase 0 foundation described by `README.md`. The repository contains working implementations for master data, invoices, FIFO inventory, accounting, reports, exports, barcode lookup/scanning, and PWA scaffolding. The backend suite reports **88 passing tests with 1 skipped** (the PostgreSQL-only concurrency test), the frontend check gate passes, and the financial-correctness findings from the first version of this plan are fixed. The list below is kept as the historical record of that review, with its resolution.

### What the first review found (2026-08-24) — all closed

- Sales do not enforce available stock. — **fixed**: FIFO availability checks, 422 on short stock.
- Inventory is movement-based only; there are no FIFO inventory lots or cost-layer allocations. — **fixed**: `inventory_lots` plus persisted `lot_allocations`.
- Payment creation is CRUD-only and does not create accounting entries or update invoice balances. — **fixed**: payment posting writes a balanced journal and updates the invoice.
- Invoice services create a second database session, mutate the request payload, and convert monetary values through `float`. — **fixed**: injected session, copied payload, `Decimal` end to end.
- Invoice creation has no idempotency-key support. — **fixed**: payload field or `Idempotency-Key` header on invoices and payments.
- The public inventory endpoint permits direct movement creation even though the transaction plan says movements should be system-controlled. — **fixed**: controlled adjustment service with actor, reason, audit record, FIFO cost, and a journal entry.
- Frontend `npm run check` currently fails on errors in the uncommitted toast/Vite changes; it also reports accessibility warnings. — **fixed** in Phase 0.
- Several plan and documentation files still describe earlier phases or claim completion without covering the remaining production requirements. — **fixed** in Phase 0; deployment now documented in `DEPLOYMENT.md`.

### Remaining work (2026-12-04)

The open work is operational and product hardening rather than financial correctness. It is ranked in the [Follow-up backlog](#follow-up-backlog-ranked-2026-12-04):

- Backend tests run against PostgreSQL 16 in CI as of 2026-12-05; local runs still default to SQLite for speed. That pass exposed and fixed a first-invoice counter race.
- Reports aggregate in SQL now; the balance-sheet join chains in `accounting.py` are still unreviewed (no query plan available on SQLite).
- Frontend patterns and i18n coverage remain incomplete.
- Staff accounts landed on 2026-12-14: an administrator can create accounts with an explicit `is_admin` flag, and every user can change their own password (which ends their other sessions). Per-role permissions remain post-MVP.

Closed on 2026-12-04: application logging with request IDs and logged tracebacks on 500s, login throttling with a one-hour access token, `is_admin` enforced on privileged mutations with login/logout auditing, single-flight frontend refresh, a frontend Vitest runner with tested invoice totals shared by both invoice forms, and the inventory report N+1. Closed on 2026-12-05: the backend suite runs on PostgreSQL 16 in CI, a clean `docker compose up` on PostgreSQL applies every migration and serves invoice PDFs in both locales, the database can be backed up and restored against both PostgreSQL and SQLite with a tested round-trip, and products and customers can be bulk-imported from Excel with whole-file validation. See the [Follow-up backlog](#follow-up-backlog-ranked-2026-12-04) for what each change covers.

This plan treats “complete” as a reliable single-company back-office MVP. The future storefront, payment gateways, CRM, logistics, multi-user roles, and native app remain post-MVP scope.

## Evidence-based current state

Validation performed during the first review (2026-08-24):

- Backend: `PYTHONPATH=. .venv/bin/pytest -q` → **34 passed**, 2 SQLAlchemy deprecation warnings.
- Frontend: `npm run build` → **successful**, with accessibility and unused-code warnings.
- Frontend: `npm run check` → **failed** with errors in `frontend/vite.config.ts`, `frontend/src/lib/stores/toast.ts`, and `frontend/src/lib/components/ToastContainer.svelte`.
- Docker: `docker compose config --quiet` → valid configuration.
- The worktree contains uncommitted frontend/design changes. They are preserved and should be reviewed as part of Phase 0.

Current validation (2026-12-05):

- Backend on PostgreSQL 16: `DATABASE_URL=postgresql+psycopg://... pytest -q` → **109 passed**, including `test_concurrent_invoice_creation_postgres`.
- Backend on SQLite (local default): `pytest -q` → **108 passed, 1 skipped** (the concurrency test skips itself).
- Docker: `docker compose up -d --build backend` on PostgreSQL 16 applied all ten migrations; `GET /reports/invoices/1/pdf` returned 200 `application/pdf` for `locale=en` (14,320 bytes) and `locale=fa` (19,822 bytes) with Noto Sans/Arabic subsets embedded and no errors in the backend log.
- Frontend: `npm run check` → **exit 0**.
- CI (`.github/workflows/ci.yml`) gates backend tests, Alembic validation, `npm run check`, `npm run build`, and `docker compose config`; the backend job still runs on SQLite.
- Docker: PostgreSQL 16, backend and frontend compose stack; `backend/docker-entrypoint.sh` runs migrations and seeding on boot.

### Comparison with existing plans

| Planned area | Repository state | Assessment |
|---|---|---|
| Phase 0 foundation | FastAPI, SvelteKit shell, JWT auth, migrations, Docker, shared response envelope, bilingual shell | Implemented; check gate green, documentation reconciled |
| Phase 1 master data | Customers, suppliers, categories, tags, products, soft deletes, pagination, category parent links, product custom JSON, category Excel import | Implemented to the deliberately reduced scope; recursive category UI, variants and images remain deferred (product/customer import closed as backlog item 7 on 2026-12-05) |
| Phase 2 transaction core | Bank accounts, purchase/sale invoices, payments, FIFO lots and allocations, controlled adjustments, sale returns, seeded accounts, automatic journals, counters, idempotency keys | Implemented; batch/expiry workflow and report-facing lot views remain |
| Phase 3 accounting core | Manual journals, reversal workflow, general ledger, trial balance, P&L, balance sheet, customer/supplier statements | Implemented; journal detail view, approval/fiscal-period controls, opening balances, and the wider report set remain |
| Phase 4 reports/exports | Sales, purchases, inventory, return netting, PDF, Excel, report pages | Minimal implementation exists; Python-side aggregation, a placeholder invoice PDF, CSV, and the broader financial/aged/tax/cash-flow report set are absent |
| Phase 5 mobile/workflow | ZXing scanner, barcode lookup, manifest, service worker/PWA plugin, authenticated blob downloads, responsive shell | Scaffolding exists; mobile verification, offline behavior, and frontend tests still need work |
| BUGFIX_PLAN.md (retired) | Corrective backend work from 2026-08-04 to 2026-08-07, recorded as complete against 34 tests of the time | Every task verified done; the file was merged into this plan and deleted on 2026-12-04. Its two unfinished items — accounting/report query optimisation and frontend test setup — are backlog items 6 and 9 |

## Completion phases

### Phase 0 — Baseline, documentation, and quality gates

**Priority:** P0  
**Goal:** Establish a trustworthy baseline before changing financial behavior.
**Status:** Completed on 2026-08-24.

Tasks:

- [x] Fix all `npm run check` errors:
  - Type the `configResolved` hook in `frontend/vite.config.ts`.
  - Align the toast type union with the supported `info` notification or remove the unsupported value.
  - Correct the invalid `{id=...}` attribute in `ToastContainer.svelte`.
- [x] Resolve the current frontend accessibility warnings for modal backdrops, close buttons, and unused toast properties/selectors.
- [x] Add a documented, reproducible test command using the project environment, with the import path handled by `backend/pytest.ini`.
- [x] Update `README.md` so it no longer claims that the current implementation follows an unavailable `MVP.md`.
- [x] Mark `DESIGN.md` roadmap checkboxes and the old `BUGFIX_PLAN.md` (since retired) completion statement as historical/current status rather than future truth.
- [x] Keep `PROJECT_COMPLETION_PLAN.md` as the implementation source for the remaining MVP work.
- [x] Add CI gates for backend tests, frontend check, frontend build, migration validation, and Docker Compose configuration.

Acceptance criteria:

- [x] Backend tests pass from a clean checkout using documented commands.
- [x] `npm run check` passes with no errors and no warnings.
- [x] `npm run build` passes.
- [x] Documentation identifies the actual current phase and the remaining MVP scope.

### Phase 1 — Transaction integrity and API contract

**Priority:** P0  
**Goal:** Make every financial write deterministic, atomic, typed, and safe to retry.  
**Status:** Completed on 2026-08-31: single-session atomic invoice posting, no payload mutation, Decimal arithmetic end to end, row-locked invoice number allocation, active-entity validation, sale stock enforcement (physical products), controlled inventory adjustments with audit records, transactional payment posting (payment + balanced journal + invoice status), idempotency keys (payload field or `Idempotency-Key` header) for invoices and payments, audit-log wiring for invoice/payment/adjustment/return/reversal writes, and a journal-entry reversal endpoint (posted entries are immutable; duplicate reversals rejected). A later pass on 2026-12-03 (`a00a7d2`) corrected the money details: header-level tax as a fallback, payment guards on cash/bank and fully-paid invoices, discounted and header-tax return credits, net profit in the balance sheet, FIFO valuation in reports, FIFO cost on adjustments, statement payment joins, and return-net sales report totals. A PostgreSQL concurrent-creation test exists (`test_concurrent_invoice_creation_postgres`); it runs in CI against PostgreSQL 16 and skips itself on SQLite. It exposed a first-invoice counter race, fixed on 2026-12-05 (`9dde34c`).

Backend tasks:

- [x] Refactor `backend/app/services/invoice.py` to use the injected SQLAlchemy session. Do not create a second session from `db.bind`, mix transaction context managers with explicit commits, or return objects from a closed session.
- [x] Stop mutating request payloads with `pop`; copy or use typed Pydantic request models and explicit service command objects.
- [x] Replace float-based monetary and quantity writes with `Decimal` values all the way through validation, calculation, persistence, and response serialization.
- [x] Enforce references to active suppliers, customers, products, and bank accounts before posting.
- [x] Validate line totals, invoice-level discounts, tax, shipping, payment method, and payment status in one canonical calculation service.
- [x] Make invoice number allocation concurrency-safe in PostgreSQL with a unique constraint and row-lock/upsert strategy. Add a concurrent creation test against PostgreSQL, not only SQLite. (Test exists; it is skipped wherever `DATABASE_URL` is SQLite — see backlog item 1.)
- [x] Add idempotency keys for invoice and payment creation. A retried request must return the original result and must not duplicate inventory, journal, payment, or invoice records.
- [x] Add a unique reference from a payment to its source request and implement payment posting as a transaction: payment record, invoice balance/status update, and balanced journal entry.
- [x] Validate payment amount against the remaining invoice balance unless overpayments are explicitly supported.
- [x] Decide and document the canonical report/API paths. Keep frontend helpers and backend routes aligned, including journal entry detail endpoints and pagination metadata. (Closed 2026-12-15: report routes live under `/api/v1/reports/*` and match the frontend helpers in `frontend/src/lib/api/reports.ts`. Every report collection accepts `page` and `page_size` (default 200, max 200), returns `meta: {page, page_size, total, collections}` with full-window totals preserved, and the frontend helpers accept `{page, page_size}`. Excel/CSV exports stay whole-report. The journal-entry detail endpoint landed 2026-12-06.)
- [x] Make automatic journal entries immutable and add reversal/correction operations instead of update/delete paths.
- [x] Wire the existing audit-log model into authentication and financial mutations. (Closed 2026-12-06: login/logout were already audited; create, update, delete and import now write audit rows for customers, suppliers, products, categories, tags and bank accounts, and manual journal entries are audited too.)

Acceptance criteria:

- [x] Any failure during invoice or payment posting rolls back every related record.
- [x] Retrying the same idempotency key returns the original response without duplicate effects.
- [x] Concurrent invoice creation produces unique numbers. (The PostgreSQL test now runs in CI — backlog item 1.)
- [x] Every posted journal entry balances exactly using `Decimal` arithmetic.
- [x] API contracts are typed, documented in OpenAPI, and covered by integration tests.

### Phase 2 — Inventory correctness and stock workflows

**Priority:** P0  
**Goal:** Replace aggregate movement arithmetic with auditable stock and cost-layer behavior.  
**Status:** Substantially implemented on 2026-08-31: `inventory_lots` FIFO cost layers created on purchase, consumed FIFO on sales and adjustments with persisted `lot_allocations` (COGS reproducible from allocations, not `cost_price`), lot-based availability so negative stock is impossible, and sale returns (credit notes, `RET-S` series) that reverse revenue/tax/settlement/COGS and restock goods as new lots. Legacy movement history is backfilled into aggregate opening lots by the migration. Covered by FIFO, adjustment, and return tests in `tests/test_transaction_integrity.py`. Purchase returns (supplier credit notes, `RET-P`) were added on 2026-12-06 in `app/services/purchase_return.py`. Open lots now appear in the inventory report and product stock details (2026-12-15). Remaining: batch/expiry UI.

Tasks:

- [x] Add the `inventory_lots` table and model described in `DESIGN.md`: source item, received quantity, remaining quantity, unit cost, batch, and optional expiry.
- [x] On purchase, create lots and link inbound movements to the originating lot/source item.
- [x] On sale, reserve and consume lots using FIFO; persist the allocation so COGS is reproducible later.
- [x] Reject sales that exceed available stock for physical products. Services and digital products must bypass stock checks intentionally.
- [x] Calculate sale-item unit cost and journal COGS from FIFO allocations, not the product’s current `cost_price`.
- [x] Define and implement returns/refunds/credit notes as reversing workflows for inventory, payment, and accounting. (Closed 2026-12-06: sale returns were already in place; purchase returns / supplier credit notes now reverse the purchase's inventory, tax, discounts and settlement legs from the original invoice's FIFO lots.)
- [x] Replace the current unrestricted inventory POST with a controlled adjustment service requiring a reason, actor, and audit record; or remove the endpoint from the MVP surface.
- [x] Support stock adjustments and inventory counts without allowing arbitrary historical references. (Adjustments are supported; physical count workflow remains.)
- [x] Update product inventory and inventory reports to show on-hand quantity, valuation, lots, low stock, and movement traceability without N+1 queries. (Closed 2026-12-15: `GET /products/{id}/inventory` returns the open FIFO lots beside on-hand, valuation and movements; the inventory report loads open lots in one query, attaches them to each product row, and its page shows the lot quantities and costs. Categories already came from one join, and query count is constant as product count grows.)
- [x] Add tests for partial lot consumption, multiple cost layers, insufficient stock, returns, adjustments, and rollback.

Acceptance criteria:

- [x] Stock on hand equals the sum of lot balances and is traceable to source transactions.
- [x] Every sale has a deterministic FIFO COGS result.
- [x] Negative stock cannot be created through any public API.
- [x] Inventory reports and product detail agree with the ledger and lot state.

### Phase 3 — Accounting completeness and reporting contracts

**Priority:** P1  
**Goal:** Turn the current basic accounting/reporting implementation into a dependable management layer.  
**Status:** Mostly implemented on 2026-12-03: reversal workflow, customer/supplier statements, and accounting tests are in place. On 2026-12-14 opening balances and a two-level account hierarchy landed; dated fiscal years with a closing entry and lock replaced the year-number lock on 2026-12-30. The wider report set is partially done (aging, stock valuation). Journal entry detail and CSV export were closed earlier.

Tasks:

- [x] Add journal entry detail retrieval with nested lines, account validation, date filtering, and consistent pagination. (Closed 2026-12-06: `GET /accounting/journal-entries/{id}` returns the entry with nested lines carrying account code and name plus a balance check, and the ledger list paginates with `meta`.)
- [x] Add reversal-entry workflows and prevent mutation/deletion of posted entries.
- [x] Add opening balances and a documented retained-earnings treatment so the balance sheet remains meaningful across periods. (Closed 2026-12-14, updated 2026-12-30: `fiscal_years` rows carry a title plus start and end dates; documents store only `date` and the fiscal year is inferred from that range. `POST /accounting/opening-balances` takes `fiscal_year_id` and writes one balanced `OPENING` entry per fiscal year at its start date. Closing a year in Settings posts a `CLOSING` entry at its end date that zeroes revenue and expenses into retained earnings (`3200`) and sets `lock_date`; the closing entry is excluded from the profit and loss report, and the continuous ledger carries balance-sheet balances forward without a separate opening entry. Unposted net profit still counts toward equity, which is the documented retained-earnings treatment.)
- [x] Add account hierarchy/parent support and safe chart-of-accounts administration, including protection for system account codes used by invoice posting. (Closed 2026-12-14: admin-only create and patch endpoints enforce two levels and a matching parent type, and the seeded codes used by invoice and payment posting cannot be moved or deactivated.)
- [x] Expand reports to match the design scope: cash-flow summary, tax/VAT summary, receivables/payables aging, top products, sales by category, customer purchase history, stock valuation, and movement history. (Closed 2026-12-15: aging, stock valuation, the cash-flow summary, the tax/VAT summary, sales by category and the customer purchase history landed 2026-12-14; `/reports/customer-history` lists one customer's sale invoices for a window with returns taken off; `/reports/sales-by-category` groups sale and return lines by product category, netting returns; `/reports/cash-flow` reads the cash and bank journal lines, carries the opening balance into the window and groups the movement by source, and `/reports/tax-summary` reports VAT charged (account 2120) against VAT paid (account 1150) for any window, net of returns. Top products is the sales report's product table. `/reports/stock-movements` lists stock in, out and adjustments for a date window, with an optional product filter and in/out totals. Every collection now paginates with metadata.)
- [x] Add CSV export in addition to PDF and Excel where specified. (Closed 2026-12-06: `/reports/{sales,purchases,inventory}/csv` shares one table builder with the Excel export, writes a UTF-8 BOM for Excel, and the three report pages have an Export CSV button with bilingual labels.)
- [x] Make report date boundaries timezone-safe and consistent between frontend, API, and database.
- [x] Move expensive report aggregation to grouped SQL queries and add indexes based on query plans; avoid one query per product. (Closed 2026-12-04, backlog item 6 (`8b878c0`): reports aggregate in SQL and the inventory report resolves categories in one join; `tests/test_report_aggregation.py` checks the grouped sums against the per-row oracle. The separate balance-sheet join review below stays open because it needs PostgreSQL query plans.)
- [x] Review the balance-sheet join chains in `backend/app/services/accounting.py` and optimise where the plans justify it. (Closed 2026-12-15: `EXPLAIN (ANALYZE, BUFFERS)` on PostgreSQL 16 with 50,000 entries and 100,000 lines showed the sheet running five separate hash-join scans (~250 ms total); `get_balance_sheet` now uses one grouped `account_type` scan (~65 ms) and `test_balance_sheet_aggregates_all_account_types` proves all five account types and net profit. The full-history scan is not selective enough to justify a new index.)
- [x] Add report tests with known journal, payment, lot, return, and opening-balance fixtures.

Acceptance criteria:

- [x] Trial balance balances for every tested period.
- [x] P&L, balance sheet, inventory valuation, and customer/supplier balances reconcile to canonical transactions.
- [x] Exported files contain the same values as the JSON report response. (Excel and CSV are generated from the same report functions across the whole window; the invoice PDF renders the stored invoice values.)
- [x] Reports remain correct after reversals, payments, returns, and partial lot consumption.

### Phase 4 — Frontend productization and workflow UX

**Priority:** P1  
**Goal:** Make all completed backend workflows usable, accessible, localized, and safe in the browser.  
**Status:** Implemented. Downloads are authenticated, the check gate is green, and the build receives its API URL. Shared components and bilingual coverage were closed on 2026-12-05 (backlog item 10), as were the invoice detail views, the invoice-form UX, and the barcode resilience work. Returns are reachable from both invoice detail views (2026-12-06). The Playwright smoke suite now runs the core flow at 1280, 1024, 768 and 375px, including a Persian RTL layout pass; the RTL utility and design-token audit closed on 2026-12-15.

Tasks:

- [x] Finish the Phase 0 frontend fixes and keep `svelte-check` as a required gate.
- [x] Replace duplicated invoice, modal, table, loading, empty-state, and error patterns with shared components where behavior is identical. (Backlog item 10; the identical table, empty, error and add/edit-modal markup was shared on 2026-12-05, slice 5.)
- [x] Complete bilingual coverage: remove hardcoded English labels from invoice, payment, bank-account, report, and scanner flows; keep `en.json` and `fa.json` key-for-key aligned. (Closed 2026-12-05, slices 1–4.)
- [x] Audit RTL layout using logical spacing/alignment utilities and verify the design-system tokens are consistent between Tailwind and CSS variables. (Closed 2026-12-15: physical `mr-*`/`space-x-*`/`text-right`/`left`/`right` utilities were replaced with `me-*`, `gap-*`, `text-end`, `end-*` and `rtl:space-x-reverse`; Tailwind colours now read the `--app-*` CSS variables, the duplicate `.text-muted` definition is gone, and `design-system/totalsell/MASTER.md` lists the same tokens. `e2e/layout-smoke.spec.ts` checks Persian RTL pages at all four widths.)
- [x] Add invoice detail views with printable/PDF actions, payment history, stock effects, and journal references. (Closed 2026-12-05: `/sales/[id]` and `/purchases/[id]` render from the existing invoice, payment and stock endpoints, and the journal lines come from the general-ledger reference filter.)
- [x] Make report/PDF/Excel downloads use the authenticated API client or a token-safe download mechanism; direct unauthenticated `window.open`/anchor URLs must not be relied on. (`apiDownload` fetches as a blob with the bearer header and saves it.)
- [x] Improve invoice forms with searchable product/customer/supplier selection, per-line validation, stock feedback, totals preview, duplicate-submit protection, and clear transaction errors. (Closed 2026-12-05: `SearchSelect.svelte` replaces the plain pickers, `invoiceForm.ts` holds the line/header rules, stock check, payload builders and single-submit lock, and create failures now show inside the open modal.)
- [x] Make barcode scanning resilient: permission denial, no camera, unsupported device, repeated scans, unmatched code, and manual fallback. (Closed 2026-12-06: the scanner maps `NotAllowedError`/`NotFoundError`/other failures to localized messages, reports a browser without `mediaDevices`, stops after a successful decode, and always offers manual code entry, which trims scanner padding. `src/lib/barcode.test.ts` covers the mapping and trimming; `e2e/barcode-fallback.spec.ts` resolves a typed code into an invoice line and checks the unknown-code message at desktop and 375px.)
- [x] Complete mobile checks at 375px, 768px, 1024px, and desktop widths, including tables, modals, sidebar, camera view, and touch targets. (Closed 2026-12-15: Playwright runs the purchase/payment/return/sale/report and barcode-fallback flows at 1280, 1024, 768 and 375px with no sideways document overflow; `layout-smoke.spec.ts` opens the off-canvas sidebar below 1024px and walks the main Persian pages at every width. Camera-denial and unsupported-device paths stay covered by unit tests and the barcode fallback spec; a live camera image is not available in headless Chromium.)
- [x] Add component/unit tests for API helpers and critical form calculations; add browser smoke tests for login, master data, invoice posting, payment, reports, and barcode fallback. (Unit tests were closed in backlog item 9 (`f13e992`). The Playwright suite added 2026-12-05 runs login, customer creation, purchase-invoice posting through the searchable form, payment posting and the sales report at 1280px and 375px, asserting the posted payload and that the page does not scroll sideways; the barcode fallback is covered by `e2e/barcode-fallback.spec.ts`.)

Acceptance criteria:

- [x] `npm run check` and `npm run build` pass.
- [x] All primary workflows are available in English and Persian with correct RTL behavior. (Displayed dates use the Persian calendar with Persian digits when the locale is `fa`; storage and filters stay Gregorian. The i18n suite pins aligned catalogs and translated values, the invoice smoke flow covers the English workflow, and `e2e/layout-smoke.spec.ts` verifies the Persian `dir=rtl` pages and sidebar fit at 1280/1024/768/375.)
- [x] Authenticated users can view/download protected reports and invoices.
- [x] Critical workflows pass browser smoke tests on desktop and mobile viewport sizes. (`e2e/invoice-smoke.spec.ts` now runs login, customer creation, a purchase invoice through the form, a payment, a purchase return, a sale invoice, a sale return and the sales report at 1280px and 375px; the barcode fallback has its own spec.)

### Phase 5 — Production hardening and release readiness

**Priority:** P1  
**Goal:** Verify the application under its intended PostgreSQL/Docker runtime and prepare a safe release.  
**Status:** Backlog items 1–4 are closed: PostgreSQL CI, backup/restore, observability and rate limiting are in place. The route-by-route authorization review closed on 2026-12-15, and PostgreSQL 16 plus the four-viewport browser smoke suites pass. The operator still runs the post-deploy acceptance on the target server.

Tasks:

- [x] Run migrations and the full integration suite against PostgreSQL 16 in Docker; keep SQLite only for fast unit tests where behavior is portable. (Backlog item 1, closed 2026-12-05.)
- [x] Add migration upgrade tests from a fresh database and from a representative existing database. (Closed 2026-12-06: CI validates the fresh upgrade, and `tests/test_migrations.py` upgrades a populated database from the Phase 2 revision to head and asserts the rows survive and the newer tables exist.)
- [x] Validate production settings: no development JWT/admin defaults, explicit CORS origins, secure deployment configuration, HTTPS guidance, and secret rotation. (Defaults are rejected at startup in production; CORS, HTTPS and secret handling are documented in `DEPLOYMENT.md`.)
- [x] Add readiness/liveness checks for API and database, structured logs, request correlation, and actionable startup failures. (Closed 2026-12-15: `/health` and `/health/db` exist; `app/logging.py` configures structured logs with a request-ID context, `app/main.py` echoes `X-Request-ID` and logs tracebacks on 500s, and `tests/test_observability.py` plus `tests/test_health.py` cover them. Backlog item 3.)
- [x] Add backup/restore documentation and a release rollback procedure for database migrations. (Backlog item 2, closed 2026-12-05.)
- [x] Add rate limiting for login and protected file/PDF endpoints, and review authorization on every route. (Backlog items 4 and 5. Login is throttled at 5 failures per minute per email and client address; report exports and invoice PDFs are throttled per user by `EXPORT_MAX_PER_MINUTE`, default 20. The route review closed on 2026-12-15: all routes require auth except health and the login/refresh/logout endpoints, the eleven privileged routes require an administrator, and `tests/test_route_authorization.py` pins both sets.)
- [x] Verify audit logs cover login, master-data changes, invoice/payment posting, stock adjustments, reversals, and administrative actions. (Closed 2026-12-06: `tests/test_audit.py` asserts the master-data and manual-journal actions alongside the existing posting, adjustment, return and reversal records. 2026-12-14: administrators can read the log at `GET /audit/logs` and in Settings with filters, and rows older than `AUDIT_RETENTION_DAYS` (90) are deleted at startup and once a day.)
- [x] Define PWA behavior precisely: cached shell only, no offline financial writes, visible offline state, and login redirect behavior when API access is unavailable. (Closed 2026-12-14: API requests are `NetworkOnly`, the navigation fallback refuses `/api/`, and an offline banner replaces the old silent failure. No offline write queue exists by design.)
- [x] Add a release checklist covering dependency lockfiles, database migrations, Docker images, accessibility, security, and documentation. (In `DEPLOYMENT.md`.)

Acceptance criteria:

- [x] A clean `docker compose up --build` creates a usable PostgreSQL-backed installation and applies migrations once. (Verified on 2026-12-05 per the plan summary: a clean compose up on PostgreSQL 16 applied every migration and served invoice PDFs in both locales, and the compose stack was used for the backup/restore round-trip in backlog item 2.)
- [x] Postgres integration, concurrency, idempotency, and browser smoke suites pass. (Verified 2026-12-15: full backend suite on PostgreSQL 16 locally: 196 passed, 8 skipped where tests are SQLite-only; SQLite: 202 passed, 2 PostgreSQL-only concurrency tests skipped; `npm run test:e2e`: 12 passed across 1280/1024/768/375 viewports, including the Persian RTL layout spec. CI keeps the PostgreSQL job.)
- [x] Backup/restore and rollback procedures have been exercised at least once. (Backlog item 2: a compose dump restored into a scratch database with identical counts and revision, and `alembic downgrade -1` / `upgrade head` round-tripped there. Five tests cover the SQLite round-trip and refusal paths.)
- [x] No known P0/P1 correctness, security, or release-blocking issue remains. (Reviewed 2026-12-15 against the current code and test evidence; the review items 5–11 and the remaining plan audits are fixed or verified. Post-MVP features stay listed on the roadmap.)

## Follow-up backlog (ranked, 2026-12-04)

Ten items found while reviewing the current code, ranked by value. Sizes are rough: **S** ≤ half a day, **M** 1–3 days, **L** a week or more. Items 3, 4, 5, 6 and 9 are closed as of 2026-12-04; the notes below each item describe the state before the passes that closed them.

This section also absorbs the retired `BUGFIX_PLAN.md` (deleted 2026-12-04). Its configuration, model-relationship, router, frontend and service tasks were all verified complete; the two still open — report/accounting query optimisation and frontend test setup — are items 6 and 9 here.

| # | Item | Size | Phase | Status |
|---|---|---|---|---|
| 1 | Run the money-path tests against PostgreSQL in CI | M | 5 | ✅ closed 2026-12-05 (`9dde34c`, `ee85e8b`) |
| 2 | Backup, restore and migration rollback that have been exercised | S–M | 5 | ✅ closed 2026-12-05 (`018793d`, `d154c01`) |
| 3 | Application logging, request IDs, unhidden 500s | S | 5 | ✅ closed 2026-12-04 |
| 4 | Login rate limiting and the remaining auth gaps | S–M | 5 | ✅ closed 2026-12-04 |
| 5 | Single-flight token refresh and a route guard | S | 4 | ✅ closed 2026-12-04 |
| 6 | SQL aggregation for reports; inventory report N+1 | S–M | 3 | ✅ closed 2026-12-04 (`8b878c0`) |
| 7 | Bulk import for products and customers | M | 1 | ✅ closed 2026-12-05 (`00267e3`, `75e03a9`) |
| 8 | A real invoice PDF template | M | 4 | ✅ closed 2026-12-04 (`68a53fc`) |
| 9 | Frontend test runner, starting with money calculations | M | 4 | ✅ closed 2026-12-04 (`f13e992`) |
| 10 | Frontend deduplication and bilingual completeness | L | 4 | ✅ closed 2026-12-05 (slices 1–5) |

### 1. Run the money-path tests against PostgreSQL in CI — M

CI runs `pytest -q` with no database service and `conftest.py` points at a SQLite file, so every assertion about `NUMERIC(15,2)` rounding, `DateTime(timezone=True)` behaviour and `with_for_update()` number allocation is exercised on an engine that implements none of them. The concurrency test is skipped as a result. The recent correctness work is verified on SQLite; nothing proves it on the database the product ships with. Work: a Postgres 16 service container in CI, `DATABASE_URL` in conftest, SQLite kept for fast local runs. This item gates any claim that concurrent posting is verified.

**Closed 2026-12-05 (`9dde34c`, `ee85e8b`):** `conftest.py` now only defaults to SQLite (`setdefault`), so an externally set `DATABASE_URL` is honoured, and the backend CI job starts a PostgreSQL 16 service and runs the whole suite against it. The first run of the no-longer-skipped `test_concurrent_invoice_creation_postgres` failed: four concurrent sales on an empty series all missed the `invoice_counters` row and inserted it, so three died on the primary key. `_next_number` now inserts inside a savepoint and, on the unique violation, locks the winner's row and increments it. The suite passes on both engines (109 on PostgreSQL, 108 + 1 skipped on SQLite), and the same pass verified the compose/PostgreSQL stack end to end, including the invoice PDF endpoint in both locales.

### 2. Backup, restore and migration rollback that have actually been run — S–M

The stack has a `postgres_data` volume and nothing else: no `pg_dump` script, no restore path, no rollback procedure, while `docker-entrypoint.sh` applies `alembic upgrade head` on every boot. For a system holding a shop's books, an unrehearsed restore is the largest single risk in this list. Work: `scripts/backup.sh` and `scripts/restore.sh`, a one-page procedure, and one real restore into a scratch volume.

**Closed 2026-12-05 (`018793d`, `d154c01`):** `python -m app.backup backup|restore` copies the database configured by `DATABASE_URL` — pg_dump/pg_restore custom format for PostgreSQL, the stdlib online backup API for SQLite — and `scripts/backup.sh` / `scripts/restore.sh` drive it inside the backend container for compose or with `--local` for the SQLite dev database. Restore requires `--force`, validates the archive, and refuses a SQLite file without the users table; a backup is refused over an existing file or from an empty database. The backend image installs `postgresql-client-16` from PGDG because Debian's client 17 writes `SET transaction_timeout`, which a `postgres:16` server rejects — the first real restore failed on exactly that. Verified against the compose stack: a 97 KB dump restored into a scratch `totalsell_restore` database with identical counts (3 sales, 3 products, 1 user) and Alembic revision, `alembic downgrade -1` and `upgrade head` round-tripped there, and both a missing `--force` and a non-archive file exit 1. Five tests round-trip a populated SQLite database and cover the refusal paths using `tmp_path`. Retention and scheduling were added on 2026-12-14: `python -m app.backup backup --keep N` deletes the oldest dumps after writing a new one, and the compose `backup` service dumps on start and then every `BACKUP_INTERVAL_SECONDS`, keeping `BACKUP_KEEP` files.

### 3. Application logging, request IDs, unhidden 500s — S

There is no `logging` or `logger` call anywhere in `backend/app`, and `main.py` registers a catch-all `Exception` handler — registering it means the exception is not re-raised, so uvicorn never prints the traceback. A production 500 leaves one access-log line and no cause. Work: logging configuration, a request-ID middleware echoed in error bodies, and 5xx logging with `exc_info`.

### 4. Login rate limiting and the remaining auth gaps — S–M

`/auth/login` has no throttle, lockout or delay, and it is the only credential gate on a self-hosted box that will be exposed to the internet. Access tokens last 480 minutes, and `is_admin` is stored but never checked by any route — it is only reported by `/auth/me`, while the column defaults to `True`, so the first staff account added is automatically an administrator. Work: throttle login/refresh, shorten access-token lifetime, add an admin dependency to administrative mutations, and audit login/logout while the audit log is already open.

### 5. Single-flight token refresh and a route guard — S

`frontend/src/lib/api/client.ts` shares no in-flight refresh promise while the backend revokes the old refresh token on every use. Two requests that both see a 401 POST the same refresh token: the first stores a new pair, the second receives 401 and calls `clearTokens()`, wiping the tokens the first just saved — the user is logged out mid-invoice. Work: one module-level promise for the refresh, plus a layout guard that actually redirects on `isAuthenticated()`.

### 6. SQL aggregation for reports and accounting; inventory report N+1 — S–M

`get_sales_report` and `get_purchase_report` load every invoice and item in the window into Python to sum them, and `get_inventory_report` still resolves a category per row. Fine at a few thousand rows, painful at a few hundred thousand, and reports are the most-used screen. The retired `BUGFIX_PLAN.md` also left an open review of the balance-sheet join chains in `app/services/accounting.py`. Work: the inventory N+1 first (minutes), then `GROUP BY` aggregates and a plan-based look at the balance-sheet joins. Triggers are based on reading the queries, not on measurements.

**Closed 2026-12-04 (`8b878c0`):** the inventory report joins its category (`bbe403d`), and both transaction reports now aggregate with one grouped query per dimension instead of loading the window — the purchase report also lost its per-invoice `db.get(Supplier)`. Each SQL sum is rounded back to the stored 2dp scale so SQLite's float `SUM` over `NUMERIC` returns what Postgres' exact sum and the old `Decimal` summation returned. `tests/test_report_aggregation.py` keeps the per-row computation as the oracle and proves equality on a fixture with mixed tax rates, line and header discounts, multiple items, a partial return, an out-of-window invoice and an empty database. The balance-sheet join review was not attempted: it needs a real query plan, which SQLite cannot provide.

### 7. Bulk import for products and customers — M

Only categories can be imported (Excel, with a per-row error report). Nobody adopting a back-office hand-types 800 products; without product and customer import they stay on their spreadsheet. `categories.import_categories` already establishes the pattern — parsing, validation, row-level errors — so this is two more endpoints, a template download, and a dry-run count.

**Closed 2026-12-05 (`00267e3`, `75e03a9`):** `POST /products/import` and `POST /customers/import` accept .xlsx/.xlsm with the columns shown by `GET /products/import-template` and `GET /customers/import-template`; both take `?dry_run=true`, which validates and counts without writing. The file is validated as a whole — one invalid row returns 400 with `error.details.errors` (row number and reason) and writes nothing, rather than leaving a half-imported catalogue. Existing product SKUs (and customer phones, or email when there is no phone) are reported as skipped, blank product SKUs are allocated from the category like the create endpoints, and Persian header aliases and active values match the category importer. Seven tests cover the populated round trip, skips, dry run, both templates and atomic rejection.

### 8. A real invoice PDF template — M

`routers/reports.py` builds the PDF from a four-line HTML string: number, date, party name, total. No line items, no tax/discount breakdown, no payment terms or balance, no logo, and no Persian font despite RTL support elsewhere. This document is handed to customers. WeasyPrint is already a dependency. Work: a template with item rows, totals that match `invoice.total`, and a Persian font.

**Closed 2026-12-04 (`68a53fc`):** the page lives in `app/services/invoice_pdf.py` with a line-item table, the stored subtotal/discount/tax/(shipping)/total, and paid/balance derived from payment records — with the one exception that an invoice posted as already settled carries no Payment row, so its status marks it paid. Text is HTML-escaped and `?locale=fa` renders Persian labels RTL. The Dockerfile now installs WeasyPrint's pango/harfbuzz runtime libraries and `fonts-noto-core`, without which the endpoint could not render in the image at all. Nine tests in `tests/test_invoice_pdf.py` cover items and totals, unpaid/partial/paid balances, purchase shipping, omitted zero rows, escaping, the Persian locale, and the endpoint's 401/404. On 2026-12-15 the UI started passing its locale, and a `fa` PDF now shows the Solar Hijri date with Persian digits (`app/services/jalali.py`). Still missing: a logo (no asset pipeline exists).

### 9. Frontend test runner, starting with money calculations — M

`frontend/package.json` has no test script and no Vitest/Playwright; the gates are `svelte-check` and `build`. Invoice forms compute totals client-side, so a UI showing a different total than the backend posts is a plausible money bug with no coverage. Work: Vitest plus tests for the total/tax/discount helpers and the API client's 401 path; browser smoke tests are a separate, larger effort.

**Closed 2026-12-04 (`f13e992`):** the forms had no client-side math at all — they posted line items and only the API computed a total. `frontend/src/lib/money.ts` now holds the backend's canonical calculation in integer cent units (`ROUND_HALF_UP` ties included), both invoice modals show a subtotal/discount/tax/shipping/total preview from it, and `npm test` (Vitest, wired into CI) covers the helper against values produced by the backend's `Decimal` code plus the API client's shared-refresh 401 path. Browser smoke tests remain out of scope here.

### 10. Frontend deduplication and bilingual completeness — L

Per Phase 4, invoice modals, tables, loading and error states are duplicated per page, and labels in invoice, payment, report and scanner flows are still hardcoded English while `en.json`/`fa.json` should stay key-for-key aligned. Real, but a refactor across 26 Svelte files with regression risk and no change in capability — do it after items 1–6, in slices.

**Slice 1 (2026-12-05):** the payments flow no longer hardcodes labels. Table headers, form fields, option labels and the create-failure message resolve through `t()` with matching `payments.*` keys in both catalogs, and `products.minStock` gained the English entry it was missing so the products form stops rendering its raw key. `frontend/src/lib/i18n/i18n.test.ts` pins key-for-key alignment, non-empty values, placeholder parity and locale lookup, so later slices cannot drift.

**Slice 2 (2026-12-05):** the sales and purchases invoice flows are fully translated. Headings, table headers, modal fields, item-row placeholders, payment/status options, the scanner dialog, and the create/PDF/scan failure messages all resolve through `t()`, with shared `invoice.*` keys plus `payments.credit` and `purchases.selectSupplier` added to both catalogs. Payment status and method codes are now label functions in `frontend/src/lib/invoiceLabels.ts` (shared by both pages, with a fallback that shows an unknown backend code instead of a raw key), covered by `invoiceLabels.test.ts` in both locales.

**Slice 3 (2026-12-05):** the reporting and barcode-scanner flows are fully translated. The reports index, sales/purchases/inventory/trial-balance/profit-loss/balance-sheet pages now use `reports.*` labels for headings, descriptions, date-range fields, table headers, cards, yes/no and export/error text; `BarcodeScanner.svelte` translates its camera-permission, no-camera, start-failure and cancel text through `barcode.*`/`common.cancel`; and the barcode API's "Product not found" message (shown in every scanner consumer) resolves through `barcode.notFound`. `i18n.test.ts` gained a guard that every Persian value contains Persian text except acronym-only labels, so an English string copied into `fa.json` now fails the suite. No new shared module was needed — the duplication here was strings, not logic.

**Slice 4 (2026-12-05):** every remaining page label resolves through `t()`. The inventory movements page (filter, headers, IN/OUT/ADJ movement labels), both accounting pages (journal-entry headers, manual-entry form, totals, balanced state, save confirmation), the bank-accounts page (headers, form, account types, edit/add titles, delete confirmation), the dashboard (signed-in-as and owner-workspace text), the login form's empty-field error, and the last stragglers — the Excel import error row label shared by categories and tags, the online-lookup source fallback on products, and the toast dismiss button — now use catalog keys. The bank-accounts heading previously called a non-existent `nav.banking` key behind a `||` fallback; it now uses `nav.bankAccounts`. `i18n.test.ts` gained a guard that every literal key passed to `t()` in a Svelte or TypeScript source exists in the catalog, which would have caught both the missing `products.minStock` entry from slice 1 and that `nav.banking` key. Both catalogs stand at 323 aligned keys.

**Slice 5 (2026-12-05):** the duplicated markup that was identical now lives in shared components. `TableSkeleton.svelte` and `TableEmptyRow.svelte` replace the per-page skeleton rows and empty-state row on customers, suppliers, categories, tags and products (the customers icon is an opt-in prop, so the rendering is unchanged); `ErrorBanner.svelte` replaces all 14 hand-rolled error banners, including the compact form used inside dialogs and `BarcodeScanner`; and `Modal.svelte` owns the overlay, panel, title and cancel/save footer of the five add/edit forms. The import dialogs and the invoice modals keep their own markup because their description placement, confirm labels and disabled conditions differ, and page headers are page-specific content. `sharedMarkup.test.ts` loads every Svelte page as text and fails if the table, empty or error markup is inlined again, so the deduplication cannot silently regress.

## Post-MVP roadmap

Only begin these after Phases 0–5 are accepted:

1. **Operations enhancement:** multi-user roles, purchase orders, supplier price lists, advanced lot/expiry workflows, notifications, imports, dashboards, and Telegram integration.
2. **Customer-facing:** storefront, payment gateways, customer portal, CRM, logistics, and customer notifications.
3. **Open-source maturity:** Playwright coverage, published images, one-click VPS deployment, English/Persian contributor documentation, and a demo instance.

## Dependency order

```text
Phase 0 quality gates
        ↓
Phase 1 transaction integrity ─────┐
        ↓                           │
Phase 2 inventory/FIFO              │
        ↓                           │
Phase 3 accounting and reports     │
        ↓                           │
Phase 4 frontend workflows ────────┘
        ↓
Phase 5 PostgreSQL/Docker/release verification
```

Phase 1 must precede FIFO and report expansion because inventory, accounting, and payment correctness depend on a single reliable transaction boundary. Phase 4 can proceed in parallel with the backend work after the API contracts are frozen, but protected downloads and invoice UX should wait for the final API contract.

The 2026-12-04 backlog cuts across these phases: items 1–4 are Phase 5 gates, item 5 is a Phase 4 bug, and items 6–10 are Phase 1/3/4 work. Only item 1 was unusual in that it conditioned an existing completion claim — Phases 1 and 2 were marked complete while concurrent posting had never run against PostgreSQL in CI; that was closed on 2026-12-05.

## Definition of MVP complete

TotalSell can be called MVP-complete when all of the following are true:

- Master data, purchasing, sales, payments, inventory, accounting, and reports work end to end.
- Financial writes are atomic, idempotent, auditable, and safe under concurrent PostgreSQL requests.
- Physical inventory uses FIFO lots, blocks negative stock, and reconciles to COGS and valuation reports.
- Corrections use documented reversal/return workflows; posted financial records are immutable.
- Frontend check/build gates and critical browser workflows pass in both locales.
- Docker/PostgreSQL setup, migrations, backups, security settings, and release procedures are verified.
- Remaining deferred features are explicitly listed as post-MVP rather than silently treated as complete.

As of 2026-12-15 all checklist tasks and acceptance criteria in Phases 0–5 are closed, and the Phase 4 and 5 gaps (RTL/mobile checks, authorization review, balance-sheet plan review, PostgreSQL and browser suites) are verified. The target-server post-deploy acceptance run and the post-MVP features on the roadmap remain outside this repository checklist.

Current validation (2026-12-15):

- Backend on SQLite: `PYTHONPATH=. .venv/bin/python -m pytest -q` → **202 passed, 2 skipped** (PostgreSQL-only concurrency tests).
- Backend on PostgreSQL 16: `DATABASE_URL=postgresql+psycopg://... pytest -q` → **196 passed, 8 skipped** (SQLite-only tests); concurrency tests run and pass.
- Frontend: `npm test` → **69 passed**; `npm run check` → 0 errors, 0 warnings; `npm run build` → success; `npm run test:e2e` → **12 passed** at 1280/1024/768/375px.
