# Decisions

A log of the major decisions I made on this project: what I chose, why, and
what I considered instead. Newest at the bottom. The design doc
([docs/design.md](docs/design.md)) has the full picture.

Format: date, decision, why, alternatives.

---

### 2026-12-16 · Map baseload growth per balancing authority

- **Decision:** Build a U.S. map of EIA-930 balancing authorities (BAs) with
  a yearly slider, colored by baseload growth.
- **Why:** Data-center load is a big grid story, but no operator publishes it
  directly. Growth in a BA's demand floor is a reasonable public proxy.
- **Alternatives:** Peak demand (driven by weather, not flat loads);
  a single-ISO deep dive (smaller, but less interesting).

### 2026-12-16 · Baseload = p10 of hourly demand, as a config value

- **Why:** p10 captures the floor while being less sensitive than p5 to
  outage or bad-data hours.
- **Alternatives:** p5 (more sensitive to bad hours); minimum (one bad hour
  sets it); p10 pulls in more weather-driven hours, which I accept.

### 2026-12-16 · Index each BA to its first full year = 100, raw MW in the tooltip

- **Why:** BAs range from tiny to PJM-sized. An index puts them on one color
  scale; the tooltip keeps the real number.
- **Alternatives:** Raw MW (big BAs dominate the color scale); percent change
  year over year (noisy).
- **Base year:** 2016, the first full year. Data starts July 2015, so a 2015
  p10 only covers summer and fall. 2015 is shown greyed out as partial. BAs
  that start reporting later use their own first full year.

### 2026-12-16 · State the limitations instead of modeling them

- **Decision:** No weather normalization. BA demand includes all load, not
  just data centers. Both are stated in the UI and README.
- **Why:** Keeps scope to 1-2 days. Weather normalization is its own project.

### 2026-12-16 · Write my own EIA API v2 client

- **Why:** Pagination, retries, rate limiting and idempotent loads are the
  core of the job I'm applying for. I want to show them.
- **Alternatives:** The `gridstatus` library or Grid Status API (less code,
  but hides the ETL work).

### 2026-12-16 · pandas for the ingest job

- **Why:** Familiar, fits ~6M rows, and `clickhouse-connect` loads a
  DataFrame directly with `insert_df`.
- **Alternatives:** Polars (faster, also in their stack; not needed at this
  size).

### 2026-12-16 · ClickHouse for storage

- **Why:** Columnar OLAP store built for time series aggregates like
  percentiles over millions of rows. It's in Grid Status's stack.
- **Alternatives:** Postgres (simpler to run, fine at this size, but not built
  for this query shape).

### 2026-12-16 · FastAPI between the frontend and ClickHouse

- **Why:** Keeps credentials server-side, controls which queries run, and is
  one place for caching, logging and errors.
- **Alternatives:** Query ClickHouse from the browser (exposes credentials
  and the database); static JSON files (no API to show).

### 2026-12-16 · React + Vite SPA

- **Why:** Matches Grid Status's frontend stack.

### 2026-12-16 · Electricity Maps geometries for BA boundaries

- **Why:** Zones are keyed to EIA codes, so no ID crosswalk.
- **Alternatives:** EIA Atlas BA layer (token-locked); HIFLD Control Areas
  (public domain, but keyed to EIA-861 IDs, so a crosswalk is needed).
- **Note:** the license turned out to be AGPL-3.0, not ODbL.

### 2026-12-16 · License the whole repo AGPL-3.0

- **Why:** The boundary shapes are AGPL-3.0. Licensing everything the same
  way is the simplest way to comply and avoids arguing whether a data file is
  a separate work. The repo will be shared anyway.
- **Alternatives:** AGPL only for `data/boundaries/` with a permissive code
  license (legal gray area); HIFLD Control Areas (public domain, but needs an
  EIA-861 → EIA-930 crosswalk).
- **Trade-off:** Anyone who reuses this code in a network service must share
  their source.

### 2026-12-16 · BAs first, schema ready for subregions

- **Why:** Ship the core map first. A `level` column lets PJM subregions
  (e.g. Dominion) be added later without a schema change.

### 2026-12-16 · Local-first with docker compose

- **Why:** A reviewer can run it with one command, with no cloud cost or
  secrets beyond an EIA API key.
- **Alternatives:** Deploy on Render (stretch goal).

### 2026-12-16 · All changes go through PRs

- **Why:** Reviewable history, like working on a real team. I review each PR
  and pull it into my local clone.

### 2026-12-16 · uv, Ruff and pytest for Python tooling

- **Decision:** uv for packages and the lockfile, Ruff for linting and
  formatting, pytest for tests.
- **Why:** All three are in Grid Status's stack, they're fast, and I already
  know uv. Ruff replaces several tools with one.
- **Alternatives:** pip + requirements.txt (no lockfile by default);
  Flake8 + Black + isort (three tools for what Ruff does); `unittest`
  (built in, more boilerplate).
- **Still open:** type checker (Pyright vs. MyPy), map library, frontend
  libraries, CI.

### 2026-12-16 · One uv workspace for the Python services

- **Decision:** `ingest/` and `api/` are separate packages in one uv
  workspace, with one `uv.lock` and one Ruff config at the root.
- **Why:** One lockfile and one `uv sync`, while each service keeps its own
  dependencies (the API doesn't install pandas).
- **Alternatives:** Two independent uv projects (simpler standalone Docker
  builds, but two lockfiles to keep in sync); one package for both (the API
  would carry the ingest dependencies).

### 2026-12-16 · Flat package layout

- **Decision:** Packages sit directly in their project folder
  (`ingest/ingest/`, `api/app/`), not under `src/`.
- **Why:** Simpler paths, and it's the layout the `gridstatus` library uses.
- **Alternatives:** `src/` layout (uv's default; guarantees tests import the
  installed package, not the working folder).

### 2026-12-16 · ClickHouse schema as plain SQL, applied on first start

- **Decision:** DDL lives in `db/schema/*.sql`, mounted into the ClickHouse
  container's `/docker-entrypoint-initdb.d`.
- **Why:** Plain SQL is easy to review and needs no extra tool.
- **Alternatives:** The ingest job runs `CREATE TABLE IF NOT EXISTS` on start
  (mixes DDL into the job); a migration tool (one more dependency).
- **Trade-off:** Scripts only run on an empty volume, so a schema change means
  resetting the volume. Fine for a local, rebuildable dataset.

### 2026-12-16 · Store demand as Float32

- **Why:** Half the size of Float64 and fast to aggregate. At the largest
  BA (~165,000 MW) it is accurate to about 0.02 MW, so values can still be
  shown to one decimal. Rounding happens at display time only.
- **Alternatives:** Int32 (drops any fractional MW the source reports);
  Decimal32(1) (exact, but slower to aggregate and rounds on insert);
  Float64 (more precision than the data has).

### 2026-12-16 · Hardcode the `grid` database in the schema

- **Decision:** `db/schema/01_tables.sql` creates `grid` and names its tables
  `grid.<table>`. Compose no longer sets `CLICKHOUSE_DB`.
- **Why:** The image runs `.sql` init files without selecting a database, so
  unqualified tables would land in `default`. The database name is part of
  the schema, not deploy config.
- **Alternatives:** An init shell script that runs each file with
  `--database $CLICKHOUSE_DB` (configurable, but one more script).

### 2026-12-16 · Retries with urllib3's `Retry`

- **Decision:** Mount urllib3's `Retry` on the requests session: 5 retries,
  exponential backoff with jitter, on timeouts, connection errors, 429 and
  5xx, honoring `Retry-After` (capped at 2 minutes). Other 4xx fail at once.
- **Why:** It's the standard, well-tested tool that requests already ships
  with. Jitter keeps retries from arriving in lockstep.
- **Alternatives:** A hand-written retry loop (easier to log each attempt,
  but more code to own); `tenacity` (one more dependency).

### 2026-12-16 · Stop paginating at the API's `total`

- **Decision:** Page with `offset` until it reaches the response's `total`,
  stop early on an empty page, and fail if rows received ≠ `total`.
- **Why:** Stopping on a short page costs an extra empty request whenever the
  total is a multiple of 5,000. The count check catches missing rows.
- **Alternatives:** Stop when a page has fewer than 5,000 rows (the design
  doc's first plan).

### 2026-12-16 · 1 s minimum gap between EIA requests

- **Why:** EIA asks clients to throttle but publishes no limit
  ([docs](https://www.eia.gov/opendata/documentation.php)). 1 s keeps the
  ~1,150-page backfill near 20 minutes. It's a setting, so it can change.

### 2026-12-16 · Mock HTTP in tests with `responses`

- **Why:** Tests never hit the real API, and `responses` works with urllib3
  retries, so the retry policy itself is tested.
- **Alternatives:** `requests-mock` (similar); a hand-made fake session (no
  dependency, more test code, and it would skip the real retry path).

### 2026-12-17 · Ingest job shape

- **Decision:** A CLI (`uv run --env-file .env ingest`) loads one month per
  EIA request window, from `--start` (default 2015-07) to `--end` (default
  this month). Settings come from env vars into a frozen dataclass that fails
  fast on anything missing.
- **Why:** Monthly windows limit what a failure costs. uv loads `.env`, so
  the code only reads env vars, the same way it will under Docker.
- **Alternatives:** python-dotenv (shorter command, one more dependency);
  pydantic-settings (richer validation, one more dependency); resuming from
  the latest stored hour (more logic, and EIA revises recent hours anyway).

### 2026-12-17 · Skip a failed month and report it

- **Decision:** If a month still fails after the client's retries, log it,
  continue with the other months, and exit nonzero listing the failed months.
  Only API and ClickHouse errors are caught; anything else is a bug and stops
  the run.
- **Why:** The backfill takes ~20 minutes. One bad month shouldn't throw that
  away, and idempotent loads make rerunning a single month safe.
- **Alternatives:** Stop on the first failure (simpler, loses the run).

### 2026-12-17 · Drop EIA regional totals

- **Decision:** Drop the 14 non-BA respondents (US48 and 13 regions such as
  CAL, MIDA, TEX) with an explicit list in the code.
- **Why:** They are sums of BAs, not BAs. The list matches the region types in
  EIA's Grid Monitor files, as used by the
  [gridstatus library](https://github.com/gridstatus/gridstatus/blob/main/gridstatus/eia_data/grid_monitor_files.json).
- **Alternatives:** Keep only BAs that have a map shape (couples ingest to the
  map).

### 2026-12-17 · Fill `grid.regions` from the demand rows

- **Why:** Every row carries `respondent` and `respondent-name`, so the BA
  list and names come free with the data, with no seed file to maintain.
- **Alternatives:** A hand-written seed SQL file.

### 2026-12-17 · One API endpoint with every BA and year

- **Decision:** `GET /baseload` returns all BAs for all years, with the BA
  name, in one response. No `?year=` filter and no `/regions` or `/health`.
- **Why:** It's about 700 rows, so the map's slider filters in the browser
  with no request per move. Fewer endpoints to build and test.
- **Alternatives:** `/baseload?year=` plus `/regions` (the design doc's first
  plan; smaller responses, more requests and code).

### 2026-12-17 · SQL computes p10, Python computes the index

- **Decision:** One `GROUP BY` query returns p10 and hours per BA per year.
  A pure Python function sets each BA's first full year to 100.
- **Why:** Plain SQL is easy to read, and the index logic is unit tested
  without a database.
- **Alternatives:** Window functions in SQL (one step, but harder to read and
  only testable against ClickHouse).

### 2026-12-17 · A full year has at least 90% of its hours

- **Why:** The base year needs a whole year of seasons. 90% (7,884 hours)
  tolerates reporting gaps. Years before the base year get no index.

### 2026-12-17 · `quantileExact` for p10

- **Why:** ClickHouse's `quantile` is approximate (it samples), so results
  could vary between runs. Exact is cheap at ~8,760 rows per group.

### 2026-12-17 · Boundaries as a static GeoJSON keyed by EIA code

- **Decision:** A script extracts the lower-48 Electricity Maps zones into
  `data/boundaries/us-bas.geojson`, with one property, `code`. The frontend
  joins it to `/baseload` on `code`. `geo_key` is dropped from
  `grid.regions`.
- **Why:** The zone names already end in the EIA code, so no mapping needs
  storing. Ingest never wrote `geo_key`, and a second writer to the
  ReplacingMergeTree table could overwrite ingest's rows. A pinned source
  commit and a script make the modified file reproducible, as the AGPL asks.
- **Alternatives:** Fill `geo_key` during ingest, or a separate mapping table
  (more code, no gain); a `jq` one-liner instead of a script (less code, but
  needs jq installed).

### 2026-12-17 · MapLibre GL for the map

- **Decision:** Draw the BA shapes with MapLibre GL, with no basemap.
- **Why:** It's the open-source fork of Mapbox GL with the same API, so it
  needs no account or token to run, and its BSD license fits our AGPL repo.
  The shapes are the whole map, so no tile service is needed.
- **Alternatives:** Mapbox GL (in Grid Status's stack, but needs a token and
  isn't open source since v2); ECharts `map` series (no token, but less like
  a real web map).

### 2026-12-17 · A small React stack for the map page

- **Decision:** `@vis.gl/react-maplibre` to use MapLibre from React, Mantine
  for the slider and layout, and a plain `fetch` with no data-fetching
  library.
- **Why:** The wrapper lets the map's data and layers be written as React
  components instead of manual setup and cleanup code. Mantine is in Grid
  Status's stack and has an accessible slider. The page makes one request,
  once, so it doesn't need a cache.
- **Alternatives:** Calling `maplibre-gl` directly (one less dependency, more
  code); plain HTML and CSS instead of Mantine (no dependency, plainer UI);
  TanStack Query (caching and retries the page doesn't need yet).

### 2026-12-17 · Start the data at 2019

- **Decision:** Ingest from 2019-01, so the base year is 2019 for most BAs.
  This replaces the 2015 start and 2016 base year above.
- **Why:** The API's `electricity/rto/region-data` metadata gives
  `startPeriod` 2019-01-01T00; earlier months return no rows. 2019 is also a
  clean baseline from before COVID and the AI data-center build-out.
- **Alternatives:** Load 2015-2018 from the EIA-930 bulk files (keeps 2016 as
  the base year, but adds a second ingest path and file format).
- **Also:** A month that returns no rows now counts as failed, so a gap like
  this can't pass as `loaded` again.

### 2026-12-17 · Label the current year as partial

- **Decision:** The slider labels the current year "(partial)" instead of
  hiding it.
- **Why:** It runs only through today, so its p10 isn't a full year's, but
  it is the newest data and already covers most of the year.
- **Alternatives:** Hide the current year (every year shown is full, but the
  newest data is gone).

### 2026-12-18 · List the 10 fastest-growing BAs beside the map

- **Decision:** A table next to the map ranks the selected year's BAs by
  index (growth since the base year), with name, index and baseload MW.
- **Why:** The map shows where growth is; the list makes the leaders easy to
  read. Ranking by the index the map colors by keeps the two consistent, and
  it reuses the data already fetched.
- **Alternatives:** Rank by change from the year before (shows this year's
  jumps, but needs a new calculation and disagrees with the map colors).
  A small BA can rank high on a modest MW change; the MW column shows it.

### 2026-12-18 · Fetch months in parallel, with a 0.2 s request gap

- **Decision:** Fetch 4 months at a time on a thread pool, then clean and
  store them one at a time, in month order, on the main thread. Lower the
  default gap between EIA requests from 1 s to 0.2 s, enforced across threads
  by a lock in the client.
- **Why:** The backfill took ~20 minutes, mostly waiting on the network.
  Months are independent, so fetching several at once hides that wait. The
  gap stays a global cap on what we send EIA (at most 5 requests a second),
  and retries still handle any 429s. Storing on one thread keeps the
  ClickHouse client to one query at a time, as it requires.
- **Alternatives:** One client per thread (no lock, but the gap becomes per
  thread, so the total rate grows with the thread count); only lowering the
  gap (one line, but each request still waits on the last).

### 2026-12-18 · Run every service in docker compose

- **Decision:** One Python image (root `Dockerfile`, built from the uv
  workspace) runs the API and the ingest job. The web app is built to static
  files and served by nginx, which forwards `/api` to the API. Ingest is a
  one-off service behind a compose profile, run with `docker compose run`.
- **Why:** The reviewer needs only Docker and an EIA key. A static build on
  nginx is how the SPA would be deployed. Ingest is a batch job that takes
  arguments and can fail, so it should not start on every `up`.
- **Alternatives:** Only ClickHouse in Docker (fewer files, but uv and Node
  must be installed); the Vite dev server in a container (fewer lines, but
  ships a dev server); one image per Python service (duplicates the
  workspace setup).

### 2026-12-18 · Check every PR with GitHub Actions

- **Decision:** One workflow runs on each PR and each push to `main`, in two
  parallel jobs. Python: Ruff lint, Ruff format check, pytest. Web: oxlint,
  Vitest, and the production build (which type checks with `tsc`). Actions
  are pinned by major version tag (`@v7`).
- **Why:** The same checks I run locally now run on every change, so a PR
  can't merge with failing tests or unformatted code. Version tags are
  readable and pick up fixes from official GitHub and Astral actions.
- **Alternatives:** Pin actions by commit SHA (safe from a moved or hijacked
  tag, but harder to read and needs Dependabot to stay current); one job
  running both stacks in sequence (fewer lines, but slower and one failure
  hides the other).
