import pytest

from app.baseload import MIN_FULL_YEAR_HOURS, RegionYear, index_to_first_full_year

FULL = MIN_FULL_YEAR_HOURS
PARTIAL = MIN_FULL_YEAR_HOURS - 1


def test_first_full_year_is_100_and_partial_years_before_it_have_no_index() -> None:
    rows = [
        RegionYear("PJM", "PJM", 2015, 70.0, PARTIAL),
        RegionYear("PJM", "PJM", 2016, 80.0, FULL),
        RegionYear("PJM", "PJM", 2017, 100.0, FULL),
    ]

    result = index_to_first_full_year(rows)

    assert [r.index for r in result] == [None, 100.0, 125.0]


def test_partial_year_after_the_base_year_is_indexed() -> None:
    rows = [
        RegionYear("PJM", "PJM", 2016, 80.0, FULL),
        RegionYear("PJM", "PJM", 2026, 88.0, PARTIAL),
    ]

    result = index_to_first_full_year(rows)

    assert result[1].index == pytest.approx(110.0)


def test_each_region_uses_its_own_base_year_whatever_the_row_order() -> None:
    rows = [
        RegionYear("NEW", "New BA", 2021, 60.0, FULL),
        RegionYear("PJM", "PJM", 2016, 80.0, FULL),
        RegionYear("NEW", "New BA", 2020, 50.0, FULL),
    ]

    result = index_to_first_full_year(rows)

    assert [(r.code, r.year, r.index) for r in result] == [
        ("NEW", 2020, 100.0),
        ("NEW", 2021, 120.0),
        ("PJM", 2016, 100.0),
    ]


def test_region_without_a_full_year_has_no_index() -> None:
    result = index_to_first_full_year([RegionYear("NEW", "New BA", 2026, 5.0, 10)])

    assert result[0].index is None
