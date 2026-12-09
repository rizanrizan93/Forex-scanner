"""Coverage check for two native CP118 audit arms; not candidate comparison or replay."""
import bisect,gzip,json,sys
from datetime import datetime,timedelta
from pathlib import Path

def load(path):
    with gzip.open(path,'rt') as f: data=json.load(f)
    assert not data['Errors'] and not data['CashFlows']
    m={}
    for row in data['EquityCurve']:
        m[datetime.fromisoformat(row['At'])]=row['Equity']
    assert all(x>0 for x in m.values())
    return sorted(m)

def first_strict(t, target):
    i=bisect.bisect_left(t,target)
    return t[i-1] if i else None

def anchors(t,day,lag):
    a=[first_strict(t,day-timedelta(days=n)) for n in [0,90,365]]
    if any(x is None or day-timedelta(days=n)>x+timedelta(days=lag) for x,n in zip(a,[0,90,365])):return None
    return tuple(a)

t0,t1=[load(p) for p in sys.argv[1:3]]
begin=datetime.fromisoformat('2012-01-01T00:00:00+00:00'); end=datetime.fromisoformat('2026-11-13T03:00:00+00:00')
last=None
count=dict(day_boundaries=0,after_one_year=0,both_all_anchors_fresh=0,both_fresh_same_window=0,same_window_new_joint_mark=0)
for d in (begin+timedelta(days=k) for k in range((end-begin).days+1)):
    count['day_boundaries']+=1
    count['after_one_year']+=int(d>=begin+timedelta(days=365))
    a,b=anchors(t0,d,7),anchors(t1,d,7)
    if a is None or b is None:continue
    count['both_all_anchors_fresh']+=1
    if a!=b:continue
    count['both_fresh_same_window']+=1
    if a[0]==last:continue
    count['same_window_new_joint_mark']+=1
    last=a[0]
print(json.dumps(dict(arm1_unique_native_marks=len(t0),arm2_unique_native_marks=len(t1),exact_shared_native_timestamps=len(set(t0)&set(t1)),counts=count),indent=2))
