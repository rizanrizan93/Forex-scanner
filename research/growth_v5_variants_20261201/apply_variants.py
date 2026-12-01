"""V5.3 per-symbol regime routing and original benchmark multi-seed pilot.
Only replay source; no production cBot changes. Default mode is original.
"""
from pathlib import Path
import sys,shutil
d=Path(sys.argv[1]);p=d/'native_replay';h=d/'source'/'PortfolioHost.cs';s=p/'SeedController.cs';r=p/'Replay.cs';b=p/'AdaptiveGrowthBrain.cs'
shutil.copy2(Path(__file__).with_name('V5Variants.cs'),p/'V5Variants.cs')
def once(path,old,new):
 x=path.read_text()
 if x.count(old)!=1:raise RuntimeError((str(path),old,x.count(old)))
 path.write_text(x.replace(old,new))
once(h,'EnableBtc&&p.SymbolName=="BTCUSD"&&p.Label?.StartsWith(BtcEngine.Prefix+"|",StringComparison.Ordinal)==true);','''EnableBtc&&p.SymbolName=="BTCUSD"&&p.Label?.StartsWith(BtcEngine.Prefix+"|",StringComparison.Ordinal)==true
#if REPLAY
 || V5Variants.Concurrent&&p.Label?.StartsWith("RZSEED|",StringComparison.Ordinal)==true&&(p.SymbolName=="EURUSD"||p.SymbolName=="XAUUSD")
#endif
 );''')
# Expose regime from unchanged closed-day evaluator; do not enable risk authority.
once(b,'if(!Enabled&&!V3NativeAudit.Enabled)return;','if(!Enabled&&!V3NativeAudit.Enabled&&!V5Variants.Regime)return;')
once(b,'if(!Enabled)return;\n  BuildOne','if(!Enabled&&!V5Variants.Regime)return;\n  BuildOne')
once(b,' public static void Observe(DateTime at,double equity,bool growth){',''' public static (int Regime,double Novelty,bool Ready) V5Regime(string symbol,DateTime at){
   return daily.TryGetValue((symbol,at.Date),out var q)?(q.Regime,q.Novelty,q.Regime!=0):(0,0,false);
 }
 public static void Observe(DateTime at,double equity,bool growth){''')
once(s,'DateTime deadline,nextEntry,day;','''readonly Dictionary<int,DateTime> deadlines=new();readonly Dictionary<long,int> seedModules=new();
 readonly Dictionary<(string,int),DateTime> cooldown=new();int historyCursor;
 DateTime deadline,nextEntry,day;''')
once(s,'public bool GrowthEnabled=>c==null||graduated!=null&&!c.SeedOnly;','public bool GrowthEnabled=>c==null||!c.SeedOnly&&(V5Variants.Regime||graduated!=null);')
once(s,'if(c==null||GrowthEnabled)return;peak=','if(c==null||GrowthEnabled&&!V5Variants.Regime)return;peak=')
once(s,'if(Active&&at>=deadline)foreach(var p in host.Positions.Where(p=>p.Label.StartsWith("RZSEED|")).ToArray())','if(Active&&(V5Variants.MultiSeed||at>=deadline))foreach(var p in host.Positions.Where(p=>p.Label.StartsWith("RZSEED|")&&(!V5Variants.MultiSeed||at>=deadlines.GetValueOrDefault(p.Id,DateTime.MinValue))).ToArray())')
once(s,'foreach(var h in host.History.Where(h=>h.Label.StartsWith("RZSEED|")&&!recorded.Contains(h.PositionId)).ToArray()){','''var hist=V5Variants.Enabled?host.History.Skip(historyCursor).Where(h=>h.Label.StartsWith("RZSEED|")&&!recorded.Contains(h.PositionId)).ToArray():host.History.Where(h=>h.Label.StartsWith("RZSEED|")&&!recorded.Contains(h.PositionId)).ToArray();
  if(V5Variants.Enabled)historyCursor=host.History.Count;
  foreach(var h in hist){''')
once(s,'recorded.Add(h.PositionId);record(h);nextEntry=h.ClosingTime.AddMinutes(h.NetProfit<0?60:5);','''recorded.Add(h.PositionId);record(h);nextEntry=h.ClosingTime.AddMinutes(h.NetProfit<0?60:5);
   if(V5Variants.MultiSeed){deadlines.Remove((int)h.PositionId);if(seedModules.Remove(h.PositionId,out int m)){var k=(h.SymbolName,m);cooldown[k]=new[]{nextEntry,cooldown.GetValueOrDefault(k)}.Max();}}''')
once(s,'if(host.Account.Balance>=Goal&&host.Account.Equity>=Goal){','if(!V5Variants.Regime&&host.Account.Balance>=Goal&&host.Account.Equity>=Goal){')
once(s,'public void Enter(DateTime at){if(c==null||GrowthEnabled||graduated!=null||halted||Active||host.Positions.Count!=0||at<nextEntry||','''public void Enter(DateTime at,Func<string,bool>? ready=null){if(c==null||GrowthEnabled&&!V5Variants.Regime||graduated!=null||halted||!V5Variants.MultiSeed&&(Active||at<nextEntry)||!V5Variants.Concurrent&&host.Positions.Count!=0||''')
once(s,'if(at.Date!=day){day=at.Date;count=0;}if(count>=Days[c.Day])return;','''if(V5Variants.MultiSeed&&host.Account.Balance>=Goal&&host.Account.Equity>=Goal&&(gateDays==null||gateDays.Contains(at.Year*10000+at.Month*100+at.Day))){V5Variants.Draining++;return;}
  if(at.Date!=day){day=at.Date;count=0;}if(!V5Variants.MultiSeed&&count>=Days[c.Day])return;''')
once(s,'var sym=host.Symbols.GetSymbol(Symbols[p.Symbol]);if(!sym.MarketHours','''var sym=host.Symbols.GetSymbol(Symbols[p.Symbol]);
   if(V5Variants.Concurrent&&(ready==null||!ready(sym.Name))){V5Variants.SeedMissingQuote++;continue;}
   if(V5Variants.Regime&&(!V5Variants.Seed(sym.Name,at)||host.Positions.Any(x=>x.SymbolName==sym.Name)))continue;
   if(V5Variants.MultiSeed&&at<cooldown.GetValueOrDefault((sym.Name,p.Trend>>8)))continue;
   if(!sym.MarketHours''')
once(s,'if(c.GuardStart>0&&peak>0&&(peak-host.Account.Equity)/peak>=c.GuardStart)risk*=c.GuardFactor;','''if(c.GuardStart>0&&peak>0&&(peak-host.Account.Equity)/peak>=c.GuardStart)risk*=c.GuardFactor;
   bool overlapSeed=V5Variants.MultiSeed&&Active;
   if(overlapSeed)risk*=V5Variants.OverlapRisk;''')
once(s,'if(units<sym.VolumeInUnitsMin){unaffordable++;continue;}','''if(V5Variants.Concurrent){
     double oldRisk=host.GuardOpenRisk(),pendingRisk=host.Engines.Sum(e=>e.PendingRisk),pendingMargin=host.Engines.Sum(e=>e.PendingMargin);
     long lo=0,hi=(long)Math.Floor(units/sym.VolumeInUnitsStep);
     while(lo<hi){long mid=lo+(hi-lo+1)/2;double q=mid*sym.VolumeInUnitsStep;
       double after=reference-q*entryCost,m=sym.GetEstimatedMargin(sign>0?TradeType.Buy:TradeType.Sell,q);
       if(after>0&&double.IsFinite(m)&&m>0&&oldRisk+pendingRisk+q*perRisk<=host.SharedRiskBudget(after)&&host.Account.Margin+pendingMargin+m<=Math.Min((overlapSeed?V5Variants.OverlapMargin:.5)*after,host.SharedMarginBudget(after))&&m+pendingMargin+q*entryCost<=host.Account.FreeMargin)lo=mid;else hi=mid-1;
     }
     if(lo*sym.VolumeInUnitsStep<units)V5Variants.SeedBudgetBlocks++;
     units=lo*sym.VolumeInUnitsStep;
   }
   if(units<sym.VolumeInUnitsMin){unaffordable++;continue;}''')
once(s,'count++;if(!result.IsSuccessful||result.Position==null){nextEntry=host.Server.TimeInUtc.AddMinutes(5);return;}','''count++;if(!result.IsSuccessful||result.Position==null){nextEntry=host.Server.TimeInUtc.AddMinutes(5);if(V5Variants.MultiSeed){cooldown[(sym.Name,p.Trend>>8)]=nextEntry;continue;}return;}''')
once(s,'var pos=result.Position;entries++;','''var pos=result.Position;entries++;
   if(V5Variants.MultiSeed){deadlines[pos.Id]=deadline;seedModules[pos.Id]=p.Trend>>8;int n=host.Positions.Count(x=>x.Label.StartsWith("RZSEED|"));V5Variants.PeakSeedPositions=Math.Max(V5Variants.PeakSeedPositions,n);if(n>1)V5Variants.SeedConcurrentEntries++;}''')
once(s,'if(actualRisk>reference*risk+1e-8||host.Account.Margin>host.Account.Equity*.5+1e-8||','''if(actualRisk>reference*risk+1e-8||host.Account.Margin>host.Account.Equity*.5+1e-8||
       V5Variants.Concurrent&&(host.GuardOpenRisk()+host.Engines.Sum(e=>e.PendingRisk)>host.SharedRiskBudget(Math.Min(host.Account.Balance,host.Account.Equity))+1e-8||host.Account.Margin+host.Engines.Sum(e=>e.PendingMargin)>host.SharedMarginBudget(Math.Min(host.Account.Balance,host.Account.Equity))+1e-8)||''')
once(s,'Manage(host.Server.TimeInUtc);return;','Manage(host.Server.TimeInUtc);if(!V5Variants.MultiSeed||graduated!=null||halted)return;')
# Track seed throughout each active minute, not only at other strategy signals.
# Apply to both new variants; old benchmark path unchanged when off.
once(r,'ReplaySizing.Reset();var scenario=','ReplaySizing.Reset();V5Variants.Reset();var scenario=')
once(r,'if(legs.All(l=>!l.Active)&&!host.Positions.Any(p=>p.SymbolName=="BTCUSD")){while(si<signals.Length','if((!V5Variants.Enabled||!seed.Active)&&legs.All(l=>!l.Active)&&!host.Positions.Any(p=>p.SymbolName=="BTCUSD")){while(si<signals.Length')
once(r,'if(!AdaptiveGrowthBrain.Allow(l.Symbol,phaseTime))continue;','''if(V5Variants.Regime&&(host.Positions.Any(p=>p.SymbolName==l.Symbol&&p.Label.StartsWith("RZSEED|"))||!V5Variants.Growth(l.Symbol,phaseTime,l.IsXau?((X.Signal)point!.Signal).Side:((E.Signal)point!.Signal).Side)))continue;
      if(!AdaptiveGrowthBrain.Allow(l.Symbol,phaseTime))continue;''')
once(r,'seed.Manage(host.Server.TimeInUtc);seed.Enter(at);if(seed.GrowthEnabled)','''seed.Manage(host.Server.TimeInUtc);seed.Enter(at,symbol=>(symbol=="XAUUSD"?hx:he)&&(!V5Variants.Regime||legs.All(l=>l.Symbol!=symbol||l.Basket==null&&l.Acks.Count==0)));if(seed.GrowthEnabled)''')
once(r,'BtcResearchFilter.Allow(bs)&&AdaptiveGrowthBrain.Allow("BTCUSD",host.Server.TimeInUtc))','BtcResearchFilter.Allow(bs)&&AdaptiveGrowthBrain.Allow("BTCUSD",host.Server.TimeInUtc)&&V5Variants.Growth("BTCUSD",host.Server.TimeInUtc,bs.Side))')
once(r,'if(legs.Any(l=>l.Active)||host.Positions.Any(p=>p.SymbolName=="BTCUSD"))for','if(V5Variants.Enabled&&seed.Active||legs.Any(l=>l.Active)||host.Positions.Any(p=>p.SymbolName=="BTCUSD"))for')
once(r,'if(legs.All(l=>!l.Active)&&!host.Positions.Any(p=>p.SymbolName=="BTCUSD"))break;','if((!V5Variants.Enabled||!seed.Active)&&legs.All(l=>!l.Active)&&!host.Positions.Any(p=>p.SymbolName=="BTCUSD"))break;')
# Sidecar audit. Original receipt schema unaffected.
once(r,'var result=engine.Run();AdaptiveGrowthBrain.Finish();','var result=engine.Run();AdaptiveGrowthBrain.Finish();if(V5Variants.Enabled)File.WriteAllText(args[2]+"."+profile.Id+".v5.json",JsonSerializer.Serialize(V5Variants.Audit()));')
print('V5_VARIANTS_REPLAY_ONLY_APPLIED')
