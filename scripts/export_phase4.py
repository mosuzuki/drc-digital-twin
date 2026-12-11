import json,sqlite3,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def export(out):
 temporal=json.loads((ROOT/'data/phase4/temporal.json').read_text())
 for s in temporal['sources']:
  if hashlib.sha256((ROOT/s['path']).read_bytes()).hexdigest()!=s['sha256']:raise ValueError('Temporal source hash mismatch')
 interim=json.loads((ROOT/'data/phase4/ebola-interim.json').read_text())
 past=json.loads((ROOT/'modules/ebola/data/reports.json').read_text());final=next(r for r in past['records'] if r['report_id']=='WHO-EQ-20201118').copy();final['source_url']=next(s['url'] for s in past['sources'] if s['id']==final['source_id'])
 payload=dict(temporal=temporal,historical=[interim,final])
 (out/'dynamic.json').write_text(json.dumps(payload,sort_keys=True)+'\n')
 path=out/'dynamic.sqlite';path.unlink(missing_ok=True)
 with sqlite3.connect(path) as db:
  db.executescript('CREATE TABLE source(id TEXT PRIMARY KEY,metadata_json TEXT); CREATE TABLE observation(id INTEGER PRIMARY KEY,geography_id TEXT,indicator TEXT,valid_time TEXT,recorded_on TEXT,value REAL,value_kind TEXT,metadata_json TEXT); CREATE TABLE revision(id TEXT PRIMARY KEY,supersedes TEXT,reason TEXT,review_status TEXT);')
  db.executemany('INSERT INTO source VALUES(?,?)',[(s['id'],json.dumps(s,sort_keys=True)) for s in temporal['sources']])
  db.executemany('INSERT INTO observation VALUES(?,?,?,?,?,?,?,?)',[(i,r['geography_id'],r['indicator'],r['valid_time'],r['recorded_on'],r['value'],r['value_kind'],json.dumps(r,sort_keys=True)) for i,r in enumerate(temporal['records'])])

  assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'

 path=out/'historical.sqlite';path.unlink(missing_ok=True)
 with sqlite3.connect(path) as db:
  db.execute('CREATE TABLE report(id INTEGER PRIMARY KEY,metadata_json TEXT)')
  db.executemany('INSERT INTO report VALUES(?,?)',[(i,json.dumps(r,sort_keys=True)) for i,r in enumerate(payload['historical'])])
