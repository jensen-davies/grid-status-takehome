"""Settings for the API, read from environment variables."""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Self


class ConfigError(Exception):
    """A required setting is missing or invalid."""


@dataclass(frozen=True)
class Settings:
    clickhouse_host: str
    clickhouse_port: int
    clickhouse_user: str
    clickhouse_password: str
    baseload_percentile: float

    @classmethod
    def from_env(cls, env: Mapping[str, str] = os.environ) -> Self:
        required = ("CLICKHOUSE_USER", "CLICKHOUSE_PASSWORD")
        missing = [name for name in required if not env.get(name)]
        if missing:
            raise ConfigError(f"Missing environment variables: {', '.join(missing)}")
        try:
            settings = cls(
                clickhouse_host=env.get("CLICKHOUSE_HOST", "localhost"),
                clickhouse_port=int(env.get("CLICKHOUSE_PORT", "8123")),
                clickhouse_user=env["CLICKHOUSE_USER"],
                clickhouse_password=env["CLICKHOUSE_PASSWORD"],
                baseload_percentile=float(env.get("BASELOAD_PERCENTILE", "0.10")),
            )
        except ValueError as exc:
            raise ConfigError(f"Invalid setting: {exc}") from None
        if not 0 < settings.baseload_percentile < 1:
            raise ConfigError("BASELOAD_PERCENTILE must be between 0 and 1")
        return settings
