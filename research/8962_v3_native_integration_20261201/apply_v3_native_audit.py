"""Apply opt-in V3 diagnostic overlay after pinned V2 native patch. Never mutates repository sources."""
from pathlib import Path
import shutil, sys
d=Path(sys.argv[1])/'native_replay'
src=Path(__file__).resolve().parent
for n in ('AdaptiveKernels.cs','V3NativeAudit.cs','V3SelfTest.cs'):
    target=d/n
    if target.exists(): raise RuntimeError(f'Unexpected existing {target}')
    shutil.copy2(src/n,target)
def replace(path,old,new):
    s=path.read_text()
    if s.count(old)!=1: raise RuntimeError(f'Patch anchor count {s.count(old)} for {old[:100]}')
    path.write_text(s.replace(old,new))
p=d/'AdaptiveGrowthBrain.cs'
replace(p,'sealed record Market(DateTime Available,int Regime,double Novelty);',
          'sealed record Market(DateTime Available,int Regime,double Novelty,double Trend=0,double Volatility=0,double Return=0);')
replace(p,'z.Add(new(a.At.AddDays(1),regime,novel));','z.Add(new(a.At.AddDays(1),regime,novel,t,v,r));')
replace(p,'  if(!Enabled)return;\n  var stop=',
          '  if(!Enabled&&!V3NativeAudit.Enabled)return;\n  if(V3NativeAudit.Enabled)V3NativeAudit.Reset(output);\n  var stop=')
replace(p,'  BuildOne(x,xi,"XAUUSD",stop);BuildOne(e,ei,"EURUSD",stop);BuildOne(b,bi,"BTCUSD",stop);',
          '''  if(V3NativeAudit.Enabled){BuildV3(x,xi,"XAUUSD",stop);BuildV3(e,ei,"EURUSD",stop);BuildV3(b,bi,"BTCUSD",stop);}
  if(!Enabled)return;
  BuildOne(x,xi,"XAUUSD",stop);BuildOne(e,ei,"EURUSD",stop);BuildOne(b,bi,"BTCUSD",stop);''')
replace(p,' public static void Observe(DateTime at,double equity,bool growth){',
          ''' static void BuildV3(Data d,IEnumerable<Idea> ideas,string symbol,DateTime stop){
  var source=ideas.ToArray();
  var rows=new List<V3NativeAudit.EvidencePoint>();
  foreach(var arm in new[]{"BASE","TARGET_UP","STOP_DOWN"}){
    var variant=source.Select(a=>arm=="TARGET_UP"?a with{Target=a.Target*1.15}:arm=="STOP_DOWN"?a with{Stop=a.Stop*.90}:a);
    foreach(var o in BuildShadow(d,variant,symbol))rows.Add(new(arm,o.Entry,o.Closed,o.Normal,o.Stress));
  }
  V3NativeAudit.Build(symbol,MarketHistory(d).Select(m=>new V3NativeAudit.MarketPoint(m.Available,m.Trend,m.Volatility,m.Return)),rows,stop);
 }
 public static void Observe(DateTime at,double equity,bool growth){
  V3NativeAudit.Observe(at,equity);''')
replace(p,' public static void Finish(){',' public static void Finish(){\n  V3NativeAudit.Finish();')
p=d/'Replay.cs'
replace(p,'if(args.Length==1&&args[0]=="--adaptive-growth-selftest"){AdaptiveGrowthBrain.SelfTest();return;}',
          'if(args.Length==1&&args[0]=="--v3-selftest"){V3SelfTest.Run();return;}\nif(args.Length==1&&args[0]=="--adaptive-growth-selftest"){AdaptiveGrowthBrain.SelfTest();return;}')
print('V3_NATIVE_AUDIT_PATCH_APPLIED; opt-in diagnostic only')
