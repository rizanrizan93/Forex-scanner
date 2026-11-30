"""Reconstruct normalized archived seed basket events, no price path reconstruction.
This input is not an independently simulated counterfactual fill stream.
"""
import sys,json,re
from pathlib import Path
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'reversible_regime_router_20261130'))
from daily_router_screen import records
def at(x):return int(datetime.fromisoformat(x.replace('Z','+00:00')).timestamp())
def events(name,cost,ledger,s):
 assert s['TotalContributions']==100 and s['OpenPositions']==0 and s['ErrorCount']==0
 l=sorted(ledger,key=lambda x:(at(x['Entry']),at(x['Exit'])))
 b=100.;prev=-1;out=[]
 for x in l:
  entry,exit=at(x['Entry']),at(x['Exit'])
  assert exit>=entry>=prev,(name,cost,entry,prev)
  assert b>0
  r=x['Pnl']/b
  assert r>-1 and x['AcceptedChildren']>0
  out.append(dict(Module=name,Cost=cost,Entry=entry,Exit=exit,Return=r,Symbol=x['Symbol']))
  b+=x['Pnl'];prev=exit
 assert abs(b-s['EndingBalance'])<.05
 return out
def main():
 e=[];proof=[]
 for key in ('neighbor','router'):
  for n,obj in records(key).items():
   for x in obj['results']:
    f=x['file'];m=re.search(r'(7200|7201|7202|7300).*?cost([12])',f);assert m,f
    a=events(m[1],int(m[2]),x['ledger'],x['summary']);e.extend(a)
    proof.append([m[1],int(m[2]),len(a),x['summary']['EndingBalance'],x['sha256']])
 for n,obj in records('g25').items():
  c=int(re.search(r'G25F35_B([12])',n)[1]);a=events('G25F35',c,obj['Ledger'],obj['Summary']);e.extend(a)
  proof.append(['G25F35',c,len(a),obj['Summary']['EndingBalance']])
 e.sort(key=lambda x:(x['Entry'],x['Cost'],x['Module']))
 assert len(e)==5021
 Path('ARCHIVED_BASKET_EVENTS.json').write_text(json.dumps(dict(Events=e,SourceProof=proof),separators=(',',':')))
 print('VERIFIED_BASKETS',len(e))
if __name__=='__main__':main()
