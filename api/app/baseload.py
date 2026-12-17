"""Indexes each region's yearly baseload to its first full year."""

from collections.abc import Iterable
from typing import NamedTuple

from pydantic import BaseModel

# A year counts as full with at least 90% of a 365-day year's hours.
MIN_FULL_YEAR_HOURS = 7_884


class RegionYear(NamedTuple):
    """One row of the baseload query."""

    code: str
    name: str
    year: int
    baseload_mw: float
    hours: int


class Baseload(BaseModel):
    code: str
    name: str
    year: int
    baseload_mw: float
    index: float | None  # first full year = 100; None before that year
    hours: int


def index_to_first_full_year(rows: Iterable[RegionYear]) -> list[Baseload]:
    base_mw: dict[str, float] = {}
    result = []
    for row in sorted(rows, key=lambda r: (r.code, r.year)):
        if row.code not in base_mw and row.hours >= MIN_FULL_YEAR_HOURS:
            base_mw[row.code] = row.baseload_mw
        base = base_mw.get(row.code)
        result.append(
            Baseload(
                **row._asdict(),
                index=None if base is None else 100 * row.baseload_mw / base,
            )
        )
    return result
