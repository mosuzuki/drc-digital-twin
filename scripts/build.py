"""Build the static site from pinned public data or a separate local preview."""
import argparse
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
CATALOG = json.loads((ROOT / "data/catalog.json").read_text())
SOURCES = CATALOG["sources"]
LEGACY_REF = "9cfd2604baf9fd9364f77916f377e688672e817a"
BOUNDS = (11, -14, 32, 6)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def checked_bytes(raw, source):
    require(hashlib.sha256(raw).hexdigest() == source["sha256"],
            f"Checksum mismatch: {source['title']}")
    return raw


def checked_json(path, source):
    return json.loads(checked_bytes(path.read_bytes(), source))


def adm1_bytes():
    compressed = (ROOT / "data/upstream/adm1.geojson.gz").read_bytes()
    return checked_bytes(gzip.decompress(compressed), SOURCES["adm1"])


def validate_boundary(feature):
    geometry = feature["geometry"]
    require(geometry["type"] in {"Polygon", "MultiPolygon"}, "Expected polygon geometry")
    polygons = [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
    require(bool(polygons), "Empty geometry")
    for polygon in polygons:
        require(bool(polygon), "Empty polygon")
        for ring in polygon:
            require(len(ring) >= 4 and ring[0] == ring[-1], "Invalid ring closure")
            for lon, lat in ring:
                require(BOUNDS[0] <= lon <= BOUNDS[2] and BOUNDS[1] <= lat <= BOUNDS[3],
                        "Coordinate outside DRC envelope")


def public_data():
    inputs = ROOT / "data/upstream"
    geo = json.loads(adm1_bytes())
    ids = set()
    for feature in geo["features"]:
        validate_boundary(feature)
        props = feature["properties"]
        require(props["shapeGroup"] == "COD" and props["shapeType"] == "ADM1", "Non-COD ADM1")
        code = props["shapeISO"]
        require(re.fullmatch(r"CD-[A-Z]{2}", code) and code not in ids, f"Invalid ADM1 code: {code}")
        ids.add(code)
    require(len(ids) == 26, "Expected 26 provinces")

    metadata, rows = checked_json(inputs / "wdi-population.json", SOURCES["wdi_population"])
    require(metadata["pages"] == 1 and metadata["sourceid"] == "2", "WDI source changed")
    series = {}
    for row in rows:
        year, people = row["date"], row["value"]
        require(row["countryiso3code"] == "COD" and row["indicator"]["id"] == "SP.POP.TOTL", "Wrong WDI series")
        require(type(people) is int and people > 0 and year not in series, "Invalid WDI observation")
        series[year] = people
    require(set(series) == {str(year) for year in range(2020, 2026)}, "Unexpected WDI years")
    return {"schema_version": 1, "mode": "public", "boundary_source": "adm1",
            "national_population": dict(sorted(series.items())), "national_source": "wdi_population"}


def legacy_input(repo, name):
    return subprocess.check_output(["git", "-C", str(repo), "show", f"{LEGACY_REF}:data/{name}"]).decode("utf-8-sig")


def lookup(rows, fields, ignore_empty_id=False):
    result = {}
    for row in rows:
        key = tuple(row[field] for field in fields)
        if ignore_empty_id and not key[0]:
            continue
        require(key not in result, f"Duplicate key {key}")
        result[key] = row
    return result


def numeric(value):
    number = float(value) if value not in ("", None) else None
    require(number is None or math.isfinite(number), f"Non-finite value: {value}")
    return number


def legacy_data(repo):
    geo = json.loads(legacy_input(repo, "health_zones.geojson"))
    population = list(csv.DictReader(legacy_input(repo, "population_by_hz.csv").splitlines()))
    wealth = list(csv.DictReader(legacy_input(repo, "health_zone_rwi.csv").splitlines()))
    names = ("province", "zone_name")
    features = [feature["properties"] for feature in geo["features"]]
    lookup(features, names)
    feature_ids = lookup(features, ("zone_id",), ignore_empty_id=True)
    month = max(row["month"] for row in population)
    require(all(re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", row["month"]) for row in population), "Invalid month")
    lookup(population, ("zone_id", "month"))
    pop = lookup([row for row in population if row["month"] == month], ("zone_id",))
    rwi = lookup(wealth, ("zone_id",), ignore_empty_id=True)
    rwi_by_name = lookup([row for row in wealth if not row["zone_id"]], names)

    for feature in geo["features"]:
        validate_boundary(feature)
        props = feature["properties"]
        key = (props["zone_id"],)
        pr = pop.get(key, {})
        wr = rwi.get(key, {}) if key[0] else rwi_by_name.get(tuple(props[field] for field in names), {})
        people = numeric(pr.get("population"))
        area = numeric(props.get("area_km2"))
        people = people if people is not None and people > 0 else None
        points = numeric(wr.get("n_rwi_points"))
        feature["properties"] = {
            "zone_id": key[0], "zone_name": props["zone_name"], "province": props["province"],
            "population": people, "density": people / area if people is not None and area and area > 0 else None,
            "wealth": numeric(wr.get("rwi_median")) if points and points > 0 else None,
            "wealth_match": ("id" if key[0] else "exact_name_pair") if wr else None,
        }
    qa = {
        "boundaries": len(features), "boundaries_without_id": len(features) - len(feature_ids),
        "population_rows": len(pop), "population_unmatched_ids": len(set(pop) - set(feature_ids)),
        "population_zeroes": sum(numeric(row["population"]) == 0 for row in pop.values()),
        "rwi_unmatched_ids": len(set(rwi) - set(feature_ids)),
        "rwi_name_pair_matches": sum(f["properties"]["wealth_match"] == "exact_name_pair" for f in geo["features"]),
    }
    return {"type": "FeatureCollection", "features": geo["features"]}, month, qa


def build(legacy=None):
    manifest = public_data()
    out = ROOT / ("_preview" if legacy else "_site")
    if legacy:
        geo, month, qa = legacy_data(legacy)
        manifest.update(mode="local_review", legacy_month=month, legacy_qa=qa)
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(ROOT / "web", out)
    (out / "adm1.geojson").write_bytes(adm1_bytes())
    manifest["catalog"] = CATALOG
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    if legacy:
        (out / "health-zones.geojson").write_text(json.dumps(geo, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    if (ROOT / "data/phase2-snapshot.json.gz").exists():
        import sys
        sys.path.insert(0, str(ROOT / "scripts"))
        from export_phase2 import export
        export(out)
    if (ROOT / "data/phase3/lock.json").exists():
        from export_phase3 import export as export_laboratory
        export_laboratory(out)
    from export_phase4 import export as export_dynamic
    export_dynamic(out)
    from export_integrated import export as export_integrated
    export_integrated(out)
    from export_replay import export as export_replay
    export_replay(out)
    import base64, zlib
    lab = ROOT / "data/assimilation"
    target = out / "assimilation"
    target.mkdir()
    shutil.copyfile(lab / "scores.json", target / "scores.json")
    for case in json.loads((lab / "scores.json").read_text())["cases"]:
        packed = (lab / (case + ".b64")).read_bytes()
        (target / (case + ".json")).write_bytes(zlib.decompress(base64.b64decode(packed, validate=True)))
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--legacy", type=Path, help="Read legacy data at the pinned commit from a local Git clone")
    print(build(parser.parse_args().legacy))
