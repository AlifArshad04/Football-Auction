"""
Startup script to run migrations, seed (if empty), then launch uvicorn.
"""
import subprocess

import uvicorn

from .config import get_settings
from .database import SessionLocal
from .models import Team
from .seed import run_seed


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
    run_migrations()
    maybe_seed()
    uvicorn.run("app.main:app", host="0.0.0.0", port=settings.api_port, reload=False)


if __name__ == "__main__":
    main()
