"""CP07 causal per-symbol adverse-regime de-risking; research-only.
Cap never above STATIC08. Do not allocate using unrealized or future basket P&L.
"""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'native_replay/V5ReplayGate.cs';s=p.read_text()
def edit(a,b):
 global s
 assert s.count(a)==1,('CP07_ROTATION_ANCHOR',a,s.count(a))
 s=s.replace(a,b)
edit(' internal void HyperSettle(DateTime at,string symbol,double pnl,double balanceAfter)=>hyper?.Observe(at,symbol,pnl,balanceAfter);',''' readonly bool cp07Rotation=Environment.GetEnvironmentVariable("RESEARCH_V7_CP07_SETTLED_ROTATION")=="1";
 readonly Dictionary<string,List<(DateTime At,double Return)>> cp07History=new();
 long cp07RotationCalls,cp07RotationReduced,cp07RotationInvalid;
 internal void HyperSettle(DateTime at,string symbol,double pnl,double balanceAfter){
  hyper?.Observe(at,symbol,pnl,balanceAfter);
  if(!cp07Rotation)return;
  double before=balanceAfter-pnl;
  if(symbol is not ("XAUUSD" or "BTCUSD" or "EURUSD")||!double.IsFinite(before)||before<=0||!double.IsFinite(balanceAfter)||balanceAfter<=0){cp07RotationInvalid++;return;}
  double r=Math.Log(balanceAfter/before);
  if(!double.IsFinite(r)){cp07RotationInvalid++;return;}
  if(!cp07History.TryGetValue(symbol,out var h))cp07History[symbol]=h=new();
  if(h.Count>0&&at<h[^1].At)throw new Exception("CP07_ROTATION_NONMONOTONIC");
  h.Add((at,Math.Clamp(r,-.25,.25)));
 }
 double CP07RotationCap(string symbol,DateTime at,double incumbent){
  cp07RotationCalls++;
  if(!cp07History.TryGetValue(symbol,out var h))return incumbent;
  var v=h.Where(x=>x.At<at).TakeLast(24).Select(x=>x.Return).ToArray();
  if(v.Length<16)return incumbent;
  double recent=v.TakeLast(8).Average(),longer=v.Average();
  double cap=recent<0?(longer<0?.04:.06):.08;
  if(cap<incumbent)cp07RotationReduced++;
  return Math.Min(incumbent,cap);
 }''')
edit('  adaptiveCapCalls++;','''  if(cp07Rotation)cap=CP07RotationCap(symbol,at,cap);
  adaptiveCapCalls++;''')
edit('  growthConfig.Validate();','''  growthConfig.Validate();
  if(cp07Rotation&&(!Enabled||!GrowthEnabled||!cp06SharedHeadroom||DiagnosticWallet.Enabled))throw new ArgumentException("CP07_ROTATION_SCOPE");''')
edit('cp07SmoothCalls,denied,','cp07SmoothCalls,cp07Rotation,cp07RotationCalls,cp07RotationReduced,cp07RotationInvalid,CP07RotationSettlements=cp07History.ToDictionary(x=>x.Key,x=>x.Value.Count),denied,')
p.write_text(s)
print("CP07_SETTLED_ROTATION_APPLIED_DEFAULT_OFF")
