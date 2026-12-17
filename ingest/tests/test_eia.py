import logging
from urllib.parse import parse_qs, urlsplit

import pytest
import requests
import responses

from ingest import eia
from ingest.eia import PAGE_SIZE, EiaApiError, EiaClient

API_KEY = "test-key-123"
ROUTE = "electricity/rto/region-data"
URL = f"{eia.BASE_URL}/{ROUTE}/data/"
PARAMS = {"frequency": "hourly", "data[]": ["value"], "facets[type][]": ["D"]}


def make_client(**kwargs: float) -> EiaClient:
    options = {"min_request_gap_s": 0.0, "backoff_factor_s": 0.0} | kwargs
    return EiaClient(API_KEY, **options)


def page(total: int, n_rows: int) -> dict:
    rows = [{"period": "2024-01-01T00", "value": "1"}] * n_rows
    return {"response": {"total": str(total), "data": rows}}


def query_of(call: responses.Call) -> dict[str, list[str]]:
    return parse_qs(urlsplit(call.request.url).query)


@responses.activate
def test_iter_rows_pages_until_total() -> None:
    responses.get(URL, json=page(12_000, PAGE_SIZE))
    responses.get(URL, json=page(12_000, PAGE_SIZE))
    responses.get(URL, json=page(12_000, 2_000))

    with make_client() as client:
        rows = list(client.iter_rows(ROUTE, PARAMS))

    assert len(rows) == 12_000
    offsets = [query_of(call)["offset"] for call in responses.calls]
    assert offsets == [["0"], ["5000"], ["10000"]]


@responses.activate
def test_iter_rows_sends_params_key_and_page_size() -> None:
    responses.get(URL, json=page(1, 1))

    with make_client() as client:
        list(client.iter_rows(ROUTE, PARAMS))

    query = query_of(responses.calls[0])
    assert query["api_key"] == [API_KEY]
    assert query["length"] == [str(PAGE_SIZE)]
    assert query["frequency"] == ["hourly"]
    assert query["data[]"] == ["value"]


@responses.activate
def test_iter_rows_stops_without_extra_request_when_total_fills_last_page() -> None:
    responses.get(URL, json=page(10_000, PAGE_SIZE))
    responses.get(URL, json=page(10_000, PAGE_SIZE))

    with make_client() as client:
        rows = list(client.iter_rows(ROUTE, PARAMS))

    assert len(rows) == 10_000
    assert len(responses.calls) == 2


@responses.activate
def test_iter_rows_handles_no_rows() -> None:
    responses.get(URL, json=page(0, 0))

    with make_client() as client:
        assert list(client.iter_rows(ROUTE, PARAMS)) == []


@responses.activate
def test_iter_rows_raises_when_rows_fall_short_of_total() -> None:
    responses.get(URL, json=page(7_000, PAGE_SIZE))
    responses.get(URL, json=page(7_000, 0))

    with make_client() as client, pytest.raises(EiaApiError, match="expected 7000"):
        list(client.iter_rows(ROUTE, PARAMS))


@responses.activate
@pytest.mark.parametrize("status", [429, 503])
def test_retries_retryable_status(status: int) -> None:
    responses.get(URL, status=status)
    responses.get(URL, json=page(1, 1))

    with make_client() as client:
        assert len(list(client.iter_rows(ROUTE, PARAMS))) == 1
    assert len(responses.calls) == 2


@responses.activate
def test_raises_after_retries_run_out() -> None:
    responses.get(URL, status=503)

    with make_client(max_retries=2) as client, pytest.raises(EiaApiError, match="503"):
        list(client.iter_rows(ROUTE, PARAMS))
    assert len(responses.calls) == 3


@responses.activate
def test_does_not_retry_client_error_and_redacts_key() -> None:
    responses.get(URL, status=400, json={"error": "bad facet"})

    with make_client() as client, pytest.raises(EiaApiError) as excinfo:
        list(client.iter_rows(ROUTE, PARAMS))

    assert len(responses.calls) == 1
    message = str(excinfo.value)
    assert "400" in message
    assert "bad facet" in message
    assert API_KEY not in message
    assert excinfo.value.__cause__ is None
    assert excinfo.value.__suppress_context__


@responses.activate
def test_connection_error_is_wrapped_and_redacted() -> None:
    responses.get(
        URL, body=requests.ConnectionError(f"refused: {URL}?api_key={API_KEY}")
    )

    with make_client() as client, pytest.raises(EiaApiError) as excinfo:
        list(client.iter_rows(ROUTE, PARAMS))

    assert API_KEY not in str(excinfo.value)


@responses.activate
@pytest.mark.parametrize(
    "body", [{"error": "x"}, {"response": {"data": []}}, {"response": {"total": "1"}}]
)
def test_malformed_body_raises(body: dict) -> None:
    responses.get(URL, json=body)

    with make_client() as client, pytest.raises(EiaApiError):
        list(client.iter_rows(ROUTE, PARAMS))


@responses.activate
def test_waits_min_gap_between_requests(monkeypatch: pytest.MonkeyPatch) -> None:
    now = [100.0]
    sleeps: list[float] = []
    monkeypatch.setattr(eia.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(eia.time, "sleep", sleeps.append)
    responses.get(URL, json=page(2 * PAGE_SIZE, PAGE_SIZE))

    with make_client(min_request_gap_s=1.0) as client:
        for i, _ in enumerate(client.iter_rows(ROUTE, PARAMS)):
            if i == 0:
                now[0] += 0.25  # time passes while the first page is consumed

    assert sleeps == [0.75]


def test_urllib3_log_records_are_redacted(caplog: pytest.LogCaptureFixture) -> None:
    urllib3_logger = logging.getLogger("urllib3.connectionpool")

    with make_client(), caplog.at_level(logging.WARNING):
        urllib3_logger.warning("Retrying after error: /v2/x?api_key=%s", API_KEY)

    assert API_KEY not in caplog.text
    assert "api_key=***" in caplog.text


def test_empty_api_key_is_rejected() -> None:
    with pytest.raises(ValueError):
        EiaClient("")
