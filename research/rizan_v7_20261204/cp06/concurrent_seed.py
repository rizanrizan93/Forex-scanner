"""CP06 isolated native multi-basket SeedOnly pilot.
Use original strategy contracts and global V5 authority. No growth-phase concurrency claim.
Default off, reject use outside research SeedOnly EUR/XAU.
"""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'native_replay/SeedController.cs'
s=p.read_text()
def edit(a,b):
 global s
 assert s.count(a)==1,('CP06_SEED_ANCHOR',a[:120],s.count(a))
 s=s.replace(a,b)
edit(' DateTime deadline,nextEntry,day;', ''' readonly bool concurrent=Environment.GetEnvironmentVariable("RESEARCH_V7_CP06_CONCURRENT_SEED")=="1";
 readonly Dictionary<long,DateTime> expiryByPosition=new();
 readonly Dictionary<string,DateTime> cooldownBySymbol=new();
 int peakConcurrent,concurrentAttempts;
 DateTime deadline,nextEntry,day;''')
edit('c=SeedSettings.Current;if(c==null)return;', '''c=SeedSettings.Current;
 if(concurrent&&(c==null||!c.SeedOnly||c.Universe!=4||!V5ReplayGate.Enabled||!V5ReplayGate.GrowthEnabled||Environment.GetEnvironmentVariable("RESEARCH_V5_SEED_SIZING")!="1"||Environment.GetEnvironmentVariable("RESEARCH_V5_SEED_CAP")!="0.06"||Environment.GetEnvironmentVariable("RESEARCH_CP33_EMPTY_BTC_PREFIX")!="1"))
  throw new Exception("CP06_CONCURRENT_SEED_SCOPE");
 if(c==null)return;''')
edit('  if(Active&&at>=deadline)foreach(var p in host.Positions.Where(p=>p.Label.StartsWith("RZSEED|")).ToArray())if(!host.ClosePosition(p).IsSuccessful)throw new Exception("SEED_EXPIRY_CLOSE");','''  if(concurrent){
   foreach(var p in host.Positions.Where(p=>p.Label.StartsWith("RZSEED|")).ToArray()){
    if(!expiryByPosition.TryGetValue(p.Id,out var expires))throw new Exception("CP06_SEED_EXPIRY_MISSING");
    if(at>=expires&&!host.ClosePosition(p).IsSuccessful)throw new Exception("SEED_EXPIRY_CLOSE");
   }
  }else if(Active&&at>=deadline)foreach(var p in host.Positions.Where(p=>p.Label.StartsWith("RZSEED|")).ToArray())if(!host.ClosePosition(p).IsSuccessful)throw new Exception("SEED_EXPIRY_CLOSE");''')
edit('recorded.Add(h.PositionId);record(h);nextEntry=h.ClosingTime.AddMinutes(h.NetProfit<0?60:5);','''recorded.Add(h.PositionId);record(h);nextEntry=h.ClosingTime.AddMinutes(h.NetProfit<0?60:5);
   if(concurrent){expiryByPosition.Remove(h.PositionId);var prev=cooldownBySymbol.GetValueOrDefault(h.SymbolName);if(nextEntry>prev)cooldownBySymbol[h.SymbolName]=nextEntry;}''')
edit('||halted||Active||host.Positions.Count!=0||at<nextEntry||','''||halted||(!concurrent&&(Active||host.Positions.Count!=0||at<nextEntry))||
  (concurrent&&host.Positions.Any(p=>!p.Label.StartsWith("RZSEED|")))||''')
edit('  foreach(var p in signals){int sl=', '''  var attemptedSymbols=new HashSet<string>();
  foreach(var p in signals){int sl=''')
edit('var sym=host.Symbols.GetSymbol(Symbols[p.Symbol]);if(!sym.MarketHours.IsOpened(host.Server.TimeInUtc))continue;', '''var sym=host.Symbols.GetSymbol(Symbols[p.Symbol]);
   if(concurrent&&(at<cooldownBySymbol.GetValueOrDefault(sym.Name)||attemptedSymbols.Contains(sym.Name)||count>=Days[c.Day]))continue;
   if(!sym.MarketHours.IsOpened(host.Server.TimeInUtc))continue;''')
edit('   var result=host.Send(', '''   if(concurrent){attemptedSymbols.Add(sym.Name);concurrentAttempts++;}
   var result=host.Send(''')
edit('count++;if(!result.IsSuccessful||result.Position==null){nextEntry=host.Server.TimeInUtc.AddMinutes(5);return;}','''count++;if(!result.IsSuccessful||result.Position==null){nextEntry=host.Server.TimeInUtc.AddMinutes(5);if(concurrent){cooldownBySymbol[sym.Name]=nextEntry;continue;}return;}''')
edit('var pos=result.Position;entries++;','''var pos=result.Position;entries++;
   if(concurrent){expiryByPosition.Add(pos.Id,deadline);peakConcurrent=Math.Max(peakConcurrent,expiryByPosition.Count);}''')
edit('   Manage(host.Server.TimeInUtc);return;','''   Manage(host.Server.TimeInUtc);if(!concurrent||count>=Days[c.Day])return;''')
edit('PostfillBudgetCloses=postfillCloses,','PostfillBudgetCloses=postfillCloses,CP06Concurrent=concurrent,CP06PeakConcurrent=peakConcurrent,CP06ConcurrentAttempts=concurrentAttempts,')
p.write_text(s)
print("CP06_CONCURRENT_SEED_PATCH_APPLIED_DEFAULT_OFF")
