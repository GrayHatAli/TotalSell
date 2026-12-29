# Deployment

TotalSell is a two-part application:

- `frontend/` – SvelteKit (client-side only: every screen fetches data in `onMount`
  and stores JWTs in `localStorage`; there are no `+page.server.ts` or `+server.ts` files)
- `backend/` – FastAPI + SQLAlchemy + Alembic, backed by PostgreSQL

Because the frontend is a pure browser client and the backend is a long-running
FastAPI container, the stack fits a single server running Docker Compose.

## Environment variables

| Variable | Used by | Notes |
| --- | --- | --- |
| `PUBLIC_API_BASE_URL` | frontend | Inlined at **build time**. Set it in the shell before building. Changing it requires a rebuild. |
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

## Deploying on a server

1. Copy `.env.example` to `.env` and set the production values (`DATABASE_URL`,
   `JWT_SECRET_KEY`, `ADMIN_PASSWORD`, `CORS_ORIGINS=https://<frontend-domain>`,
   `ENVIRONMENT=production`, ...).
2. Start the stack with `docker compose up -d --build`. The compose file runs
   PostgreSQL, the API and the scheduled backup job. `alembic upgrade head` and
   `python -m app.seed` run from `backend/docker-entrypoint.sh` on every start.
3. Put a reverse proxy with TLS (Caddy, Nginx) in front of the exposed services.
4. For the frontend, set `PUBLIC_API_BASE_URL=https://<backend-domain>/api/v1`
   before building. The project ships with `@sveltejs/adapter-auto`, which only
   warns and writes no adapter output on an unknown platform; add a SvelteKit
   adapter for the chosen setup (`@sveltejs/adapter-node` to run it as a Node
   server, or `@sveltejs/adapter-static` to serve plain files with
   `export const ssr = false; export const prerender = true;` in
   `frontend/src/routes/+layout.ts`).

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
