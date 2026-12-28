# Deployment

TotalSell is a two-part application:

- `frontend/` – SvelteKit (client-side only: every screen fetches data in `onMount`
  and stores JWTs in `localStorage`; there are no `+page.server.ts` or `+server.ts` files)
- `backend/` – FastAPI + SQLAlchemy + Alembic, backed by PostgreSQL

Because the frontend is a pure browser client, it deploys to Vercel very cleanly.
The FastAPI backend is a better fit for a long-running container host, and only
deploys to Vercel with caveats (see "Option B: everything on Vercel" below).

## Environment variables

| Variable | Used by | Notes |
| --- | --- | --- |
| `PUBLIC_API_BASE_URL` | frontend | Inlined at **build time**. Set it in the Vercel project (or the shell) before building. Changing it requires a redeploy. |
| `DATABASE_URL` | backend | `postgresql+psycopg://user:pass@host:5432/db` |
| `JWT_SECRET_KEY` | backend | Must be a long random secret in production (minimum 16 characters). |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | backend | Used by `python -m app.seed` to create the first admin user (idempotent). |
| `CORS_ORIGINS` | backend | Comma-separated browser origins, e.g. `https://app.example.com`. Must include the deployed frontend origin. |
| `ENVIRONMENT` | backend | `development` \| `test` \| `production` |
| `BARCODENEST_API_KEY` | backend | Optional. Online barcode lookup fallback; can also be saved in Settings > Barcode lookup service (Open Food Facts and UPCitemdb are used first with no key). |
| `BACKUP_INTERVAL_SECONDS` | backup | Seconds between dumps in the compose `backup` service (default 86400). |
| `BACKUP_KEEP` | backup | Dumps to keep in `backend/backups/`; older ones are deleted after each dump (default 7). |
| `AUDIT_RETENTION_DAYS` | backend | Days an audit row is kept (default 90). Older rows are deleted at startup and once a day. |
| `EXPORT_MAX_PER_MINUTE` | backend | Report exports and invoice PDFs one user may download per minute (default 20). Extra requests get `429`. |

### Audit log and fiscal year lock

Administrators read the audit log in **Settings → Audit log** (or
`GET /api/v1/audit/logs`). The pass that deletes rows older than
`AUDIT_RETENTION_DAYS` runs when the API starts and every 24 hours after that,
so a restart is never required to apply a shorter window.

To close a year, lock it in **Settings → Fiscal year lock**. A locked year
rejects manual entries, reversals, invoices, payments, returns and stock
adjustments dated inside it; unlock it to correct a mistake. Lock the year only
after opening balances and the last period entries are posted.

### Frontend environment variable gotcha

`frontend/src/lib/api/client.ts` reads `import.meta.env.PUBLIC_API_BASE_URL`.
Vite only exposes variables matching `envPrefix`, which defaults to `['VITE_']`,
so `frontend/vite.config.ts` sets `envPrefix: ['VITE_', 'PUBLIC_']`.
When the variable is missing the client falls back to `http://localhost:8000/api/v1`.

Verify the value that actually landed in the bundle:

```bash
cd frontend
PUBLIC_API_BASE_URL=https://api.example.com/api/v1 npm run build
grep -rl 'api.example.com' .svelte-kit/output/client/_app/immutable/chunks/
grep -rl 'localhost:8000' .svelte-kit/output/client/_app/immutable/chunks/   # should be empty
```

## Option A (recommended): frontend on Vercel, backend on a container host

1. Deploy the backend with the existing `docker-compose.yml` (or `backend/Dockerfile`)
   to any container host (VPS, Railway, Render, Fly.io). Point a domain at it and
   terminate TLS in front of it (Caddy, Nginx, or the host's load balancer).
2. Set the backend environment variables (`DATABASE_URL`, `JWT_SECRET_KEY`,
   `CORS_ORIGINS=https://<frontend-domain>`, `ENVIRONMENT=production`, ...).
   `alembic upgrade head` and `python -m app.seed` already run from
   `backend/docker-entrypoint.sh`.
3. Create a Vercel project from this repository and set:
   - **Root Directory**: `frontend`
   - **Framework Preset**: SvelteKit
   - **Environment Variable**: `PUBLIC_API_BASE_URL=https://<backend-domain>/api/v1`
4. Add `@sveltejs/adapter-vercel` to `frontend/package.json` devDependencies so the
   build does not depend on `adapter-auto` installing it on the fly.

## Option B: everything on Vercel

The frontend steps are identical to Option A. For the backend:

1. Provision PostgreSQL through the Vercel Marketplace (Neon, Supabase, ...) and use
   its **pooled** connection endpoint. Vercel does not provide a managed database.
2. Deploy the backend as a separate Vercel project whose Root Directory is `backend`,
   using a `Dockerfile.vercel` (Root Directory must be `backend` so the file is
   detected). Container Images are in beta but available on all plans, and they are
   the only way to get the native libraries WeasyPrint needs. Base it on
   `python:3.12-slim`, install `libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz0b
   libcairo2 libgdk-pixbuf-2.0-0 shared-mime-info fonts-dejavu-core` (plus a Persian
   font such as Vazirmatn for RTL invoice PDFs), then run
   `uvicorn app.main:app --host 0.0.0.0 --port $PORT` **without** `--reload`.
3. Swap the SQLAlchemy pool for serverless: `create_engine(..., poolclass=NullPool)`
   in `backend/app/database.py`, otherwise every function instance holds its own pool
   and PostgreSQL connections run out.
4. Move `alembic upgrade head` out of the container entrypoint into CI. On serverless,
   cold starts would run migrations concurrently against the same database.
5. Requests and responses are capped at roughly 4.5 MB per function invocation, so
   large `POST /api/v1/categories/import` uploads and large Excel/PDF downloads need a
   different path (Vercel Blob or a streaming/direct-upload flow).
6. Use the Pro plan for a commercial back-office: the Hobby plan is limited to
   non-commercial use and has no static egress IPs (relevant if the database uses an
   IP allow-list).

## Option C: static frontend on Vercel

Because no route uses server-side rendering, the frontend can be exported statically:

```js
// frontend/svelte.config.js
import adapter from '@sveltejs/adapter-static';
adapter: adapter({ fallback: 'index.html' })
```

```ts
// frontend/src/routes/+layout.ts
export const ssr = false;
export const prerender = true;
```

This produces plain static assets (no Vercel Functions, no cold starts), while the
backend stays on a container host.

## Backup, restore and migration rollback

Backups are written to `backend/backups/` (git-ignored, bind-mounted into the
backend container). PostgreSQL dumps use `pg_dump --format=custom`, with
`postgresql-client-16` installed in the backend image so the client matches the
`postgres:16` server — a newer client writes `SET transaction_timeout`, which
the server rejects on restore. Bump the Dockerfile's `PG_MAJOR` with the compose
image. SQLite uses the stdlib online backup API. The default name is
`totalsell-<UTC timestamp>`.

```bash
# Compose PostgreSQL (runs inside the backend container, which can reach `db`)
scripts/backup.sh
scripts/backup.sh --output /app/backups/before-release.dump
scripts/restore.sh totalsell-20261205-193000.dump --force

# Local SQLite dev database (backend/.env)
scripts/backup.sh --local
scripts/restore.sh --local totalsell-20261205-193000.sqlite3 --force
```

Restore replaces the live database and refuses to run without `--force`. Stop the
API first so no request writes while tables are dropped and recreated:

```bash
docker compose stop backend
scripts/restore.sh totalsell-20261205-193000.dump --force
docker compose start backend
```

### Automatic backups

The compose stack runs a `backup` service. It writes a dump when it starts and
then every `BACKUP_INTERVAL_SECONDS`, keeping the newest `BACKUP_KEEP` files.
It reuses the backend image, so `pg_dump` matches the server version, and
`./backend` is bind-mounted, so the dumps land in `backend/backups/` on the host.

```bash
docker compose logs -f backup            # one line per dump or failure
BACKUP_KEEP=14 docker compose up -d backup   # change the retention
```

Without compose, call the same command from cron (it returns 0 on success):

```cron
15 2 * * * cd /srv/totalsell && scripts/backup.sh --output /srv/backups/totalsell-$(date +\%Y\%m\%d).dump --keep 14
```

`--keep` deletes only older `totalsell-*` files with the same extension, oldest
first, and refuses a value below 1.

Prove a backup is restorable before relying on it — restore into a scratch
database and compare row counts:

```bash
docker compose exec -T db createdb -U totalsell totalsell_restore
docker compose exec -T -e \
  DATABASE_URL=postgresql+psycopg://totalsell:totalsell@db:5432/totalsell_restore \
  backend python -m app.backup restore totalsell-20261205-193000.dump --force
docker compose exec -T db psql -U totalsell -d totalsell -tAc 'select count(*) from sale_invoices'
docker compose exec -T db psql -U totalsell -d totalsell_restore -tAc 'select count(*) from sale_invoices'
docker compose exec -T db dropdb -U totalsell totalsell_restore
```

Migration rollback: `alembic upgrade head` runs on every container start, so a
bad deploy is rolled back by restoring the pre-deploy dump. A single reversible
revision can also be undone with
`docker compose exec -T backend alembic downgrade -1`. Always take a backup
before deploying migrations. The scheduled job above handles retention; a manual
file with a different name is kept until it becomes the oldest.

## Checklist before switching to production

- [ ] `JWT_SECRET_KEY` replaced with a long random value
- [ ] `ADMIN_PASSWORD` changed from the example value
- [ ] `CORS_ORIGINS` contains the deployed frontend origin
- [ ] `ENVIRONMENT=production`
- [ ] `PUBLIC_API_BASE_URL` points at the public backend URL and the bundle was rebuilt
- [ ] `alembic upgrade head` ran against the production database
- [ ] Barcode/PDF/Excel endpoints smoke-tested on the target platform
- [ ] `docker compose logs backup` shows a successful dump and the file is in `backend/backups/`
