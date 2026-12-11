"""Build traceable aggregates from GRID3 v9, WorldPop R2025A and Meta RWI."""

import ijson
import subprocess
import csv
import gzip
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
import rasterio
from rasterio.features import rasterize
from shapely.geometry import shape, mapping, Point
from shapely import make_valid, union_all, STRtree, prepare
from pyproj import Geod

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"


def load(name):
    return ijson.items(
        gzip.open(RAW / (name + ".geojson.gz"), "rb"), "features.item", use_float=True
    )


def run():
    sources = json.loads((ROOT / "data/phase2-sources.json").read_text())
    for entry in sources:
        assert (
            hashlib.sha256((ROOT / entry["path"]).read_bytes()).hexdigest()
            == entry["sha256"]
        )
    qa = {}
    rows = {}
    geoms = {}
    for kind, uid, name in [
        ("health_zones", "zs_uid", "zonesante"),
        ("health_areas", "as_uid", "airesante"),
    ]:
        features = load(kind)
        qa[kind] = {"records": 0, "invalid": 0, "missing_uid": 0}
        rows[kind] = []
        geoms[kind] = []
        seen = set()
        for f in features:
            qa[kind]["records"] += 1
            p = f["properties"]
            g = shape(f["geometry"])
            qa[kind]["invalid"] += int(not g.is_valid)
            if not g.is_valid:
                g = make_valid(g)
            assert g.geom_type in ("Polygon", "MultiPolygon")
            identifier = p["grid3id"]
            assert identifier and identifier not in seen
            seen.add(identifier)
            qa[kind]["missing_uid"] += int(not p.get(uid))
            geoms[kind].append(g)
            rows[kind].append(
                {
                    "id": identifier,
                    "uid": p.get(uid),
                    "name": p[name],
                    "province": p["province"],
                    "province_uid": p.get("prov_uid"),
                    "parent_uid": (
                        p.get("zs_uid") if kind == "health_areas" else p.get("prov_uid")
                    ),
                    "population": [],
                    "facilities": 0,
                    "settlements": 0,
                    "rwi": None,
                    "rwi_points": 0,
                }
            )
    print("Loaded boundaries", flush=True)
    prepare(geoms["health_zones"])
    areas = rows["health_areas"]
    zones = rows["health_zones"]
    zone_ids = defaultdict(list)
    for i, z in enumerate(zones):
        if z["uid"]:
            zone_ids[z["uid"]].append(i)
    qa["zone_duplicate_uids"] = {k: len(v) for k, v in zone_ids.items() if len(v) > 1}
    old = json.loads(
        subprocess.check_output(
            [
                "git",
                "-C",
                str(ROOT.parent / "legacy"),
                "show",
                "9cfd2604baf9fd9364f77916f377e688672e817a:data/health_zones.geojson",
            ]
        )
    )
    crosswalk = []
    for f in old["features"]:
        props = f["properties"]
        candidates = zone_ids.get(props.get("zone_id"), [])
        crosswalk.append(
            {
                "source_version": "drc_mobility@9cfd2604",
                "source_id": props.get("zone_id"),
                "source_name": props["zone_name"],
                "source_province": props["province"],
                "target_version": "GRID3-v9",
                "target_id": (
                    zones[candidates[0]]["id"] if len(candidates) == 1 else None
                ),
                "method": "source_uid" if len(candidates) == 1 else "unresolved",
            }
        )
    qa["legacy_crosswalk"] = {
        "records": len(crosswalk),
        "matched": sum(r["target_id"] is not None for r in crosswalk),
    }
    parents = []
    for a in areas:
        matches = zone_ids.get(a["parent_uid"], [])
        parents.append(matches[0] if len(matches) == 1 else None)
    qa["areas_without_unique_parent"] = sum(x is None for x in parents)
    tree = STRtree(geoms["health_zones"])
    qa["area_parent_spatial_mismatch"] = sum(
        1
        for i, p in enumerate(parents)
        if p is not None
        and not geoms["health_zones"][p].covers(
            geoms["health_areas"][i].representative_point()
        )
    )
    print("Checked parent links", flush=True)
    raster_paths = sorted(RAW.glob("cod_[mf]_*.tif"))
    assert len(raster_paths) == 40
    with rasterio.open(raster_paths[0]) as ds:
        profile = (ds.shape, ds.transform, ds.crs)
        labels = rasterize(
            [(g, i + 1) for i, g in enumerate(geoms["health_areas"])],
            out_shape=ds.shape,
            transform=ds.transform,
            dtype="int32",
        )
    print("Rasterized health areas", flush=True)
    national = []
    unassigned = []
    strata = []
    for path in raster_paths:
        with rasterio.open(path) as ds:
            assert (ds.shape, ds.transform, ds.crs) == profile
            values = ds.read(1, masked=True).filled(0).astype("float64")
            assert np.isfinite(values).all() and (values >= 0).all()
            sums = np.bincount(
                labels.ravel(), weights=values.ravel(), minlength=len(areas) + 1
            )
            national.append(float(values.sum()))
            unassigned.append(float(sums[0]))
            parts = path.stem.split("_")
            strata.append({"sex": parts[1], "age_start": int(parts[2])})
            for i, a in enumerate(areas):
                a["population"].append(round(float(sums[i + 1]), 5))
    print("Summed age-sex grids", flush=True)
    qa["population"] = {
        "national": sum(national),
        "unassigned": sum(unassigned),
        "assigned": sum(sum(a["population"]) for a in areas),
        "method": "1 km cell-centre allocation; overlapping cells use last feature in ascending source OBJECTID order",
    }
    for z in zones:
        z["population"] = [0.0] * 40
    for a, parent in zip(areas, parents):
        if parent is not None:
            zones[parent]["population"] = [
                x + y for x, y in zip(zones[parent]["population"], a["population"])
            ]
    for kind, field in [
        ("health_facilities", "facilities"),
        ("settlement_names", "settlements"),
    ]:
        points = load(kind)
        matched = 0
        spatial_mismatch = 0
        count = 0
        for f in points:
            count += 1
            candidates = zone_ids.get(f["properties"].get("zs_uid"), [])
            if len(candidates) == 1:
                i = candidates[0]
                zones[i][field] += 1
                matched += 1
                if f["geometry"] and not geoms["health_zones"][i].covers(
                    shape(f["geometry"])
                ):
                    spatial_mismatch += 1
        qa[kind] = {
            "records": count,
            "joined": matched,
            "unmatched": count - matched,
            "spatial_mismatch": spatial_mismatch,
        }
    print("Joined facility and settlement records", flush=True)
    rwi_values = defaultdict(list)
    ambiguous = 0
    unmatched = 0
    with (RAW / "rwi.csv").open() as stream:
        rwi_rows = list(csv.DictReader(stream))
    for row in rwi_rows:
        p = Point(float(row["longitude"]), float(row["latitude"]))
        matches = tree.query(p, predicate="intersects")
        if len(matches) == 1:
            rwi_values[int(matches[0])].append(float(row["rwi"]))
        elif len(matches) > 1:
            ambiguous += 1
        else:
            unmatched += 1
    for i, v in rwi_values.items():
        zones[i]["rwi"] = round(float(np.median(v)), 5)
        zones[i]["rwi_points"] = len(v)
    qa["rwi"] = {
        "records": len(rwi_rows),
        "unmatched": unmatched,
        "ambiguous": ambiguous,
        "matched": sum(map(len, rwi_values.values())),
    }
    print("Joined RWI", flush=True)
    display_zones = [
        g.simplify(0.005, preserve_topology=True) for g in geoms["health_zones"]
    ]
    provinces = []
    for province in sorted(set(z["province"] for z in zones)):
        indices = [i for i, z in enumerate(zones) if z["province"] == province]
        p = {
            "id": "GRID3-v9-province-" + zones[indices[0]]["province_uid"],
            "name": province,
            "population": [
                sum(zones[i]["population"][j] for i in indices) for j in range(40)
            ],
            "facilities": sum(zones[i]["facilities"] for i in indices),
            "settlements": sum(zones[i]["settlements"] for i in indices),
        }
        p["geometry"] = mapping(
            union_all([display_zones[i] for i in indices]).simplify(
                0.01, preserve_topology=True
            )
        )
        provinces.append(p)
    print("Dissolved province displays", flush=True)
    geod = Geod(ellps="WGS84")
    for kind in rows:
        for row, g in zip(rows[kind], geoms[kind]):
            row["area_km2"] = abs(geod.geometry_area_perimeter(g)[0]) / 1e6
            row["geometry"] = mapping(g.simplify(0.005, preserve_topology=True))
    for extra, url, license, version in [
        (
            "rwi.csv",
            "https://data.humdata.org/dataset/relative-wealth-index",
            "CC-BY-NC-4.0",
            "HDX 2021–2023 distribution; DRC input vintage unverified",
        ),
        (
            "dhs-fr393.pdf",
            "https://www.dhsprogram.com/pubs/pdf/FR393/FR393.pdf",
            "Report copyright; attributed public aggregate facts",
            "EDS-RDC 2023–2024 FR393",
        ),
    ]:
        sources.append(
            {
                "id": extra,
                "url": url,
                "license": license,
                "version": version,
                "retrieved_on": "2026-12-11",
                "path": "data/raw/" + extra,
                "sha256": hashlib.sha256((RAW / extra).read_bytes()).hexdigest(),
            }
        )
    for source in sources:
        model = source["id"].startswith("cod_")
        source["resolution"] = (
            "approximately 1 km, geographic WGS84"
            if model
            else "see dataset layer and geometry"
        )
        source["reference_period"] = "2025" if model else source["version"]
        source["uncertainty"] = (
            "Model estimates; source intervals unavailable in this extract"
            if model
            else "Operational records; coverage, positional and temporal uncertainty remain"
        )
    snapshot = {
        "schema_version": 2,
        "sources": sources,
        "strata": strata,
        "national": national,
        "unassigned": unassigned,
        "provinces": provinces,
        "zones": zones,
        "areas": areas,
        "qa": qa,
        "crosswalk": crosswalk,
        "households": {
            "source": "DHS FR393 Table 2.8, printed p22",
            "year": "2023–2024",
            "size_categories": ["1", "2", "3", "4", "5", "6", "7", "8", "9+"],
            "percent": [6.7, 8.6, 11.9, 14.5, 15.1, 13.5, 10.3, 7.9, 11.6],
            "mean": 5.3,
            "sample_households": 26347,
        },
    }
    output = ROOT / "data/phase2-snapshot.json.gz"
    output.write_bytes(
        gzip.compress(
            json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")).encode(),
            mtime=0,
        )
    )
    (ROOT / "data/phase2-quality.json").write_text(json.dumps(qa, indent=2) + "\n")
    (ROOT / "data/phase2-lock.json").write_text(
        json.dumps(
            {
                "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
                "sources": sources,
            },
            indent=2,
        )
        + "\n"
    )
    print(json.dumps(qa, indent=2), flush=True)


if __name__ == "__main__":
    run()
