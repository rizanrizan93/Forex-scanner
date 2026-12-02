from pathlib import Path
import json,datetime,hashlib,contextlib,io
with contextlib.redirect_stdout(io.StringIO()):import daily_audit as a
P=Path(__file__).parent;j=json.load(open(P/'runs/r3_reference_cost1/receipt.json.bear_gate.json'));r={}
for sym,tag in [('XAU','Xau'),('EUR','Eur'),('BTC','Btc')]:
 py=a.flags(a.load(sym));native=j[tag+'Days'];assert len(py)==len(native);diff=0
 for q,n in zip(py,native):
  t=datetime.datetime.fromtimestamp(q[0]*86400,datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
  if (t,q[1],q[2],q[3])!=(n['AvailableUtc'],n['Early'],n['Persistent'],n['Drawdown']):diff+=1
 r[sym]={'observations':len(py),'flag_comparisons':3*len(py),'row_mismatches':diff}
print(json.dumps(r));assert all(v['row_mismatches']==0 for v in r.values())
(P/'P1_NATIVE_GATE_PARITY.json').write_text(json.dumps({'status':'EXACT_CLOSED_D1_FLAG_PARITY','symbols':r,'total_observations':sum(v['observations'] for v in r.values()),'total_flags':sum(v['flag_comparisons'] for v in r.values()),'native_gate_sha256':hashlib.sha256((P/'runs/r3_reference_cost1/receipt.json.bear_gate.json').read_bytes()).hexdigest()},indent=2)+'\n')
