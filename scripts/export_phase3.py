"""Build offline laboratory exports; disease tables remain in a separate database."""

import gzip, hashlib, json, shutil, sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return json.loads((ROOT / "data/phase3" / name).read_text())


def export(out):
    lock = read("lock.json")
    for path, expected in lock["sha256"].items():
        if hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != expected:
            raise ValueError("Phase 3 checksum mismatch: " + path)
    lab = read("laboratory.json")
    lab["controls"] = read("dhs-controls.json")
    lab["population_comparison"] = read("population-comparison.json")
    lab["topology"] = read("topology.json")
    lab["sources"] = read("sources.json")
    (out / "laboratory.json").write_text(json.dumps(lab, separators=(",", ":")) + "\n")
    shutil.copyfile(
        ROOT / "data/phase3/samples.json.gz", out / "synthetic-samples.json.gz"
    )
    samples = json.loads(
        gzip.decompress((ROOT / "data/phase3/samples.json.gz").read_bytes())
    )
    path = out / "laboratory.sqlite"
    path.unlink(missing_ok=True)
    with sqlite3.connect(path) as db:
        db.executescript("""PRAGMA foreign_keys=ON;
        CREATE TABLE run(run_id TEXT PRIMARY KEY,seed INTEGER NOT NULL,model_version TEXT NOT NULL,input_sha256 TEXT NOT NULL,conditions_json TEXT NOT NULL,metrics_json TEXT NOT NULL,output_sha256 TEXT NOT NULL,value_kind TEXT NOT NULL CHECK(value_kind='synthetic'));
        CREATE TABLE household(run_id TEXT REFERENCES run(run_id),household_id TEXT,size INTEGER NOT NULL CHECK(size>0),head_sex TEXT CHECK(head_sex IN ('f','m')),value_kind TEXT NOT NULL CHECK(value_kind='synthetic'),PRIMARY KEY(run_id,household_id));
        CREATE TABLE person(run_id TEXT,person_id TEXT,household_id TEXT NOT NULL,age INTEGER NOT NULL CHECK(age BETWEEN 0 AND 99),sex TEXT NOT NULL CHECK(sex IN ('f','m')),age_group INTEGER NOT NULL,role TEXT NOT NULL CHECK(role IN ('head','member')),value_kind TEXT NOT NULL CHECK(value_kind='synthetic'),PRIMARY KEY(run_id,person_id),FOREIGN KEY(run_id,household_id) REFERENCES household(run_id,household_id));
        CREATE TABLE evidence(id TEXT PRIMARY KEY,value_kind TEXT NOT NULL,metadata_json TEXT NOT NULL);
        CREATE INDEX person_household ON person(run_id,household_id);
        PRAGMA user_version=3;""")
        for r in lab["runs"]:
            c = r["config"]
            db.execute(
                "INSERT INTO run VALUES(?,?,?,?,?,?,?,?)",
                (
                    r["run_id"],
                    c["seed"],
                    c["model_version"],
                    c["input_hash"],
                    json.dumps(c, sort_keys=True),
                    json.dumps(r["metrics"], sort_keys=True),
                    r["output_sha256"],
                    "synthetic",
                ),
            )
        for sample in samples:
            rid = sample["run_id"]
            db.executemany(
                "INSERT INTO household VALUES(?,?,?,?,?)",
                [
                    (rid, h["household_id"], h["size"], h["head_sex"], "synthetic")
                    for h in sample["households"]
                ],
            )
            db.executemany(
                "INSERT INTO person VALUES(?,?,?,?,?,?,?,?)",
                [
                    (
                        rid,
                        p["person_id"],
                        p["household_id"],
                        p["age"],
                        p["sex"],
                        p["age_group"],
                        p["role"],
                        "synthetic",
                    )
                    for p in sample["people"]
                ],
            )
        for key, kind in [
            ("controls", "observed"),
            ("population_comparison", "estimated"),
            ("topology", "derived"),
            ("ipf_benchmark", "synthetic"),
        ]:
            db.execute(
                "INSERT INTO evidence VALUES(?,?,?)",
                (key, kind, json.dumps(lab[key], sort_keys=True)),
            )
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
    ebola = json.loads((ROOT / "modules/ebola/data/reports.json").read_text())
    (out / "ebola.json").write_text(json.dumps(ebola, separators=(",", ":")) + "\n")
    path = out / "ebola.sqlite"
    path.unlink(missing_ok=True)
    with sqlite3.connect(path) as db:
        db.executescript("""PRAGMA foreign_keys=ON;
        CREATE TABLE source(source_id TEXT PRIMARY KEY,url TEXT NOT NULL,sha256 TEXT NOT NULL,metadata_json TEXT NOT NULL);
        CREATE TABLE report(report_id TEXT PRIMARY KEY,outbreak_id TEXT NOT NULL,source_id TEXT NOT NULL REFERENCES source(source_id),reported_on TEXT,data_as_of TEXT,observation_start TEXT,observation_end TEXT,cases INTEGER CHECK(cases>=0),deaths INTEGER CHECK(deaths>=0 AND deaths<=cases),confirmed INTEGER,probable INTEGER,case_definition TEXT NOT NULL,revision_of TEXT REFERENCES report(report_id),value_kind TEXT NOT NULL CHECK(value_kind='observed'),metadata_json TEXT NOT NULL);
        CREATE TABLE comparison(reference_report TEXT REFERENCES report(report_id),comparison_report TEXT REFERENCES report(report_id),case_difference INTEGER,death_difference INTEGER,independent_data_collection INTEGER CHECK(independent_data_collection=0));
        PRAGMA user_version=1;""")
        for s in ebola["sources"]:
            db.execute(
                "INSERT INTO source VALUES(?,?,?,?)",
                (s["id"], s["url"], s["sha256"], json.dumps(s, sort_keys=True)),
            )
        for r in ebola["records"]:
            db.execute(
                "INSERT INTO report VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                tuple(
                    r[k]
                    for k in [
                        "report_id",
                        "outbreak_id",
                        "source_id",
                        "reported_on",
                        "data_as_of",
                        "observation_start",
                        "observation_end",
                        "cases",
                        "deaths",
                        "confirmed",
                        "probable",
                        "case_definition",
                        "revision_of",
                        "value_kind",
                    ]
                )
                + (json.dumps(r, sort_keys=True),),
            )
        for r in ebola["comparisons"]:
            db.execute(
                "INSERT INTO comparison VALUES(?,?,?,?,?)",
                tuple(
                    r[k]
                    for k in [
                        "reference_report",
                        "comparison_report",
                        "case_difference",
                        "death_difference",
                    ]
                )
                + (0,),
            )
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
