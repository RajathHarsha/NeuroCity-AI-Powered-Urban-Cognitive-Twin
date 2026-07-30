"""
Alembic Environment Configuration
====================================
CRITICAL: This file must import Base WITHOUT triggering app/db/__init__.py.

app/db/__init__.py imports mongo.py which imports motor/beanie.
If motor/beanie have any issues, alembic upgrade head crashes.

Solution: Import app.db.postgres directly as a module file using importlib,
bypassing the package __init__.py entirely.

All other imports (models) are also done directly from their module files.
"""

import sys
import importlib.util
from pathlib import Path
from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool
from alembic import context

# ── Path setup ────────────────────────────────────────────────────────────────
BACKEND_DIR = Path(__file__).parent.parent   # F:\Project 1\backend
PROJECT_ROOT = BACKEND_DIR.parent            # F:\Project 1

sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(PROJECT_ROOT))

# ── Import settings (safe — only reads .env, no DB drivers) ──────────────────
from app.core.config import settings  # noqa: E402

# ── Import Base directly from postgres.py file ───────────────────────────────
# We do NOT do: from app.db import Base       (triggers __init__.py → mongo → motor)
# We DO do: load postgres.py as a standalone module via importlib
# This completely bypasses app/db/__init__.py

_postgres_module_path = BACKEND_DIR / "app" / "db" / "postgres.py"
_spec = importlib.util.spec_from_file_location("app.db.postgres", _postgres_module_path)
_postgres_mod = importlib.util.module_from_spec(_spec)
sys.modules["app.db.postgres"] = _postgres_mod   # register so other imports reuse it
_spec.loader.exec_module(_postgres_mod)
Base = _postgres_mod.Base

# ── Import ORM models so Alembic autogenerate sees the full schema ────────────
# Import directly from module files — do NOT import from __init__.py files
# Each direct import uses the already-registered app.db.postgres module above

from app.models.postgres.user import User           # noqa: E402, F401
from app.models.postgres.zone import Zone           # noqa: E402, F401
from app.models.postgres.sensor import Sensor       # noqa: E402, F401
from app.models.postgres.incident import Incident   # noqa: E402, F401
from app.models.postgres.simulation import Simulation  # noqa: E402, F401

# ── Alembic config object ─────────────────────────────────────────────────────
config = context.config

# Use SYNC psycopg2 URL — Alembic does not support async
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL_SYNC)

# Configure Python logging from alembic.ini
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# The metadata object Alembic uses for autogenerate
target_metadata = Base.metadata


# ── Migration runners ─────────────────────────────────────────────────────────
def run_migrations_offline() -> None:
    """
    Offline mode: generate SQL without connecting to the database.
    Run with: alembic upgrade head --sql > migration.sql
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """
    Online mode: connect to live database and apply migrations.
    Used by: alembic upgrade head
    """
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            compare_server_default=True,
            include_schemas=True,
        )
        with context.begin_transaction():
            context.run_migrations()


# ── Entry point ───────────────────────────────────────────────────────────────
if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()