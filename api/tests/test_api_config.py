import pytest

from app.config import ConfigError, Settings

REQUIRED = {"CLICKHOUSE_USER": "grid", "CLICKHOUSE_PASSWORD": "secret"}


def test_from_env_applies_defaults() -> None:
    settings = Settings.from_env(REQUIRED)

    assert settings.clickhouse_host == "localhost"
    assert settings.clickhouse_port == 8123
    assert settings.baseload_percentile == 0.10


def test_from_env_lists_every_missing_variable() -> None:
    with pytest.raises(ConfigError, match="CLICKHOUSE_USER, CLICKHOUSE_PASSWORD"):
        Settings.from_env({})


@pytest.mark.parametrize("value", ["abc", "0", "1", "10"])
def test_from_env_rejects_bad_percentile(value: str) -> None:
    with pytest.raises(ConfigError):
        Settings.from_env(REQUIRED | {"BASELOAD_PERCENTILE": value})
