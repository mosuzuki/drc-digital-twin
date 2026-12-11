import json
import sqlite3
from pathlib import Path
from .contracts import validate_cohorts


class VirtualDRC:
    """Standard-library SDK. One self-contained SQLite database; no engine dependency."""
    def __init__(self, database):
        self.path = Path(database).resolve()
        self.db = sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True)
        self.db.row_factory = sqlite3.Row
        self.metadata = self._metadata("contract")
        self.definitions = self._metadata("definitions")
        if self.metadata["schema_version"] != "virtual-drc-1":
            raise ValueError("Unsupported Virtual DRC contract")

    def _metadata(self, key):
        row = self.db.execute("SELECT value_json FROM virtual_metadata WHERE key=?", (key,)).fetchone()
        if row is None:
            raise ValueError(f"Missing metadata: {key}; run scripts/build.py")
        return json.loads(row[0])

    def close(self):
        self.db.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def regions(self, level="zones", province=None, parent_id=None):
        if level not in {"country", "provinces", "zones", "areas"}:
            raise ValueError("Unknown geographic level")
        sql = "SELECT id,level,name,province,parent_id FROM region_profile WHERE level=?"
        params = [level]
        for key, value in [("province", province), ("parent_id", parent_id)]:
            if value is not None:
                sql += f" AND {key}=?"
                params.append(value)
        return [dict(r) for r in self.db.execute(sql + " ORDER BY name,id", params)]

    def profile(self, region_id):
        row = self.db.execute("SELECT profile_json FROM region_profile WHERE id=?", (region_id,)).fetchone()
        if row is None:
            raise KeyError(region_id)
        result = json.loads(row[0])
        result["indicators"] = {k: dict(self.definitions[k], value=v,
            missing_reason="not_available_at_this_support" if v is None else None)
            for k, v in result["metrics"].items()}
        return result

    def geometry(self, region_id):
        self.profile(region_id)
        r = self.db.execute("SELECT geometry_json FROM geography WHERE id=?", (region_id,)).fetchone()
        return {"geometry":json.loads(r[0]) if r[0] else None, "role":"display",
                "boundary_version":self.profile(region_id)["boundary_version"],
                "limitation":"Generalized polygons; original precision required for boundary analysis"}

    def cohorts(self, region_id, *, sex=None, year=2025, model="WorldPop-R2025A", age_start=None):
        p = self.profile(region_id)
        if model != "WorldPop-R2025A" or year != 2025:
            raise ValueError("Age-sex cohorts available only for WorldPop 2025; no interpolation")
        if sex is not None and sex not in {"f", "m"}:
            raise ValueError("sex must be f, m or None (source categories)")
        sql = "SELECT sex,age_start,value,source_id FROM population WHERE geography_id=? AND year=?"
        params = [region_id, year]
        for key, value in [("sex",sex),("age_start",age_start)]:
            if value is not None:
                sql += f" AND {key}=?"
                params.append(value)
        rows = []
        for r in self.db.execute(sql + " ORDER BY sex,age_start", params):
            a = r["age_start"]
            rows.append({"sex":r["sex"], "age_start":a,
                         "age_end_exclusive":1 if a == 0 else 5 if a == 1 else None if a == 90 else a+5,
                         "count":r["value"], "source_id":r["source_id"]})
        return validate_cohorts({"schema_version":"cohort-1", "region_id":region_id, "snapshot_id":self.metadata["snapshot_id"],
                "reference_year":year, "population_model":model, "value_kind":"estimated", "unit":"persons",
                "boundary_version":p["boundary_version"], "cohorts":rows,
                "method":"1 km raster cell-centre allocation; unassigned cells retained nationally",
                "uncertainty":"Model expectations, not enumerated persons; intervals unavailable"})

    def aggregate(self, region_ids):
        ids = list(region_ids)
        if not ids or len(ids) != len(set(ids)):
            raise ValueError("Supply nonempty unique IDs")
        if len({self.profile(i)["level"] for i in ids}) != 1:
            raise ValueError("Mixed geographic levels would double-count population")
        totals = {}
        for i in ids:
            for c in self.cohorts(i)["cohorts"]:
                key = (c["sex"],c["age_start"],c["age_end_exclusive"])
                totals[key] = totals.get(key,0) + c["count"]
        rows = [dict(sex=k[0],age_start=k[1],age_end_exclusive=k[2],count=v) for k,v in sorted(totals.items())]
        return {"region_ids":ids,"reference_year":2025,"value_kind":"estimated","population_model":"WorldPop-R2025A",
                "snapshot_id":self.metadata["snapshot_id"],"population":sum(r["count"] for r in rows),"cohorts":rows,
                "limitation":"Assigned counts only; no RWI averaging or independent uncertainty interval"}

    def population_estimates(self, region_id):
        self.profile(region_id)
        return [json.loads(r[0]) for r in self.db.execute(
            "SELECT metadata_json FROM population_estimate WHERE geography_id=? ORDER BY model",(region_id,))]

    def compare_population(self, region_id):
        rows = self.population_estimates(region_id)
        by = {r["model"]:r for r in rows}
        a,b = by.get("WorldPop-R2025A"),by.get("GRID3-v4.4")
        return {"region_id":region_id,"estimates":rows,"difference":a["value"]-b["value"] if a and b else None,
                "comparable_same_support":False,
                "limitation":"Different years, spatial supports and methods; not population change or truth error"}

    def sources(self):
        return self._metadata("sources")

    def quality(self, region_id=None):
        return self.profile(region_id)["quality"] if region_id else self._metadata("quality")

    def household_statistics(self):
        return self._metadata("households")
