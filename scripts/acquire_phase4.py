"""Acquire national annual estimates without inventing subnational temporal coverage."""
import requests,json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];out=ROOT/'data/phase4';out.mkdir(exist_ok=True)
indicators={'SP.POP.TOTL':'Population','SP.POP.0014.TO.ZS':'Population age 0–14 (%)','SP.POP.65UP.TO.ZS':'Population age 65+ (%)','SP.URB.TOTL.IN.ZS':'Urban population (%)','SH.DYN.MORT':'Under-five mortality per 1,000 live births'}
records=[];sources=[]
for code,label in indicators.items():
    url=f'https://api.worldbank.org/v2/country/COD/indicator/{code}?format=json&date=2000:2025&per_page=100'
    r=requests.get(url,timeout=90);r.raise_for_status();d=r.json();path=out/(code+'.json');path.write_bytes(r.content)
    sha=hashlib.sha256(r.content).hexdigest();sources.append(dict(id=code,url=url,path=str(path.relative_to(ROOT)),sha256=sha,retrieved_on='2026-12-11',version=d[0].get('lastupdated'),license='CC-BY-4.0'))
    for row in d[1]:records.append(dict(geography_id='COD',boundary_version=None,indicator=code,label=label,valid_time=row['date'],recorded_on='2026-12-11',source_id=code,value=row['value'],value_kind='estimated',uncertainty=None,missing_reason='not published' if row['value'] is None else None,supersedes=None))
(out/'temporal.json').write_text(json.dumps(dict(schema_version=1,records=records,sources=sources),indent=2)+'\n')
print('Acquired',len(records),'annual records')
