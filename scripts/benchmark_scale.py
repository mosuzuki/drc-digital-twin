"""Measure generator scaling in fresh processes; avoid claiming a national production run."""

import gzip, hashlib, json, resource, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from research.synthetic import generate

if len(sys.argv) > 1:
    raw = (ROOT / "data/phase2-snapshot.json.gz").read_bytes()
    d = json.loads(gzip.decompress(raw))
    d["input_hash"] = hashlib.sha256(raw).hexdigest()
    baseline = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    start = time.perf_counter()
    r = generate(d, int(sys.argv[1]), 0, 11)
    seconds = time.perf_counter() - start
    gen_peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    size = len(json.dumps(r, separators=(",", ":")).encode())
    print(
        json.dumps(
            dict(
                households=int(sys.argv[1]),
                people=len(r["people"]),
                seconds=seconds,
                json_bytes=size,
                baseline_peak_kib=baseline,
                generation_peak_kib=gen_peak,
                serialization_peak_kib=resource.getrusage(
                    resource.RUSAGE_SELF
                ).ru_maxrss,
            )
        )
    )
else:
    runs = [
        json.loads(subprocess.check_output([sys.executable, __file__, str(n)]))
        for n in [1000, 10000, 50000]
    ]
    out = dict(
        platform=sys.platform,
        python=sys.version,
        runs=runs,
        method="Fresh process per household count. Linux ru_maxrss in KiB. Includes source snapshot loading. Timing covers generation only; JSON size is compact UTF-8. National projection is linear, not measured.",
    )
    (ROOT / "data/phase3/performance-scale.json").write_text(
        json.dumps(out, indent=2) + "\n"
    )
    print(json.dumps(out))
