# Boundaries

`us-bas.geojson` holds one shape per lower-48 balancing authority, with a
single property, `code`, the EIA-930 BA code (e.g. `PJM`).

Built by `extract.py` from Electricity Maps'
[`geo/world.geojson`](https://github.com/electricitymaps/electricitymaps-contrib/blob/c8a07099c1e675fb5aec1a8107ea36708cc65170/geo/world.geojson)
at commit `c8a0709`. To rebuild:

```sh
uv run python data/boundaries/extract.py
```

The source is by Electricity Maps contributors, licensed under
[GNU AGPL-3.0](https://github.com/electricitymaps/electricitymaps-contrib/blob/c8a07099c1e675fb5aec1a8107ea36708cc65170/LICENSE.md),
the same license as this repo (see [`LICENSE`](../../LICENSE)). This file is
a modified version: U.S. zones only, Alaska and Hawaii removed, and
properties replaced by `code`.
