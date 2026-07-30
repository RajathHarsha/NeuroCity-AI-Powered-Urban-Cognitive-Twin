import asyncio
from sqlalchemy import text
from app.db.postgres import engine

async def check():
    async with engine.connect() as conn:
        r = await conn.execute(text("""
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema='public'
            ORDER BY table_name;
        """))
        print("TABLES:", [row[0] for row in r])

        r2 = await conn.execute(text("""
            SELECT typname
            FROM pg_type
            WHERE typtype='e'
            ORDER BY typname;
        """))
        print("ENUMS:", [row[0] for row in r2])

        try:
            r3 = await conn.execute(text("""
                SELECT version_num
                FROM alembic_version;
            """))
            print("ALEMBIC VERSION:", [row[0] for row in r3])
        except Exception:
            print("ALEMBIC VERSION: table does not exist")

asyncio.run(check())