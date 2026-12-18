import threading
from datetime import date

import pandas as pd
import pytest

from ingest.__main__ import ingest_months, month_window, months
from ingest.eia import EiaApiError, Row


def test_months_spans_years_inclusive() -> None:
    assert list(months(date(2015, 11, 1), date(2016, 2, 1))) == [
        date(2015, 11, 1),
        date(2015, 12, 1),
        date(2016, 1, 1),
        date(2016, 2, 1),
    ]


@pytest.mark.parametrize(
    ("month", "window"),
    [
        (date(2024, 2, 1), ("2024-02-01T00", "2024-02-29T23")),
        (date(2023, 12, 1), ("2023-12-01T00", "2023-12-31T23")),
    ],
)
def test_month_window(month: date, window: tuple[str, str]) -> None:
    assert month_window(month) == window


def test_ingest_months_skips_failed_month_and_reports_it() -> None:
    def fetch(month: date) -> list[Row]:
        if month == date(2024, 2, 1):
            raise EiaApiError("503 Server Error")
        period = f"{month:%Y-%m}-01T05"
        return [
            {
                "period": period,
                "respondent": "PJM",
                "respondent-name": "PJM",
                "value": 1,
            }
        ]

    stored: list[pd.DataFrame] = []

    def store(regions: pd.DataFrame, demand: pd.DataFrame) -> None:
        stored.append(demand)

    failed = ingest_months(months(date(2024, 1, 1), date(2024, 3, 1)), fetch, store)

    assert failed == [date(2024, 2, 1)]
    assert [df["period_utc"].iloc[0].month for df in stored] == [1, 3]


def test_ingest_months_raises_unexpected_errors() -> None:
    def fetch(month: date) -> list[Row]:
        raise KeyError("bug")

    with pytest.raises(KeyError):
        ingest_months(
            months(date(2024, 1, 1), date(2024, 1, 1)), fetch, lambda r, d: None
        )


def test_ingest_months_fails_a_month_with_no_rows() -> None:
    stored: list[pd.DataFrame] = []

    def store(regions: pd.DataFrame, demand: pd.DataFrame) -> None:
        stored.append(demand)

    failed = ingest_months(
        months(date(2018, 12, 1), date(2018, 12, 1)), lambda month: [], store
    )

    assert failed == [date(2018, 12, 1)]
    assert stored == []


def test_ingest_months_stores_in_order_when_fetches_finish_out_of_order() -> None:
    february_fetched = threading.Event()

    def fetch(month: date) -> list[Row]:
        if month == date(2024, 1, 1):
            # January's fetch finishes after February's.
            assert february_fetched.wait(timeout=5)
        else:
            february_fetched.set()
        period = f"{month:%Y-%m}-01T05"
        return [
            {
                "period": period,
                "respondent": "PJM",
                "respondent-name": "PJM",
                "value": 1,
            }
        ]

    stored: list[pd.DataFrame] = []

    def store(regions: pd.DataFrame, demand: pd.DataFrame) -> None:
        stored.append(demand)

    failed = ingest_months(
        months(date(2024, 1, 1), date(2024, 2, 1)), fetch, store, workers=2
    )

    assert failed == []
    assert [df["period_utc"].iloc[0].month for df in stored] == [1, 2]
