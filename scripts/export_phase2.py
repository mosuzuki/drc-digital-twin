"""Export the reviewed snapshot as a relational research database and web data."""

import gzip, hashlib, json, sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def export(out):
    path = ROOT / "data/phase2-snapshot.json.gz"
    lock = json.loads((ROOT / "data/phase2-lock.json").read_text())
    assert hashlib.sha256(path.read_bytes()).hexdigest() == lock["sha256"]
    data = json.loads(gzip.decompress(path.read_bytes()))
    output = out / "drc.sqlite"
    output.unlink(missing_ok=True)
    with sqlite3.connect(output) as db:
        db.executescript("""
        PRAGMA foreign_keys=ON;
        CREATE TABLE quality(check_name TEXT PRIMARY KEY, result_json TEXT);
        CREATE TABLE source(id TEXT PRIMARY KEY, metadata_json TEXT NOT NULL);
        CREATE TABLE geography(id TEXT PRIMARY KEY, level TEXT, name TEXT, source_uid TEXT,
                               parent_uid TEXT, province TEXT, boundary_version TEXT, geometry_json TEXT);
        CREATE TABLE population(geography_id TEXT REFERENCES geography(id), source_id TEXT REFERENCES source(id),
                                year INTEGER, sex TEXT, age_start INTEGER, value REAL CHECK(value>=0),
                                value_kind TEXT CHECK(value_kind='estimated'), PRIMARY KEY(geography_id,source_id,year,sex,age_start));
        CREATE TABLE indicator(geography_id TEXT REFERENCES geography(id), indicator TEXT, value REAL,
                               source_id TEXT, value_kind TEXT, PRIMARY KEY(geography_id,indicator));
        CREATE TABLE crosswalk(source_version TEXT, source_id TEXT, source_name TEXT, source_province TEXT,
                               target_version TEXT, target_id TEXT, method TEXT);
        CREATE TABLE household_margin(category TEXT PRIMARY KEY, percent REAL, source TEXT, value_kind TEXT);
        CREATE TABLE synthetic_run(run_id TEXT PRIMARY KEY, seed INTEGER, generator_version TEXT,
                                   input_hash TEXT, assumptions_json TEXT, quality_json TEXT);
        CREATE TABLE synthetic_household(run_id TEXT REFERENCES synthetic_run(run_id), household_id TEXT,
                                         geography_id TEXT REFERENCES geography(id), size INTEGER,
                                         value_kind TEXT CHECK(value_kind='synthetic'), PRIMARY KEY(run_id,household_id));
        """)
        for s in data["sources"]:
            db.execute("INSERT INTO source VALUES(?,?)", (s["id"], json.dumps(s)))
        for level in ("provinces", "zones", "areas"):
            for r in data[level]:
                db.execute(
                    "INSERT INTO geography VALUES(?,?,?,?,?,?,?,?)",
                    (
                        r["id"],
                        level,
                        r["name"],
                        r.get("uid"),
                        r.get("parent_uid"),
                        r.get("province", r["name"]),
                        "GRID3 v9.0",
                        json.dumps(r["geometry"]),
                    ),
                )
                for j, value in enumerate(r["population"]):
                    st = data["strata"][j]
                    source = (
                        f"cod_{st['sex']}_{st['age_start']:02}_2025_CN_1km_R2025A_UA_v1"
                    )
                    db.execute(
                        "INSERT INTO population VALUES(?,?,?,?,?,?,?)",
                        (
                            r["id"],
                            source,
                            2025,
                            st["sex"],
                            st["age_start"],
                            value,
                            "estimated",
                        ),
                    )
                if level == "zones":
                    for key, source, kind in [
                        ("rwi", "rwi.csv", "estimated"),
                        ("facilities", "health_facilities", "observed"),
                        ("settlements", "settlement_names", "observed"),
                    ]:
                        db.execute(
                            "INSERT INTO indicator VALUES(?,?,?,?,?)",
                            (r["id"], key, r[key], source, kind),
                        )
        for row in data["crosswalk"]:
            db.execute(
                "INSERT INTO crosswalk VALUES(?,?,?,?,?,?,?)",
                tuple(
                    row[k]
                    for k in [
                        "source_version",
                        "source_id",
                        "source_name",
                        "source_province",
                        "target_version",
                        "target_id",
                        "method",
                    ]
                ),
            )
        for category, value in zip(
            data["households"]["size_categories"], data["households"]["percent"]
        ):
            db.execute(
                "INSERT INTO household_margin VALUES(?,?,?,?)",
                (category, value, "DHS FR393 Table 2.8", "estimated"),
            )
        for name, result in data["qa"].items():
            db.execute("INSERT INTO quality VALUES(?,?)", (name, json.dumps(result)))
        db.execute(
            "INSERT INTO geography VALUES(?,?,?,?,?,?,?,?)",
            (
                "COD",
                "country",
                "Democratic Republic of the Congo",
                "COD",
                None,
                None,
                "WorldPop raster domain",
                None,
            ),
        )
        for j, value in enumerate(data["national"]):
            st = data["strata"][j]
            source = f"cod_{st['sex']}_{st['age_start']:02}_2025_CN_1km_R2025A_UA_v1"
            db.execute(
                "INSERT INTO population VALUES(?,?,?,?,?,?,?)",
                ("COD", source, 2025, st["sex"], st["age_start"], value, "estimated"),
            )
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    (out / "research.json").write_text(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    print("Research database", output.stat().st_size)
