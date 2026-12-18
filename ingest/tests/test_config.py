import pytest

from ingest.config import ConfigError, Settings

REQUIRED = {
    "EIA_API_KEY": "key",
    "CLICKHOUSE_USER": "grid",
    "CLICKHOUSE_PASSWORD": "secret",
}


def test_from_env_applies_defaults() -> None:
    settings = Settings.from_env(REQUIRED)

    assert settings.eia_min_request_gap_s == 0.2
    assert settings.clickhouse_host == "localhost"
    assert settings.clickhouse_port == 8123


def test_from_env_reads_overrides() -> None:
    env = REQUIRED | {"EIA_MIN_REQUEST_GAP_S": "0.5", "CLICKHOUSE_PORT": "9000"}

    settings = Settings.from_env(env)

    assert settings.eia_min_request_gap_s == 0.5
    assert settings.clickhouse_port == 9000


def test_from_env_lists_every_missing_variable() -> None:
    with pytest.raises(ConfigError, match="EIA_API_KEY, CLICKHOUSE_PASSWORD"):
        Settings.from_env({"CLICKHOUSE_USER": "grid", "CLICKHOUSE_PASSWORD": ""})


def test_from_env_rejects_bad_number() -> None:
    with pytest.raises(ConfigError):
        Settings.from_env(REQUIRED | {"CLICKHOUSE_PORT": "eighty"})
