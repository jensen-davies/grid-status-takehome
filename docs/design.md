# Design: U.S. baseload growth map

Status: draft for review. No application code yet.

## 1. Goal

A map of U.S. balancing authorities (BAs) from EIA-930 with a yearly time
slider (2015 onward). Each BA is colored by its **baseload indexed to its own
first year (= 100)**. The tooltip shows the raw baseload in MW.

**Why baseload:** it's a proxy for data-center load growth. Data centers run
flat, around the clock, so they raise the floor of demand more than the peaks.
No operator publishes data-center load directly.

**Limitations (stated in the UI and README):**

- No weather normalization. A mild or harsh year moves the floor too.
- BA demand is everything (homes, industry, EVs, data centers), not just data
  centers.
- Boundaries are today's shapes. BA footprints that changed since 2015 are
  not reflected.

## 2. Architecture

```
EIA API v2 ──> ingest job (Python) ──> ClickHouse ──> FastAPI ──> React (Vite) SPA
                                                                    ▲
                             Electricity Maps geometries (static) ──┘
```

All three services run locally with `docker compose` (ClickHouse, API, web).

## 3. Decisions

Each decision has a one-line why and the trade-off we accept.

| Area | Decision | Why | Trade-off |
|---|---|---|---|
| Data | EIA-930 hourly demand, `electricity/rto/region-data`, `type=D` | One public source covering every U.S. BA, hourly, since July 2015 | Raw operator-reported data with spikes and gaps; we clean it ourselves |
| Metric | Baseload = p10 of hourly demand per BA per year, set in config | p10 is the "floor" but less sensitive than p5 to outage or bad-data hours | p10 pulls in more weather-driven hours than p5 |
| Index | First year = 100, raw MW in tooltip | Makes BAs of very different sizes comparable on one color scale | Hides absolute size; small BAs can show big swings |
| Ingest | Our own EIA API v2 client in Python, not the `gridstatus` library or API | Shows the ETL work the role needs: pagination, retries, rate limits, idempotency | More code to write and test than calling a library |
| Ingest libs | `requests` (or `httpx`), pandas, `clickhouse-connect` `insert_df` | pandas fits a ~6M row batch; `insert_df` loads a DataFrame in one call | pandas holds a page set in memory; fine at this size, not for 100x |
| Storage | ClickHouse | Columnar OLAP store built for time series aggregates; in Grid Status's stack | Another service to run vs. Postgres; updates and deletes are awkward |
| Serving | FastAPI JSON API between React and ClickHouse | Keeps credentials server-side, controls which queries run, one place for caching, logging, errors | One more service than querying from the browser |
| Frontend | React + Vite + TypeScript SPA | Matches the role's stack; fast dev server | Map library still open (see §8) |
| Boundaries | Electricity Maps contrib `geo/world.geojson`, U.S. zones | Zones are keyed to EIA codes (`US-MIDA-PJM` → `PJM`), so no ID crosswalk | AGPL-3.0 licensed (see §7); not every EIA-930 BA has a shape |
| Hosting | Local-first with docker compose; Render deploy is a stretch goal | Reviewer can run it with one command; no cloud cost or secrets | No live URL unless we reach the stretch goal |
| Scope | BAs first; schema has a `level` column for subregions | Ship the core map in 1-2 days | Phase 2 work (PJM subregions) may not happen |
| Workflow | All changes via PRs, pulled into a local VS Code clone | Reviewable history, like a real team | Slower than committing to main |

## 4. Ingest job

Source: `GET https://api.eia.gov/v2/electricity/rto/region-data/data/`
with `frequency=hourly`, `data[]=value`, `facets[type][]=D`, sorted by
`period` then `respondent`.

- **Pagination:** `length=5000` (the API max) and `offset`, until a page
  returns fewer rows than `length`. The response's `total` is logged and
  checked against rows received.
- **Retries:** exponential backoff with jitter on timeouts, 429 and 5xx.
  No retry on other 4xx (bad request or bad key fails fast).
- **Rate limiting:** a fixed minimum gap between requests, set in config.
- **Chunking:** one request window per month, so a failure re-fetches one
  month, not the whole backfill.
- **Cleaning:** drop null, zero and negative demand; log counts per BA.
- **Idempotent loads:** re-running the same window gives the same table
  (see §5).
- **Size:** ~66 BAs × ~8,760 h × ~11 years ≈ 5.7M rows for the backfill,
  about 1,150 pages.
- **Time zone:** EIA `hourly` periods are UTC. Years are UTC years. The few
  hours that shift across New Year's in local time don't move a p10.

Config (env vars): `EIA_API_KEY`, `BASELOAD_PERCENTILE=0.10`, start date,
ClickHouse connection, request gap.

## 5. Storage (ClickHouse)

```sql
CREATE TABLE regions
(
    region_code LowCardinality(String),       -- EIA code, e.g. 'PJM'
    level       Enum8('ba' = 1, 'subregion' = 2),
    parent_code Nullable(String),             -- e.g. 'PJM' for 'DOM'
    name        String,
    geo_key     Nullable(String)              -- e.g. 'US-MIDA-PJM'
)
ENGINE = ReplacingMergeTree
ORDER BY (level, region_code);

CREATE TABLE hourly_demand
(
    level       Enum8('ba' = 1, 'subregion' = 2),
    region_code LowCardinality(String),
    period_utc  DateTime('UTC'),
    demand_mw   Float64,
    ingested_at DateTime DEFAULT now()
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
| `GET /health` | ClickHouse reachable |
| `GET /regions` | `[{code, level, name, geo_key}]` |
| `GET /baseload?year=2020&level=ba` | `[{code, year, baseload_mw, index, hours}]` |

`hours` lets the UI grey out BAs with too few valid hours that year.
Responses are cacheable: past years never change.

## 7. Boundaries and licensing

Source: [`electricitymaps/electricitymaps-contrib`](https://github.com/electricitymaps/electricitymaps-contrib),
file `geo/world.geojson`. We extract the `US-*` features and match them to
EIA codes by the suffix of `zoneName`.

**License (checked at commit `c8a0709`, 2026-12-16):** the repo's
[`LICENSE.md`](https://github.com/electricitymaps/electricitymaps-contrib/blob/master/LICENSE.md)
is **GNU AGPL-3.0** (since v1.5.0; older contributions MIT, see
`LICENSE_MIT.txt`). We found no separate ODbL notice for the geometry, so
earlier notes that said ODbL were wrong. What that means for us:

- Keep `LICENSE.md` next to the extracted file in `data/boundaries/`.
- Credit Electricity Maps in the README and on the map.
- Our extracted or simplified shapes are a modified version, so they stay
  AGPL-3.0, and we must share them (and the script that made them) with
  anyone who uses the app over a network.
- Open question (§8): whether the rest of the repo needs to be AGPL too.

**Coverage:** the file has 56 `US-*` zones. EIA-930 has ~66 BAs. The gaps
are mostly generation-only BAs with little or no demand (e.g. `AVRN`,
`DEAA`, `GRID`, `GRIF`, `GWA`, `WWA`, `YAD`, `SEPA`), which don't matter for
a demand map. Small BAs with demand but no shape (possibly `AEC`, `EEI`,
`GLHB`, `NSB`, `OVEC`) are listed in a "not mapped" note. The ingest step
prints the exact diff. `US-AK`, `US-HI` and `US-AK-SEAPA` have shapes but no
EIA-930 data.

## 8. Open questions and risks

1. **2015 is a partial year.** Data starts July 2015, so a 2015 p10 only
   covers summer and fall and makes a bad base year. Options: index to 2016
   (first full year) and show 2015 greyed out, or keep 2015 as the base.
2. **AGPL scope.** License the whole repo AGPL-3.0 (simplest, and the repo
   must be public for any deploy), keep only `data/boundaries/` under AGPL
   (a gray area), or switch to HIFLD Control Areas (public domain, but needs
   an EIA-861 → EIA-930 crosswalk).
3. **BAs that start or stop reporting mid-series.** Their "first year" is
   later than 2015 or their line ends early. Index each BA to its own first
   full year and show "no data" after it stops.
4. **Bad data.** EIA-930 has spikes, zeros and stuck values. p10 ignores high
   spikes, but low outliers pull it down. We drop ≤ 0 values; we may also
   need a minimum valid-hours threshold per year (the `hours` field).
5. **Map library.** MapLibre GL (WebGL, smooth) vs. D3 `geoAlbersUsa` SVG
   (simpler, no tiles, fits ~60 shapes). Not decided.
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
