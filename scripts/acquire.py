"""Acquire versioned primary inputs with pagination and byte hashes."""

import concurrent.futures
import datetime
import gzip
import hashlib
import json
from pathlib import Path
import re
import time
import requests
import ijson

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
RAW.mkdir(exist_ok=True, parents=True)


def get(url, params=None):
    for attempt in range(4):
        try:
            response = requests.get(url, params=params, timeout=180)
            response.raise_for_status()
            return response
        except requests.RequestException:
            if attempt == 3:
                raise
            time.sleep(2**attempt)


def grid(kind):
    url = f"https://services3.arcgis.com/BU6Aadhn6tbBEdyk/ArcGIS/rest/services/GRID3_COD_{kind}_v9_0/FeatureServer/0"
    path = RAW / (kind + ".geojson.gz")
    if path.exists():
        count = sum(
            1
            for _ in ijson.items(gzip.open(path, "rb"), "features.item", use_float=True)
        )
        return {
            "id": kind,
            "path": str(path.relative_to(ROOT)),
            "url": url,
            "version": "v9.0",
            "retrieved_on": "2026-12-11",
            "license": "CC-BY-4.0",
            "value_kind": "observed",
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "records": count,
        }
    meta = get(url, {"f": "json"}).json()
    (RAW / (kind + "-metadata.json")).write_text(json.dumps(meta))
    ids = get(
        url + "/query", {"where": "1=1", "returnIdsOnly": "true", "f": "json"}
    ).json()["objectIds"]
    batch_size = 150 if kind in {"health_zones", "health_areas"} else 2000

    def page(start):
        chunk = sorted(ids)[start : start + batch_size]
        result = get(
            url + "/query",
            {
                "where": f"OBJECTID >= {chunk[0]} AND OBJECTID <= {chunk[-1]}",
                "outFields": "*",
                "orderByFields": "OBJECTID ASC",
                "returnGeometry": "true",
                "outSR": "4326",
                "f": "geojson",
            },
        ).json()
        assert len(result["features"]) == len(chunk)
        print(kind, start + len(chunk), "/", len(ids), flush=True)
        return result["features"]

    with concurrent.futures.ThreadPoolExecutor(6) as executor:
        pages = list(executor.map(page, range(0, len(ids), batch_size)))
    features = [feature for page in pages for feature in page]
    assert len(features) == len(ids)
    raw = json.dumps(
        {"type": "FeatureCollection", "features": features},
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode()
    path.write_bytes(gzip.compress(raw, mtime=0))
    print(kind, len(features), flush=True)
    return {
        "id": kind,
        "path": str(path.relative_to(ROOT)),
        "url": url,
        "version": "v9.0",
        "retrieved_on": "2026-12-11",
        "license": "CC-BY-4.0",
        "value_kind": "observed",
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "records": len(features),
    }


def raster(url):
    path = RAW / url.rsplit("/", 1)[1]
    if not path.exists():
        path.write_bytes(get(url).content)
    print(path.name, path.stat().st_size, flush=True)
    return {
        "id": path.stem,
        "path": str(path.relative_to(ROOT)),
        "url": url,
        "version": "R2025A_UA_v1",
        "retrieved_on": "2026-12-11",
        "license": "CC-BY-4.0",
        "value_kind": "estimated",
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }


if __name__ == "__main__":
    for filename, url in [
        (
            "rwi.csv",
            "https://data.humdata.org/dataset/76f2a2ea-ba50-40f5-b79c-db95d668b843/resource/b5585f1a-9ef9-465e-a565-dbe53e9a69a0/download/cod_relative_wealth_index.csv",
        ),
        ("dhs-fr393.pdf", "https://www.dhsprogram.com/pubs/pdf/FR393/FR393.pdf"),
    ]:
        path = RAW / filename
        if not path.exists():
            path.write_bytes(get(url).content)
    html = get("https://hub.worldpop.org/geodata/summary?id=96303").text
    urls = sorted(
        set(
            re.findall(r'https[^"\s<>]+cod_[mf]_\d+_2025_CN_1km_R2025A_UA_v1.tif', html)
        )
    )
    assert len(urls) == 40, len(urls)
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        futures = [
            pool.submit(grid, kind)
            for kind in [
                "health_zones",
                "health_areas",
                "health_facilities",
                "settlement_names",
            ]
        ]
        futures += [pool.submit(raster, url) for url in urls]
        sources = [f.result() for f in concurrent.futures.as_completed(futures)]
    (ROOT / "data/phase2-sources.json").write_text(
        json.dumps(sorted(sources, key=lambda x: x["id"]), ensure_ascii=False, indent=2)
        + "\n"
    )
