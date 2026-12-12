"""Score ensemble distributions before display rounding. Run with DAPPER env."""

import base64, hashlib, json, sys, zlib
from pathlib import Path
import numpy as np


def rmse(x):
    return np.sqrt(np.mean(x * x))


def evaluate(truth, held, prior, draws, weights):
    assert draws.shape[::2] == truth.shape == (120, 40)
    assert weights.shape == draws.shape[:2] and np.all(weights >= 0)
    assert np.allclose(weights.sum(1), 1)
    mean = (draws * weights[:, :, None]).sum(1)
    order = draws.argsort(axis=1)
    x = np.take_along_axis(draws, order, axis=1)
    p = np.take_along_axis(weights[:, :, None], order, axis=1)
    c = p.cumsum(axis=1)

    def quantile(q):
        return np.take_along_axis(x, (c >= q).argmax(1)[:, None], axis=1)[:, 0]

    lo, hi = quantile(0.05), quantile(0.95)
    # Empirical CRPS, exact weighted half pairwise term via sorted cumulative masses.
    crps = (p * (abs(x - truth[:, None]) - x * (2 * c - p - 1))).sum(1)
    e = mean - truth
    scores = dict(
        prior=rmse(prior - truth),
        rmse=rmse(e),
        mae=abs(e).mean(),
        crps=crps.mean(),
        width=(hi - lo).mean(),
        coverage=((truth >= lo) & (truth <= hi)).mean(),
        blind=rmse(e[:, 1::2]),
        held=rmse(mean[:, 1::2] - held),
    )
    return scores, dict(mean=mean, lo=lo, hi=hi, prior=prior)


def compact(a):
    assert np.isfinite(a).all()
    return np.rint(a * 100).astype(int).tolist()


def digest(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def publish(src, dst):
    dst.mkdir(parents=True, exist_ok=True)
    config = json.loads((src / "config.json").read_text())
    pilot = json.loads((src / "pilot.json").read_text())
    config["runs"].update(pilot.pop("runs"))
    config.update(pilot=pilot, trainHash=digest(np.load(src / "train.npy")))
    for case in config["cases"]:
        for seed in config["test"]:
            key = f"{case}-{seed}"
            sample = np.load(src / f"{key}.npz")
            truth = sample["truth"]
            view = dict(
                truth=compact(truth),
                sites=sample["sites"].tolist(),
                obs=compact(sample["measurements"][-120:]),
                held=compact(sample["held"]),
            )
            for method in ["enkf", "enks", "pf", "sda"]:
                run = f"{key}-{method}"
                with np.load(src / f"{run}.npz") as ensemble:
                    scores, fields = evaluate(truth, sample["held"], **ensemble)
                    scores.update(
                        {name + "Hash": digest(ensemble[name]) for name in ensemble}
                    )
                config["runs"][run].update(scores)
                view[method] = {k: compact(a) for k, a in fields.items()}
            if seed == 701:
                raw = json.dumps(view, separators=(",", ":")).encode()
                (dst / (case + ".b64")).write_bytes(
                    base64.b64encode(zlib.compress(raw, 9))
                )
    (dst / "scores.json").write_text(
        json.dumps(config, indent=2, default=float, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    publish(Path(sys.argv[1]), Path(sys.argv[2]))
