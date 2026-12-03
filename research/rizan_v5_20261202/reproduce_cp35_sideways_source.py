"""Generate exact CP35 screen from archived executed CP33F source (not an unverified checkout)."""
from pathlib import Path
import hashlib,sys
p=Path(sys.argv[1]);b=p.read_bytes()
assert hashlib.sha256(b).hexdigest()=="9b8f8e325a5fb7754f06ed6e03fcb707a495d48e4c09df69b6cb6ab0449d9bc2"
s=b.decode()
def edit(old,new):
 global s
 assert s.count(old)==1,(old[:60],s.count(old))
 s=s.replace(old,new)
edit("CP33F prereg ec63c9d8","CP35 prereg f94e959e")
edit("ema20=h.close.ewm(span=20,adjust=False,min_periods=80).mean();ema80=h.close.ewm(span=80,adjust=False,min_periods=80).mean();trend=np.sign(ema20-ema80).reindex(q.index,method='ffill').fillna(0)","ema20=h.close.ewm(span=20,adjust=False,min_periods=80).mean();ema80=h.close.ewm(span=80,adjust=False,min_periods=80).mean();hp=h.close.shift(1);htr=pd.concat([h.high-h.low,(h.high-hp).abs(),(h.low-hp).abs()],axis=1).max(axis=1);hatr=htr.ewm(alpha=1/14,adjust=False,min_periods=14).mean();neutral=((ema20-ema80).abs()<=.5*hatr).reindex(q.index,method='ffill').fillna(False)")
edit("buy=ok&(q.close>hi)&(trend>0);sell=ok&(q.close<lo)&(trend<0);assert not (buy&sell).any()","buy=ok&neutral&(q.low<lo)&(q.close>lo)&(q.close>q.open);sell=ok&neutral&(q.high>hi)&(q.close<hi)&(q.close<q.open);both=buy&sell;buy=buy&~both;sell=sell&~both;assert not (buy&sell).any()")
edit("cp33f_trend_screen_actual.json","cp35_sideways_sweep_actual.json")
b=s.encode()
assert hashlib.sha256(b).hexdigest()=="538f3e09fa6b3a21dc5d5d253feb065462bed6582f1853a905a2387f336e1876"
Path("cp35_sideways_sweep.py").write_bytes(b)
print("CP35 source hash verified")
