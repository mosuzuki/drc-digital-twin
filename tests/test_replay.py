import unittest
import json
from pathlib import Path
from datetime import date
from scripts.export_replay import SOURCE


class ReplayEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = json.loads((SOURCE / "catalog.json").read_text())
        cls.east, cls.current = (
            [f for path in d["files"] for f in json.loads((SOURCE / path).read_text())]
            for d in cls.meta["datasets"]
        )

    def test_historical_support_and_revisions(self):
        self.assertEqual(len(self.east), 77)
        self.assertIsNone(self.east[0]["period_start"])
        self.assertEqual(self.east[-1]["reference_date"], "2020-01-26")
        self.assertEqual(self.east[-1]["values"]["COD"][1], 3418)
        residuals = 0
        previous = {}
        for f in self.east:
            vals = f["values"]
            self.assertEqual(len(vals), 30)
            for i in range(2):
                self.assertEqual(
                    sum(v[i] for k, v in vals.items() if k != "COD"), vals["COD"][i]
                )
            for k, (change, n) in vals.items():
                self.assertEqual(previous.get(k, 0) + change, n)
                previous[k] = n
                residuals += change < 0
        self.assertEqual(residuals, 26)

    def test_notifications_and_exclusions(self):
        self.assertEqual(len(self.current), 201)
        self.assertEqual(list(self.current[0]["values"]), ["COD"])
        self.assertIsNone(self.current[1]["values"]["COD"][1])
        self.assertEqual(sum(f["values"]["COD"][2] != None for f in self.current), 34)
        self.assertEqual(self.meta["excluded"]["ambiguous_daily"], 1369)
        self.assertEqual(self.meta["excluded"]["inferred"], 110)
        self.assertEqual(self.current[-1]["values"]["COD"], [13037, 6495, 81, 50])
        self.assertEqual(self.current[-1]["reference_date"], "2026-12-09")
        for f in self.current:
            self.assertGreaterEqual(
                date.fromisoformat(f["reporting_date"]),
                date.fromisoformat(f["reference_date"]),
            )
        self.assertFalse(self.meta["model_inventory"]["published_in_replay"])

    def test_zones_not_forced_to_national(self):
        zone_rows = [
            v[0]
            for k, v in self.current[-1]["values"].items()
            if k != "COD" and not k.startswith("GRID3-") and v[0] is not None
        ]
        self.assertEqual((len(zone_rows), sum(zone_rows)), (67, 13025))
        self.assertIn("differs", self.current[-1]["quality_flag"])
