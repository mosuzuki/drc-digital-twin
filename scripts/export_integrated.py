"""Extend the existing DB without changing original tables; export a compact web view."""
import gzip
import hashlib
import json
import sqlite3
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads((ROOT/path).read_text())


def export(out):
    raw = (ROOT/"data/phase2-snapshot.json.gz").read_bytes()
    if hashlib.sha256(raw).hexdigest() != read("data/phase2-lock.json")["sha256"]:
        raise ValueError("Snapshot checksum mismatch")
    data = json.loads(gzip.decompress(raw))
    comparison = read("data/phase3/population-comparison.json")
    inputs = ["data/phase2-snapshot.json.gz","data/phase3/population-comparison.json","data/phase3/dhs-controls.json","data/phase3/sources.json"]
    hashes = {p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in inputs}
    transform_hash=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    contract = {"schema_version":"virtual-drc-1","sdk_version":"0.5.0",
        "snapshot_id":"vdr-"+hashlib.sha256(json.dumps({"inputs":hashes,"transform":transform_hash},sort_keys=True).encode()).hexdigest()[:20],
        "input_hashes":hashes,"transform_sha256":transform_hash,"geometry_role":"display","boundary_version":"GRID3 v9.0",
        "province_interpretation":"26 health-service aggregates, not a replacement for official administrative boundaries"}
    sources = {s["id"]:s for s in data["sources"]+read("data/phase3/sources.json")}
    definitions = {
        "population":{"kind":"estimated","unit":"persons","reference_period":"2025","method":"WorldPop R2025A UA v1; 1 km cell-centre allocation","source_group":"WorldPop age-sex rasters"},
        "density":{"kind":"estimated","unit":"persons/km²","reference_period":"2025 population / GRID3 v9 geometry","method":"Assigned WorldPop / geodesic source-geometry area; province area sums zones"},
        "rwi":{"kind":"estimated","unit":"relative index","reference_period":None,"source_id":"rwi.csv","method":"Unweighted median of matched points, Zone only","limitation":"Resource released April 2021; observation year unresolved; not individual wealth"},
        "facilities":{"kind":"observed","unit":"listed records","reference_period":None,"source_id":"health_facilities","method":"Records joined to Zone; province sums","limitation":"Not operating status, staffing, beds or capacity"},
        "settlements":{"kind":"observed","unit":"named records","reference_period":None,"source_id":"settlement_names","method":"Records joined to Zone; province sums"}}
    zones = {r["uid"]:r["id"] for r in data["zones"]}
    areas = {p["name"]:sum(z["area_km2"] for z in data["zones"] if z["province"]==p["name"]) for p in data["provinces"]}
    profiles = {}
    for level in ("provinces","zones","areas"):
        for r in data[level]:
            province = r.get("province",r["name"])
            parent = "COD" if level=="provinces" else "GRID3-v9-province-"+r["province_uid"] if level=="zones" else zones[r["parent_uid"]]
            area = areas[province] if level=="provinces" else r["area_km2"]
            metrics = {"population":sum(r["population"]),"density":sum(r["population"])/area,
                "rwi":r.get("rwi") if level=="zones" else None,
                "facilities":r.get("facilities") if level!="areas" else None,
                "settlements":r.get("settlements") if level!="areas" else None}
            profiles[r["id"]] = {"id":r["id"],"name":r["name"],"level":level,"province":province,"parent_id":parent,
                "source_uid":r.get("uid"),"boundary_version":"GRID3 v9.0","historical_validity":"unverified",
                "snapshot_id":contract["snapshot_id"],"area_km2":area,"metrics":metrics,
                "context_region_id":parent if level=="areas" else None,
                "quality":{"source_uid_missing":level!="provinces" and not r.get("uid"),
                    "unavailable_metrics":[k for k,v in metrics.items() if v is None],
                    "context_only":"Area social/health counts unavailable; parent context is not an Area value" if level=="areas" else None,
                    "geometry":"Display boundary; complete original-precision topology not verified",
                    "uncertainty":"Source intervals unavailable; no local DHS joint distribution"}}
    profiles["COD"]={"id":"COD","name":"Democratic Republic of the Congo","level":"country","province":None,
        "parent_id":None,"source_uid":"COD","boundary_version":"WorldPop raster domain","historical_validity":"population 2025",
        "snapshot_id":contract["snapshot_id"],"area_km2":None,"context_region_id":None,
        "metrics":{"population":sum(data["national"]),"density":None,"rwi":None,"facilities":None,"settlements":None},
        "quality":{"unassigned_population":sum(data["unassigned"]),"uncertainty":"Full raster includes unassigned cells"}}
    estimates=[]
    pop_sources=[s["id"] for s in data["sources"] if s["id"].startswith("cod_")]
    for p in profiles.values():
        estimates.append({"geography_id":p["id"],"model":"WorldPop-R2025A","value":p["metrics"]["population"],
            "reference_period":"2025","boundary_version":p["boundary_version"],"resolution":"approximately 1 km",
            "value_kind":"estimated","method":"cell-centre allocation" if p["id"]!="COD" else "full raster sum",
            "source_group":"WorldPop age-sex rasters","uncertainty":"Intervals unavailable"})
    for p in comparison["provinces"]:
        estimates.append({"geography_id":p["province_id"],"model":"GRID3-v4.4","value":p["grid3_population"],
            "reference_period":str(p["grid3_reference_year"]),"boundary_version":"GRID3 v8.0 province support",
            "resolution":"approximately 100 m","value_kind":"estimated","method":"source province raster sum",
            "source_ids":[p["grid3_source"]],"uncertainty":"Different support/year; intervals unavailable"})
    households={"geography_id":"COD","local_assignment":False,"value_kind":"estimated",
        "interpretation":"National survey estimates; not local joint distributions","household_size":data["households"],
        "controls":read("data/phase3/dhs-controls.json")}
    with sqlite3.connect(out/"drc.sqlite") as db:
        db.executescript("""
        PRAGMA foreign_keys=ON;
        CREATE TABLE virtual_metadata(key TEXT PRIMARY KEY,value_json TEXT NOT NULL);
        CREATE TABLE region_profile(id TEXT PRIMARY KEY REFERENCES geography(id),level TEXT,name TEXT,province TEXT,
            parent_id TEXT REFERENCES geography(id),profile_json TEXT NOT NULL);
        CREATE INDEX region_selection ON region_profile(level,province,parent_id);
        CREATE TABLE population_estimate(geography_id TEXT REFERENCES geography(id),model TEXT,metadata_json TEXT,
            PRIMARY KEY(geography_id,model));
        """)
        for k,v in {"contract":contract,"sources":sources,"definitions":definitions,"quality":data["qa"],"households":households}.items():
            db.execute("INSERT INTO virtual_metadata VALUES(?,?)",(k,json.dumps(v,sort_keys=True)))
        db.executemany("INSERT INTO region_profile VALUES(?,?,?,?,?,?)",[(p["id"],p["level"],p["name"],p["province"],p["parent_id"],json.dumps(p,sort_keys=True)) for p in profiles.values()])
        db.executemany("INSERT INTO population_estimate VALUES(?,?,?)",[(p["geography_id"],p["model"],json.dumps(p,sort_keys=True)) for p in estimates])
        if db.execute("PRAGMA foreign_key_check").fetchall():
            raise ValueError("Integrated database foreign key failure")
    (out/"virtual-drc.json").write_text(json.dumps({"contract":contract,"definitions":definitions,"profiles":profiles,
        "quality":data["qa"],"sources":sources,"population_comparison":comparison},ensure_ascii=False,separators=(",",":")))
    from modules.ebola.interface import export_study
    export_study(out,profiles)
    from shutil import copyfile
    from research.starsim_adapter import digest
    experiment=read("data/integrated/starsim-results.json")
    if experiment["input_hash"]!=digest(read("data/integrated/starsim-config.json")):
        raise ValueError("Experiment config changed; rerun the registered study")
    if experiment["scientific_hash"]!=digest(experiment["runs"]):
        raise ValueError("Experiment result hash mismatch")
    if experiment["environment"]["adapter_sha256"]!=hashlib.sha256((ROOT/"research/starsim_adapter.py").read_bytes()).hexdigest():
        raise ValueError("Adapter changed; rerun the registered study")
    copyfile(ROOT/"data/integrated/starsim-results.json",out/"experiment.json")
