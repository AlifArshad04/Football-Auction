"""
Startup script to run migrations, seed (if empty), then launch uvicorn.
"""
import subprocess
import time

import psycopg2
import uvicorn

from .config import get_settings
from .database import SessionLocal
from .models import Team
from .seed import run_seed


def wait_for_db(max_attempts: int = 30, delay_seconds: int = 2):
    settings = get_settings()
    dsn = f"dbname={settings.db_name} user={settings.db_user} password={settings.db_password} host={settings.db_host} port={settings.db_port}"
    for attempt in range(1, max_attempts + 1):
        try:
            conn = psycopg2.connect(dsn)
            conn.close()
            print("Database is ready.")
            return
        except Exception as exc:
            print(f"DB not ready (attempt {attempt}/{max_attempts}): {exc}")
            time.sleep(delay_seconds)
    raise RuntimeError("Database did not become ready in time.")


def run_migrations():
    subprocess.run(["alembic", "upgrade", "head"], check=True)


def maybe_seed():
    session = SessionLocal()
    try:
        count = session.query(Team).count()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
    if count == 0:
        run_seed()


def main():
    settings = get_settings()
    wait_for_db()
    run_migrations()
    maybe_seed()
    uvicorn.run("app.main:app", host="0.0.0.0", port=settings.api_port, reload=False)


if __name__ == "__main__":
    main()
