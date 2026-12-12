"""Read compressed-by-column observation frames in long form, against one SDK release."""

from pathlib import Path
import json
import hashlib


class Replay:
    def __init__(self, drc, directory=None):
        self.drc = drc
        self.root = Path(directory or drc.path.parent / "replay")
        self.meta = json.loads((self.root / "catalog.json").read_text())
        if (
            self.meta["schema_version"] != "replay-1"
            or self.meta["snapshot_id"] != drc.metadata["snapshot_id"]
        ):
            raise ValueError("Incompatible observation release")

    def records(self, outbreak_id, geography_id=None, indicator=None):
        ds = next(
            (d for d in self.meta["datasets"] if d["outbreak_id"] == outbreak_id), None
        )
        if not ds:
            raise KeyError(outbreak_id)
        if indicator and indicator not in ds["indicators"]:
            raise KeyError(indicator)
        if geography_id is not None:
            self.drc.profile(geography_id)
        base = {
            k: v
            for k, v in ds.items()
            if k not in ("files", "indicators", "coverage", "context_reports")
        }
        for k in (
            "coordinate_reference_system",
            "boundary_version",
            "value_kind",
            "spatial_resolution",
            "spatial_representation",
            "unit",
        ):
            base[k] = self.meta[k]
        base.update(
            {
                k: None
                for k in (
                    "model_id",
                    "model_version",
                    "model_output_id",
                    "generated_at",
                    "forecast_origin",
                    "lower_interval",
                    "upper_interval",
                    "interval_type",
                    "interval_level",
                    "ensemble_id",
                    "ensemble_member_id",
                )
            }
        )
        base["validation_status"] = self.meta["review_status"]
        profiles = {}
        for file in ds["files"]:
            raw = (self.root / file).read_bytes()
            if hashlib.sha256(raw).hexdigest() != self.meta["inputs"][file]:
                raise ValueError("Frame checksum")
            for f in json.loads(raw):
                fields = {
                    k: v
                    for k, v in f.items()
                    if k not in ("values", "province_source_new")
                }
                for key in ([geography_id] if geography_id else f["values"]):
                    if key not in profiles:
                        profiles[key] = self.drc.profile(key)["level"]
                    level = profiles[key]
                    support = {
                        "country": "country",
                        "provinces": "province",
                        "areas": "health_area",
                        "zones": "health_zone",
                    }[level]
                    for i, name in enumerate(ds["indicators"]):
                        if indicator and name != indicator:
                            continue
                        source = ds["source_id"]
                        if ds["dataset_id"] == "insp-2026":
                            if level == "zones":
                                source = "data/cases_by_hz.csv"
                            if level == "provinces":
                                source = "data/public_province_reports.json"
                            if i >= 2:
                                source = "data/sitrep_daily_notifications.csv"
                            if i == 2 and key in f.get("province_source_new", []):
                                source = "data/public_province_reports.json"
                        if ds["dataset_id"] == "andersen-east":
                            fields["period_start"] = (
                                None if i == 1 else f["period_start"]
                            )
                        value = f["values"].get(key, [None] * len(ds["indicators"]))[i]
                        yield dict(
                            {**base, "source_id": source},
                            **fields,
                            geography_id=key,
                            geography_level=level,
                            spatial_support=support,
                            indicator=name,
                            value=value,
                            missing=value is None,
                            source_url=self.meta["sources"][source]["source_url"],
                            source_table=source,
                            time_basis=(
                                ("reported change" if i == 0 else "cumulative")
                                if ds["dataset_id"] == "andersen-east"
                                else ("24h notification" if i >= 2 else "cumulative")
                            ),
                        )
