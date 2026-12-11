"""Derive auditable model comparisons and public DHS table transcriptions."""

import gzip, hashlib, json, re, unicodedata
from pathlib import Path
import numpy as np
import rasterio

ROOT = Path(__file__).resolve().parents[1]


def norm(s):
    return re.sub(
        "[^a-z0-9]",
        "",
        unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower(),
    )


def run():
    sources = json.loads((ROOT / "data/phase3/sources.json").read_text())
    for s in sources:
        assert (
            hashlib.sha256((ROOT / s["path"]).read_bytes()).hexdigest() == s["sha256"]
        )
    d = json.loads(
        gzip.decompress((ROOT / "data/phase2-snapshot.json.gz").read_bytes())
    )
    provinces = {norm(p["name"]): p for p in d["provinces"]}
    comparison = []
    for s in sources:
        if not s["path"].endswith(".tif"):
            continue
        name = s["id"].removeprefix("grid3-")
        p = provinces[norm(name)]
        with rasterio.open(ROOT / s["path"]) as ds:
            total = 0.0
            cells = 0
            for _, window in ds.block_windows(1):
                a = ds.read(1, window=window, masked=True)
                assert not np.any(a.compressed() < 0)
                total += float(a.filled(0).sum(dtype=np.float64))
                cells += int(a.count())
            resolution = list(ds.res)
        year = (
            2022
            if name in ["Equateur", "Kwilu", "Lomami", "Maniema", "Sankuru"]
            else 2024 if name in ["Kasai_Oriental", "Mai_Ndombe"] else 2023
        )
        wp = sum(p["population"])
        comparison.append(
            dict(
                province=p["name"],
                province_id=p["id"],
                grid3_reference_year=year,
                grid3_population=total,
                worldpop_reference_year=2025,
                worldpop_population=wp,
                relative_difference_percent=100 * (wp - total) / total,
                grid3_valid_cells=cells,
                grid3_resolution_degrees=resolution,
                grid3_source=s["id"],
            )
        )
    comparison.sort(key=lambda x: x["province"])
    data = dict(
        schema_version=1,
        value_kind="estimated",
        grid3_version="4.4",
        grid3_release_date="2025-12-22",
        grid3_boundary_version="8.0",
        worldpop_version="R2025A-UA-v1",
        worldpop_aggregation_boundary_version="GRID3-9.0",
        provinces=comparison,
        grid3_mixed_year_total=sum(r["grid3_population"] for r in comparison),
        worldpop_assigned_total=sum(r["worldpop_population"] for r in comparison),
        limitations=[
            "GRID3 totals sum province rasters on v8.0 support; WorldPop uses v9.0 health-area cell-centre assignment.",
            "Reference years differ. Differences cannot be attributed to accuracy or model method alone.",
            "GRID3 is also produced by WorldPop; products are not independent validations.",
            "Unsettled or out-of-boundary cells are NoData in GRID3; NoData are not measured zero.",
            "GRID3 cell uncertainty is available upstream; covariance is unavailable, so no summed confidence interval is asserted.",
        ],
    )
    (ROOT / "data/phase3/population-comparison.json").write_text(
        json.dumps(data, indent=2) + "\n"
    )
    dhs_source = next(s for s in d["sources"] if "dhs" in s["id"])
    ages = ["0–4"] + [f"{i}–{i+4}" for i in range(5, 80, 5)] + ["80+"]
    dhs = dict(
        schema_version=1,
        source=dhs_source,
        value_kind="observed",
        survey_period="2023–2024",
        extraction="Manual transcription checked against the rendered table and pdftotext layout; no microdata obtained.",
        age_sex=dict(
            table="2.7",
            printed_page=21,
            universe="de facto household population",
            age_groups=ages,
            male_percent=[
                17.6,
                17.5,
                16,
                10.7,
                7,
                5.1,
                4.4,
                4.6,
                3.8,
                2.9,
                2.6,
                2,
                2.6,
                1.5,
                0.8,
                0.5,
                0.4,
            ],
            female_percent=[
                15.4,
                16.4,
                15.5,
                9.9,
                8.3,
                6.3,
                5.2,
                5.1,
                3.5,
                2.8,
                3.9,
                2.4,
                2,
                1.4,
                0.9,
                0.5,
                0.4,
            ],
            male_unknown=0.1,
            female_unknown=0,
            male_sample_count=66479,
            female_sample_count=70706,
        ),
        households=dict(
            table="2.8",
            printed_page=22,
            universe="de jure usual residents",
            sample_households=26347,
            mean_size=5.3,
            size_categories=list(range(1, 9)) + ["9+"],
            size_percent=d["households"]["percent"],
            female_head_percent=28.0,
            urban_female_head_percent=32.1,
            rural_female_head_percent=25.7,
            households_with_double_orphans_percent=2.5,
            households_with_single_orphans_percent=12.8,
            households_with_children_not_living_with_a_biological_parent_percent=26.0,
            households_with_orphans_or_children_not_living_with_a_biological_parent_percent=31.2,
        ),
        limitations=[
            "Published rounded percentages and survey estimates, not census counts.",
            "Age-sex table and household-size table use different residency universes.",
            "Household size by head sex by member age is unavailable; no joint table is inferred.",
            "Female-headed household percentage is held out as a diagnostic, not fitted.",
        ],
    )
    p = d["households"]["percent"]
    dhs["households"]["implied_9plus_mean_if_rounded_margins_exact"] = (
        5.3 * sum(p) - sum((i + 1) * x for i, x in enumerate(p[:-1]))
    ) / p[-1]
    dhs["worldpop_age_comparison"] = []
    for sex, label in [("m", "male"), ("f", "female")]:
        wp = []
        for start in range(0, 81, 5):
            wp.append(
                sum(
                    v
                    for v, s in zip(d["national"], d["strata"])
                    if s["sex"] == sex
                    and (
                        s["age_start"] >= 80
                        if start == 80
                        else start <= s["age_start"] < start + 5
                    )
                )
            )
        wp = [100 * x / sum(wp) for x in wp]
        survey = dhs["age_sex"][label + "_percent"]
        dhs["worldpop_age_comparison"].append(
            dict(
                sex=sex,
                worldpop_percent=wp,
                dhs_percent=survey,
                max_absolute_difference_pp=max(abs(a - b) for a, b in zip(wp, survey)),
            )
        )
    (ROOT / "data/phase3/dhs-controls.json").write_text(
        json.dumps(dhs, indent=2) + "\n"
    )
    print(
        "GRID3 mixed-year population",
        data["grid3_mixed_year_total"],
        "WorldPop assigned",
        data["worldpop_assigned_total"],
    )


if __name__ == "__main__":
    run()
