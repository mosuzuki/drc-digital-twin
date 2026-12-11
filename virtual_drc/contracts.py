"""Shared cohort contract for real-data readers and external model adapters."""
import math


def validate_cohorts(bundle):
    if bundle.get('schema_version')!='cohort-1' or not bundle.get('region_id'):
        raise ValueError('cohort-1 and region_id are required')
    if bundle.get('value_kind') not in {'observed','estimated','synthetic'} or bundle.get('unit')!='persons':
        raise ValueError('Cohort kind/unit mismatch')
    seen=set();bands={}
    for c in bundle['cohorts']:
        lo,hi=c['age_start'],c['age_end_exclusive'];key=(c['sex'],lo)
        if c['sex'] not in {'f','m'} or key in seen:raise ValueError('Duplicate or invalid stratum')
        if type(lo) not in {int,float} or not math.isfinite(lo) or lo<0:raise ValueError('Invalid lower age')
        if hi is not None and (type(hi) not in {int,float} or not math.isfinite(hi) or hi<=lo):raise ValueError('Invalid upper age')
        if type(c['count']) not in {int,float} or not math.isfinite(c['count']) or c['count']<0:raise ValueError('Invalid population')
        seen.add(key);bands.setdefault(c['sex'],[]).append((lo,hi))
    for rows in bands.values():
        rows.sort()
        for a,b in zip(rows,rows[1:]):
            if a[1] is None or a[1]>b[0]:raise ValueError('Overlapping age bands')
    return bundle
