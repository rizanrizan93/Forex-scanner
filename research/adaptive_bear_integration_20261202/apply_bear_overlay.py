from pathlib import Path
import shutil,sys
d=Path(sys.argv[1])/'native_replay'
src=Path(__file__).resolve().parent
shutil.copy2(src.parent/'bear_intraday_v2_20261202'/'NativeBearAdmission.cs',d/'NativeBearAdmission.cs')
def rep(p,a,b):
 s=p.read_text();assert s.count(a)==1,(p,a,s.count(a));p.write_text(s.replace(a,b))
p=d/'AdaptiveGrowthBrain.cs'
s=p.read_text();i=s.rfind('}');assert i>0;p.write_text(s[:i]+(src/'BearOverlayFragment.cs.txt').read_text()+s[i:])
rep(p,'  if(!Enabled&&!V3NativeAudit.Enabled)return;', '  BearReset();\n  if(!Enabled&&!V3NativeAudit.Enabled&&!BearEnabled)return;')
rep(p,'  if(!Enabled)return;\n  BuildOne(x,xi,','  if(BearEnabled){BuildBearOne(x,xi,"XAUUSD",stop);BuildBearOne(e,ei,"EURUSD",stop);BuildBearOne(b,bi,"BTCUSD",stop);File.WriteAllText(Path.Combine(folder!,"bear_overlay_daily.json"),JsonSerializer.Serialize(bearDaily.Values.OrderBy(x=>x.Day).ThenBy(x=>x.Symbol)));}\n  if(!Enabled)return;\n  BuildOne(x,xi,')
rep(p,'  V3NativeAudit.Observe(at,equity);','  V3NativeAudit.Observe(at,equity);BearObserve(equity);')
rep(p,'  V3NativeAudit.Finish();','  V3NativeAudit.Finish();if(BearEnabled)File.WriteAllText(Path.Combine(folder!,"bear_overlay_admissions.json"),JsonSerializer.Serialize(bearAdmissions));')
p=d/'EarlyRiskPolicy.cs'
rep(p,'double adaptive=AdaptiveGrowthBrain.Factor(symbol,at);','double adaptive=AdaptiveGrowthBrain.Factor(symbol,at)*AdaptiveGrowthBrain.BearFactor(symbol);')
p=d/'Replay.cs'
rep(p,'if(args.Length==1&&args[0]=="--adaptive-growth-selftest"){AdaptiveGrowthBrain.SelfTest();return;}','if(args.Length==1&&args[0]=="--bear-overlay-selftest"){AdaptiveGrowthBrain.BearSelfTest();return;}\nif(args.Length==1&&args[0]=="--adaptive-growth-selftest"){AdaptiveGrowthBrain.SelfTest();return;}')
rep(p,'l.EntryBalance=host.Account.Balance;l.Call("PrepareBasket",point.Signal,phaseTime);','using(var bearScope=AdaptiveGrowthBrain.BeginBear(l.Symbol,l.IsXau?((X.Signal)point.Signal).Side:((E.Signal)point.Signal).Side,phaseTime,host.Account.Balance,host.Account.Equity,host.Account.Margin,seed.GrowthEnabled)){if(!bearScope.Allowed)continue;l.EntryBalance=host.Account.Balance;l.Call("PrepareBasket",point.Signal,phaseTime);}')
rep(p,'host.Btc?.Enter(bs,host.Server.TimeInUtc);','{using var bearScope=AdaptiveGrowthBrain.BeginBear("BTCUSD",bs.Side,host.Server.TimeInUtc,host.Account.Balance,host.Account.Equity,host.Account.Margin,seed.GrowthEnabled);if(bearScope.Allowed)host.Btc?.Enter(bs,host.Server.TimeInUtc);}')
print("BEAR_OVERLAY_PATCH_APPLIED")
