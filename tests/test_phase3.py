import gzip, hashlib, json, math, sqlite3, unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from research.synthetic import digest, generate, integer_counts, ipf
from scripts.export_phase3 import export

ROOT = Path(__file__).resolve().parents[1]


class SyntheticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = (ROOT / "data/phase2-snapshot.json.gz").read_bytes()
        cls.inputs = json.loads(gzip.decompress(raw))
        cls.inputs["input_hash"] = hashlib.sha256(raw).hexdigest()

    def test_ipf_converges_and_preserves_odds_ratio(self):
        t, _, residual = ipf([[1, 2], [3, 4]], [30, 70], [50, 50])
        self.assertLessEqual(residual, 1e-9)
        self.assertAlmostEqual(t[0][0] * t[1][1] / (t[0][1] * t[1][0]), 2 / 3)
        self.assertAlmostEqual(sum(t[0]), 30, places=8)

    def test_ipf_zeros_and_infeasibility(self):
        t, _, _ = ipf([[1, 0], [1, 1]], [20, 80], [50, 50])
        self.assertEqual(t[0][1], 0)
        for seed, row, col in [
            ([[0, 0], [1, 1]], [20, 80], [50, 50]),
            ([[1, 1], [1, 1]], [20, 80], [40, 50]),
            ([[1, 0], [0, 1]], [50, 50], [25, 75]),
        ]:
            with self.assertRaises(ValueError):
                ipf(seed, row, col, max_iter=50)

    def test_integerization_conserves_total_and_bounds(self):
        for total in [0, 1, 17, 10000]:
            weights = [0.1, 2, 0, 4.7]
            c = integer_counts(weights, total)
            self.assertEqual(sum(c), total)
            self.assertEqual(c[2], 0)
            self.assertTrue(
                all(abs(a - total * b / sum(weights)) < 1 for a, b in zip(c, weights))
            )
        for weights in [[-1, 2], [0, 0], [float("nan"), 1]]:
            with self.assertRaises(ValueError):
                integer_counts(weights, 100)

    def test_people_households_and_margins(self):
        for tail in [9, 11, 14]:
            r = generate(self.inputs, 1000, 3, tail)
            n = len(r["people"])
            sizes = Counter(p["household_id"] for p in r["people"])
            heads = Counter(
                p["household_id"] for p in r["people"] if p["role"] == "head"
            )
            self.assertEqual(n, r["metrics"]["people"])
            self.assertEqual(len({p["person_id"] for p in r["people"]}), n)
            for h in r["households"]:
                self.assertEqual(sizes[h["household_id"]], h["size"])
                self.assertEqual(heads[h["household_id"]], 1)
            self.assertTrue(
                all(p["age"] >= 18 for p in r["people"] if p["role"] == "head")
            )
            counts = Counter((p["sex"], p["age_group"]) for p in r["people"])
            expected = integer_counts(self.inputs["national"], n)
            self.assertEqual(
                [counts[(s["sex"], s["age_start"])] for s in self.inputs["strata"]],
                expected,
            )
            self.assertTrue(all(p["value_kind"] == "synthetic" for p in r["people"]))

    def test_replay_all_registered_runs(self):
        lab = json.loads((ROOT / "data/phase3/laboratory.json").read_text())
        self.assertEqual(len(lab["runs"]), 30)
        for run in lab["runs"]:
            c = run["config"]
            r = generate(self.inputs, c["households"], c["seed"], c["tail_size"])
            self.assertEqual(digest(r), run["output_sha256"])
            self.assertEqual(digest(c)[:16], run["run_id"])
        self.assertNotEqual(
            digest(generate(self.inputs, 1000, 1, 9)),
            digest(generate(self.inputs, 1000, 2, 9)),
        )

    def test_marginal_fit_does_not_identify_joint(self):
        lab = json.loads((ROOT / "data/phase3/laboratory.json").read_text())
        a, b = lab["ipf_benchmark"]["fits"]
        self.assertEqual(a["marginal_residual"], b["marginal_residual"])
        self.assertGreater(a["joint_total_variation"], b["joint_total_variation"])

    def test_invalid_scenarios_rejected(self):
        for households, tail in [(0, 9), (100, 8), (100, 31), (100, 9.5)]:
            with self.assertRaises(ValueError):
                generate(self.inputs, households, 0, tail)

    def test_output_sample_hashes(self):
        lab = json.loads((ROOT / "data/phase3/laboratory.json").read_text())
        expected = {r["run_id"]: r["output_sha256"] for r in lab["runs"]}
        for sample in json.loads(
            gzip.decompress((ROOT / "data/phase3/samples.json.gz").read_bytes())
        ):
            rid = sample.pop("run_id")
            self.assertEqual(digest(sample), expected[rid])


class EvidenceTests(unittest.TestCase):
    def test_source_locks_and_metadata(self):
        lock = json.loads((ROOT / "data/phase3/lock.json").read_text())
        for path, sha in lock["sha256"].items():
            self.assertEqual(
                hashlib.sha256((ROOT / path).read_bytes()).hexdigest(), sha
            )
        sources = json.loads((ROOT / "data/phase3/sources.json").read_text())
        self.assertEqual(sum(s["path"].endswith(".tif") for s in sources), 26)
        for s in sources:
            self.assertTrue(
                {"url", "sha256", "retrieved_on", "version", "license", "value_kind"}
                <= s.keys()
            )
            if (ROOT / s["path"]).exists():
                self.assertEqual(
                    hashlib.sha256((ROOT / s["path"]).read_bytes()).hexdigest(),
                    s["sha256"],
                )

    def test_population_products_reconcile_separately(self):
        p = json.loads((ROOT / "data/phase3/population-comparison.json").read_text())
        self.assertEqual(len(p["provinces"]), 26)
        for metric, total in [
            ("grid3_population", "grid3_mixed_year_total"),
            ("worldpop_population", "worldpop_assigned_total"),
        ]:
            values = [r[metric] for r in p["provinces"]]
            self.assertTrue(all(math.isfinite(v) and v > 0 for v in values))
            self.assertAlmostEqual(sum(values), p[total])
        self.assertEqual(
            {r["grid3_reference_year"] for r in p["provinces"]}, {2022, 2023, 2024}
        )

    def test_dhs_rounding_and_distinct_universes(self):
        d = json.loads((ROOT / "data/phase3/dhs-controls.json").read_text())
        for sex in ["male", "female"]:
            self.assertAlmostEqual(
                sum(d["age_sex"][sex + "_percent"]) + d["age_sex"][sex + "_unknown"],
                100,
                delta=0.6,
            )
        self.assertNotEqual(d["age_sex"]["universe"], d["households"]["universe"])
        self.assertEqual(d["households"]["size_categories"][-1], "9+")
        self.assertGreater(
            d["households"]["implied_9plus_mean_if_rounded_margins_exact"], 9
        )

    def test_geographic_diagnostics_and_crosswalk_status(self):
        q = json.loads((ROOT / "data/phase3/topology.json").read_text())
        cross = json.loads((ROOT / "data/phase3/crosswalk-candidates.json").read_text())
        self.assertEqual(len(cross), 424)
        self.assertEqual(sum(not r["source_id"] for r in cross), 104)
        for r in cross:
            self.assertEqual(r["status"], "candidate_requires_review")
            self.assertTrue(all(0 <= c["iou"] <= 1.000001 for c in r["candidates"]))
        self.assertEqual(len(q["coverage"]["by_zone"]), 519)
        for values in q["unsimplified_largest_overlap_recheck"].values():
            self.assertEqual(len(values), 20)
            self.assertTrue(all(x["unsimplified_km2"] < 1e-6 for x in values))

    def test_historical_reports_preserve_conflicts(self):
        e = json.loads((ROOT / "modules/ebola/data/reports.json").read_text())
        self.assertEqual(len(e["records"]), 7)
        for r in e["records"]:
            self.assertLessEqual(r["deaths"], r["cases"])
            if r["confirmed"] is not None:
                self.assertEqual(r["confirmed"] + r["probable"], r["cases"])
            self.assertEqual(r["value_kind"], "observed")
            self.assertIsNone(r["revision_of"])
        self.assertEqual(
            [
                (r["case_difference"], r["death_difference"])
                for r in e["comparisons"]
                if r["comparison_report"] == "UKHSA-NK-snapshot"
            ],
            [(-11, -12)],
        )
        self.assertTrue(
            all(not r["independent_data_collection"] for r in e["comparisons"])
        )

    def test_sqlite_foreign_keys_and_module_separation(self):
        with TemporaryDirectory() as temp:
            export(Path(temp))
            with sqlite3.connect(Path(temp) / "laboratory.sqlite") as db:
                self.assertEqual(
                    db.execute("SELECT COUNT(*) FROM run").fetchone()[0], 30
                )
                self.assertEqual(
                    db.execute("SELECT COUNT(*) FROM household").fetchone()[0], 3000
                )
                self.assertEqual(
                    db.execute("SELECT COUNT(*) FROM person").fetchone()[0], 16211
                )
                self.assertFalse(db.execute("PRAGMA foreign_key_check").fetchall())
                self.assertFalse(
                    db.execute(
                        "SELECT name FROM sqlite_master WHERE name='report'"
                    ).fetchall()
                )
                self.assertFalse(
                    db.execute(
                        "SELECT h.household_id FROM household h LEFT JOIN person p ON h.run_id=p.run_id AND h.household_id=p.household_id GROUP BY h.run_id,h.household_id HAVING COUNT(p.person_id)!=h.size"
                    ).fetchall()
                )
            with sqlite3.connect(Path(temp) / "ebola.sqlite") as db:
                self.assertEqual(
                    db.execute("SELECT COUNT(*) FROM report").fetchone()[0], 7
                )
                self.assertFalse(db.execute("PRAGMA foreign_key_check").fetchall())
