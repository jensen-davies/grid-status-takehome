# Design: U.S. baseload growth map

Status: draft for review. No application code yet.

## 1. Goal

A map of U.S. balancing authorities (BAs) from EIA-930 with a yearly time
slider (2019 onward). Each BA is colored by its **baseload indexed to its own
first full year (= 100)**, which is 2019 for most BAs. The tooltip shows the
raw baseload in MW.

**Why baseload:** it's a proxy for data-center load growth. Data centers run
flat, around the clock, so they raise the floor of demand more than the peaks.
No operator publishes data-center load directly.

**Limitations (stated in the UI and README):**

- No weather normalization. A mild or harsh year moves the floor too.
- BA demand is everything (homes, industry, EVs, data centers), not just data
  centers.
- Boundaries are today's shapes. BA footprints that changed since 2019 are
  not reflected.

## 2. Architecture

```
EIA API v2 ──> ingest job (Python) ──> ClickHouse ──> FastAPI ──> React (Vite) SPA
                                                                    ▲
                             Electricity Maps geometries (static) ──┘
```

Docker Compose runs ClickHouse, the API and the web app (static build on
nginx). The ingest job is a one-off compose service.

## 3. Decisions

Each decision has a one-line why and the trade-off we accept.

| Area | Decision | Why | Trade-off |
|---|---|---|---|
| Data | EIA-930 hourly demand, `electricity/rto/region-data`, `type=D` | One public source covering every U.S. BA, hourly; the API serves 2019 onward | Raw operator-reported data with spikes and gaps; we clean it ourselves |
| Metric | Baseload = p10 of hourly demand per BA per year, set in config | p10 is the "floor" but less sensitive than p5 to outage or bad-data hours | p10 pulls in more weather-driven hours than p5 |
| Index | First full year = 100 (2019 for most BAs), raw MW in tooltip | Makes BAs of very different sizes comparable on one color scale; a full year avoids a half-year base | Hides absolute size; a partial year is shown greyed out, not indexed |
| Ingest | Our own EIA API v2 client in Python, not the `gridstatus` library or API | Shows the ETL work the role needs: pagination, retries, rate limits, idempotency | More code to write and test than calling a library |
| Ingest libs | `requests` (or `httpx`), pandas, `clickhouse-connect` `insert_df` | pandas fits a ~6M row batch; `insert_df` loads a DataFrame in one call | pandas holds a page set in memory; fine at this size, not for 100x |
| Storage | ClickHouse | Columnar OLAP store built for time series aggregates; in Grid Status's stack | Another service to run vs. Postgres; updates and deletes are awkward |
| Serving | FastAPI JSON API between React and ClickHouse | Keeps credentials server-side, controls which queries run, one place for caching, logging, errors | One more service than querying from the browser |
| Frontend | React + Vite + TypeScript SPA | Matches the role's stack; fast dev server | Map library still open (see §8) |
| Boundaries | Electricity Maps contrib `geo/world.geojson`, U.S. zones | Zones are keyed to EIA codes (`US-MIDA-PJM` → `PJM`), so no ID crosswalk | AGPL-3.0, so our repo is AGPL too (see §7); not every EIA-930 BA has a shape |
| Hosting | Local-first with docker compose; Render deploy is a stretch goal | Reviewer runs it with Docker and an EIA API key; no cloud cost | No live URL unless we reach the stretch goal |
| Scope | BAs first; schema has a `level` column for subregions | Ship the core map in 1-2 days | Phase 2 work (PJM subregions) may not happen |
| Workflow | All changes via PRs, pulled into a local VS Code clone | Reviewable history, like a real team | Slower than committing to main |

## 4. Ingest job

Source: `GET https://api.eia.gov/v2/electricity/rto/region-data/data/`
with `frequency=hourly`, `data[]=value`, `facets[type][]=D`, sorted by
`period` then `respondent`.

- **Pagination:** `length=5000` (the API max) and `offset`, until `offset`
  reaches the response's `total` (or a page comes back empty). Rows received
  must equal `total`, or the request window fails.
- **Retries:** urllib3 `Retry` on the requests session: exponential backoff
  with jitter on timeouts, 429 and 5xx, honoring `Retry-After`. No retry on
  other 4xx (bad request or bad key fails fast).
- **Rate limiting:** a fixed minimum gap between requests (1 s by default),
  set in config.
- **API key:** EIA only accepts it as a URL parameter, so it is redacted from
  errors and urllib3's retry logs.
- **Chunking:** one request window per month, so a failure re-fetches one
  month, not the whole backfill.
- **Cleaning:** drop null, zero and negative demand; log counts per BA.
- **Idempotent loads:** re-running the same window gives the same table
  (see §5).
- **Size:** ~51,000 rows a month × 96 months (2019-2026) ≈ 4.9M rows for
  the backfill, about 1,000 pages.
- **Time zone:** EIA `hourly` periods are UTC. Years are UTC years. The few
  hours that shift across New Year's in local time don't move a p10.

Config (env vars): `EIA_API_KEY`, `BASELOAD_PERCENTILE=0.10`, start date,
ClickHouse connection, request gap.

## 5. Storage (ClickHouse)

```sql
CREATE DATABASE IF NOT EXISTS grid;

CREATE TABLE grid.regions
(
    region_code LowCardinality(String),        -- EIA code, e.g. 'PJM'
    level       Enum8('ba' = 1, 'subregion' = 2),
    parent_code Nullable(String),              -- e.g. 'PJM' for 'DOM'
    name        String
)
ENGINE = ReplacingMergeTree
ORDER BY (level, region_code);

CREATE TABLE grid.hourly_demand
(
    level       Enum8('ba' = 1, 'subregion' = 2),
    region_code LowCardinality(String),
    period_utc  DateTime('UTC'),               -- EIA period, the end of the hour
    demand_mw   Float32,
    ingested_at DateTime('UTC') DEFAULT now()
)
ENGINE = ReplacingMergeTree(ingested_at)
PARTITION BY toYear(period_utc)
ORDER BY (level, region_code, period_utc);
```

- **Idempotency:** `ReplacingMergeTree` keeps the latest row per sort key
  (`level, region_code, period_utc`). Re-loading a month inserts duplicates
  that collapse on merge; queries use `FINAL` so they're correct before the
  merge. Trade-off: `FINAL` costs some query speed; fine at 6M rows.
- **Baseload query:** `quantileExact(0.10)(demand_mw)` grouped by region and
  year. Exact, not the default approximate `quantile`, so the number is
  defensible; ~8,760 rows per group makes exact cheap.
- **No precomputed table yet.** The aggregate is fast at this size. A
  materialized view is the next step if it isn't.

## 6. API (FastAPI)

| Endpoint | Returns |
|---|---|
| `GET /baseload` | `[{code, name, year, baseload_mw, index, hours}]`, every BA and year |

One response (~700 rows) holds the whole dataset, so the slider filters in
the browser. A year is full with at least 90% of its hours; `index` is
`null` before a BA's first full year.

`hours` lets the UI grey out BAs with too few valid hours that year.
Responses are cacheable: past years never change.

## 7. Boundaries and licensing

Source: [`electricitymaps/electricitymaps-contrib`](https://github.com/electricitymaps/electricitymaps-contrib),
file `geo/world.geojson`. `data/boundaries/extract.py` keeps the lower-48
`US-*` features, names each by the EIA code at the end of its `zoneName`, and
writes `data/boundaries/us-bas.geojson`. The frontend loads that file and
joins it to `/baseload` on `code`, so geometry never goes through ClickHouse.

**License (checked at commit `c8a0709`, 2026-12-16):** the repo's
[`LICENSE.md`](https://github.com/electricitymaps/electricitymaps-contrib/blob/master/LICENSE.md)
is **GNU AGPL-3.0** (since v1.5.0; older contributions MIT, see
`LICENSE_MIT.txt`). We found no separate ODbL notice for the geometry, so
earlier notes that said ODbL were wrong. What that means for us:

- `data/boundaries/README.md` names the source, the pinned commit and the
  license. Upstream's `LICENSE.md` is the same AGPL-3.0 text as our root
  `LICENSE`, so we don't keep a second copy.
- Credit Electricity Maps in the README and on the map.
- Our extracted or simplified shapes are a modified version, so they stay
  AGPL-3.0, and we must share them (and the script that made them) with
  anyone who uses the app over a network.
- Decided: the whole repo is licensed AGPL-3.0 (`LICENSE` at the root), so
  there's no question about where the AGPL boundary sits. The repo must be
  public for any deploy.

**Coverage:** the file has 56 `US-*` zones. EIA-930 has ~66 BAs. The gaps
are mostly generation-only BAs with little or no demand (e.g. `AVRN`,
`DEAA`, `GRID`, `GRIF`, `GWA`, `WWA`, `YAD`, `SEPA`), which don't matter for
a demand map. Small BAs with demand but no shape (possibly `AEC`, `EEI`,
`GLHB`, `NSB`, `OVEC`) are listed in a "not mapped" note on the map.
`US-AK`, `US-HI` and `US-AK-SEAPA` have shapes but no EIA-930 data and would
stretch the map, so the extract drops them (53 shapes remain).

## 8. Open questions and risks

1. ~~**Partial first year.**~~ Decided: index to each BA's first full
   year and show partial years greyed out. The API starts at 2019-01, so the
   base year is 2019 for most BAs. See DECISIONS.md.
2. ~~**AGPL scope.**~~ Decided: license the whole repo AGPL-3.0. See
   DECISIONS.md.
3. **BAs that start or stop reporting mid-series.** Their "first year" is
   later than 2019 or their line ends early. Index each BA to its own first
   full year and show "no data" after it stops.
4. **Bad data.** EIA-930 has spikes, zeros and stuck values. p10 ignores high
   spikes, but low outliers pull it down. We drop ≤ 0 values; we may also
   need a minimum valid-hours threshold per year (the `hours` field).
5. **Map library.** See §11. Not decided.
6. **EIA rate limits** aren't published as a number. We start conservative
   and make the request gap configurable.

## 9. Phase 2 (if time allows)

PJM subregions such as Dominion (`DOM`), from
`electricity/rto/region-sub-ba-data`. `DOM` is a PJM subregion, not a BA.
Load into the same `hourly_demand` table with `level = 'subregion'`.
Subregion shapes need another source (not in Electricity Maps).

## 10. Testing and observability

- Unit tests (pytest) for the EIA client using recorded responses:
  pagination end, retry on 429/5xx, no retry on 400.
- Unit test for baseload and index math on a small fixture.
- Structured logs from ingest (rows per page, dropped rows per BA, retries).
- Sentry is a stretch goal.

## 11. Tooling

**Decided** (see DECISIONS.md):

| Area | Choice | Why | Trade-off / alternative |
|---|---|---|---|
| Python packaging | uv | Fast, lockfile, in their stack; already familiar | pip + requirements.txt has no lock by default |
| Python lint/format | Ruff | One fast tool for both; in their stack | Flake8 + Black + isort: three tools for the same job |
| Python tests | pytest | Standard; fixtures make recorded EIA responses easy | `unittest` is built in but more boilerplate |
| CI | GitHub Actions: Ruff, pytest, oxlint, Vitest, build on each PR and push to `main` | Every PR is checked, not just reviewed; in their stack | Actions pinned by version tag, not commit SHA |

**Proposed, not decided.** Once decided, each moves to the table above and
DECISIONS.md.

| Area | Proposal | Why | Trade-off / alternative |
|---|---|---|---|
| Python type checking | Pyright | Fast, strict, in their stack | MyPy (slower, also in their stack); Bandit/SQLFluff skipped for scope |
| HTTP client | `requests` | Same as their scrapers; simple | `httpx` adds async, which a sequential paginated job doesn't need |
| Map | ECharts `map` series with our GeoJSON | In their stack; no token; handles ~60 shapes, tooltips, color scale | Mapbox GL (in their stack, basemap, but needs a token); MapLibre GL (Mapbox-compatible, no token, more setup) |
| UI kit | Mantine (slider, layout) | In their stack; ready-made slider | Plain CSS is less to learn but more to build |
| Data fetching | TanStack Query | In their stack; caching per year for free | `fetch` + `useEffect` is fewer deps but handles caching and errors by hand |
| TS quality | ESLint, Prettier, `tsc`, Vitest | Standard Vite setup, in their stack | React Testing Library only if a component has real logic |
| Skipped for scope | React Router, Clerk, Redis, dbt, Alembic, Sentry, PostHog | One page, no auth, one ClickHouse aggregate | Natural next steps if the project grows |
