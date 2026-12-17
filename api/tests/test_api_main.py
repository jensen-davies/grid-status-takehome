from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

import pytest
from clickhouse_connect.driver.exceptions import OperationalError
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import app, get_db, get_settings

SETTINGS = Settings(
    clickhouse_host="localhost",
    clickhouse_port=8123,
    clickhouse_user="grid",
    clickhouse_password="secret",
    baseload_percentile=0.10,
)


@dataclass
class FakeResult:
    result_rows: list[tuple[Any, ...]]


@dataclass
class FakeDb:
    rows: list[tuple[Any, ...]] = field(default_factory=list)
    error: Exception | None = None
    parameters: dict[str, Any] | None = None

    def query(self, sql: str, parameters: dict[str, Any]) -> FakeResult:
        self.parameters = parameters
        if self.error:
            raise self.error
        return FakeResult(self.rows)


@pytest.fixture
def db() -> Iterator[FakeDb]:
    fake = FakeDb()
    app.dependency_overrides[get_db] = lambda: fake
    app.dependency_overrides[get_settings] = lambda: SETTINGS
    yield fake
    app.dependency_overrides.clear()


def test_baseload_returns_indexed_rows(db: FakeDb) -> None:
    db.rows = [("PJM", "PJM Interconnection", 2016, 80000.0, 8784)]

    response = TestClient(app).get("/baseload")

    assert response.status_code == 200
    assert response.json() == [
        {
            "code": "PJM",
            "name": "PJM Interconnection",
            "year": 2016,
            "baseload_mw": 80000.0,
            "index": 100.0,
            "hours": 8784,
        }
    ]
    assert db.parameters == {"percentile": 0.10}


def test_baseload_returns_503_when_clickhouse_fails(db: FakeDb) -> None:
    db.error = OperationalError("connection refused")

    response = TestClient(app).get("/baseload")

    assert response.status_code == 503
