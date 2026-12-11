"""Explicitly approve computed output bytes after reviewing differences."""

import hashlib, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
paths = sorted(
    p
    for p in (ROOT / "data/phase3").glob("*")
    if p.is_file() and p.name != "lock.json" and not p.name.startswith("performance")
)
paths += [
    ROOT / "modules/ebola/data/reports.json",
    ROOT / "research/synthetic.py",
    ROOT / "scripts/run_laboratory.py",
]
(ROOT / "data/phase3/lock.json").write_text(
    json.dumps(
        {
            "schema_version": 1,
            "sha256": {
                str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in paths
            },
        },
        indent=2,
    )
    + "\n"
)
