# grid-status-takehome

A map of U.S. balancing authorities showing how their baseload (the floor of
hourly demand) has grown since 2015, as a proxy for data-center load growth.
Built as a takehome exercise.

## Status

Scaffolding. See the [design doc](docs/design.md) for scope, architecture,
decisions and open questions. No application code yet.

- [DECISIONS.md](DECISIONS.md): log of major decisions, with alternatives
- [AI_USAGE.md](AI_USAGE.md): how AI tools were used
- [CLAUDE.md](CLAUDE.md): working rules for AI tools in this repo

## Development

Requires [uv](https://docs.astral.sh/uv/) and Docker.

```sh
uv sync                    # install Python packages and dev tools
cp .env.example .env       # then set a ClickHouse password
docker compose up -d       # start ClickHouse on localhost:8123
uv run ruff check .        # lint
```

## Data sources and attribution

- Demand: [U.S. EIA Form 930](https://www.eia.gov/electricity/gridmonitor/),
  via the EIA API v2.
- Boundaries: [Electricity Maps](https://github.com/electricitymaps/electricitymaps-contrib)
  (`geo/world.geojson`), licensed under
  [GNU AGPL-3.0](https://github.com/electricitymaps/electricitymaps-contrib/blob/master/LICENSE.md).

## License

[GNU AGPL-3.0](LICENSE), to match the boundary data it builds on.
