"""Writes to the ClickHouse tables defined in db/schema/."""

import clickhouse_connect
import pandas as pd
from clickhouse_connect.driver.client import Client

from ingest.config import Settings

DATABASE = "grid"


def connect(settings: Settings) -> Client:
    return clickhouse_connect.get_client(
        host=settings.clickhouse_host,
        port=settings.clickhouse_port,
        username=settings.clickhouse_user,
        password=settings.clickhouse_password,
        database=DATABASE,
    )


def insert_month(client: Client, regions: pd.DataFrame, demand: pd.DataFrame) -> None:
    """Inserts one month's regions and hourly demand.

    Both tables are ReplacingMergeTree, so inserting the same month again
    replaces its rows once parts merge; read with FINAL.
    """
    if not regions.empty:
        client.insert_df("regions", regions)
    if not demand.empty:
        client.insert_df("hourly_demand", demand)
