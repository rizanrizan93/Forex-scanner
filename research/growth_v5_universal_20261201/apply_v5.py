"""Replay-only V5.4 / V5.5 challenger. Never modify frozen V4 or LIVE cBot."""
from pathlib import Path
import sys,shutil
d=Path(sys.argv[1]);p=d/'native_replay';h=d/'source'/'PortfolioHost.cs';s=p/'SeedController.cs';r=p/'Replay.cs'
shutil.copy2(Path(__file__).with_name('UniversalGrowthV5.cs'),p/'UniversalGrowthV5.cs')
def once(path,old,new):
 x=path.read_text()
 if x.count(old)!=1:raise RuntimeError((str(path),old,x.count(old)))
 path.write_text(x.replace(old,new))
# Admit registered seed positions only in replay challenger.
once(h,'EnableBtc&&p.SymbolName=="BTCUSD"&&p.Label?.StartsWith(BtcEngine.Prefix+"|",StringComparison.Ordinal)==true);','''EnableBtc&&p.SymbolName=="BTCUSD"&&p.Label?.StartsWith(BtcEngine.Prefix+"|",StringComparison.Ordinal)==true
#if REPLAY
        || UniversalGrowthV5.Enabled&&UniversalGrowthV5.OwnSeed(p)&&(p.SymbolName=="EURUSD"||p.SymbolName=="XAUUSD")
#endif
        );''')
once(s,'public bool GrowthEnabled=>c==null||graduated!=null&&!c.SeedOnly;','public bool GrowthEnabled=>c==null||!c.SeedOnly&&(UniversalGrowthV5.Enabled||graduated!=null);')
once(s,'if(c==null||GrowthEnabled)return;peak=','if(c==null||GrowthEnabled&&!UniversalGrowthV5.Enabled)return;peak=')
once(s,'if(c==null||graduated!=null)return;','if(c==null||graduated!=null&&!UniversalGrowthV5.Enabled)return;')
# Do not stop the seed specialist at its original one-way capital handoff.
once(s,'if(host.Account.Balance>=Goal&&host.Account.Equity>=Goal){','if(!UniversalGrowthV5.Enabled&&host.Account.Balance>=Goal&&host.Account.Equity>=Goal){')
# Incremental history cursor for concurrent seed settlements. Prevent repeated
# full scan of large growth history. Original behavior is unchanged off-mode.
once(s,'DateTime deadline,nextEntry,day;','int v5HistoryCursor; DateTime deadline,nextEntry,day;')
once(s,'foreach(var h in host.History.Where(h=>h.Label.StartsWith("RZSEED|")&&!recorded.Contains(h.PositionId)).ToArray()){','''IEnumerable<HistoricalTrade> v5History=UniversalGrowthV5.Enabled?host.History.Skip(v5HistoryCursor).Where(h=>h.Label.StartsWith("RZSEED|")&&!recorded.Contains(h.PositionId)).ToArray():host.History.Where(h=>h.Label.StartsWith("RZSEED|")&&!recorded.Contains(h.PositionId)).ToArray();
  if(UniversalGrowthV5.Enabled)v5HistoryCursor=host.History.Count;
  foreach(var h in v5History){''')
once(s,'public void Enter(DateTime at){if(c==null||GrowthEnabled||graduated!=null||halted||Active||host.Positions.Count!=0||at<nextEntry','public void Enter(DateTime at,Func<string,bool>? v5Ready=null){if(c==null||!UniversalGrowthV5.Enabled&&(GrowthEnabled||graduated!=null||host.Positions.Count!=0)||halted||Active||at<nextEntry')
once(s,'var sym=host.Symbols.GetSymbol(Symbols[p.Symbol]);if(!sym.MarketHours','''var sym=host.Symbols.GetSymbol(Symbols[p.Symbol]);
   if(UniversalGrowthV5.Enabled){
      if(v5Ready==null||!v5Ready(sym.Name)){UniversalGrowthV5.SeedOwnershipBlocks++;continue;}
      if(host.Positions.Any(x=>x.SymbolName==sym.Name)){UniversalGrowthV5.SeedOwnershipBlocks++;continue;}
      if(!UniversalGrowthV5.Admit("seed",sym.Name,at))continue;
   }
   if(!sym.MarketHours''')
once(s,'double units=sym.NormalizeVolumeInUnits((1-c.EntrySizingBuffer)*Math.Min(sym.VolumeInUnitsMax,Math.Min(reference*risk/(perRisk+risk*entryCost),reference*.5/(marginUnit+.5*entryCost))),RoundingMode.Down);','''double units=sym.NormalizeVolumeInUnits((1-c.EntrySizingBuffer)*Math.Min(sym.VolumeInUnitsMax,Math.Min(reference*risk/(perRisk+risk*entryCost),reference*.5/(marginUnit+.5*entryCost))),RoundingMode.Down);
   if(UniversalGrowthV5.Enabled){
      double pendingRisk=host.Engines.Sum(e=>e.PendingRisk),pendingMargin=host.Engines.Sum(e=>e.PendingMargin);
      double openRisk=host.GuardOpenRisk(),oldMargin=host.Account.Margin;
      long lo=0,hi=(long)Math.Floor(units/sym.VolumeInUnitsStep);
      while(lo<hi){long mid=lo+(hi-lo+1)/2;double q=mid*sym.VolumeInUnitsStep;
         double after=reference-q*entryCost,m=sym.GetEstimatedMargin(sign>0?TradeType.Buy:TradeType.Sell,q);
         if(after>0&&double.IsFinite(m)&&m>0&&openRisk+pendingRisk+q*perRisk<=host.SharedRiskBudget(after)&&oldMargin+pendingMargin+m<=Math.Min(after*.5,host.SharedMarginBudget(after))&&pendingMargin+m+q*entryCost<=host.Account.FreeMargin)lo=mid;else hi=mid-1;
      }
      if(lo*sym.VolumeInUnitsStep<units)UniversalGrowthV5.SeedBudgetBlocks++;
      units=lo*sym.VolumeInUnitsStep;
   }''')
once(s,'var pos=result.Position;entries++;','''var pos=result.Position;entries++;
   if(UniversalGrowthV5.Enabled){
      UniversalGrowthV5.Register("seed",sym.Name,pos.EntryTime,reference);
      if(host.Positions.Any(q=>q.Id!=pos.Id&&!UniversalGrowthV5.OwnSeed(q)))UniversalGrowthV5.SeedOverlapEntries++;
   }''')
once(s,'if(actualRisk>reference*risk+1e-8||host.Account.Margin>host.Account.Equity*.5+1e-8||','''if(actualRisk>reference*risk+1e-8||host.Account.Margin>host.Account.Equity*.5+1e-8||
       UniversalGrowthV5.Enabled&&(host.GuardOpenRisk()+host.Engines.Sum(e=>e.PendingRisk)>host.SharedRiskBudget(Math.Min(host.Account.Balance,host.Account.Equity))+1e-8||
        host.Account.Margin+host.Engines.Sum(e=>e.PendingMargin)>host.SharedMarginBudget(Math.Min(host.Account.Balance,host.Account.Equity))+1e-8)||''')
once(r,'if(args.Length==1&&args[0]=="--early-risk-selftest")','if(args.Length==1&&args[0]=="--v5-selftest"){UniversalGrowthV5.SelfTest();return;}\nif(args.Length==1&&args[0]=="--early-risk-selftest")')
once(r,'ReplaySizing.Reset();var scenario=','ReplaySizing.Reset();UniversalGrowthV5.Reset();var scenario=')
once(r,'bool EarlyAllows(string symbol)=>earlyGraduated||','bool EarlyAllows(string symbol)=>UniversalGrowthV5.Enabled||earlyGraduated||')
once(r,'void Observe(){host.Mark();AdaptiveGrowthBrain.Observe','void Observe(){host.Mark();UniversalGrowthV5.Observe(host.Account.Equity);AdaptiveGrowthBrain.Observe')
once(r,'void RecordV5(Trade t){trades.Add(t);EarlyRiskPolicy.Record(t.Symbol,t.Exit,t.Pnl);}','void RecordV5(Trade t){trades.Add(t);EarlyRiskPolicy.Record(t.Symbol,t.Exit,t.Pnl);UniversalGrowthV5.Record(t);}')
once(r,'if(!AdaptiveGrowthBrain.Allow(l.Symbol,phaseTime))continue;','''if(UniversalGrowthV5.Enabled&&host.Positions.Any(p=>p.SymbolName==l.Symbol&&UniversalGrowthV5.OwnSeed(p))){UniversalGrowthV5.GrowthBlockedBySeed++;continue;}
      if(!UniversalGrowthV5.Admit("growth",l.Symbol,phaseTime))continue;
      if(!AdaptiveGrowthBrain.Allow(l.Symbol,phaseTime))continue;''')
once(r,'seed.Manage(host.Server.TimeInUtc);seed.Enter(at);if(seed.GrowthEnabled)','''seed.Manage(host.Server.TimeInUtc);seed.Enter(at,symbol=>{
       if(symbol=="XAUUSD"&&!hx||symbol=="EURUSD"&&!he){UniversalGrowthV5.SeedMissingQuoteBlocks++;return false;}
       return legs.All(l=>l.Symbol!=symbol||l.Basket==null&&l.Acks.Count==0&&l.Tracked==null)&&host.Positions.All(p=>p.SymbolName!=symbol);
   });if(seed.GrowthEnabled)''')
once(r,'AdaptiveGrowthBrain.Allow("BTCUSD",host.Server.TimeInUtc))host.Btc?.Enter(bs,host.Server.TimeInUtc);RecordBtc();','''AdaptiveGrowthBrain.Allow("BTCUSD",host.Server.TimeInUtc)){
       if(UniversalGrowthV5.Enabled)UniversalGrowthV5.Register("growth","BTCUSD",bs.At,Math.Min(host.Account.Balance,host.Account.Equity));
       host.Btc?.Enter(bs,host.Server.TimeInUtc);
   }RecordBtc();''')
# Keep default output identical. Extra audit in separate sidecar, not original receipt schema.
once(r,'var result=engine.Run();AdaptiveGrowthBrain.Finish();','var result=engine.Run();AdaptiveGrowthBrain.Finish();if(UniversalGrowthV5.Enabled)File.WriteAllText(args[2]+"."+profile.Id+".v5.json",JsonSerializer.Serialize(UniversalGrowthV5.Audit()));')
# Clear an empty rejected preparation only after queue, ACK and owned exposure
# are gone. Record any actual history normally; never discard a filled basket.
once(r,'if(history.Length==0)return;double pnl=history.Sum(h=>h.NetProfit);','''if(history.Length==0){
    if(UniversalGrowthV5.Enabled&&accepted==0&&l.Basket==null&&l.Acks.Count==0){l.Tracked=null;UniversalGrowthV5.EmptyTrackedCleared++;}
    return;
 }double pnl=history.Sum(h=>h.NetProfit);''')
once(r,'Observe();if(host.Positions.Any(p=>p.SymbolName=="XAUUSD")&&host.Positions.Any(p=>p.SymbolName=="EURUSD"))overlap++;','''Observe();
   if(UniversalGrowthV5.Enabled&&seed.Active&&host.Positions.Any(p=>!UniversalGrowthV5.OwnSeed(p)))UniversalGrowthV5.MixedFamilyMinutes++;
   if(host.Positions.Any(p=>p.SymbolName=="XAUUSD")&&host.Positions.Any(p=>p.SymbolName=="EURUSD"))overlap++;''')
# Read the unchanged V4 paired-outcome evaluator as evidence without enabling
# V4 risk authority. All evidence is strictly closed before the decision day.
brain=p/'AdaptiveGrowthBrain.cs'
once(brain,'if(!Enabled&&!V3NativeAudit.Enabled)return;','if(!Enabled&&!V3NativeAudit.Enabled&&!UniversalGrowthV5.ShadowRamp)return;')
once(brain,'if(!Enabled)return;\n  BuildOne','if(!Enabled&&!UniversalGrowthV5.ShadowRamp)return;\n  BuildOne')
once(brain,' public static void Observe(DateTime at,double equity,bool growth){',''' public static (int N,double Short,double Long,int Regime,double Novelty) V5Evidence(string symbol,DateTime at){
   return daily.TryGetValue((symbol,at.Date),out var q)?(q.Count,q.Short,q.Long,q.Regime,q.Novelty):(0,0,0,0,0);
 }
 public static void Observe(DateTime at,double equity,bool growth){''')
early=p/'EarlyRiskPolicy.cs'
once(early,'double adaptive=AdaptiveGrowthBrain.Factor(symbol,at);','double adaptive=AdaptiveGrowthBrain.Factor(symbol,at)*UniversalGrowthV5.SizingFactor(balance);')
# Apply independent BTC evidence to admission too.
once(r,'AdaptiveGrowthBrain.Allow("BTCUSD",host.Server.TimeInUtc)){','AdaptiveGrowthBrain.Allow("BTCUSD",host.Server.TimeInUtc)&&UniversalGrowthV5.Admit("growth","BTCUSD",host.Server.TimeInUtc)){')
print('V5_PATCH_APPLIED_REPLAY_ONLY')
