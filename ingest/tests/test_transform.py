import pandas as pd

from ingest.transform import clean_demand, regions_from_rows


def row(respondent: str, value: object, period: str = "2024-01-01T05") -> dict:
    return {
        "period": period,
        "respondent": respondent,
        "respondent-name": f"{respondent} name",
        "type": "D",
        "value": value,
    }


def test_clean_demand_shapes_rows_for_hourly_demand() -> None:
    demand, dropped = clean_demand([row("PJM", "90000.5"), row("ERCO", 45000)])

    assert list(demand.columns) == ["level", "region_code", "period_utc", "demand_mw"]
    assert demand["level"].tolist() == ["ba", "ba"]
    assert demand["region_code"].tolist() == ["PJM", "ERCO"]
    assert (
        demand["period_utc"].tolist()
        == [pd.Timestamp("2024-01-01 05:00", tz="UTC")] * 2
    )
    assert demand["demand_mw"].dtype == "float32"
    assert demand["demand_mw"].tolist() == [90000.5, 45000.0]
    assert dropped == {}


def test_clean_demand_drops_and_counts_bad_values() -> None:
    rows = [row("PJM", None), row("PJM", 0), row("PJM", "-5"), row("ERCO", "n/a")]
    rows.append(row("PJM", 100))

    demand, dropped = clean_demand(rows)

    assert demand["demand_mw"].tolist() == [100.0]
    assert dropped == {"PJM": 3, "ERCO": 1}


def test_clean_demand_drops_regional_totals() -> None:
    demand, dropped = clean_demand([row("US48", 400000), row("MIDA", 0), row("PJM", 1)])

    assert demand["region_code"].tolist() == ["PJM"]
    assert dropped == {}


def test_clean_demand_handles_no_rows() -> None:
    demand, dropped = clean_demand([])

    assert demand.empty
    assert dropped == {}


def test_regions_from_rows_lists_each_ba_once() -> None:
    rows = [row("PJM", 1), row("PJM", 2), row("ERCO", 3), row("TEX", 4)]

    regions = regions_from_rows(rows)

    assert regions.to_dict("records") == [
        {"region_code": "PJM", "level": "ba", "name": "PJM name"},
        {"region_code": "ERCO", "level": "ba", "name": "ERCO name"},
    ]
