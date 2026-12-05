#!/usr/bin/env sh
# Restore a backup over the live database; --force is required and the backend
# should be stopped first. Default: the compose PostgreSQL stack. --local: the
# SQLite dev DB.
set -eu
cd "$(dirname "$0")/.."

if [ "${1:-}" = "--local" ]; then
  shift
  cd backend
  python=.venv/bin/python
  [ -x "$python" ] || python=python3
  exec "$python" -m app.backup restore "$@"
fi

exec docker compose exec -T backend python -m app.backup restore "$@"
