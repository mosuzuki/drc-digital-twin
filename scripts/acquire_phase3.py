"""Fetch versioned GRID3 population rasters and official historical reports."""

import concurrent.futures, hashlib, json, re, time
from pathlib import Path
from datetime import datetime, timezone
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/phase3"
RAW.mkdir(parents=True, exist_ok=True)
BASE = "https://data.worldpop.org/repo/wopr/COD/population/v4.4/"
PROVINCES = "Bas_Uele Equateur Haut_Katanga Haut_Lomami Haut_Uele Ituri Kasai Kasai_Central Kasai_Oriental Kinshasa Kongo_Central Kwango Kwilu Lomami Lualaba Mai_Ndombe Maniema Mongala Nord_Kivu Nord_Ubangi Sankuru Sud_Kivu Sud_Ubangi Tanganyika Tshopo Tshuapa".split()
REPORTS = [
    ("who-2018-2020", "https://www.who.int/emergencies/situations/Ebola-2019-drc-"),
    (
        "who-2020",
        "https://www.who.int/emergencies/disease-outbreak-news/item/ebola-virus-disease-democratic-republic-of-the-congo-draft",
    ),
    (
        "who-2021",
        "https://www.who.int/emergencies/disease-outbreak-news/item/2021-DON325",
    ),
    ("cdc-history", "https://www.cdc.gov/ebola/outbreaks/"),
    (
        "ukhsa-history",
        "https://www.gov.uk/guidance/ebola-and-marburg-haemorrhagic-fevers-outbreaks-and-case-locations",
    ),
]
LOCK = ROOT / "data/phase3/sources.json"
PREVIOUS = {s["path"]: s for s in json.loads(LOCK.read_text())} if LOCK.exists() else {}
EXPECTED = (
    {s["path"]: s["sha256"] for s in json.loads(LOCK.read_text())}
    if LOCK.exists()
    else {}
)


def fetch(item):
    name, url, version, kind, license = item
    p = RAW / name
    if not p.exists():
        for attempt in range(3):
            try:
                r = requests.get(url, timeout=120)
                r.raise_for_status()
                p.write_bytes(r.content)
                break
            except requests.RequestException:
                if attempt == 2:
                    raise
                time.sleep(2)
    sha = hashlib.sha256(p.read_bytes()).hexdigest()
    if (
        str(p.relative_to(ROOT)) in EXPECTED
        and EXPECTED[str(p.relative_to(ROOT))] != sha
    ):
        raise ValueError("Source bytes differ from lock: " + name)
    print(name, p.stat().st_size, flush=True)
    if str(p.relative_to(ROOT)) in PREVIOUS:
        return PREVIOUS[str(p.relative_to(ROOT))]
    retrieved = datetime.now(timezone.utc).date().isoformat()
    return dict(
        id=p.stem,
        path=str(p.relative_to(ROOT)),
        url=url,
        version=("retrieved-" + retrieved) if kind == "observed" else version,
        value_kind=kind,
        license=license,
        retrieved_on=retrieved,
        sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
        bytes=p.stat().st_size,
    )


def run():
    jobs = [
        (
            f"grid3-{p}.tif",
            BASE
            + f"Province/{p}/COD_{p}_province_population_v4.4_gridded/COD_{p}_province_population_v4_4_gridded.tif",
            "v4.4",
            "estimated",
            "CC-BY-4.0",
        )
        for p in PROVINCES
    ]
    jobs += [
        (
            "grid3-readme.pdf",
            BASE + "COD_population_v4_4_README.pdf",
            "v4.4",
            "metadata",
            "CC-BY-4.0",
        )
    ]
    jobs += [
        (
            name + ".html",
            url,
            "retrieved-2026-12-11",
            "observed",
            (
                "WHO terms"
                if name.startswith("who")
                else (
                    "US government public information"
                    if name.startswith("cdc")
                    else "Open Government Licence v3.0"
                )
            ),
        )
        for name, url in REPORTS
    ]
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        records = list(pool.map(fetch, jobs))
    (ROOT / "data/phase3/sources.json").write_text(json.dumps(records, indent=2) + "\n")


if __name__ == "__main__":
    run()
