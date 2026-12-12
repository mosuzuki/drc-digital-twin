"""Validate the release with only the standard library, no model downloads."""

import base64
import json
import math
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "data/assimilation"
METHODS = ["enkf", "enks", "pf", "sda"]


def grid(case):
    return json.loads(
        zlib.decompress(
            base64.b64decode((ROOT / (case + ".b64")).read_bytes(), validate=True)
        )
    )


class Assimilation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scores = json.loads((ROOT / "scores.json").read_text())

    def test_split_and_pairing(self):
        self.assertTrue(set(self.scores["train"]).isdisjoint(self.scores["test"]))
        standard = grid("standard")
        for case, (stride, _, _) in self.scores["cases"].items():
            view = grid(case)
            self.assertEqual(view["truth"], standard["truth"])
            self.assertEqual(view["sites"], list(range(0, 40, stride)))
            self.assertTrue(set(view["sites"]).isdisjoint(range(1, 40, 2)))
            self.assertEqual(len(view["obs"]), 120)
            self.assertTrue(all(len(r) == len(view["sites"]) for r in view["obs"]))
            self.assertTrue(all(len(r) == 20 for r in view["held"]))
        self.assertEqual(grid("sparse")["obs"], [r[::2] for r in standard["obs"]])
        for field in ["obs", "held"]:
            self.assertEqual(grid("noisy")[field], grid("overconfident")[field])

    def test_scores_from_display_fields(self):
        for case in self.scores["cases"]:
            v = grid(case)
            for method in METHODS:
                run = self.scores["runs"][case + "-701-" + method]
                for key in ("prior", "mean", "lo", "hi"):
                    self.assertEqual(len(v[method][key]), 120)
                    self.assertTrue(all(len(r) == 40 for r in v[method][key]))
                errors = {k: [] for k in ("prior", "rmse", "held", "blind")}
                certain = possible = 0
                for i, row in enumerate(v["truth"]):
                    for j, x in enumerate(row):
                        a, b, lo, hi = [
                            v[method][k][i][j] for k in ("mean", "prior", "lo", "hi")
                        ]
                        self.assertLessEqual(lo, hi)
                        certain += lo < x < hi
                        possible += lo <= x <= hi
                        errors["prior"].append(b - x)
                        errors["rmse"].append(a - x)
                        if j % 2:
                            errors["held"].append(a - v["held"][i][j // 2])
                            errors["blind"].append(a - x)
                for key, e in errors.items():
                    self.assertAlmostEqual(
                        math.sqrt(sum(x * x for x in e) / len(e)) / 100,
                        run[key],
                        delta=0.01001,
                    )
                self.assertLessEqual(certain / 4800, run["coverage"])
                self.assertLessEqual(run["coverage"], possible / 4800)

    def test_all_runs(self):
        self.assertEqual(len(self.scores["runs"]), 48)
        for case in self.scores["cases"]:
            for seed in self.scores["test"]:
                for method in METHODS:
                    r = self.scores["runs"][f"{case}-{seed}-{method}"]
                    for k in (
                        "prior",
                        "rmse",
                        "mae",
                        "blind",
                        "held",
                        "crps",
                        "width",
                        "seconds",
                        "rssMiB",
                        "coverage",
                    ):
                        self.assertTrue(0 <= r[k] < math.inf)
                    self.assertLessEqual(r["coverage"], 1)
                    self.assertLessEqual(r["mae"], r["rmse"])
                    for k in ("priorHash", "weightsHash", "drawsHash"):
                        self.assertRegex(r[k], r"^[a-f0-9]{64}$")
