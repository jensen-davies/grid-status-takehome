# grid-status-takehome

## About The Process

This project took me around 10 hours. I haven't used many of these tools in
production, e.g. ClickHouse, FastAPI, or React. This was a good challenge to
see what I can glean about these tools in a short period of time.

Given more time, I'd understand the front end more. Admittedly, there's a lot
TypeScript that I haven't dug into deeply. I'd also perform more EDA to better
understand the EIA-930 data source, and possible data quality issues with it 
(e.g. BAs that stop reporting mid year).

## Description

A map of U.S. balancing authorities showing how their baseload (the floor of
hourly demand) has grown since 2019, as a proxy for data-center load growth.
Built as a takehome exercise.

- [docs/design.md](docs/design.md): scope, architecture and open questions
- [DECISIONS.md](DECISIONS.md): log of major decisions, with alternatives
- [AI_USAGE.md](AI_USAGE.md): how AI tools were used

## What it shows

Over the last 15 years, total US electricity consumption has stayed relatively
constant ([source](https://www.eia.gov/todayinenergy/detail.php?id=65264)). We
gain efficiency through innovation, and growth roughly cancels it out. Late
2000s to 2020, the EIA's numbers have stayed pretty similar.

This map shows where that's starting to change. We define a base load (10th
percentile of hourly demand) to track the always-on load. It's a naive way to
try and account for data centers and industry without normalizing for weather.

A few catches, though: data only goes back to 2019 (EIA API didn't seem to go
back further), and we didn't normalize for weather.

## Run it

Requires Docker and a free
[EIA API key](https://www.eia.gov/opendata/register.php).

```sh
cp .env.example .env                           # 1. set EIA_API_KEY and a ClickHouse password
docker compose up -d --build                   # 2. start ClickHouse, the API and the web app
docker compose run --rm ingest --start 2023-01 # 3. load data, about a minute
```

Open <http://localhost:8080>. Drop `--start 2023-01` in step 3 for the full
backfill from 2019 (a few minutes). The current year is partial.

## Develop

Requires [uv](https://docs.astral.sh/uv/) and Node.js 22.12+. Start only
ClickHouse, then run the rest on your machine:

```sh
uv sync
docker compose up -d clickhouse
uv run --env-file .env ingest --start 2023-01
uv run --env-file .env uvicorn app.main:app    # API on :8000
cd web && npm install && npm run dev           # http://localhost:5173
```

## Tests and lint

```sh
uv run pytest
uv run ruff check .
cd web && npm test
```

## Notes

- **Ingest** loads data month by month and is safe to rerun. Months that
  fail after retries, or return no rows, are listed and the job exits
  nonzero; rerun them with `--start YYYY-MM --end YYYY-MM`.
- **Schema** in `db/schema/` is applied only when the ClickHouse volume is
  new. To reset: `docker compose down -v`.
- **API**: `GET /baseload` returns every BA and year as
  `{code, name, year, baseload_mw, index, hours}`. `baseload_mw` is the p10
  of hourly demand (`BASELOAD_PERCENTILE`); `index` is 100 in the BA's first
  full year. Docs at <http://localhost:8000/docs>.
- **Web**: `/api` is forwarded to the API, by nginx in Docker and by the
  Vite dev server locally.
- Optional settings: `EIA_MIN_REQUEST_GAP_S` (0.2), `CLICKHOUSE_HOST`
  (localhost), `CLICKHOUSE_PORT` (8123).

## Data sources and attribution

- Demand: [U.S. EIA Form 930](https://www.eia.gov/electricity/gridmonitor/),
  via the EIA API v2.
- Boundaries: [Electricity Maps](https://github.com/electricitymaps/electricitymaps-contrib)
  (`geo/world.geojson`), licensed under
  [GNU AGPL-3.0](https://github.com/electricitymaps/electricitymaps-contrib/blob/master/LICENSE.md).

## License

[GNU AGPL-3.0](LICENSE), to match the boundary data it builds on.
