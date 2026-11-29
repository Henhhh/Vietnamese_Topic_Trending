"""Needs a throwaway PostgreSQL database; its tables are emptied before every test.

    TEST_DATABASE_URL=postgresql+psycopg://topic:topic@localhost:5432/topic_test pytest backend

Without TEST_DATABASE_URL every test that uses the `session` fixture is skipped.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import text

from backend.app.db import make_session
from backend.app.models import Base
from backend.app.seed import seed

URL = os.environ.get("TEST_DATABASE_URL")
ROOT = Path(__file__).resolve().parents[2]


def alembic(*args: str) -> None:
    subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "backend/alembic.ini", *args],
        cwd=ROOT, env={**os.environ, "DATABASE_URL": URL}, check=True, capture_output=True,
    )


@pytest.fixture(scope="session")
def schema():
    if not URL:
        pytest.skip("TEST_DATABASE_URL is not set")
    alembic("downgrade", "base")
    alembic("upgrade", "head")


@pytest.fixture()
def session(schema):
    with make_session(URL) as s:
        names = ", ".join(table.name for table in Base.metadata.sorted_tables)
        s.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))
        seed(s)
        yield s
