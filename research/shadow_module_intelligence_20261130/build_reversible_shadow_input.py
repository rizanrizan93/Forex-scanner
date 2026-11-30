"""Combine independently executed native recovery/growth receipts into reversible-router input.
No replay is performed here. Requires locked receipt SHA256 and actual four-path results.
Pairing is by unambiguous signal minute/symbol/origin, then publish only after ALL paths settle.
"""
import argparse,bisect,datetime as dt,gzip,hashlib,json,math
from pathlib import Path
UTC=dt.timezone.utc
SC=('A1','A2','B1','B2')
def parse(x):
 d=dt.datetime.fromisoformat(x.replace('Z','+00:00'))
 if d.tzinfo is None:raise ValueError('UTC timestamp required')
 return d.astimezone(UTC)
def iso(d):return d.isoformat().replace('+00:00','Z')
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def load_receipt(path,expected,role,scenario,cutoff):
 if sha(path)!=expected:raise ValueError('receipt SHA mismatch')
 with gzip.open(path,'rt') if str(path).endswith('.gz') else open(path) as f:a=json.load(f)
 s=a['Summary'];seed=a['SeedAudit']
 assert s['TotalContributions']==100 and not a['CashFlows'] and s['ErrorCount']==0 and not a['Errors']
 assert not s['OpenPositions'] and not s['AccountingBlock'] and not s['Quarantined'] and not any(a['BtcResearchStatus'].values())
 assert parse(s['ActualCutoff'])==cutoff
 assert s['BrokerEntryDelaySeconds']==2 and s['RealTicks']==False
 assert bool(seed['Enabled'])==(role=='Recovery')
 if role=='Recovery':assert seed['c']['SeedOnly']
 # Explicit scenario fields come from the native scenario record, not filenames.
 cfg=s['cfg']
 assert float(cfg['Cost'])==int(scenario[1])
 assert bool(cfg['Adverse'])==(scenario[0]=='A')
 ledger=a['Ledger'];assert abs(100+math.fsum(x['Pnl'] for x in ledger)-s['EndingBalance'])<max(.05,abs(s['EndingBalance'])*1e-10)
 cash=sorted([(parse(c['At']),float(c['Balance'])) for c in a['CashLedger']],key=lambda x:x[0])
 times=[x[0] for x in cash];out={}
 for x in ledger:
  if x['AcceptedChildren']<=0:continue
  origin=x['Origin'];assert (origin=='SEED')==(role=='Recovery')
  entry,exit=parse(x['Entry']),parse(x['Exit']);assert entry<=exit<cutoff
  key=(entry.replace(second=0,microsecond=0),x['Symbol'],origin)
  if key in out:raise ValueError(f'ambiguous signal identity {role} {scenario} {key}')
  ref=float(x.get('ReferenceBalance',0))
  if ref<=0:
   ix=bisect.bisect_left(times,entry)-1
   ref=cash[ix][1] if ix>=0 else 100.
  ret=float(x['Pnl'])/ref
  if not math.isfinite(ret) or ref<=0 or ret<=-1:raise ValueError('invalid normalized shadow return')
  out[key]=(entry,exit,ret)
 return out
def pair(streams,role,min_coverage):
 keys=set.intersection(*(set(streams[s]) for s in SC))
 sizes={s:len(streams[s]) for s in SC}
 if not keys or min(len(keys)/max(1,n) for n in sizes.values())<min_coverage:raise ValueError(f'insufficient four-way coverage {role} {sizes} paired={len(keys)}')
 rows=[]
 for k in sorted(keys):
  a=[streams[s][k] for s in SC];closed=max(x[1] for x in a)
  rows.append(dict(Id=f'{role}:{iso(k[0])}:{k[1]}:{k[2]}',Sleeve=0 if role=='Recovery' else 1,
   ClosedUtc=iso(closed),AvailableUtc=iso(closed+dt.timedelta(seconds=1)),
   ReturnCost1=min(a[0][2],a[2][2]),ReturnCost2=min(a[1][2],a[3][2])))
 return rows,dict(Sizes=sizes,Paired=len(keys),Coverage={s:len(keys)/n for s,n in sizes.items()})
def selftest():
 t=dt.datetime(2012,1,1,tzinfo=UTC);k=(t,'EURUSD','SEED')
 d={s:{k:(t,t+dt.timedelta(minutes=i+1),.1-i*.01)} for i,s in enumerate(SC)}
 a,p=pair(d,'Recovery',1)
 assert len(a)==1 and a[0]['AvailableUtc']==iso(t+dt.timedelta(minutes=4,seconds=1))
 assert abs(a[0]['ReturnCost1']-.08)<1e-12 and abs(a[0]['ReturnCost2']-.07)<1e-12
 assert p['Paired']==1
 d['B2']={}
 try:pair(d,'Recovery',.5)
 except ValueError:pass
 else:raise AssertionError('missing path accepted')
 print('PASS four-path paired publication and missing-path rejection; SYNTHETIC ONLY')
def main():
 p=argparse.ArgumentParser();p.add_argument('--selftest',action='store_true');p.add_argument('--lock');p.add_argument('--markets');p.add_argument('--market-sha');p.add_argument('--config');p.add_argument('--out');p.add_argument('--min-coverage',type=float,default=.5);a=p.parse_args()
 if a.selftest:selftest();return
 if not all((a.lock,a.markets,a.market_sha,a.config,a.out)):p.error('lock, markets, market-sha, config and out are required')
 if not 0<a.min_coverage<=1:raise ValueError('coverage must be 0..1')
 lock=json.loads(Path(a.lock).read_text());cutoff=parse(lock['Cutoff'])
 assert cutoff<=dt.datetime(2026,11,13,3,tzinfo=UTC)
 if sha(a.markets)!=a.market_sha:raise ValueError('market observation SHA mismatch')
 markets=json.loads(Path(a.markets).read_text())
 for i,x in enumerate(markets):
  assert parse(x['ClosedUtc'])<=parse(x['AvailableUtc'])<cutoff
  if i:assert parse(markets[i-1]['ClosedUtc'])<parse(x['ClosedUtc'])
 rows=[];audit={}
 for role in ('Recovery','Growth'):
  streams={}
  for s in SC:
   x=lock['Receipts'][role][s];streams[s]=load_receipt(x['Path'],x['Sha256'],role,s,cutoff)
  v,stats=pair(streams,role,a.min_coverage);rows.extend(v);audit[role]=stats
 # Do not publish any final result before its availability, even if its close is before cutoff.
 rows=sorted([x for x in rows if parse(x['AvailableUtc'])<cutoff],key=lambda x:(parse(x['AvailableUtc']),x['Id']))
 result=dict(Config=json.loads(Path(a.config).read_text()),Markets=markets,Shadows=rows)
 Path(a.out).write_text(json.dumps(result,separators=(',',':'))+'\n')
 report=dict(Classification='NATIVE_RECEIPT_PAIRED_SHADOW_INPUT_NOT_FINANCIAL_REPLAY',LockSha=sha(a.lock),MarketsSha=a.market_sha,InputSha=sha(a.out),Pairing=audit,Published=len(rows),Limitations=['Matched subset only; unmatched trade coverage reported.','Independent shadow wallet capital differs from actual main wallet.','Cash reference for zero ReferenceBalance is prior cash, not initial floating equity.','Worst return across A/B for each cost, not probability estimate.','Receipt identity and SHA must be locked before replay; no retrospective module winner selection.'])
 Path(a.out+'.audit.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
