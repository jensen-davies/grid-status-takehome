"""Turns raw EIA region-data rows into rows for the ClickHouse tables."""

import pandas as pd

from ingest.eia import Row

# EIA-930 regional totals. The region-data route returns them alongside the
# balancing authorities, but they are sums of BAs, not BAs.
NON_BA_RESPONDENTS = frozenset(
    {
        "US48",
        "CAL",
        "CAR",
        "CENT",
        "FLA",
        "MIDA",
        "MIDW",
        "NE",
        "NW",
        "NY",
        "SE",
        "SW",
        "TEN",
        "TEX",
    }
)
LEVEL_BA = "ba"


def clean_demand(rows: list[Row]) -> tuple[pd.DataFrame, dict[str, int]]:
    """Returns (demand, dropped) for the BA rows in `rows`.

    `demand` has the columns of grid.hourly_demand, without `ingested_at`.
    Rows with a missing, zero or negative value are dropped and counted in
    `dropped` by region code.
    """
    raw = _ba_rows(rows)
    demand_mw = pd.to_numeric(raw["value"], errors="coerce")
    valid = demand_mw > 0  # False for NaN too
    dropped = raw.loc[~valid, "respondent"].value_counts().to_dict()
    demand = pd.DataFrame(
        {
            "level": LEVEL_BA,
            "region_code": raw.loc[valid, "respondent"],
            # Hourly periods are UTC, labeled by the end of the hour.
            "period_utc": pd.to_datetime(
                raw.loc[valid, "period"], format="%Y-%m-%dT%H", utc=True
            ),
            "demand_mw": demand_mw[valid].astype("float32"),
        }
    ).reset_index(drop=True)
    return demand, dropped


def regions_from_rows(rows: list[Row]) -> pd.DataFrame:
    """Returns one grid.regions row per BA in `rows`."""
    raw = _ba_rows(rows).drop_duplicates("respondent", keep="last")
    return pd.DataFrame(
        {
            "region_code": raw["respondent"],
            "level": LEVEL_BA,
            "name": raw["respondent-name"],
        }
    ).reset_index(drop=True)


def _ba_rows(rows: list[Row]) -> pd.DataFrame:
    raw = pd.DataFrame(
        rows, columns=["period", "respondent", "respondent-name", "value"]
    )
    return raw[~raw["respondent"].isin(NON_BA_RESPONDENTS)]
