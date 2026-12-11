"""Compute repeatable benchmark results separately from the website."""

import gzip, json, sys, time, statistics, argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from research.synthetic import generate, ipf, digest


def run(households=1000, seeds=10, tails=(9, 11, 14), output=None):
    output = Path(output) if output else ROOT / "data/phase3"
    output.mkdir(parents=True, exist_ok=True)
    if seeds < 2:
        raise ValueError("At least two seeds are required for variability estimates")
    raw = (ROOT / "data/phase2-snapshot.json.gz").read_bytes()
    import hashlib

    data = json.loads(gzip.decompress(raw))
    data["input_hash"] = hashlib.sha256(raw).hexdigest()
    runs = []
    samples = []
    timings = []
    for tail in tails:
        for seed in range(seeds):
            start = time.perf_counter()
            result = generate(data, households, seed, tail)
            elapsed = time.perf_counter() - start
            identity = digest(result["config"])[:16]
            runs.append(
                {
                    "run_id": identity,
                    "config": result["config"],
                    "metrics": result["metrics"],
                    "output_sha256": digest(result),
                }
            )
            timings.append(
                {
                    "run_id": identity,
                    "seconds": elapsed,
                    "json_bytes": len(json.dumps(result).encode()),
                    "people": len(result["people"]),
                }
            )
            if seed == 0:
                samples.append(dict(result, run_id=identity))
    truth = [[450, 550], [600, 400], [300, 700]]
    row = [sum(r) for r in truth]
    col = [sum(r[j] for r in truth) for j in range(2)]
    fits = []
    for name, seed in [
        ("independent_seed", [[1, 1], [1, 1], [1, 1]]),
        ("known_joint_seed", truth),
    ]:
        fitted, iterations, error = ipf(seed, row, col)
        fits.append(
            {
                "name": name,
                "seed_table": seed,
                "fitted_table": fitted,
                "iterations": iterations,
                "marginal_residual": error,
                "joint_total_variation": sum(
                    abs(fitted[i][j] - truth[i][j]) for i in range(3) for j in range(2)
                )
                / (2 * sum(row)),
            }
        )
    summary = []
    for tail in tails:
        values = [
            r["metrics"]["female_head_percent"]
            for r in runs
            if r["config"]["tail_size"] == tail
        ]
        summary.append(
            {
                "tail_size": tail,
                "female_head_mean": statistics.mean(values),
                "female_head_min": min(values),
                "female_head_max": max(values),
                "female_head_sd": statistics.stdev(values),
                "interpretation": "seed variability under the stated model; not an empirical confidence interval",
            }
        )
    output = {
        "schema_version": 1,
        "value_kind": "synthetic",
        "runs": runs,
        "summary": summary,
        "ipf_benchmark": {"truth": truth, "fits": fits},
        "input_hash": data["input_hash"],
    }
    (output / "laboratory.json").write_text(json.dumps(output, indent=2) + "\n")
    (output / "samples.json.gz").write_bytes(
        gzip.compress(json.dumps(samples, separators=(",", ":")).encode(), mtime=0)
    )
    (output / "performance.json").write_text(
        json.dumps(
            {
                "environment": "Python " + sys.version,
                "measurements": timings,
                "scaling_note": "Linear projection from these small runs excludes I/O contention, memory pressure and full-scale indexing. Streaming by region is required.",
            },
            indent=2,
        )
        + "\n"
    )
    print("Completed", len(runs), "runs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--households", type=int, default=1000)
    parser.add_argument("--seeds", type=int, default=10)
    parser.add_argument("--tails", type=int, nargs="+", default=[9, 11, 14])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    run(args.households, args.seeds, args.tails, args.output)
