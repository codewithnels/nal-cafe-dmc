"""Fixtures compartidas: cada prueba usa una base temporal y nunca toca data/cafe.db."""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from scripts.crear_db import crear


@pytest.fixture()
def db_temporal(tmp_path, monkeypatch):
    db = tmp_path / "test.db"
    monkeypatch.setenv("CAFE_DB", str(db))
    crear(db)
    return db


@pytest.fixture()
def cliente(db_temporal):
    return TestClient(app)


@pytest.fixture()
def anyio_backend():
    """Las pruebas async de MCP corren solo con asyncio."""
    return "asyncio"
