"""Compare exact C# contract-router decisions from physically truncated inputs."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

HANDOFF = '2019-06-20T07:15:00Z'

def h(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('attempt', type=Path)
    p=ap.parse_args().attempt
    def load(prefix):
        f=p/prefix/'trial'/'contract_router_decisions.json'
        return h(f),json.loads(f.read_text())
    full_hash,full=load('full')
    cuts={}
    for year in (2019,2020,2023):
        dig,short=load('p'+str(year))
        want=[r for r in full if r['At'][:10]<str(year+1)+'-01-01']
        exact=short==want
        keys=lambda seq: {(r['At'],r['Symbol']):r for r in seq}
        a,b=keys(short),keys(want)
        assert len(a)==len(short) and len(b)==len(want)
        cuts[str(year)]={'rows':len(short),'full_comparable_rows':len(want),'sha256':dig,'all_fields_and_order_equal':exact,
          'only_short':len(a.keys()-b.keys()),'only_full':len(b.keys()-a.keys()),'different_shared':sum(a[k]!=b[k] for k in a.keys()&b.keys())}
    syms={}
    for sym in sorted({r['Symbol'] for r in full}):
        rows=[r for r in full if r['Symbol']==sym]
        post=[r for r in rows if r['At']>=HANDOFF]
        syms[sym]={'rows':len(rows),'nondefault':sum(r['Pick']>0 for r in rows),'rows_from_archived_b1_handoff':len(post),
          'nondefault_from_handoff_by_year':dict(sorted(Counter(r['At'][:4] for r in post if r['Pick']>0).items()))}
    out={'classification':'EXECUTED_CSHARP_ROUTER_DECISION_EXPORT_ONLY','artifact_commit':'4bcd3f533cb173dde0d80893bc84d713e9cf093f',
      'artifact_zip_sha256':'6758ae15d2ae6ea0bb959ed53d88622dd67cc1a96fc46ec5ee7d1d92e86ed0ff',
      'runtime_dll_sha256':'59dead0ee0b2a6c84ac659879f51d6fb82e1c87cc8febb9f33728bfa8004ef13',
      'full_decision_sha256':full_hash,'full_decisions':len(full),'cuts':cuts,'symbols':syms}
    print(json.dumps(out,indent=2))
    assert all(c['all_fields_and_order_equal'] for c in cuts.values())

if __name__=='__main__':
    main()
