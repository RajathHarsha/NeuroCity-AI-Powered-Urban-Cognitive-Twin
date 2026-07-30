"""Initial schema — create all core tables

Revision ID: 001
Revises: None
Create Date: 2024-01-01 00:00:00.000000

Architecture: This migration uses raw SQL exclusively via conn.execute(sa.text(...))
for all table creation. This approach:
  1. Avoids op.create_table() which cannot use enum types as column types directly
  2. Avoids ALTER TABLE ... ALTER COLUMN ... TYPE which fails if the column
     already has the correct enum type (DatatypeMismatch on re-run)
  3. Makes every statement idempotent via IF NOT EXISTS guards
  4. Is safe to run on a clean database or a partially-migrated database
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()

    # ── Extensions ────────────────────────────────────────────
    conn.execute(sa.text('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"'))
    conn.execute(sa.text("CREATE EXTENSION IF NOT EXISTS postgis"))
    conn.execute(sa.text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))

    # ── ENUM Types ────────────────────────────────────────────
    # Each uses DO $$ ... EXCEPTION WHEN duplicate_object THEN NULL
    # so re-running this migration never fails on existing enums.

    conn.execute(sa.text("""
        DO $$ BEGIN
            CREATE TYPE user_role_enum AS ENUM (
                'admin', 'planner', 'viewer', 'emergency'
            );
        EXCEPTION WHEN duplicate_object THEN NULL;
        END $$;
    """))

    conn.execute(sa.text("""
        DO $$ BEGIN
            CREATE TYPE zone_type_enum AS ENUM (
                'residential', 'commercial', 'transit',
                'market', 'park', 'hospital', 'mixed'
            );
        EXCEPTION WHEN duplicate_object THEN NULL;
        END $$;
    """))

    conn.execute(sa.text("""
        DO $$ BEGIN
            CREATE TYPE sensor_type_enum AS ENUM (
                'traffic', 'air_quality', 'crowd', 'noise', 'weather'
            );
        EXCEPTION WHEN duplicate_object THEN NULL;
        END $$;
    """))

    conn.execute(sa.text("""
        DO $$ BEGIN
            CREATE TYPE incident_type_enum AS ENUM (
                'accident', 'flood', 'protest', 'construction',
                'festival', 'sports_event', 'infrastructure_failure',
                'congestion', 'road_closure'
            );
        EXCEPTION WHEN duplicate_object THEN NULL;
        END $$;
    """))

    # Idempotently add newer incident types to pre-existing enum types.
    # (Safe on both fresh and already-migrated databases; PG 12+.)
    conn.execute(sa.text(
        "ALTER TYPE incident_type_enum ADD VALUE IF NOT EXISTS 'congestion'"
    ))
    conn.execute(sa.text(
        "ALTER TYPE incident_type_enum ADD VALUE IF NOT EXISTS 'road_closure'"
    ))

    conn.execute(sa.text("""
        DO $$ BEGIN
            CREATE TYPE incident_status_enum AS ENUM (
                'predicted', 'confirmed', 'resolved', 'false_alarm'
            );
        EXCEPTION WHEN duplicate_object THEN NULL;
        END $$;
    """))

    conn.execute(sa.text("""
        DO $$ BEGIN
            CREATE TYPE simulation_status_enum AS ENUM (
                'pending', 'running', 'completed', 'failed'
            );
        EXCEPTION WHEN duplicate_object THEN NULL;
        END $$;
    """))

    # ── Table: users ──────────────────────────────────────────
    # role column is defined directly as user_role_enum.
    # No ALTER TABLE needed — eliminates DatatypeMismatch entirely.
    conn.execute(sa.text("""
        CREATE TABLE IF NOT EXISTS users (
            id            UUID        NOT NULL DEFAULT uuid_generate_v4(),
            email         VARCHAR(255) NOT NULL,
            hashed_password VARCHAR(255) NOT NULL,
            full_name     VARCHAR(200),
            avatar_url    VARCHAR(500),
            role          user_role_enum NOT NULL DEFAULT 'viewer',
            city_code     VARCHAR(20),
            is_active     BOOLEAN     NOT NULL DEFAULT true,
            is_verified   BOOLEAN     NOT NULL DEFAULT false,
            is_superuser  BOOLEAN     NOT NULL DEFAULT false,
            last_login_at TIMESTAMPTZ,
            created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
            PRIMARY KEY (id)
        )
    """))
    conn.execute(sa.text("""
        DO $$ BEGIN
            ALTER TABLE users ADD CONSTRAINT uq_users_email UNIQUE (email);
        EXCEPTION WHEN duplicate_table THEN NULL;
                 WHEN duplicate_object THEN NULL;
        END $$;
    """))

    # Indexes
    conn.execute(sa.text(
        "CREATE INDEX IF NOT EXISTS ix_users_email  ON users (email)"
    ))
    conn.execute(sa.text(
        "CREATE INDEX IF NOT EXISTS ix_users_role   ON users (role)"
    ))
    conn.execute(sa.text(
        "CREATE INDEX IF NOT EXISTS ix_users_active ON users (is_active)"
    ))

    # ── Table: zones ──────────────────────────────────────────
    conn.execute(sa.text("""
        CREATE TABLE IF NOT EXISTS zones (
            id                 UUID    NOT NULL DEFAULT uuid_generate_v4(),
            name               VARCHAR(100) NOT NULL,
            code               VARCHAR(20)  NOT NULL,
            zone_type          zone_type_enum NOT NULL DEFAULT 'mixed',
            latitude           FLOAT   NOT NULL,
            longitude          FLOAT   NOT NULL,
            area_sqm           FLOAT,
            population         INTEGER,
            population_density FLOAT,
            cluster_id         INTEGER,
            is_active          BOOLEAN NOT NULL DEFAULT true,
            created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
            PRIMARY KEY (id)
        )
    """))
    conn.execute(sa.text("""
        DO $$ BEGIN
            ALTER TABLE zones ADD CONSTRAINT uq_zones_code UNIQUE (code);
        EXCEPTION WHEN duplicate_table THEN NULL;
                 WHEN duplicate_object THEN NULL;
        END $$;
    """))

    # PostGIS geometry column — IF NOT EXISTS is idempotent
    conn.execute(sa.text("""
        ALTER TABLE zones
        ADD COLUMN IF NOT EXISTS geometry geometry(POLYGON, 4326)
    """))

    conn.execute(sa.text(
        "CREATE INDEX IF NOT EXISTS ix_zones_name       ON zones (name)"
    ))
    conn.execute(sa.text(
        "CREATE INDEX IF NOT EXISTS ix_zones_lat_lon    ON zones (latitude, longitude)"
    ))
    conn.execute(sa.text(
        "CREATE INDEX IF NOT EXISTS ix_zones_zone_type  ON zones (zone_type)"
    ))
    conn.execute(sa.text(
        "CREATE INDEX IF NOT EXISTS ix_zones_cluster_id ON zones (cluster_id)"
    ))

    # ── Table: sensors ────────────────────────────────────────
    conn.execute(sa.text("""
        CREATE TABLE IF NOT EXISTS sensors (
            id              UUID        NOT NULL DEFAULT uuid_generate_v4(),
            zone_id         UUID        NOT NULL,
            station_code    VARCHAR(50) NOT NULL,
            sensor_type     sensor_type_enum NOT NULL,
            manufacturer    VARCHAR(100),
            model_number    VARCHAR(100),
            latitude        FLOAT       NOT NULL,
            longitude       FLOAT       NOT NULL,
            altitude_m      FLOAT,
            is_active       BOOLEAN     NOT NULL DEFAULT true,
            last_reading_at TIMESTAMPTZ,
            created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
            PRIMARY KEY (id),
            CONSTRAINT fk_sensors_zone
                FOREIGN KEY (zone_id) REFERENCES zones (id) ON DELETE CASCADE
        )
    """))
    conn.execute(sa.text("""
        DO $$ BEGIN
            ALTER TABLE sensors
            ADD CONSTRAINT uq_sensors_station_code UNIQUE (station_code);
        EXCEPTION WHEN duplicate_table THEN NULL;
                 WHEN duplicate_object THEN NULL;
        END $$;
    """))

    conn.execute(sa.text(
        "CREATE INDEX IF NOT EXISTS ix_sensors_zone_type    ON sensors (zone_id, sensor_type)"
    ))
    conn.execute(sa.text(
        "CREATE INDEX IF NOT EXISTS ix_sensors_lat_lon      ON sensors (latitude, longitude)"
    ))
    conn.execute(sa.text(
        "CREATE INDEX IF NOT EXISTS ix_sensors_active       ON sensors (is_active)"
    ))
    conn.execute(sa.text(
        "CREATE INDEX IF NOT EXISTS ix_sensors_station_code ON sensors (station_code)"
    ))

    # ── Table: incidents ──────────────────────────────────────
    conn.execute(sa.text("""
        CREATE TABLE IF NOT EXISTS incidents (
            id             UUID    NOT NULL DEFAULT uuid_generate_v4(),
            zone_id        UUID,
            incident_type  incident_type_enum   NOT NULL,
            severity       INTEGER NOT NULL DEFAULT 1,
            status         incident_status_enum NOT NULL DEFAULT 'predicted',
            predicted_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
            confirmed_at   TIMESTAMPTZ,
            resolved_at    TIMESTAMPTZ,
            latitude       FLOAT,
            longitude      FLOAT,
            ml_confidence  FLOAT,
            shap_values    JSONB,
            description    TEXT,
            operator_notes TEXT,
            created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
            PRIMARY KEY (id),
            CONSTRAINT fk_incidents_zone
                FOREIGN KEY (zone_id) REFERENCES zones (id) ON DELETE SET NULL
        )
    """))

    conn.execute(sa.text(
        "CREATE INDEX IF NOT EXISTS ix_incidents_type_status  ON incidents (incident_type, status)"
    ))
    conn.execute(sa.text(
        "CREATE INDEX IF NOT EXISTS ix_incidents_predicted_at ON incidents (predicted_at)"
    ))
    conn.execute(sa.text(
        "CREATE INDEX IF NOT EXISTS ix_incidents_severity     ON incidents (severity)"
    ))
    conn.execute(sa.text(
        "CREATE INDEX IF NOT EXISTS ix_incidents_zone_status  ON incidents (zone_id, status)"
    ))

    # ── Table: simulations ────────────────────────────────────
    conn.execute(sa.text("""
        CREATE TABLE IF NOT EXISTS simulations (
            id             UUID         NOT NULL DEFAULT uuid_generate_v4(),
            created_by     UUID,
            name           VARCHAR(200) NOT NULL,
            description    TEXT,
            scenario_json  JSONB,
            result_json    JSONB,
            llm_narrative  TEXT,
            status         simulation_status_enum NOT NULL DEFAULT 'pending',
            error_message  TEXT,
            duration_sec   INTEGER,
            created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
            completed_at   TIMESTAMPTZ,
            PRIMARY KEY (id),
            CONSTRAINT fk_simulations_user
                FOREIGN KEY (created_by) REFERENCES users (id) ON DELETE SET NULL
        )
    """))

    conn.execute(sa.text(
        "CREATE INDEX IF NOT EXISTS ix_simulations_status     ON simulations (status)"
    ))
    conn.execute(sa.text(
        "CREATE INDEX IF NOT EXISTS ix_simulations_created_by ON simulations (created_by)"
    ))
    conn.execute(sa.text(
        "CREATE INDEX IF NOT EXISTS ix_simulations_created_at ON simulations (created_at)"
    ))


def downgrade() -> None:
    conn = op.get_bind()

    conn.execute(sa.text("DROP TABLE IF EXISTS simulations"))
    conn.execute(sa.text("DROP TABLE IF EXISTS incidents"))
    conn.execute(sa.text("DROP TABLE IF EXISTS sensors"))
    conn.execute(sa.text("DROP TABLE IF EXISTS zones"))
    conn.execute(sa.text("DROP TABLE IF EXISTS users"))

    conn.execute(sa.text("DROP TYPE IF EXISTS simulation_status_enum"))
    conn.execute(sa.text("DROP TYPE IF EXISTS incident_status_enum"))
    conn.execute(sa.text("DROP TYPE IF EXISTS incident_type_enum"))
    conn.execute(sa.text("DROP TYPE IF EXISTS sensor_type_enum"))
    conn.execute(sa.text("DROP TYPE IF EXISTS zone_type_enum"))
    conn.execute(sa.text("DROP TYPE IF EXISTS user_role_enum"))