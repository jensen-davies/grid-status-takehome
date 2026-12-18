"""Settings for the ingest job, read from environment variables."""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Self


class ConfigError(Exception):
    """A required setting is missing or invalid."""


@dataclass(frozen=True)
class Settings:
    eia_api_key: str
    eia_min_request_gap_s: float
    clickhouse_host: str
    clickhouse_port: int
    clickhouse_user: str
    clickhouse_password: str

    @classmethod
    def from_env(cls, env: Mapping[str, str] = os.environ) -> Self:
        required = ("EIA_API_KEY", "CLICKHOUSE_USER", "CLICKHOUSE_PASSWORD")
        missing = [name for name in required if not env.get(name)]
        if missing:
            raise ConfigError(f"Missing environment variables: {', '.join(missing)}")
        try:
            return cls(
                eia_api_key=env["EIA_API_KEY"],
                eia_min_request_gap_s=float(env.get("EIA_MIN_REQUEST_GAP_S", "0.2")),
                clickhouse_host=env.get("CLICKHOUSE_HOST", "localhost"),
                clickhouse_port=int(env.get("CLICKHOUSE_PORT", "8123")),
                clickhouse_user=env["CLICKHOUSE_USER"],
                clickhouse_password=env["CLICKHOUSE_PASSWORD"],
            )
        except ValueError as exc:
            raise ConfigError(f"Invalid setting: {exc}") from None
