import unittest
from research.dynamic import run
class DynamicTests(unittest.TestCase):
 def test_conservation_and_replay(self):
  c=dict(population=100,steps=30,forward=.2,reverse=.1,seed=4);a=run(c)
  self.assertEqual(a,run(c));self.assertTrue(all(r['a']+r['b']==100 and min(r['a'],r['b'])>=0 for r in a['trajectory']))
 def test_exact_limits(self):
  c=dict(population=100,steps=2,forward=1,reverse=1,seed=4)
  self.assertEqual([r['b'] for r in run(c)['trajectory']],[0,100,0])
 def test_invalid(self):
  with self.assertRaises(ValueError):run(dict(population=100,steps=2,forward=2,reverse=1,seed=4))
