import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.build import SOURCES, build, checked_json, legacy_data, lookup, public_data, validate_boundary


class PublicDataTests(unittest.TestCase):
    def test_source_metadata(self):
        required = {"title", "provider", "source_url", "retrieved_on", "version",
                    "license", "resolution", "uncertainty", "kind", "access"}
        for source in SOURCES.values():
            self.assertTrue(required <= source.keys())
            self.assertIn(source["kind"], {"observed", "estimated", "synthetic"})
            if source["access"] == "public":
                self.assertTrue(source["license"])
                self.assertRegex(source["sha256"], r"^[0-9a-f]{64}$")
            else:
                self.assertEqual(source["access"], "local_review")

    def test_unexpected_bytes_are_rejected(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "changed.json"
            path.write_text("{}")
            with self.assertRaisesRegex(ValueError, "Checksum mismatch"):
                checked_json(path, SOURCES["adm1"])

    def test_country_and_period(self):
        payload = public_data()
        self.assertEqual(payload["national_population"]["2025"], 112832473)
        self.assertEqual(list(payload["national_population"]), [str(year) for year in range(2020, 2026)])

    def test_geographic_checks(self):
        def polygon(ring):
            return {"geometry": {"type": "Polygon", "coordinates": [ring]}}

        with self.assertRaisesRegex(ValueError, "ring closure"):
            validate_boundary(polygon([[19, 0], [20, 0], [20, 1], [19, 1]]))
        with self.assertRaisesRegex(ValueError, "outside DRC"):
            validate_boundary(polygon([[0, 19], [0, 20], [1, 20], [0, 19]]))
        with self.assertRaisesRegex(ValueError, "Duplicate key"):
            lookup([{"zone_id": "dup"}, {"zone_id": "dup"}], ("zone_id",))

    def test_public_build_is_reproducible(self):
        output = build()
        expected = {"index.html", "style.css", "app.js", "adm1.geojson", "manifest.json", "research.json", "drc.sqlite", "lab.js", "laboratory.json", "laboratory.sqlite", "synthetic-samples.json.gz", "ebola.json", "ebola.sqlite", "dynamic.js", "dynamic-engine.js", "dynamic.json", "dynamic.sqlite", "historical.sqlite", "technical-archive.html", "virtual-drc.json", "study.json", "experiment.json", "platform.js", "replay", "replay.js", "replay.css", "surface.js", "starsim.js","screens.js","assimilation.js","research.css","assimilation","archive-assimilation.html"}
        self.assertEqual({p.name for p in output.iterdir()}, expected)
        snapshot = {str(p.relative_to(output)): hashlib.sha256(p.read_bytes()).hexdigest() for p in output.rglob("*") if p.is_file()}
        self.assertEqual(snapshot, {str(p.relative_to(output)): hashlib.sha256(p.read_bytes()).hexdigest() for p in build().rglob("*") if p.is_file()})
        self.assertNotIn("legacy_qa", json.loads((output / "manifest.json").read_text()))


@unittest.skipUnless(os.getenv("LEGACY_REPO"), "set LEGACY_REPO to a local drc_mobility clone")
class LegacyDataTests(unittest.TestCase):
    def test_pinned_snapshot_and_join_coverage(self):
        repo = Path(os.environ["LEGACY_REPO"])
        boundaries, month, qa = legacy_data(repo)
        self.assertEqual(month, "2026-04")
        self.assertEqual(qa, {"boundaries": 424, "boundaries_without_id": 104, "population_rows": 387,
                              "population_unmatched_ids": 67, "population_zeroes": 67,
                              "rwi_unmatched_ids": 0, "rwi_name_pair_matches": 101})
        props = [feature["properties"] for feature in boundaries["features"]]
        for field, count in {"population": 270, "density": 270, "wealth": 412}.items():
            self.assertEqual(sum(row[field] is not None for row in props), count)
        output = build(repo)
        self.assertTrue((output / "health-zones.geojson").exists())
        self.assertFalse((build() / "health-zones.geojson").exists())
