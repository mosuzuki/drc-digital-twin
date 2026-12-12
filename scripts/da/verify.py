"""Verify raw ensemble replay independently of runtime and memory."""

from pathlib import Path
import json, sys
import numpy as np
from score import evaluate

# A two-point weighted distribution, checked against direct pairwise CRPS.
x = np.broadcast_to(np.array([0.0, 4.0])[None, :, None], (120, 2, 40))
weights = np.tile([0.75, 0.25], (120, 1))
truth = np.full((120, 40), 2.0)
scores, fields = evaluate(truth, truth[:, 1::2], truth, x, weights)
assert scores["crps"] == 2 - 0.75 * 0.25 * 4
assert scores["rmse"] == 1 and scores["coverage"] == 1 and scores["width"] == 4
assert scores["prior"] == 0 and scores["blind"] == 1


def scientific(path):
    a = json.loads((path / "scores.json").read_text())
    del a["pilot"]["trainingSeconds"]
    for row in a["runs"].values():
        del row["seconds"], row["rssMiB"]
    return a


reference, other = map(Path, sys.argv[1:])
assert scientific(reference) == scientific(other), "Score or raw array hash mismatch"
for case in scientific(reference)["cases"]:
    name = case + ".b64"
    assert (reference / name).read_bytes() == (other / name).read_bytes()
print("Weighted CRPS test and exact scientific replay passed")
