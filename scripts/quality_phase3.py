"""Equal-area topology diagnostics and explicitly provisional legacy correspondences."""

import gzip, hashlib, json, subprocess, unicodedata, re
from pathlib import Path
from collections import defaultdict
import ijson
from pyproj import Transformer
from shapely import STRtree, union_all, make_valid
from shapely.geometry import shape
from shapely.ops import transform

ROOT = Path(__file__).resolve().parents[1]
project = Transformer.from_crs(4326, 6933, always_xy=True).transform
TOLERANCE_M = 10


def geom(g):
    return make_valid(transform(project, shape(g))).simplify(
        TOLERANCE_M, preserve_topology=True
    )


def features(kind):
    return ijson.items(
        gzip.open(ROOT / f"data/raw/{kind}.geojson.gz", "rb"),
        "features.item",
        use_float=True,
    )


def overlap(gs):
    tree = STRtree(gs)
    pairs = []
    for i, g in enumerate(gs):
        for j in tree.query(g, predicate="intersects"):
            if j <= i:
                continue
            area = g.intersection(gs[j]).area / 1e6
            if area > 1e-6:
                pairs.append(dict(left=i, right=int(j), km2=area))
    return dict(
        pairs=len(pairs),
        pairwise_area_km2=sum(x["km2"] for x in pairs),
        pairs_over_1km2=sum(x["km2"] > 1 for x in pairs),
        largest=sorted(pairs, key=lambda x: -x["km2"])[:20],
    )


def norm(s):
    return re.sub(
        "[^a-z0-9]",
        "",
        unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower(),
    )


def run():
    zones = []
    zg = []
    for f in features("health_zones"):
        zones.append(f["properties"])
        zg.append(geom(f["geometry"]))
    print("Projected zones", flush=True)
    areas = []
    ag = []
    groups = defaultdict(list)
    for f in features("health_areas"):
        p = f["properties"]
        g = geom(f["geometry"])
        areas.append(p)
        ag.append(g)
        groups[p["zs_uid"]].append(g)
    print("Projected areas", flush=True)
    zone_over = overlap(zg)
    print("Zone overlaps", zone_over["pairs"], flush=True)
    area_over = overlap(ag)
    print("Area overlaps", area_over["pairs"], flush=True)
    coverage = []
    for p, g in zip(zones, zg):
        u = union_all(groups[p["zs_uid"]])
        coverage.append(
            dict(
                zone_id=p["grid3id"],
                name=p["zonesante"],
                gap_km2=g.difference(u).area / 1e6,
                excess_km2=u.difference(g).area / 1e6,
                zone_km2=g.area / 1e6,
            )
        )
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
    tree = STRtree(zg)
    cross = []
    for f in old["features"]:
        p = f["properties"]
        g = geom(f["geometry"])
        candidates = []
        for j in tree.query(g, predicate="intersects"):
            intersection = g.intersection(zg[j]).area
            if intersection <= 0:
                continue
            candidates.append(
                dict(
                    target_id=zones[j]["grid3id"],
                    target_name=zones[j]["zonesante"],
                    iou=intersection / g.union(zg[j]).area,
                    old_coverage=intersection / g.area,
                    new_coverage=intersection / zg[j].area,
                    normalized_name_match=norm(p["zone_name"])
                    == norm(zones[j]["zonesante"]),
                )
            )
        candidates.sort(key=lambda x: -x["iou"])
        cross.append(
            dict(
                source_id=p.get("zone_id"),
                source_name=p["zone_name"],
                source_province=p["province"],
                status="candidate_requires_review",
                candidates=candidates[:3],
            )
        )
    qa = dict(
        schema_version=1,
        method="EPSG:6933 equal-area; topology-preserving 10 m simplification before operations; diagnostic approximations, not survey accuracy",
        simplification_m=TOLERANCE_M,
        inputs={
            name: hashlib.sha256(
                (ROOT / f"data/raw/{name}.geojson.gz").read_bytes()
            ).hexdigest()
            for name in ["health_zones", "health_areas"]
        },
        zone_overlap=zone_over,
        area_overlap=area_over,
        coverage=dict(
            gap_km2=sum(x["gap_km2"] for x in coverage),
            excess_km2=sum(x["excess_km2"] for x in coverage),
            zones_gap_over_1km2=sum(x["gap_km2"] > 1 for x in coverage),
            zones_excess_over_1km2=sum(x["excess_km2"] > 1 for x in coverage),
            by_zone=coverage,
        ),
        crosswalk_summary=dict(
            records=len(cross),
            without_uid=sum(not x["source_id"] for x in cross),
            without_uid_top_iou_over_09=sum(
                not x["source_id"]
                and bool(x["candidates"])
                and x["candidates"][0]["iou"] > 0.9
                for x in cross
            ),
        ),
        limitations=[
            "Small slivers can be introduced by independent simplification.",
            "Gap means health-zone area not covered by its assigned health areas, not an internationally adjudicated national boundary gap.",
            "Candidate IoU does not establish lineage or validity period. No candidate is automatically promoted.",
        ],
    )
    (ROOT / "data/phase3/topology.json").write_text(json.dumps(qa, indent=2) + "\n")
    (ROOT / "data/phase3/crosswalk-candidates.json").write_text(
        json.dumps(cross, indent=2) + "\n"
    )
    print({k: v for k, v in qa.items() if k not in ["coverage", "inputs"]}, flush=True)


if __name__ == "__main__":
    run()
