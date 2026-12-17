"""Builds us-bas.geojson: lower-48 balancing authority shapes keyed by EIA code.

Source: Electricity Maps contrib geo/world.geojson, pinned to one commit so
the output is reproducible. Run from the repo root:

    uv run python data/boundaries/extract.py
"""

import json
import urllib.request
from pathlib import Path

SOURCE_COMMIT = "c8a07099c1e675fb5aec1a8107ea36708cc65170"
SOURCE_URL = (
    "https://raw.githubusercontent.com/electricitymaps/electricitymaps-contrib/"
    f"{SOURCE_COMMIT}/geo/world.geojson"
)
OUTPUT = Path(__file__).with_name("us-bas.geojson")
# These zones have shapes but no EIA-930 data, and would stretch the map.
EXCLUDED_ZONES = {"US-AK", "US-AK-SEAPA", "US-HI"}


def eia_code(zone_name: str) -> str:
    """Returns the EIA code at the end of a zone name: 'US-MIDA-PJM' -> 'PJM'."""
    return zone_name.rsplit("-", 1)[1]


def main() -> None:
    with urllib.request.urlopen(SOURCE_URL, timeout=60) as response:
        world = json.load(response)

    features = [
        {
            "type": "Feature",
            "properties": {"code": eia_code(zone)},
            "geometry": feature["geometry"],
        }
        for feature in world["features"]
        if (zone := feature["properties"]["zoneName"]).startswith("US-")
        and zone not in EXCLUDED_ZONES
    ]
    features.sort(key=lambda f: f["properties"]["code"])

    # One feature per line keeps the file small and its git diffs readable.
    lines = [json.dumps(f, separators=(",", ":")) for f in features]
    OUTPUT.write_text(
        '{"type":"FeatureCollection","features":[\n' + ",\n".join(lines) + "\n]}\n"
    )
    print(f"Wrote {len(features)} shapes to {OUTPUT}")


if __name__ == "__main__":
    main()
