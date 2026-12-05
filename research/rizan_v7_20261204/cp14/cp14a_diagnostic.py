#!/usr/bin/env python3
"""CP14A forensic analysis of CP13 R archives; NOT a new market replay."""
import argparse, bisect, collections, datetime as dt, gzip, hashlib, json, math, pathlib, statistics
from heapq import heappush, heappop
P=pathlib.Path(__file__).resolve().parent
CUT=dt.datetime.fromisoformat('2023-01-01T00:00:00+00:00')
T=lambda s:dt.datetime.fromisoformat(s.replace('Z','+00:00'))
sha=lambda p:hashlib.file_digest(open(p,'rb'),'sha256').hexdigest()

def read(cost):
 p=next((P/f'cp13runs/R/B{cost}').glob('*.json.gz'))
 with gzip.open(p,'rt') as f:d=json.load(f)
 assert d['Summary']['TotalContributions']==100 and not d['CashFlows'] and not d['Open'] and not d['Errors']
 assert abs(100+math.fsum(x['NetProfit'] for x in d['OrderLedger'])-d['Summary']['EndingBalance'])<.01
 cash=d['CashLedger']; times=[T(x['At']) for x in cash]; assert times==sorted(times)
 out=[]
 for x in d['Ledger']:
  if x['Origin']=='SEED' or x['AcceptedChildren']<=0:continue
  at=T(x['Entry']); close=T(x['Exit']); i=bisect.bisect_left(times,at)-1
  b=cash[i]['Balance'] if i>=0 else 100
  assert close>=at and b>0
  r=x['Pnl']/b
  assert r>-1,(cost,x,r)
  out.append(dict(key=(x['Entry'],x['Symbol'],x['Origin']),group=x['Symbol']+'|'+x['Origin'],at=at,close=close,pnl=x['Pnl'],capital=b,score=math.log1p(r)))
 assert len({x['key'] for x in out})==len(out)
 return d,out,sha(p)

def choose(rows,cut=None):
 h=collections.defaultdict(lambda:collections.deque(maxlen=32)); q=[]; decisions=[]
 # All settlement events are processed strictly before the next entry; censored events at cut never delivered.
 for n,x in enumerate(sorted(rows,key=lambda z:(z['at'],z['key']))):
  if cut and x['at']>=cut:break
  while q and q[0][0]<x['at']:
   _,_,g,s=heappop(q);h[g].append(s)
  v=h[x['group']]; upper=statistics.mean(v)+1.645*statistics.stdev(v)/math.sqrt(len(v)) if len(v)>=16 else None
  denied=upper is not None and upper<0
  decisions.append(dict(key=x['key'],group=x['group'],at=x['at'].isoformat(),close=x['close'].isoformat(),pnl=x['pnl'],capital=x['capital'],score=x['score'],n=len(v),upper=upper,deny=denied))
  if not cut or x['close']<cut:heappush(q,(x['close'],n,x['group'],x['score']))
 return decisions

def metrics(rows):
 n=len(rows); banned=[x for x in rows if x['deny']]; kept=[x for x in rows if not x['deny']]
 def desc(xs):
  pos=math.fsum(max(0,x['score']) for x in xs);neg=-math.fsum(min(0,x['score']) for x in xs)
  return {'n':len(xs),'net_realized_pnl':math.fsum(x['pnl'] for x in xs),'sum_normalized_log_scores':pos-neg,'mean_score':(pos-neg)/len(xs) if xs else None,'positive_score_sum':pos,'negative_score_abs_sum':neg,'positive_baskets':sum(x['score']>0 for x in xs),'negative_baskets':sum(x['score']<0 for x in xs)}
 return {'fixed':desc(rows),'kept':desc(kept),'vetoed':desc(banned),'score_difference_kept_minus_fixed':-math.fsum(x['score'] for x in banned)}

def main():
 ds={}; rs={}; result={'classification':'Actual archived ledger forensic and chronological observed-fill-tape diagnostic; NOT new financial replay, wallet simulation, independent OOS or counterfactual attribution.','precommit':'f6ddac1b9b30d2f64032f6b7f67947fec0a6f928','costs':{}}
 for c in (1,2):
  d,rows,rawsha=read(c);ds[c]=d;rs[c]=rows;full=choose(rows);prefix=choose(rows,CUT);assert prefix==[x for x in full if T(x['at'])<CUT]
  groups={g:metrics([x for x in full if x['group']==g]) for g in sorted({x['group'] for x in full})}
  # PnL accounting for actual orders, not an estimate of unobserved spread costs.
  orders={}
  for phase in ('seed','growth'):
   for sym in ('XAUUSD','EURUSD','BTCUSD'):
    z=[x for x in d['OrderLedger'] if x['SymbolName']==sym and x['Label'].startswith('RZSEED|')==(phase=='seed')]
    if not z:continue
    gross=math.fsum(x['GrossProfit'] for x in z);net=math.fsum(x['NetProfit'] for x in z)
    orders[phase+'|'+sym]={'orders':len(z),'gross_pnl':gross,'net_pnl':net,'gross_minus_net':gross-net,'reported_commissions_field':math.fsum(x['Commissions'] for x in z),'reported_swap':math.fsum(x['Swap'] for x in z)}
  result['costs'][str(c)]={'raw_sha256':rawsha,'balance':d['Summary']['EndingBalance'],'handoff':d['SeedAudit']['GraduationBalance'],'growth_multiple':d['Summary']['EndingBalance']/d['SeedAudit']['GraduationBalance'],'annual':[{k:a[k] for k in ['Year','Start','End','AnnualEquityDDPct','Baskets']} for a in d['Annual']],'full':metrics(full),'2023_plus_reused_history':metrics([x for x in full if T(x['at'])>=CUT]),'by_group':groups,'order_accounting':orders,'event_prefix_exact':True,'prefix_entries':len(prefix)}
  (P/f'CP14A_DECISIONS_B{c}.json').write_text(json.dumps(full,indent=2)+'\n')
 a,b=result['costs']['1'],result['costs']['2'];result['path_ratio']={'final_normal_over_stress':a['balance']/b['balance'],'handoff_normal_over_stress':a['handoff']/b['handoff'],'growth_multiple_normal_over_stress':a['growth_multiple']/b['growth_multiple'],'normal_target_gap':1e10/a['balance'],'stress_retention_pct':100*b['balance']/a['balance']}
 # Matching after the fact is an attribution diagnostic, not a rule used to trade.
 ma={x['key']:x for x in rs[1]};mb={x['key']:x for x in rs[2]};common=set(ma)&set(mb)
 match={}
 for g in sorted({x['group'] for x in rs[1]+rs[2]}):
  q=sorted(k for k in common if ma[k]['group']==g);u=[x for x in rs[1] if x['group']==g and x['key'] not in common];v=[x for x in rs[2] if x['group']==g and x['key'] not in common]
  match[g]={'matched':len(q),'B1_only':len(u),'B2_only':len(v),'B1_matched_pnl':math.fsum(ma[k]['pnl'] for k in q),'B2_matched_pnl':math.fsum(mb[k]['pnl'] for k in q),'B1_matched_score':math.fsum(ma[k]['score'] for k in q),'B2_matched_score':math.fsum(mb[k]['score'] for k in q),'B1_only_pnl':math.fsum(x['pnl'] for x in u),'B2_only_pnl':math.fsum(x['pnl'] for x in v),'same_sign':sum((ma[k]['pnl']>0)==(mb[k]['pnl']>0) for k in q)}
 result['matched_growth']={'total_matched':len(common),'B1_only':len(ma)-len(common),'B2_only':len(mb)-len(common),'by_group':match}
 result['limitations']=['Filled-basket universe endogenous and historical families selected with hindsight; no rejected proposals or full shadow signals.','Scores overlap and are not additive account returns; prior cash not necessarily equity or allocated risk.','Gross-minus-net includes reported commissions, swap and accounting costs but not a complete spread/slippage counterfactual.','Physical prefix is event tape only, not independent price feed or native financial prefix.','No new native replay or new MC.']
 (P/'CP14A_DIAGNOSTIC.json').write_text(json.dumps(result,indent=2)+'\n'); print(json.dumps({'path_ratio':result['path_ratio'],'matched':result['matched_growth'],'costs':{k:{i:v[i] for i in ('full','2023_plus_reused_history','order_accounting','prefix_entries')} for k,v in result['costs'].items()}},indent=2))
if __name__=='__main__':main()
