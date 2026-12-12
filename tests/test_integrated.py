import copy
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import unittest
from scripts.build import build
from virtual_drc import VirtualDRC
from modules.ebola.interface import EbolaStudy
from research.starsim_adapter import digest, validate
from virtual_drc.contracts import validate_cohorts

ROOT=Path(__file__).resolve().parents[1]


class IntegratedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out=build()
        cls.drc=VirtualDRC(cls.out/"drc.sqlite")

    @classmethod
    def tearDownClass(cls):
        cls.drc.close()

    def test_geography_and_hierarchy(self):
        d=self.drc
        self.assertEqual([len(d.regions(l)) for l in ['provinces','zones','areas']],[26,519,9720])
        for p in d.regions('provinces'):
            zones=d.regions('zones',parent_id=p['id'])
            self.assertTrue(zones)
            self.assertAlmostEqual(d.aggregate(z['id'] for z in zones)['population'],d.profile(p['id'])['metrics']['population'],delta=.1)
        self.assertFalse(d.db.execute('PRAGMA foreign_key_check').fetchall())

    def test_cohort_filter_and_missingness(self):
        d=self.drc; a=d.regions('areas')[0]['id'];p=d.profile(a)
        self.assertIsNone(p['metrics']['facilities'])
        self.assertIsNone(p['metrics']['rwi'])
        self.assertTrue(p['context_region_id'])
        self.assertIsNone(d.geometry('COD')['geometry'])
        self.assertEqual(d.geometry(a)['role'],'display')
        self.assertEqual(len(d.cohorts(a,sex='f')['cohorts']),20)
        self.assertEqual(d.cohorts(a,sex='m',age_start=90)['cohorts'][0]['age_end_exclusive'],None)
        self.assertAlmostEqual(p['metrics']['density']*p['area_km2'],p['metrics']['population'])
        self.assertEqual(p['indicators']['population']['kind'],'estimated')
        self.assertFalse(d.household_statistics()['local_assignment'])
        with self.assertRaises(sqlite3.OperationalError):d.db.execute("DELETE FROM region_profile")

    def test_reject_invalid_aggregation_and_time(self):
        d=self.drc;z=d.regions('zones')[0]['id'];p=d.profile(z)['parent_id']
        for ids in [[],[z,z],[p,z]]:
            with self.assertRaises(ValueError):d.aggregate(ids)
        with self.assertRaises(ValueError):d.cohorts(z,year=2019)
        with self.assertRaises(ValueError):d.cohorts(z,model='GRID3-v4.4')
        with self.assertRaises(KeyError):d.profile('unknown')

    def test_population_model_provenance(self):
        d=self.drc;p=d.regions('provinces')[0]['id'];r=d.compare_population(p)
        self.assertEqual(len(r['estimates']),2)
        self.assertFalse(r['comparable_same_support'])
        self.assertEqual({r['reference_period'] for r in r['estimates']},{'2023','2025'})
        self.assertEqual(len(d.population_estimates(d.regions('zones')[0]['id'])),1)
        assigned=d.aggregate(p['id'] for p in d.regions('provinces'))['population']
        self.assertAlmostEqual(d.profile('COD')['metrics']['population']-assigned,d.quality()['population']['unassigned'],delta=.1)

    def test_evidence_context_and_time_guards(self):
        study=EbolaStudy(self.drc);rows=study.reports('COD-equateur-2020')
        self.assertEqual(len(rows),3)
        self.assertEqual(len({r['report_id'] for r in study.reports()}),8)
        self.assertEqual([r['cases'] for r in study.reports('COD-equateur-2020',available_as_of='2020-09-04')],[110])
        self.assertEqual(study.reports(available_as_of='20200904'),study.reports(available_as_of='2020-09-04'))
        with self.assertRaises(ValueError):study.reports(available_as_of='2020-02-31')
        result=study.context('WHO-EQ-20201118')
        self.assertEqual(result['regions'][0]['name'],'Equateur')
        self.assertFalse(result['linkage']['rate_eligible'])
        with self.assertRaises(ValueError):study.incidence_rate('WHO-EQ-20201118')
        zone=self.drc.regions('zones',province='Equateur')[0]['id']
        self.assertEqual(len(study.reports(region_id=zone)),3)

    def test_replay_records(self):
        from virtual_drc.replay import Replay
        replay=Replay(self.drc)
        cutoff=list(replay.records('COD-east-2018-2020','NK_OcgHFG6Hgf','Net reported change'))[40]
        self.assertEqual((cutoff['value'],cutoff['spatial_support']),(9,'health_zone'))
        self.assertIsNone(cutoff['reporting_date'])
        area=self.drc.regions('areas')[0]['id']
        self.assertTrue(all(r['missing'] for r in replay.records('COD-bdbv-2026',area)))
        last=list(replay.records('COD-bdbv-2026','COD','New reports · 24h'))[-1]
        self.assertEqual(last['value'],81)
        self.assertEqual(last['time_basis'],'24h notification')
        with self.assertRaises(KeyError): list(replay.records('unknown'))

    def test_registered_experiment_integrity(self):
        d=json.loads((ROOT/'data/integrated/starsim-results.json').read_text())
        config=json.loads((ROOT/'data/integrated/starsim-config.json').read_text())
        self.assertEqual(d['input_hash'],digest(config))
        self.assertEqual(d['scientific_hash'],digest(d['runs']))
        self.assertEqual(d['environment']['adapter_sha256'],hashlib.sha256((ROOT/'research/starsim_adapter.py').read_bytes()).hexdigest())
        self.assertEqual(len(d['runs']),18)
        self.assertEqual(d['verification']['replay'],'pass')
        for r in d['runs']:
            self.assertEqual(r['output_hash'],digest(r['trajectory']))
            self.assertTrue(all(t['susceptible']+t['infected']+t['recovered']==r['population'] for t in r['trajectory']))

    def test_real_inputs_and_silent_rounding_rejected(self):
        region=json.loads((ROOT/'data/integrated/starsim-config.json').read_text())['regions'][0]
        validate(region)
        for mutation in ['real','fraction','open']:
            r=copy.deepcopy(region)
            if mutation=='real':r['value_kind']='estimated'
            elif mutation=='fraction':r['cohorts'][0]['count']=.5
            else:r['cohorts'][0]['age_end_exclusive']=None
            with self.assertRaises(ValueError):validate(r)

    def test_shared_contract_and_overlapping_bands(self):
        real=self.drc.cohorts('COD')
        validate_cohorts(real)
        with self.assertRaises(ValueError):validate(real)
        invalid=copy.deepcopy(real)
        invalid['cohorts'][0]['age_end_exclusive']=10
        with self.assertRaises(ValueError):validate_cohorts(invalid)


@unittest.skipUnless(os.environ.get('RUN_STARSIM_TESTS')=='1','requires locked research environment')
class StarsimLiveTests(unittest.TestCase):
    def test_full_registered_study_replay(self):
        from research.starsim_adapter import run
        config=json.loads((ROOT/'data/integrated/starsim-config.json').read_text())
        saved=json.loads((ROOT/'data/integrated/starsim-results.json').read_text())
        result=run(config)
        self.assertEqual(result['scientific_hash'],saved['scientific_hash'])

    def test_reordered_regions(self):
        from research.starsim_adapter import run
        config=json.loads((ROOT/'data/integrated/starsim-config.json').read_text())
        config['scenarios']=config['scenarios'][:1];config['seeds']=[11,22];config['regions']=config['regions'][:2];config['days']=5
        serial=run(config)
        config['regions'].reverse()
        reordered=run(config)
        self.assertEqual(sorted(r['run_id'] for r in serial['runs']),sorted(r['run_id'] for r in reordered['runs']))
