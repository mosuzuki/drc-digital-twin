"""Check OGC geometry validity using Shapely (optional)."""
import argparse
import json
from pathlib import Path

from shapely.geometry import shape
from shapely.validation import explain_validity


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("geojson", type=Path)
    parser.add_argument("--report-only", action="store_true")
    args = parser.parse_args()
    features = json.loads(args.geojson.read_text(encoding="utf-8"))["features"]
    invalid = 0
    for feature in features:
        geometry = shape(feature["geometry"])
        if not geometry.is_valid:
            properties = feature["properties"]
            label = properties.get("shapeISO") or properties.get("zone_name")
            print(f"{label}: {explain_validity(geometry)}")
            invalid += 1
    print(f"{args.geojson}: {invalid} invalid / {len(features)} geometries")
    return int(invalid > 0 and not args.report_only)


if __name__ == "__main__":
    raise SystemExit(main())
