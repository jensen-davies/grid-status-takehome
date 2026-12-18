"""Client for the EIA API v2.

API docs: https://www.eia.gov/opendata/documentation.php
"""

import logging
import threading
import time
from collections.abc import Iterator, Mapping, Sequence
from types import TracebackType
from typing import Any, Self

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)

BASE_URL = "https://api.eia.gov/v2"
PAGE_SIZE = 5000  # the API's maximum rows per JSON request
RETRY_STATUSES = (429, 500, 502, 503, 504)
REDACTED = "***"

type Params = Mapping[str, str | int | Sequence[str]]
type Row = dict[str, Any]


class EiaApiError(Exception):
    """A request failed after retries, failed with a non-retryable status,
    or returned a body we can't read."""


class _RedactFilter(logging.Filter):
    """Removes a secret from log records.

    EIA only accepts the API key as a URL query parameter, and urllib3 logs
    the full URL when it retries a broken connection.
    """

    def __init__(self, secret: str) -> None:
        super().__init__()
        self._secret = secret

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        if self._secret in message:
            record.msg = message.replace(self._secret, REDACTED)
            record.args = None
        return True


class EiaClient:
    """Fetches rows from an EIA API v2 data route.

    Retries timeouts, connection errors, 429 and 5xx with exponential backoff
    and jitter. Spaces requests at least `min_request_gap_s` apart, across
    all threads that share the client.
    """

    def __init__(
        self,
        api_key: str,
        *,
        min_request_gap_s: float = 0.2,
        timeout_s: float = 60.0,
        max_retries: int = 5,
        backoff_factor_s: float = 1.0,
        base_url: str = BASE_URL,
    ) -> None:
        if not api_key:
            raise ValueError("api_key is empty")
        self._api_key = api_key
        self._min_request_gap_s = min_request_gap_s
        self._timeout_s = timeout_s
        self._base_url = base_url.rstrip("/")
        self._last_request_at: float | None = None
        self._gap_lock = threading.Lock()

        retry = Retry(
            total=max_retries,
            status_forcelist=RETRY_STATUSES,
            allowed_methods={"GET"},
            backoff_factor=backoff_factor_s,
            backoff_jitter=backoff_factor_s,
            backoff_max=60,
            retry_after_max=120,
            raise_on_status=False,
        )
        self._session = requests.Session()
        self._session.mount("https://", HTTPAdapter(max_retries=retry))

        self._log_filter = _RedactFilter(api_key)
        logging.getLogger("urllib3.connectionpool").addFilter(self._log_filter)

    def iter_rows(self, route: str, params: Params) -> Iterator[Row]:
        """Yields every row of `route` matching `params`, one page at a time.

        `route` is the path under /v2, e.g. "electricity/rto/region-data".
        Raises EiaApiError if the rows received don't match the API's total.
        """
        offset = 0
        while True:
            total, rows = self._get_page(route, params, offset)
            logger.info(
                "Fetched %s rows from %s at offset %s of %s",
                len(rows),
                route,
                offset,
                total,
            )
            yield from rows
            offset += len(rows)
            if offset >= total or not rows:
                break
        if offset != total:
            raise EiaApiError(f"{route}: expected {total} rows, received {offset}")

    def close(self) -> None:
        self._session.close()
        logging.getLogger("urllib3.connectionpool").removeFilter(self._log_filter)

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()

    def _get_page(
        self, route: str, params: Params, offset: int
    ) -> tuple[int, list[Row]]:
        self._wait_for_gap()
        url = f"{self._base_url}/{route.strip('/')}/data/"
        query = {
            **params,
            "api_key": self._api_key,
            "offset": offset,
            "length": PAGE_SIZE,
        }
        try:
            response = self._session.get(url, params=query, timeout=self._timeout_s)
            response.raise_for_status()
            body = response.json()
        except requests.HTTPError as exc:
            detail = exc.response.text[:500]
            # `from None` keeps the original exception, which holds the key, out
            # of the traceback.
            raise EiaApiError(self._redact(f"{exc}: {detail}")) from None
        except requests.RequestException as exc:
            raise EiaApiError(self._redact(str(exc))) from None
        return _parse_page(body, route)

    def _wait_for_gap(self) -> None:
        # Holding the lock while sleeping makes other threads queue behind it,
        # so requests start at least the gap apart.
        with self._gap_lock:
            if self._last_request_at is not None:
                elapsed = time.monotonic() - self._last_request_at
                if elapsed < self._min_request_gap_s:
                    time.sleep(self._min_request_gap_s - elapsed)
            self._last_request_at = time.monotonic()

    def _redact(self, text: str) -> str:
        return text.replace(self._api_key, REDACTED)


def _parse_page(body: Any, route: str) -> tuple[int, list[Row]]:
    """Returns (total, rows) from a response body."""
    response = body.get("response") if isinstance(body, dict) else None
    if not isinstance(response, dict):
        raise EiaApiError(f"{route}: response body has no 'response' object")
    for warning in response.get("warnings", []):
        logger.warning("EIA warning for %s: %s", route, warning)
    try:
        # The API returns total as a string.
        total = int(response["total"])
        rows = response["data"]
    except (KeyError, TypeError, ValueError) as exc:
        raise EiaApiError(f"{route}: malformed response: {exc!r}") from None
    if not isinstance(rows, list):
        raise EiaApiError(f"{route}: 'data' is not a list")
    return total, rows
