# grid-status-takehome

A map of U.S. balancing authorities showing how their baseload (the floor of
hourly demand) has grown since 2019, as a proxy for data-center load growth.
Built as a takehome exercise.

## Status

The ingest job (EIA API v2 → ClickHouse), the API and the map work.
See the [design doc](docs/design.md) for scope, architecture, decisions and
open questions.

- [DECISIONS.md](DECISIONS.md): log of major decisions, with alternatives
- [AI_USAGE.md](AI_USAGE.md): how AI tools were used
- [CLAUDE.md](CLAUDE.md): working rules for AI tools in this repo

## Development

Requires [uv](https://docs.astral.sh/uv/) and Docker.

```sh
uv sync                    # install Python packages and dev tools
cp .env.example .env       # then set EIA_API_KEY and a ClickHouse password
docker compose up -d       # start ClickHouse on localhost:8123
uv run ruff check .        # lint
uv run pytest              # tests
```

Get a free EIA API key at <https://www.eia.gov/opendata/register.php>.

## Loading data

```sh
uv run --env-file .env ingest                   # full backfill from 2019-01, a few minutes
uv run --env-file .env ingest --start 2023-01   # quick start, about a minute
uv run --env-file .env ingest --start 2019-03 --end 2019-03   # one month
```

The job fetches months from EIA in parallel and stores them in order. A month that still fails after retries is
logged and skipped, as is a month that returns no rows, and the job exits
nonzero listing the failed months, so
they can be rerun alone. Reruns are safe: both tables are ReplacingMergeTree,
so read them with `FINAL`.

Optional settings: `EIA_MIN_REQUEST_GAP_S` (default 0.2), `CLICKHOUSE_HOST`
(default localhost), `CLICKHOUSE_PORT` (default 8123).

## Running the API

```sh
uv run --env-file .env uvicorn app.main:app   # http://localhost:8000/docs
```

`GET /baseload` returns every balancing authority for every year:

```json
[{"code": "PJM", "name": "PJM Interconnection", "year": 2017,
  "baseload_mw": 84000.0, "index": 105.0, "hours": 8760}]
```

`baseload_mw` is the p10 of that year's hourly demand. `index` is 100 in the
BA's first full year (at least 90% of hours reported) and `null` before it.
`hours` is how many hours were reported. Set the percentile with
`BASELOAD_PERCENTILE` (default 0.10).

## Running the map

With the API running, in another terminal:

```sh
cd web
npm install
npm run dev     # http://localhost:5173
npm test        # Vitest
```

The dev server forwards `/api` to the API on port 8000, so the API needs no
CORS setup.

## Data sources and attribution

- Demand: [U.S. EIA Form 930](https://www.eia.gov/electricity/gridmonitor/),
  via the EIA API v2.
- Boundaries: [Electricity Maps](https://github.com/electricitymaps/electricitymaps-contrib)
  (`geo/world.geojson`), licensed under
  [GNU AGPL-3.0](https://github.com/electricitymaps/electricitymaps-contrib/blob/master/LICENSE.md).

## License

[GNU AGPL-3.0](LICENSE), to match the boundary data it builds on.
