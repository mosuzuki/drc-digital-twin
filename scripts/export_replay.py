"""Publish checked observations and a non-geographic raster rendering fixture."""

import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/replay"


def save(path, obj):
    raw = json.dumps(obj, separators=(",", ":"), allow_nan=False).encode()
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def fixture(out):
    # Moving graphics on a fictional island. No DRC data or transmission model.
    width, height = 80, 48
    start = dt.date(2000, 1, 1)
    files = []
    for day in range(40):
        t = day / 39
        stamp = str(start + dt.timedelta(days=day))
        members = []
        for member in (0, 1):
            cells = []
            for j in range(height):
                for i in range(width):
                    x = (i + 0.5) / width
                    y = (j + 0.5) / height
                    edge = (
                        ((x - 0.5) / 0.47) ** 2
                        + ((y - 0.5) / 0.44) ** 2
                        + 0.11 * math.sin(x * 23 + y * 18)
                        + 0.06 * math.cos(y * 14 - x * 26)
                    )
                    if edge > 1:
                        cells.append(None)
                    elif 0.63 < x < 0.70 and 0.28 < y < 0.40:
                        cells.append(-1)
                    else:
                        a = math.sin(math.pi * t)
                        dx = x - 0.22 - 0.54 * t
                        dy = y - 0.51 - 0.13 * math.sin(6 * t + member * 0.75)
                        r = 0.038 + 0.13 * a
                        z = 96 * a * math.exp(-(dx * dx + dy * dy * 0.57) / r**2)
                        z += (
                            52
                            * a
                            * a
                            * math.exp(
                                -((x - 0.67) ** 2 + (y - 0.66 + member * 0.13) ** 2)
                                / 0.009
                            )
                        )
                        cells.append(round(z, 2))
            lo = [
                v if v in (None, -1) else round(v * (0.62 + 0.12 * t), 2) for v in cells
            ]
            hi = [
                v if v in (None, -1) else round(v * (1.24 + 0.22 * t), 2) for v in cells
            ]
            members.append(dict(value=cells, lower_interval=lo, upper_interval=hi))
        path = out / f"island-{day:02}.json"
        digest = save(path, members)
        files.append(
            dict(
                reference_date=stamp,
                period_start=stamp,
                period_end=stamp,
                reporting_date=None,
                file=path.name,
                sha256=digest,
                phase="estimated" if day <= 23 else "forecast",
                totals=[
                    {
                        k: round(sum(x for x in a if x != None and x >= 0), 2)
                        for k, a in m.items()
                    }
                    for m in members
                ],
            )
        )
    save(
        out / "island.manifest.json",
        dict(
            schema_version="surface-1",
            outbreak_id="island",
            disease_id="none",
            dataset_id="illustration",
            data_version="1",
            source_id="graphics",
            source_url="https://github.com/mosuzuki/drc-digital-twin/blob/main/scripts/export_replay.py",
            value_kind="synthetic",
            quality_flag="Fictional geography and values",
            forecast_origin=files[23]["reference_date"],
            time_resolution="daily",
            geography_id="ISLAND",
            geography_level="grid",
            boundary_version="illustration-1",
            coordinate_reference_system="LOCAL",
            spatial_resolution="1 × 1 fictional units",
            spatial_representation="raster_surface",
            spatial_support="synthetic_geography",
            width=width,
            height=height,
            bounds=[0, 0, width, height],
            nodata=-1,
            indicator="Active infections",
            unit="persons per cell",
            aggregation_method="sum of available cells",
            generated_at="2026-12-12",
            validation_status="graphics test only",
            interval_type="scenario range",
            interval_level=None,
            ensemble_id="demo-pair",
            scale_max=155,
            models=[
                dict(
                    model_id="Illustration " + tag,
                    model_version="1",
                    model_output_id="art-" + tag,
                    ensemble_member_id=tag,
                )
                for tag in "AB"
            ],
            frames=files,
        ),
    )


def export(out):
    meta = json.loads((SOURCE / "catalog.json").read_text())
    profiles = json.loads((out / "virtual-drc.json").read_text())
    if meta["snapshot_id"] != profiles["contract"]["snapshot_id"]:
        raise ValueError("Recheck links for new Virtual DRC release")
    for f, digest in meta["inputs"].items():
        if hashlib.sha256((SOURCE / f).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Changed replay input {f}")
    for ds in meta["datasets"]:
        previous = None
        for file in ds["files"]:
            for frame in json.loads((SOURCE / file).read_text()):
                d = dt.date.fromisoformat(frame["reference_date"])
                if previous and d <= previous:
                    raise ValueError("Nonmonotone cutoffs")
                previous = d
                for key, values in frame["values"].items():
                    if key not in profiles["profiles"] or len(values) != len(
                        ds["indicators"]
                    ):
                        raise ValueError("Bad geography or indicator count")
                    if any(
                        v is not None
                        and (
                            type(v) != int
                            or (v < 0 and ds["indicators"][i] != "Net reported change")
                        )
                        for i, v in enumerate(values)
                    ):
                        raise ValueError("Invalid observation")
    target = out / "replay"
    target.mkdir()
    for f in ["catalog.json", *meta["inputs"]]:
        shutil.copyfile(SOURCE / f, target / f)
    fixture(target)
