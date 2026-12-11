"""Reproducible aggregate household-category allocation, preserving the open 9+ bin."""

import argparse, gzip, json
from pathlib import Path
import math
import random


def allocate(percent, households, seed):
    if households < 1:
        raise ValueError("households must be positive")
    p = list(percent)
    if any(not math.isfinite(x) or x < 0 for x in p) or abs(sum(p) - 100) > 0.5:
        raise ValueError("invalid published margins")
    expected = [households * x / sum(p) for x in p]
    counts = [math.floor(x) for x in expected]
    order = list(range(len(p)))
    random.Random(seed).shuffle(order)
    order.sort(key=lambda i: expected[i] - counts[i], reverse=True)
    for i in order[: households - sum(counts)]:
        counts[i] += 1
    assert sum(counts) == households
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--households", type=int, default=10000)
    parser.add_argument("--seed", type=int, default=20261211)
    args = parser.parse_args()
    data = json.loads(
        gzip.decompress(
            (
                Path(__file__).resolve().parents[1] / "data/phase2-snapshot.json.gz"
            ).read_bytes()
        )
    )
    margin = data["households"]
    print(
        json.dumps(
            {
                "value_kind": "synthetic",
                "method": "largest remainder; seeded tie order",
                "seed": args.seed,
                "households": args.households,
                "categories": margin["size_categories"],
                "counts": allocate(margin["percent"], args.households, args.seed),
                "assumptions": "National household-size margins only. 9+ remains open. Household membership, individual people and spatial allocation are unspecified.",
            },
            indent=2,
        )
    )
