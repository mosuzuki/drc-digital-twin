"""Disease evidence linked to regional context, without inferred case allocation."""
import hashlib
from datetime import date
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
CONTEXT={"COD-east-2018-2020":["Nord-Kivu","Sud-Kivu","Ituri"],
         "COD-equateur-2020":["Equateur"],"COD-northkivu-2021":["Nord-Kivu"]}


def export_study(out,profiles):
    path=ROOT/"modules/ebola/data/reports.json"
    evidence=json.loads(path.read_text())
    interim_path=ROOT/"data/phase4/ebola-interim.json"
    interim=json.loads(interim_path.read_text())
    interim.update(report_id="WHO-EQ-20200903",source_id="who-2020-interim",observation_start=None,
        observation_end=interim["data_as_of"],observation_period_type="cumulative at cutoff; onset interval unknown",
        revision_status="No verified supersession relation")
    sources={s["id"]:s for s in evidence["sources"]}
    sources["who-2020-interim"]={"id":"who-2020-interim","url":interim["source_url"],
        "sha256":interim["source_sha256"],"retrieved_on":interim["retrieved_on"]}
    ids={p["name"]:p["id"] for p in profiles.values() if p["level"]=="provinces"}
    records=[]
    for original in evidence["records"]+[interim]:
        r=dict(original)
        r.update(date_basis="reported cumulative burden",statistic="cumulative",unit="reported persons",
            source=sources[r["source_id"]],context_region_ids=[ids[n] for n in CONTEXT[r["outbreak_id"]]],
            geographic_unit="outbreak footprint; not individual current provinces",revision_of=r.get("revision_of"),
            linkage={"relationship":"context_only_not_case_allocation","historical_boundary_match":"unverified",
                "population_time_match":False,"rate_eligible":False,
                "reason":"Historical totals cannot be allocated to current regions or divided by WorldPop 2025"},
            independence="Publishers may share surveillance sources; not independent validation")
        records.append(r)
    bundle={"schema_version":"disease-evidence-1","disease":"ebola","records":records,
        "input_hashes":{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [path,interim_path]},
        "capabilities":{"context_lookup":True,"descriptive_report_comparison":True,"validated_forecasting":False,"causal_intervention_evaluation":False},
        "validation_requirements":["Matched historical geography and denominators","Onset/report definitions and ascertainment",
            "Independent or time-held-out observations","Intervention timing, coverage and confounding strategy"]}
    (out/"study.json").write_text(json.dumps(bundle,ensure_ascii=False,sort_keys=True)+"\n")


class EbolaStudy:
    def __init__(self,virtual_drc,evidence=None):
        self.drc=virtual_drc
        self.bundle=json.loads(Path(evidence or virtual_drc.path.parent/"study.json").read_text())
        if self.bundle["schema_version"]!="disease-evidence-1":
            raise ValueError("Unknown evidence contract")

    def reports(self,outbreak_id=None,*,region_id=None,available_as_of=None):
        if available_as_of is not None:
            available_as_of = date.fromisoformat(available_as_of).isoformat()
        if region_id:
            p=self.drc.profile(region_id)
            while p["level"] not in {"provinces","country"}:
                p=self.drc.profile(p["parent_id"])
            region_id=p["id"]
        rows=[]
        for r in self.bundle["records"]:
            if outbreak_id and r["outbreak_id"]!=outbreak_id:continue
            if region_id and region_id!="COD" and region_id not in r["context_region_ids"]:continue
            if available_as_of and (not r.get("reported_on") or r["reported_on"]>available_as_of):continue
            rows.append(r.copy())
        return rows

    def context(self,report_id):
        r=next((r for r in self.bundle["records"] if r["report_id"]==report_id),None)
        if r is None:raise KeyError(report_id)
        return {"report":r,"regions":[self.drc.profile(i) for i in r["context_region_ids"]],"linkage":r["linkage"]}

    def incidence_rate(self,report_id):
        self.context(report_id)
        raise ValueError("Not eligible: historical geography/time mismatch; cumulative reports are not onset incidence")
