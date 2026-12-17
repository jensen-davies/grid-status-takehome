# CLAUDE.md

Guidance for Claude (and other AI tools) working in this repo.

## Context

A takehome project for Grid Status: a U.S. map of balancing authorities
colored by baseload growth from EIA-930 data. Read
[docs/design.md](docs/design.md) for the design and
[DECISIONS.md](DECISIONS.md) for what has been decided.

The reviewer judges every line as production code, and values a small amount
of high-quality work over a lot of low-quality work.

## Working rules

- **Jensen makes the decisions.** For any non-trivial choice, lay out the
  options and trade-offs briefly, recommend one, and let Jensen decide. Don't
  pick a library, pattern or scope change on your own.
- **Log decisions.** When Jensen decides something, add it to DECISIONS.md
  (date, decision, why, alternatives) in the same PR.
- **Keep it simple.** Explain plainly and briefly. Prefer the simplest code
  that is correct and easy to review.
- **Keep scope small.** Don't add features, abstractions or dependencies that
  the design doc doesn't call for. Flag ideas instead of building them.
- **Production quality.** Type hints, clear names, error handling at
  boundaries, tests for logic, no dead code or commented-out code.
- **All changes go through PRs.** Never push to `main`. One focused change
  per PR, with a short description of what and why.
- **Verify, don't assume.** Check facts about data sources, APIs and licenses
  against the source and cite it.

## Layout

- `ingest/` Python ingest job (EIA API v2 → ClickHouse), package `ingest`
- `api/` FastAPI service, package `app`
- `compose.yaml` local services (ClickHouse for now)
- `db/schema/` ClickHouse DDL, applied on first start
- `data/boundaries/` BA boundary GeoJSON and the script that builds it
- `docs/` design doc

Planned: `web/` (React + Vite + TypeScript).

## Tooling

- Python: uv workspace (root `pyproject.toml`, members `ingest` and `api`,
  one `uv.lock`), Ruff (lint and format), pytest.
- Other tooling is still open; see design doc §11.

```sh
uv sync                    # install both packages and dev tools
uv run ruff check .        # lint
uv run ruff format .       # format
cp .env.example .env       # then edit
docker compose up -d       # start ClickHouse
uv run pytest              # tests
uv run --env-file .env ingest   # load EIA data (see README)
```
