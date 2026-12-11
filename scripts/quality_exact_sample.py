"""Recheck largest approximate slivers without simplification; not a full topology proof."""

import gzip, json
from pathlib import Path
import ijson
from shapely.geometry import shape
from shapely.ops import transform
from shapely import union_all
from pyproj import Transformer

ROOT = Path(__file__).resolve().parents[1]
project = Transformer.from_crs(4326, 6933, always_xy=True).transform
q = json.loads((ROOT / "data/phase3/topology.json").read_text())
results = {}
for kind, key in [("health_zones", "zone_overlap"), ("health_areas", "area_overlap")]:
    pairs = q[key]["largest"]
    need = {x[k] for x in pairs for k in ("left", "right")}
    selected = {}
    for i, f in enumerate(
        ijson.items(
            gzip.open(ROOT / f"data/raw/{kind}.geojson.gz", "rb"),
            "features.item",
            use_float=True,
        )
    ):
        if i in need:
            selected[i] = transform(project, shape(f["geometry"]))
    results[key] = [
        dict(
            left=x["left"],
            right=x["right"],
            approximate_km2=x["km2"],
            unsimplified_km2=selected[x["left"]].intersection(selected[x["right"]]).area
            / 1e6,
        )
        for x in pairs
    ]
    print(kind, "exact sample complete", flush=True)
q["unsimplified_largest_overlap_recheck"] = results
(ROOT / "data/phase3/topology.json").write_text(json.dumps(q, indent=2) + "\n")
top = sorted(q["coverage"]["by_zone"], key=lambda x: -x["gap_km2"])[:10]
need = {x["zone_id"] for x in top}
zones = {}
uids = {}
for f in ijson.items(
    gzip.open(ROOT / "data/raw/health_zones.geojson.gz", "rb"),
    "features.item",
    use_float=True,
):
    p = f["properties"]
    if p["grid3id"] in need:
        zones[p["grid3id"]] = transform(project, shape(f["geometry"]))
        uids[p["zs_uid"]] = p["grid3id"]
groups = {id: [] for id in need}
for f in ijson.items(
    gzip.open(ROOT / "data/raw/health_areas.geojson.gz", "rb"),
    "features.item",
    use_float=True,
):
    id = uids.get(f["properties"]["zs_uid"])
    if id:
        groups[id].append(transform(project, shape(f["geometry"])))
check = []
for r in top:
    id = r["zone_id"]
    g = zones[id]
    u = union_all(groups[id])
    check.append(
        dict(
            zone_id=id,
            approximate_gap_km2=r["gap_km2"],
            unsimplified_gap_km2=g.difference(u).area / 1e6,
            unsimplified_excess_km2=u.difference(g).area / 1e6,
        )
    )
q["unsimplified_largest_gap_recheck"] = check
(ROOT / "data/phase3/topology.json").write_text(json.dumps(q, indent=2) + "\n")
print("Exact parent coverage sample complete", flush=True)
