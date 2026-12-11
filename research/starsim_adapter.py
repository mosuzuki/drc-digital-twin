"""Thin synthetic-input adapter. Dynamics, networks and repeats are implemented by Starsim."""
import hashlib
import importlib.metadata
import json
import math
import platform
import resource
import time
from pathlib import Path
from virtual_drc.contracts import validate_cohorts
VERSION="starsim-adapter-1"
PIN="3.7.4"


def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def validate(region):
    validate_cohorts(region)
    if region.get("schema_version")!="cohort-1" or region.get("value_kind")!="synthetic":
        raise ValueError("Pilot accepts explicit synthetic cohort-1 only; real DRC modelling needs a reviewed study")
    keys=set()
    for c in region["cohorts"]:
        key=(c["sex"],c["age_start"])
        if key in keys or c["sex"] not in {"f","m"}:raise ValueError("Duplicate or invalid stratum")
        keys.add(key)
        if type(c["count"]) is not int or c["count"]<0:raise ValueError("Counts must be nonnegative integers; no silent rounding")
        if c["age_end_exclusive"] is None or not 0<=c["age_start"]<c["age_end_exclusive"]<=120:
            raise ValueError("Pilot requires finite explicit age bands")
    if not 1<=sum(c["count"] for c in region["cohorts"])<=5000:raise ValueError("Pilot population limit is 1–5000 per region")


def run(config):
    import numpy as np
    import starsim as ss
    if ss.__version__!=PIN:raise RuntimeError(f"Use Starsim {PIN}, got {ss.__version__}")
    regions=config["regions"]
    if not regions or len({r["region_id"] for r in regions})!=len(regions):raise ValueError("Unique nonempty regions required")
    for r in regions:validate(r)
    seeds,scenarios,days=config["seeds"],config["scenarios"],config["days"]
    if type(days) is not int or not 1<=days<=100:raise ValueError("Duration limit 1–100 days")
    if not seeds or len(set(seeds))!=len(seeds) or any(type(s) is not int or not 0<=s<2**31 for s in seeds):raise ValueError("Unique nonnegative integer seeds required")
    if not scenarios or len({s['id'] for s in scenarios})!=len(scenarios):raise ValueError("Unique scenarios required")
    if len(regions)*len(seeds)*len(scenarios)>60:raise ValueError("Maximum 60 runs")
    sims,inputs=[],[]
    start=time.perf_counter()
    for r in regions:
        ages=np.concatenate([np.full(c["count"],(c["age_start"]+c["age_end_exclusive"])/2) for c in r["cohorts"]])
        female=np.concatenate([np.full(c["count"],c["sex"]=="f",dtype=bool) for c in r["cohorts"]])
        for scenario in scenarios:
            beta=scenario["beta_per_day"]
            if isinstance(beta,bool) or not math.isfinite(beta) or not 0<=beta<=1:raise ValueError("Invalid beta")
            for seed in seeds:
                stream_seed=int(digest([r["region_id"],seed])[:8],16)%(2**31)
                people=ss.People(len(ages));people.age.default=ages.copy();people.female.default=female.copy()
                sim=ss.Sim(people=people,diseases=ss.SIR(beta=ss.perday(beta),init_prev=0.05,dur_inf=ss.days(7),p_death=0),
                    networks=ss.RandomNet(n_contacts=6,dur=ss.days(1)),start="2000-01-01",dur=ss.days(days),
                    dt=ss.days(1),use_aging=False,rand_seed=stream_seed,verbose=0,label=f"{r['region_id']}/{scenario['id']}/{seed}")
                sim.init()
                if not np.array_equal(sim.people.age.values,ages) or not np.array_equal(sim.people.female.values,female):
                    raise AssertionError("Input attributes not transferred exactly")
                sims.append(sim)
                inputs.append({"region_id":r["region_id"],"scenario":scenario["id"],"seed":seed,"rng_seed":stream_seed,
                    "population":len(ages),"input_hash":digest(r),"input_attributes_verified":True,
                    "female_count":int(female.sum()),"beta_per_day":beta})
    init_seconds=time.perf_counter()-start
    start=time.perf_counter()
    multi=ss.MultiSim(sims)
    multi.run(parallel=False,reseed=False,shrink=False)
    compute_seconds=time.perf_counter()-start
    runs=[]
    for sim,meta in zip(multi.sims,inputs):
        res=sim.results.sir
        trajectory=[{"day":i,"susceptible":int(s),"infected":int(inf),"recovered":int(rec)}
            for i,(s,inf,rec) in enumerate(zip(res.n_susceptible.values,res.n_infected.values,res.n_recovered.values))]
        if not all(sum(row[k] for k in ("susceptible","infected","recovered"))==meta["population"] for row in trajectory):
            raise AssertionError("Population conservation failed")
        scientific=dict(meta,trajectory=trajectory,model_version=PIN,adapter_version=VERSION)
        runs.append(dict(scientific,run_id=digest(scientific)[:20],output_hash=digest(trajectory)))
    return {"schema_version":"experiment-1","engine":"Starsim","engine_version":PIN,"adapter_version":VERSION,
        "input_kind":"synthetic","result_kind":"model_output","config":config,"input_hash":digest(config),
        "runs":runs,"scientific_hash":digest(runs),
        "assumptions":["Independent hypothetical regions; no inter-region mobility","Homogeneous random contacts; no household structure",
            "Band midpoint ages; age and sex transferred but no age/sex effects in SIR","Six contacts, 5% initial prevalence, 7-day infection, no disease deaths",
            "Synthetic beta assumptions; not interventions or Ebola calibration","Context fields are metadata, not causal parameters"],
        "uncertainty":"Seed variation conditional on fixed synthetic inputs; not empirical confidence intervals",
        "performance":{"initialization_seconds":init_seconds,"compute_seconds":compute_seconds,
            "peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"parallel":False,
            "note":"Linux process high-water RSS; initialization may include JIT; not a national-scale benchmark"},
        "environment":{"python":platform.python_version(),"platform":platform.platform(),
            "packages":{p:importlib.metadata.version(p) for p in ["starsim","numpy","numba","scipy","sciris"]},
            "adapter_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}}
