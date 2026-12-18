"""Loads EIA-930 hourly demand into ClickHouse, one month at a time.

Usage: uv run --env-file .env ingest [--start YYYY-MM] [--end YYYY-MM]
"""

import argparse
import logging
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from functools import partial

import pandas as pd
from clickhouse_connect.driver.exceptions import ClickHouseError

from ingest import load
from ingest.config import ConfigError, Settings
from ingest.eia import EiaApiError, EiaClient, Row
from ingest.transform import clean_demand, regions_from_rows

logger = logging.getLogger("ingest")

ROUTE = "electricity/rto/region-data"
DEMAND_PARAMS = {
    "frequency": "hourly",
    "data[]": ["value"],
    "facets[type][]": ["D"],
    # A stable order keeps offset pagination from skipping or repeating rows.
    "sort[0][column]": "period",
    "sort[0][direction]": "asc",
    "sort[1][column]": "respondent",
    "sort[1][direction]": "asc",
}
# The API's hourly region-data starts at 2019-01-01T00, per its metadata.
FIRST_MONTH = date(2019, 1, 1)
# Months are independent, so a few can download at once. The client's request
# gap still caps the total rate.
FETCH_WORKERS = 4

type Fetch = Callable[[date], list[Row]]
type Store = Callable[[pd.DataFrame, pd.DataFrame], None]


def main(argv: Sequence[str] | None = None) -> int:
    args = _parse_args(argv)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s"
    )
    try:
        settings = Settings.from_env()
    except ConfigError as exc:
        logger.error("%s", exc)
        return 1

    db = load.connect(settings)
    try:
        with EiaClient(
            settings.eia_api_key, min_request_gap_s=settings.eia_min_request_gap_s
        ) as eia:
            failed = ingest_months(
                months(args.start, args.end),
                fetch=partial(fetch_month, eia),
                store=partial(load.insert_month, db),
            )
    finally:
        db.close()

    if failed:
        logger.error("failed_months=%s", ",".join(f"{m:%Y-%m}" for m in failed))
        return 1
    return 0


def ingest_months(
    months: Iterator[date], fetch: Fetch, store: Store, workers: int = FETCH_WORKERS
) -> list[date]:
    """Loads each month and returns the months that failed.

    Months are fetched on `workers` threads, then cleaned and stored one at a
    time, in order, on this thread. A month that fails, or returns no rows, is
    logged and skipped, so one bad month doesn't stop a long backfill. Loads
    are idempotent, so a failed month can be rerun alone.
    """
    failed = []
    pool = ThreadPoolExecutor(max_workers=workers)
    try:
        fetches = [(month, pool.submit(fetch, month)) for month in months]
        for month, fetched in fetches:
            try:
                rows = fetched.result()
                if not rows:
                    logger.error(
                        "month=%s status=failed reason=no_rows", f"{month:%Y-%m}"
                    )
                    failed.append(month)
                    continue
                demand, dropped = clean_demand(rows)
                store(regions_from_rows(rows), demand)
            except (EiaApiError, ClickHouseError):
                logger.exception("month=%s status=failed", f"{month:%Y-%m}")
                failed.append(month)
                continue
            for region, count in sorted(dropped.items()):
                logger.info(
                    "month=%s region=%s dropped=%s", f"{month:%Y-%m}", region, count
                )
            logger.info("month=%s rows=%s status=loaded", f"{month:%Y-%m}", len(demand))
    finally:
        # If an unexpected error ends the loop early, drop the queued fetches.
        pool.shutdown(cancel_futures=True)
    return failed


def fetch_month(eia: EiaClient, month: date) -> list[Row]:
    start, end = month_window(month)
    params = DEMAND_PARAMS | {"start": start, "end": end}
    return list(eia.iter_rows(ROUTE, params))


def month_window(month: date) -> tuple[str, str]:
    """Returns the EIA `start` and `end` for every hour labeled in `month`.

    Both bounds are inclusive. Hours are labeled by their end, so the window
    runs from the first day at T00 to the last day at T23.
    """
    last_day = _next_month(month) - timedelta(days=1)
    return f"{month:%Y-%m-%d}T00", f"{last_day:%Y-%m-%d}T23"


def months(start: date, end: date) -> Iterator[date]:
    """Yields the first day of each month from `start` to `end`, inclusive."""
    month = start.replace(day=1)
    while month <= end:
        yield month
        month = _next_month(month)


def _next_month(month: date) -> date:
    return date(month.year + month.month // 12, month.month % 12 + 1, 1)


def _parse_month(value: str) -> date:
    try:
        return datetime.strptime(value, "%Y-%m").date()
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected YYYY-MM, got {value!r}") from None


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="ingest", description=__doc__)
    parser.add_argument(
        "--start",
        type=_parse_month,
        default=FIRST_MONTH,
        help="first month to load, YYYY-MM (default: 2019-01)",
    )
    parser.add_argument(
        "--end",
        type=_parse_month,
        default=datetime.now(UTC).date().replace(day=1),
        help="last month to load, YYYY-MM (default: this month)",
    )
    args = parser.parse_args(argv)
    if args.start > args.end:
        parser.error("--start is after --end")
    return args


if __name__ == "__main__":
    raise SystemExit(main())
