"""An existing installation must survive `alembic upgrade head`.

CI validates a fresh upgrade, where every migration starts from an empty
schema. Real installations carry rows, and a migration that drops or rewrites
data only fails there. These tests upgrade a populated database from an older
revision and check the rows are still intact afterwards.
"""
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import create_engine, text

BACKEND_DIR = Path(__file__).resolve().parents[1]
# Phase 2 transaction core: before FIFO lots, category codes, shipping accounts
# and purchase returns, so the upgrade path covers several migrations.
BASELINE_REVISION = "ce22c9bb631f"


def _alembic(url: str, revision: str) -> None:
    env = dict(os.environ, DATABASE_URL=url, PYTHONPATH=str(BACKEND_DIR))
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", revision],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def test_upgrade_from_populated_database_preserves_rows(tmp_path):
    url = f"sqlite:///{tmp_path / 'existing.db'}"
    _alembic(url, BASELINE_REVISION)

    engine = create_engine(url)
    now = datetime.now(UTC).replace(tzinfo=None)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO users (id, email, password_hash, is_active, is_admin, created_at, updated_at) "
                "VALUES (1, 'owner@example.com', 'hash', 1, 1, :now, :now)"
            ),
            {"now": now},
        )
        conn.execute(
            text(
                "INSERT INTO accounts (id, code, name, account_type, is_active, created_at, updated_at) "
                "VALUES (1, '1000', 'Cash', 'ASSET', 1, :now, :now)"
            ),
            {"now": now},
        )
        conn.execute(
            text(
                "INSERT INTO products (id, name, product_type, active, sale_price, cost_price, created_at, updated_at) "
                "VALUES (1, 'Widget', 'physical', 1, 10, 5, :now, :now)"
            ),
            {"now": now},
        )

    _alembic(url, "head")

    with engine.connect() as conn:
        assert conn.scalar(text("SELECT email FROM users WHERE id = 1")) == "owner@example.com"
        assert conn.scalar(text("SELECT code FROM accounts WHERE id = 1")) == "1000"
        assert conn.scalar(text("SELECT name FROM products WHERE id = 1")) == "Widget"
        # Newer tables exist and are empty, not missing.
        assert conn.scalar(text("SELECT COUNT(*) FROM purchase_returns")) == 0
        assert conn.scalar(text("SELECT COUNT(*) FROM inventory_lots")) == 0
        assert conn.scalar(text("SELECT version_num FROM alembic_version")) is not None
