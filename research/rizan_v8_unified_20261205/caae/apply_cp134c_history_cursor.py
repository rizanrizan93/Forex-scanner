"""Performance-only patch of CP134B; preserve original order, record and cooldown.
Research replay History is an append-only List<HistoricalTrade> (ApiStubs).
Scope only opt-in CAAE mode, exact prefix parity required."""
import pathlib,sys
p=pathlib.Path(sys.argv[1])/'native_replay/SeedController.cs'
s=p.read_text()
old='readonly List<object> caaeApplied=new();'
new=old+'\n int caaeHistoryCursor;'
assert s.count(old)==1
s=s.replace(old,new)
old='''  if(Active&&at>=deadline)foreach(var p in host.Positions.Where(p=>p.Label.StartsWith("RZSEED|")).ToArray())if(!host.ClosePosition(p).IsSuccessful)throw new Exception("SEED_EXPIRY_CLOSE");
  foreach(var h in host.History.Where(h=>h.Label.StartsWith("RZSEED|")&&!recorded.Contains(h.PositionId)).ToArray()){
   recorded.Add(h.PositionId);record(h);nextEntry=h.ClosingTime.AddMinutes(h.NetProfit<0?60:5);
  }'''
new='''  if((caae==null||!GrowthEnabled)&&Active&&at>=deadline)foreach(var p in host.Positions.Where(p=>p.Label.StartsWith("RZSEED|")).ToArray())if(!host.ClosePosition(p).IsSuccessful)throw new Exception("SEED_EXPIRY_CLOSE");
  if(caae==null){
   foreach(var h in host.History.Where(h=>h.Label.StartsWith("RZSEED|")&&!recorded.Contains(h.PositionId)).ToArray()){
    recorded.Add(h.PositionId);record(h);nextEntry=h.ClosingTime.AddMinutes(h.NetProfit<0?60:5);
   }
  }else{
   int end=host.History.Count;
   if(end<caaeHistoryCursor)throw new Exception("CAAE_HISTORY_SHRANK");
   for(;caaeHistoryCursor<end;caaeHistoryCursor++){
    var h=host.History[caaeHistoryCursor];
    if(!h.Label.StartsWith("RZSEED|")||recorded.Contains(h.PositionId))continue;
    recorded.Add(h.PositionId);record(h);nextEntry=h.ClosingTime.AddMinutes(h.NetProfit<0?60:5);
   }
   // Switching is allowed only when the portfolio is flat; seed.Enter is disabled in growth.
   if(GrowthEnabled)return;
  }'''
assert s.count(old)==1
s=s.replace(old,new)
p.write_text(s)
print('CAAE_CP134C_HISTORY_CURSOR_APPLIED; EXACT PREFIX PARITY REQUIRED')
