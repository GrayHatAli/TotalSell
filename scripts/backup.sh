#!/usr/bin/env sh
# Back up the database. Default: the compose PostgreSQL stack (inside the backend
# container, where pg_dump and the DB hostname live). --local: the SQLite dev DB.
set -eu
cd "$(dirname "$0")/.."

if [ "${1:-}" = "--local" ]; then
  shift
  cd backend
  python=.venv/bin/python
  [ -x "$python" ] || python=python3
  exec "$python" -m app.backup backup "$@"
fi

exec docker compose exec -T backend python -m app.backup backup "$@"
