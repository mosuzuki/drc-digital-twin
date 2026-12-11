import gzip, json, math, unittest
from pathlib import Path
from scripts.synthetic_margins import allocate

ROOT = Path(__file__).resolve().parents[1]


class ResearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(
            gzip.decompress((ROOT / "data/phase2-snapshot.json.gz").read_bytes())
        )

    def test_population_conservation(self):
        d = self.data
        for i, total in enumerate(d["national"]):
            assigned = sum(r["population"][i] for r in d["areas"])
            self.assertAlmostEqual(total, assigned + d["unassigned"][i], delta=0.1)
        self.assertAlmostEqual(
            sum(sum(r["population"]) for r in d["zones"]),
            sum(sum(r["population"]) for r in d["provinces"]),
            delta=0.1,
        )

    def test_geography_and_missingness(self):
        for key, count in [("provinces", 26), ("zones", 519), ("areas", 9720)]:
            rows = self.data[key]
            self.assertEqual(len(rows), count)
            self.assertEqual(len({r["id"] for r in rows}), count)
            for r in rows:
                self.assertEqual(len(r["population"]), 40)
                self.assertTrue(
                    all(math.isfinite(v) and v >= 0 for v in r["population"])
                )
        q = self.data["qa"]["rwi"]
        self.assertEqual(q["records"], q["matched"] + q["unmatched"] + q["ambiguous"])

    def test_synthetic_margin_reproducibility(self):
        p = self.data["households"]["percent"]
        result = allocate(p, 10000, 20261211)
        self.assertEqual(result, allocate(p, 10000, 20261211))
        self.assertEqual(sum(result), 10000)
        self.assertTrue(
            all(abs(n - 10000 * v / sum(p)) <= 1 for n, v in zip(result, p))
        )
        self.assertEqual(self.data["households"]["size_categories"][-1], "9+")
