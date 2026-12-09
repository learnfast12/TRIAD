"""Pytest fixtures for TRIAD backend and workflow tests."""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import get_engine, reset_engine_cache  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture()
def client(tmp_path: Path):
    """Isolated FastAPI TestClient backed by a clean temporary SQLite DB."""
    db_file = tmp_path / "test_triad.db"
    os.environ["TRIAD_ENV"] = "test"
    os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{db_file}"
    os.environ["TRIAD_LLM_MODE"] = "demo"
    os.environ["TRIAD_ALLOW_GUEST_WORKSPACE"] = "true"
    os.environ["TRIAD_SECRET_KEY"] = "test-secret-key-at-least-32-characters-long"

    get_settings.cache_clear()
    reset_engine_cache()

    async def _init_db():
        engine = get_engine()
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(_init_db())

    with TestClient(app) as tc:
        yield tc

    async def _dispose_db():
        await get_engine().dispose()

    asyncio.run(_dispose_db())
    reset_engine_cache()
    get_settings.cache_clear()
