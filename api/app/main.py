"""JSON API serving yearly baseload per balancing authority from ClickHouse.

Usage: uv run --env-file .env uvicorn app.main:app
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

import clickhouse_connect
from clickhouse_connect.driver.client import Client
from clickhouse_connect.driver.exceptions import ClickHouseError
from fastapi import Depends, FastAPI, HTTPException, Request

from app.baseload import Baseload, RegionYear, index_to_first_full_year
from app.config import Settings

logger = logging.getLogger("app")

# EIA periods are hour-ending, so an hour is in the year its start falls in.
BASELOAD_SQL = """
SELECT
    d.region_code AS code,
    r.name AS name,
    toYear(d.period_utc - INTERVAL 1 HOUR) AS year,
    quantileExact({percentile:Float64})(d.demand_mw) AS baseload_mw,
    count() AS hours
FROM grid.hourly_demand AS d FINAL
INNER JOIN grid.regions AS r FINAL
    ON d.level = r.level AND d.region_code = r.region_code
WHERE d.level = 'ba'
GROUP BY code, name, year
ORDER BY code, year
"""


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = Settings.from_env()
    app.state.settings = settings
    app.state.db = clickhouse_connect.get_client(
        host=settings.clickhouse_host,
        port=settings.clickhouse_port,
        username=settings.clickhouse_user,
        password=settings.clickhouse_password,
        # Sessions don't allow concurrent queries; requests run in parallel.
        autogenerate_session_id=False,
    )
    yield
    app.state.db.close()


app = FastAPI(title="Grid baseload API", lifespan=lifespan)


def get_db(request: Request) -> Client:
    return request.app.state.db


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


@app.get("/baseload")
def baseload(
    db: Annotated[Client, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> list[Baseload]:
    """Baseload per balancing authority per year, with its index."""
    try:
        result = db.query(
            BASELOAD_SQL, parameters={"percentile": settings.baseload_percentile}
        )
    except ClickHouseError:
        logger.exception("Baseload query failed")
        raise HTTPException(status_code=503, detail="Database unavailable") from None
    return index_to_first_full_year(RegionYear(*row) for row in result.result_rows)
