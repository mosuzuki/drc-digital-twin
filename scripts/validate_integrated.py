"""Read-only release validation and optional previous-release comparison."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from virtual_drc import VirtualDRC


def inspect(path):
    with VirtualDRC(path) as d:
        counts={level:len(d.regions(level)) for level in ['provinces','zones','areas']}
        if counts!={'provinces':26,'zones':519,'areas':9720}:raise ValueError('Unexpected coverage; review boundary release')
        if d.db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('SQLite integrity failure')
        if d.db.execute('PRAGMA foreign_key_check').fetchall():raise ValueError('Foreign key failure')
        assigned=d.aggregate(p['id'] for p in d.regions('provinces'))['population']
        total=d.profile('COD')['metrics']['population'];unassigned=d.quality()['population']['unassigned']
        if abs(total-assigned-unassigned)>.1:raise ValueError('Population mass mismatch')
        ids=[r['id'] for r in d.regions('zones')]
        values={i:d.profile(i)['metrics'] for i in ids}
        return {'snapshot_id':d.metadata['snapshot_id'],'input_hashes':d.metadata['input_hashes'],
            'counts':counts,'national_population':total,'assigned_population':assigned,'unassigned_population':unassigned,
            'zone_metrics':values,'quality':d.quality()}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--database',type=Path,default=Path('_site/drc.sqlite'))
    p.add_argument('--baseline',type=Path)
    p.add_argument('--output',type=Path)
    a=p.parse_args();now=inspect(a.database);diff=None
    if a.baseline:
        old=inspect(a.baseline);keys=set(now['zone_metrics'])|set(old['zone_metrics'])
        diff={'previous_snapshot':old['snapshot_id'],'population_change':now['national_population']-old['national_population'],
            'changed_regions':[i for i in sorted(keys) if now['zone_metrics'].get(i)!=old['zone_metrics'].get(i)],
            'quality_before':old['quality'],'quality_after':now['quality'],
            'interpretation':'Release differences, not inferred demographic change'}
    now.pop('zone_metrics')
    report={'checks':'pass','release':now,'previous_release_diff':diff,
        'database_sha256':hashlib.sha256(a.database.read_bytes()).hexdigest(),
        'limits':['Display geometry, not a complete topology audit','No validation of disease prediction or intervention effects']}
    encoded=json.dumps(report,ensure_ascii=False,indent=2)+'\n'
    if a.output:a.output.write_text(encoded)
    else:print(encoded)


if __name__=='__main__':main()
