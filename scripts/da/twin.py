"""Run with the DAPPER environment. No DRC input, no network access."""

import sys, time, resource, json
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import dapper as d
import dapper.da_methods as da
import dapper.mods as mods
from dapper.mods.Lorenz96.bocquet2010_m40 import HMM

d.rc.progbar = False
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
BURN, END, STEPS = 400, 520, 524
CASES = dict(
    standard=(2, 1.5, 1.5),
    sparse=(4, 1.5, 1.5),
    noisy=(2, 3.0, 3.0),
    overconfident=(2, 3.0, 1.5),
)
TRAIN = list(range(101, 113))
TEST = [701, 702, 703]


def run_reference():
    d.set_seed(42)
    x, y = HMM.simulate()
    xp = da.EnKF_N(N=24, rot=True, infl=1.01)
    xp.assimilate(HMM, x, y)
    xp.stats.average_in_time()
    return str(xp.avrgs.err.rms.a)


class Recorder:
    """DAPPER 1.9.0 stats adapter. Only retain the evaluation window."""

    def __init__(self, smoothed):
        for key in ["trHK", "N_eff", "resmpl"]:
            setattr(self, key, SimpleNamespace(a=np.zeros(STEPS)))
        self.result = {}
        self.target = "s" if smoothed else "a"

    def assess(self, k, ko=None, faus=None, E=None, w=None):
        if ko is None or not BURN <= ko < END:
            return
        if (faus or "a") not in ["f", self.target]:
            return
        p = np.full(len(E), 1 / len(E)) if w is None else w.copy()
        if faus == "f":
            self.result.setdefault("prior", []).append(p @ E)
        else:
            self.result.setdefault("draws", []).append(E.copy())
            self.result.setdefault("weights", []).append(p)


def simulate(seed):
    d.set_seed(seed)
    return HMM.simulate()[0][1:]


if __name__ == "__main__":
    assert not set(TRAIN) & set(TEST)
    np.save(OUT / "train.npy", np.stack([simulate(s)[BURN:] for s in TRAIN]))
    config = dict(
        train=TRAIN, test=TEST, cases=CASES, reference=run_reference(), runs={}
    )
    for seed in TEST:
        truth = simulate(seed)[:STEPS]
        noise = np.random.default_rng(seed + 1000).standard_normal(truth.shape)
        for case, (stride, actual, assumed) in CASES.items():
            sites = np.arange(0, 40, stride)
            noisy = truth + actual * noise
            obs = mods.Operator(**mods.partial_Id_Obs(40, sites), noise=assumed**2)
            hmm = mods.HiddenMarkovModel(
                HMM.Dyn,
                obs,
                mods.Chronology(0.05, dko=1, Ko=STEPS - 1, BurnIn=20),
                HMM.X0,
            )
            stem = f"{case}-{seed}"
            np.savez(
                OUT / f"{stem}.npz",
                truth=truth[BURN:END],
                held=noisy[BURN:END, 1::2],
                sites=sites,
                measurements=noisy[:END, sites],
                assumed=assumed,
            )
            for method, xp in dict(
                enkf=da.EnKF("Sqrt", N=32, infl=1.04),
                enks=da.EnKS("Sqrt", N=32, Lag=4, infl=1.04),
                pf=da.PartFilt(N=256, NER=0.2, reg=1.2),
            ).items():
                d.set_seed(seed + 2000)
                xp.stats = Recorder(method == "enks")
                start = time.perf_counter()
                xp._assimilate(hmm, None, noisy[:, sites])
                key = f"{stem}-{method}"
                config["runs"][key] = dict(
                    seconds=time.perf_counter() - start,
                    rssMiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                )
                assert all(len(x) == 120 for x in xp.stats.result.values())
                np.savez(OUT / f"{key}.npz", **xp.stats.result)
    (OUT / "config.json").write_text(json.dumps(config))
