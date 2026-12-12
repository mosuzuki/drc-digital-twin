"""Freeze public aggregate tables from two read-only git checkouts. No line lists."""

import argparse
import collections
import csv
import datetime as dt
import hashlib
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from virtual_drc import VirtualDRC
from modules.ebola.interface import EbolaStudy

HIST = "bb7a905801b49da5bcc4edafbc6e944655e76e3a"
CURRENT = "e2b53877f8ffe7028bf755b31afc5951515a9203"
EAST = "COD-east-2018-2020"
INSP = "COD-bdbv-2026"


def norm(name):
    return re.sub("[^a-z]", "", unicodedata.normalize("NFKD", name.lower()))


def number(x):
    if x in ("", None):
        return None
    n = float(x)
    if n < 0 or not n.is_integer():
        raise ValueError(x)
    return int(n)


def acquire(args):
    sources, hashes, crosswalk = {}, {}, {}
    excluded = collections.Counter()
    out = args.output
    out.mkdir(parents=True, exist_ok=True)

    def read(path, historical=False):
        repo, rev, slug = (
            (args.historical, HIST, "andersen-lab/ebola-drc-epidemiology")
            if historical
            else (args.dashboard, args.commit, "mosuzuki/drc_mobility")
        )
        raw = subprocess.check_output(
            ["git", "-C", str(repo), "show", rev + ":" + path]
        )
        sources[path] = {
            "source_url": f"https://github.com/{slug}/blob/{rev}/{path}",
            "sha256": hashlib.sha256(raw).hexdigest(),
            "data_version": rev,
        }
        return raw.decode("utf-8-sig").splitlines()

    def write(name, obj):
        raw = (
            json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            + "\n"
        ).encode()
        (out / name).write_bytes(raw)
        hashes[name] = hashlib.sha256(raw).hexdigest()

    with VirtualDRC(args.database) as sdk:
        profiles = [sdk.profile(z["id"]) for z in sdk.regions("zones")]
        provinces = {norm(r["name"]): r["id"] for r in sdk.regions("provinces")}
        snapshot = sdk.metadata["snapshot_id"]
        context = [r["report_id"] for r in EbolaStudy(sdk).reports(EAST)]

    def match(province, name, uid=""):
        k = "|".join([province, name, uid])
        if k not in crosswalk:
            rows = [
                p
                for p in profiles
                if norm(p["province"]) == norm(province)
                and norm(p["name"]) == norm(name)
            ]
            if len(rows) != 1:
                crosswalk[k] = [None, "unresolved"]
            else:
                p = rows[0]
                crosswalk[k] = [
                    p["id"],
                    (
                        "uid+names"
                        if uid and p["source_uid"] == uid
                        else "names; different uid" if uid else "names"
                    ),
                ]
        return crosswalk[k][0]

    data = list(csv.reader(read("dataonly_ebolaDRC.csv", True)))
    rows = {}
    for row in data[2:-1]:
        if row[0]:
            prov = {
                "South Kivu": "Sud-Kivu",
                "North Kivu": "Nord-Kivu",
                "Ituri": "Ituri",
            }[row[0]]
        key = match(prov, row[1])
        if key is None:
            raise ValueError(row[1])
        pair = rows.setdefault(key, {})
        label = row[2].strip()
        if label in pair:
            raise ValueError("Duplicate historical row")
        pair[label] = list(map(int, row[3:]))
    frames = []
    cumulative = collections.Counter()
    for i, col in enumerate(data[0][3:]):
        end = (
            dt.datetime.strptime(
                col.split(" - ")[1].replace("August", "Aug"), "%d %b %Y"
            )
            .date()
            .isoformat()
        )
        cells = {}
        for key, pair in rows.items():
            delta = pair["Confirmed"][i] + pair["Probable"][i]
            cumulative[key] += delta
            cells[key] = [delta, cumulative[key]]
        if sum(v[0] for v in cells.values()) != int(data[-1][i + 3]):
            raise ValueError("Historical margin mismatch")
        cells["COD"] = [int(data[-1][i + 3]), sum(cumulative.values())]
        frames.append(
            dict(
                reference_date=end,
                reporting_date="2018-08-07" if i == 0 else None,
                period_start=frames[-1]["reference_date"] if frames else None,
                period_end=end,
                source=col,
                values=cells,
                quality_flag=(
                    "net revisions; first interval has unknown start"
                    if not i
                    else "net revisions"
                ),
            )
        )
    write("east.json", frames)

    def table(name):
        return csv.DictReader(read("data/" + name))

    current = {}
    for r in table("public_report_summary.csv"):
        d = r["reporting_date"]
        if d in current:
            raise ValueError("Duplicate national cutoff")
        current[d] = dict(
            reference_date=d,
            reporting_date=r["publication_date"] or None,
            period_start=None,
            period_end=d,
            report_no=r["report_no"],
            source=r["source"],
            quality_flag=[],
            values={
                "COD": [
                    number(r["drc_confirmed_cases"]),
                    number(r["drc_confirmed_deaths"]),
                    None,
                    None,
                ]
            },
        )

    def flag(frame, note):
        if note not in frame["quality_flag"]:
            frame["quality_flag"].append(note)

    def put(frame, key, start, a, b):
        v = frame["values"].setdefault(key, [None] * 4)
        for i, raw in enumerate([a, b], start):
            if start == 2 and raw and float(raw) < 0:
                flag(frame, "negative notification excluded")
                excluded["negative_notifications"] += 1
                continue
            n = number(raw)
            if n is None:
                continue
            if v[i] is not None and v[i] != n:
                raise ValueError((frame["reference_date"], key, i, v[i], n))
            v[i] = n

    for r in table("cases_by_hz.csv"):
        f = current[r["date"]]
        if re.search("reconstructed|interpreted", r["notes"], re.I):
            excluded["inferred"] += 1
            flag(f, "inferred rows excluded")
            continue
        if "OpenAI" in r["notes"]:
            flag(f, "AI-assisted transcription in source")
        if "corrected" in r["notes"]:
            flag(f, "corrected source")
        key = match(r["province"], r["health_zone"], r["zone_id"])
        if not key:
            excluded["unlinked_cumulative"] += 1
            flag(f, "unlinked rows")
            continue
        put(f, key, 0, r["confirmed_cases"], r["confirmed_deaths"])
    for r in table("sitrep_daily_notifications.csv"):
        f = current[r["date"]]
        if "difference /" in r["source"]:
            excluded["ambiguous_daily"] += 1
            flag(f, "ambiguous differences excluded")
            continue
        level = r["admin_level"]
        key = (
            "COD"
            if level == "national"
            else (
                provinces.get(norm(r["province"]))
                if level == "province"
                else (
                    match(r["province"], r["health_zone"])
                    if level == "health_zone"
                    else None
                )
            )
        )
        if not key:
            excluded["unlinked_daily"] += 1
            flag(f, "unlinked notifications")
            continue
        put(f, key, 2, r["new_confirmed_cases"], r["new_confirmed_deaths"])
    for r in json.loads("".join(read("data/public_province_reports.json"))):
        f = current[r["reporting_date"]]
        if f["values"]["COD"][2] is None and r["new_confirmed"] is not None:
            f.setdefault("province_source_new", []).append("COD")
        put(f, "COD", 2, r["new_confirmed"], None)
        for row in r["provinces"]:
            key = provinces[norm(row["province"])]
            put(f, key, 0, row["confirmed"], row["deaths"])
            if f["values"][key][2] is None and row["new_confirmed"] is not None:
                f.setdefault("province_source_new", []).append(key)
            put(f, key, 2, row["new_confirmed"], None)
    months = collections.defaultdict(list)
    for d, f in sorted(current.items()):
        z = [
            v[0]
            for k, v in f["values"].items()
            if k != "COD" and k not in provinces.values() and v[0] != None
        ]
        if not z:
            flag(f, "no mapped cumulative rows")
        elif sum(z) != f["values"]["COD"][0]:
            flag(f, "zone sum differs from headline")
        f["quality_flag"] = " · ".join(f["quality_flag"]) or "secondary transcription"
        months[d[:7]].append(f)
    for m, part in months.items():
        write(m + ".json", part)
    forecast = json.loads("".join(read("data/short_term_ml_forecast.json")))
    write("links.json", crosswalk)
    index = dict(
        schema_version="replay-1",
        retrieved_on=args.date,
        snapshot_id=snapshot,
        sources=sources,
        inputs=hashes.copy(),
        excluded=dict(excluded),
        boundary_version="GRID3 v9.0",
        geography_level="country / health_zone / province",
        coordinate_reference_system="EPSG:4326",
        spatial_resolution="reported aggregate",
        spatial_representation="administrative_area",
        spatial_support=["country", "province", "health_zone"],
        value_kind="observed",
        unit="persons",
        review_status="automated checks only; historical boundaries unverified",
        model_inventory=dict(
            source_id="data/short_term_ml_forecast.json",
            model_id=forecast["method"],
            model_version=None,
            generated_at=forecast["updated_at"],
            forecast_origin=forecast["report_date"],
            validation_status=forecast["backtest"],
            spatial_support="national",
            time_resolution="weekly",
            published_in_replay=False,
        ),
        datasets=[
            dict(
                outbreak_id=EAST,
                dataset_id="andersen-east",
                disease_id="EVD",
                data_version=HIST,
                title="Eastern DRC · 2018–20",
                source_id="dataonly_ebolaDRC.csv",
                credit="Andersen Lab · WHO SitReps",
                time_resolution="Irregular weekly cutoffs",
                case_definition="Confirmed + probable",
                context_reports=context,
                aggregation_method="Reported net changes and their running sums across 29 listed zones. First interval starts at an unknown date.",
                indicators=["Net reported change", "Cumulative reported cases"],
                files=["east.json"],
            ),
            dict(
                outbreak_id=INSP,
                dataset_id="insp-2026",
                disease_id="BDBV",
                data_version=args.commit,
                title="DRC · 2026",
                source_id="data/public_report_summary.csv",
                credit="INSP SitReps · drc_mobility",
                time_resolution="Daily cutoffs with gaps",
                case_definition="Confirmed only",
                aggregation_method="Published totals and explicit 24h notifications only. Mapped rows may not sum to the headline.",
                indicators=[
                    "Cumulative confirmed cases",
                    "Cumulative confirmed deaths",
                    "New reports · 24h",
                    "New deaths · 24h",
                ],
                files=[m + ".json" for m in months],
            ),
        ],
    )
    last = current[max(current)]
    index["datasets"][1]["coverage"] = {
        "first": min(current),
        "length": len(current),
        "last": {k: last[k] for k in ["reference_date", "report_no", "reporting_date"]},
        "mapped": sum(
            any(
                k != "COD" and k not in provinces.values() and v[0] is not None
                for k, v in f["values"].items()
            )
            for f in current.values()
        ),
    }
    write("catalog.json", index)
    print("Historic/current frames", len(frames), len(current), "Excluded", excluded)
    print("Unmatched", [k for k, v in crosswalk.items() if not v[0]])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--database", type=Path, default=Path("_site/drc.sqlite"))
    p.add_argument("--historical", type=Path, default=Path("../historical"))
    p.add_argument("--dashboard", type=Path, default=Path("../legacy"))
    p.add_argument("--commit", default=CURRENT)
    p.add_argument("--date", required=True)
    p.add_argument("--output", type=Path, required=True)
    acquire(p.parse_args())
