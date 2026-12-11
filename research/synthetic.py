"""Disease-independent synthetic experiments. Every generated record is hypothetical."""

import hashlib
import json
import math
import random

VERSION = "synthetic-drc-0.3.0"


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def integer_counts(weights, total):
    if (
        total < 0
        or not isinstance(total, int)
        or not weights
        or any(not math.isfinite(x) or x < 0 for x in weights)
        or sum(weights) <= 0
    ):
        raise ValueError("Invalid nonnegative controls")
    expected = [x * total / sum(weights) for x in weights]
    counts = [math.floor(x) for x in expected]
    order = sorted(range(len(weights)), key=lambda i: (-(expected[i] - counts[i]), i))
    for i in order[: total - sum(counts)]:
        counts[i] += 1
    return counts


def ipf(seed, row_targets, col_targets, tolerance=1e-9, max_iter=1000):
    if (
        not seed
        or any(len(row) != len(col_targets) for row in seed)
        or len(seed) != len(row_targets)
    ):
        raise ValueError("Shape mismatch")
    if any(not math.isfinite(x) or x < 0 for row in seed for x in row) or any(
        not math.isfinite(x) or x < 0 for x in row_targets + col_targets
    ):
        raise ValueError("Nonnegative finite inputs required")
    if not math.isclose(
        sum(row_targets), sum(col_targets), abs_tol=tolerance, rel_tol=0
    ):
        raise ValueError("Incompatible control totals")
    table = [list(map(float, row)) for row in seed]
    for iteration in range(max_iter):
        for i, target in enumerate(row_targets):
            current = sum(table[i])
            if current == 0 and target > 0:
                raise ValueError("Structural zero makes row infeasible")
            table[i] = [v * target / current if current else 0.0 for v in table[i]]
        for j, target in enumerate(col_targets):
            current = sum(row[j] for row in table)
            if current == 0 and target > 0:
                raise ValueError("Structural zero makes column infeasible")
            for row in table:
                row[j] = row[j] * target / current if current else 0.0
        residual = max(
            [abs(sum(row) - target) for row, target in zip(table, row_targets)]
            + [
                abs(sum(row[j] for row in table) - target)
                for j, target in enumerate(col_targets)
            ]
        )
        if residual <= tolerance:
            return table, iteration + 1, residual
    raise ValueError("IPF did not converge")


def generate(inputs, households, seed, tail_size):
    if (
        not isinstance(tail_size, int)
        or not isinstance(households, int)
        or tail_size < 9
        or tail_size > 30
        or households < 1
    ):
        raise ValueError("Invalid household scenario")
    if len(inputs["households"]["percent"]) != 9 or len(inputs["national"]) != len(
        inputs["strata"]
    ):
        raise ValueError("Invalid input dimensions")
    if any(
        s["sex"] not in ("f", "m")
        or s["age_start"] not in [0, 1] + list(range(5, 91, 5))
        for s in inputs["strata"]
    ):
        raise ValueError("Invalid age-sex strata")
    rng = random.Random(seed)
    size_counts = integer_counts(inputs["households"]["percent"], households)
    sizes = [
        size
        for size, count in zip(list(range(1, 9)) + [tail_size], size_counts)
        for _ in range(count)
    ]
    rng.shuffle(sizes)
    n = sum(sizes)
    age_counts = integer_counts(inputs["national"], n)
    people = []
    for i, count in enumerate(age_counts):
        st = inputs["strata"][i]
        a = st["age_start"]
        upper = 0 if a == 0 else 4 if a == 1 else a + 4 if a < 90 else 99
        for _ in range(count):
            people.append(
                {
                    "age": rng.randint(a, upper),
                    "sex": st["sex"],
                    "age_group": a,
                    "value_kind": "synthetic",
                }
            )
    rng.shuffle(people)
    adults = [p for p in people if p["age"] >= 18]
    children = [p for p in people if p["age"] < 18]
    if len(adults) < households:
        raise ValueError("Insufficient adults for the assumed adult-head rule")
    heads = adults[:households]
    remaining = adults[households:] + children
    rng.shuffle(remaining)
    homes = []
    members = []
    position = 0
    for i, size in enumerate(sizes):
        hid = f"SYN-H-{i:07d}"
        home = [heads[i]] + remaining[position : position + size - 1]
        position += size - 1
        homes.append(
            {
                "household_id": hid,
                "size": size,
                "head_sex": heads[i]["sex"],
                "value_kind": "synthetic",
            }
        )
        for j, p in enumerate(home):
            members.append(
                dict(
                    p,
                    person_id=f"SYN-P-{len(members):08d}",
                    household_id=hid,
                    role="head" if j == 0 else "member",
                )
            )
    assert position == len(remaining)
    config = {
        "households": households,
        "seed": seed,
        "tail_size": tail_size,
        "model_version": VERSION,
        "input_hash": inputs["input_hash"],
        "region": "hypothetical-national-margin-region",
        "value_kind": "synthetic",
        "assumptions": [
            "national margins transported to a hypothetical region",
            "9+ fixed at scenario size",
            "uniform ages within input bins; 90+ uniform 90–99",
            "one adult head per household",
            "random allocation of other members; no kinship inference",
        ],
    }
    metrics = {
        "people": n,
        "households": households,
        "mean_household_size": n / households,
        "female_head_percent": 100
        * sum(h["head_sex"] == "f" for h in homes)
        / households,
        "maximum_age_sex_rounding_error": max(
            abs(c - n * w / sum(inputs["national"]))
            for c, w in zip(age_counts, inputs["national"])
        ),
    }
    return {
        "config": config,
        "metrics": metrics,
        "households": homes,
        "people": members,
    }
