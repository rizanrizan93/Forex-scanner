"""Offline research promotion guard. Does not select trades or deploy.
Require independently verified, matched native terminal records. Missing
records block promotion; do not combine different engines as one incumbent.
"""
import math
EXPECTED={("ROLLING",y,c) for y in range(2012,2027) for c in (1,2)}|{("CONTINUOUS",2012,c) for c in (1,2)}

def gate(incumbent,candidate,require_full=True):
    issues=[]
    def index(records,label):
        result={}
        for r in records:
            k=(r['scope'],r['start'],r['cost'])
            if k in result: issues.append(f'{label}: duplicate {k}')
            result[k]=r
        if len({r.get('engine') for r in records})!=1 or any(not r.get('engine') for r in records):issues.append(f'{label}: mixed or absent engine identity')
        return result
    b=index(incumbent,'incumbent');a=index(candidate,'candidate')
    required=EXPECTED if require_full else set(b)
    if not required:issues.append('no reference windows')
    if require_full and (set(b)!=required or set(a)!=required):issues.append('full 32-arm matched matrix missing or extra arms')
    for k in sorted(required):
        if k not in b or k not in a:issues.append(f'{k}: missing matched terminal');continue
        x,y=b[k],a[k]
        fields=('input_manifest_sha256','cutoff','initial','leverage','cost_model_id','replay_protocol_id')
        if any(not x.get(f) or x.get(f)!=y.get(f) for f in fields):issues.append(f'{k}: unmatched input/protocol identity')
        if any(r.get('receipt_verified') is not True for r in (x,y)):issues.append(f'{k}: raw receipt not independently verified')
        if y.get('initial')!=100 or y.get('leverage')!=200:issues.append(f'{k}: wrong wallet or leverage')
        if any(y.get(f)!=0 for f in ('additional_cash','errors','terminal_forced_closes','open_positions')):issues.append(f'{k}: terminal accounting/position violation')
        vals=[x.get('balance'),y.get('balance'),y.get('dd'),y.get('margin')]
        if any(not isinstance(v,(int,float)) or not math.isfinite(v) for v in vals):issues.append(f'{k}: invalid financial metrics');continue
        old,new,dd,margin=vals
        if new<old-max(1e-8,abs(old)*1e-12):issues.append(f'{k}: balance regression')
        if not 0<=dd<60 or not 0<=margin<=50:issues.append(f'{k}: risk cap failed')
    return {'status':'BLOCKED' if issues else 'HISTORICAL_NONREGRESSION_PASS_ONLY','required_arms':len(required),'matched_arms':len(set(b)&set(a)&required),'issues':issues,'live_qualified':False}

def selftest():
    b=[];a=[]
    for scope,y,c in sorted(EXPECTED):
        r=dict(scope=scope,start=y,cost=c,input_manifest_sha256='a',cutoff='locked',initial=100,leverage=200,cost_model_id='native',replay_protocol_id='locked',receipt_verified=True,additional_cash=0,errors=0,terminal_forced_closes=0,open_positions=0,balance=100,dd=50,margin=40)
        b.append(dict(r,engine='I'));a.append(dict(r,engine='C',balance=101))
    assert gate(b,a)['status']=='HISTORICAL_NONREGRESSION_PASS_ONLY'
    assert gate(b,a[:-1])['status']=='BLOCKED'
    for change in ({'balance':99},{'dd':60},{'margin':50.01},{'receipt_verified':False},{'cutoff':'different'},{'engine':'mixed'},{'additional_cash':1},{'balance':float('nan')}):
        assert gate(b,[dict(a[0],**change),*a[1:]])['status']=='BLOCKED',change
    assert not gate(b,a)['live_qualified']
    print('PASS: 11 offline guard tests; no LIVE qualification')
if __name__=='__main__':selftest()
