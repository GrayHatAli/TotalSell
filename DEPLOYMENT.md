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

### Audit log and fiscal years

Administrators read the audit log in **Settings → Audit log** (or
`GET /api/v1/audit/logs`). The pass that deletes rows older than
`AUDIT_RETENTION_DAYS` runs when the API starts and every 24 hours after that,
so a restart is never required to apply a shorter window.

A fiscal year has a title and a full start date and end date. The first year
starts on any day (default today) and ends by default on 29 Esfand; each later
year starts the day after the previous year ends and may last up to 366 days.
Documents keep only their date: the fiscal year is inferred from the date
range, and a date outside every fiscal year is rejected.

To close a year, use **Settings → Fiscal years**. Closing posts a `CLOSING`
entry at the year end date that moves revenue and expense balances into
retained earnings (`3200`) and sets `lock_date`. A closed year rejects manual
entries, reversals, invoices, payments, returns and stock adjustments dated
inside it. Closing is permanent; there is no unlock. The closing entry is
excluded from the profit and loss report, and because the ledger is continuous
no separate opening entry is posted for the next year. The first year is
created during onboarding; existing installations get dated years from the
migration (old year locks become closed calendar years, and the business
profile year becomes an open calendar year).

### Frontend environment variable gotcha

`frontend/src/lib/api/client.ts` reads `import.meta.env.PUBLIC_API_BASE_URL`.
Vite only exposes variables matching `envPrefix`, which defaults to `['VITE_']`,
so `frontend/vite.config.ts` sets `envPrefix: ['VITE_', 'PUBLIC_']`.
When the variable is missing the client falls back to `http://localhost:8000/api/v1`.

Verify the value that actually landed in the bundle:

```bash
cd frontend
PUBLIC_API_BASE_URL=https://api.example.com/api/v1 npm run build
grep -rl 'api.example.com' build/_app/immutable/chunks/
grep -rl 'localhost:8000' build/_app/immutable/chunks/   # should be empty
```

## Deploying on a server

1. Copy `.env.example` to `.env` and set the production values (`DATABASE_URL`,
   `JWT_SECRET_KEY`, `ADMIN_PASSWORD`, `CORS_ORIGINS=https://<frontend-domain>`,
   `ENVIRONMENT=production`, ...).
2. Start the stack with `docker compose up -d --build`. The compose file runs
   PostgreSQL, the API and the scheduled backup job. `alembic upgrade head` and
   `python -m app.seed` run from `backend/docker-entrypoint.sh` on every start.
3. Build the frontend with `PUBLIC_API_BASE_URL` pointing at the public backend
   URL (see "Frontend production build" below), then copy `frontend/build/` to
   the server.
4. Put a reverse proxy with TLS (Caddy, Nginx) in front of the exposed services
   and serve `frontend/build/` with a static web server.

## Frontend production build

The frontend is a client-only SvelteKit app, so it uses `@sveltejs/adapter-static`.
`npm run build` prerenders every fixed route to an HTML file and writes the
result to `frontend/build/`. `frontend/build/200.html` is the fallback page: the
routes `/sales/<id>` and `/purchases/<id>` have a runtime id, so they are not
prerendered and the client router renders them from `200.html`.

Build the frontend with Node.js 22.17 or newer (SvelteKit 3 requires it).

`PUBLIC_API_BASE_URL` is inlined at build time. Set it to the public backend URL,
ending in `/api/v1`:

```bash
cd frontend
npm ci
PUBLIC_API_BASE_URL=https://api.example.com/api/v1 npm run build
```

The output is plain files and needs no Node.js at runtime. Because the browser
calls the backend at `PUBLIC_API_BASE_URL`, the frontend web server does not
need to proxy `/api`; the backend `CORS_ORIGINS` must include the frontend
origin instead (e.g. `https://app.example.com`).

### Nginx

```nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    root /srv/totalsell/frontend/build;
    index index.html;

    # Prerendered routes are files such as dashboard.html. Unknown paths
    # (/sales/12, ...) get the SPA fallback page.
    location / {
        try_files $uri.html $uri $uri/ /200.html;
    }

    # Hashed files never change, so they can be cached for a long time.
    location /_app/immutable/ {
        add_header Cache-Control "public, immutable, max-age=31536000";
        try_files $uri =404;
    }

    # The service worker must be checked for updates on every load.
    location = /sw.js {
        add_header Cache-Control "no-cache";
    }
}
```

### Caddy

```caddy
app.example.com {
    root * /srv/totalsell/frontend/build
    try_files {path}.html {path} {path}/ /200.html
    file_server
}
```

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
