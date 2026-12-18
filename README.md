# grid-status-takehome

A map of U.S. balancing authorities showing how their baseload (the floor of
hourly demand) has grown since 2019, as a proxy for data-center load growth.
Built as a takehome exercise.

- [docs/design.md](docs/design.md): scope, architecture and open questions
- [DECISIONS.md](DECISIONS.md): log of major decisions, with alternatives
- [AI_USAGE.md](AI_USAGE.md): how AI tools were used

## Run it

Requires [uv](https://docs.astral.sh/uv/), Docker and Node.js 22.12+, plus a
free [EIA API key](https://www.eia.gov/opendata/register.php).

```sh
uv sync                                        # 1. install Python packages
cp .env.example .env                           # 2. set EIA_API_KEY and a ClickHouse password
docker compose up -d                           # 3. start ClickHouse (creates the schema)
uv run --env-file .env ingest --start 2023-01  # 4. load data, about a minute
uv run --env-file .env uvicorn app.main:app    # 5. start the API on :8000
```

In a second terminal:

```sh
cd web
npm install
npm run dev     # 6. open http://localhost:5173
```

Drop `--start 2023-01` in step 4 for the full backfill from 2019 (a few
minutes). The current year is partial.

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
- **Web**: the Vite dev server forwards `/api` to port 8000.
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
