"""CP07 isolated causal seed profit retention, only tightens existing stops.
Must run after idle_fallback.py. No future price, no account injection, no guard relaxation.
"""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'native_replay/SeedController.cs';s=p.read_text()
def edit(a,b):
 global s
 assert s.count(a)==1,('CP07_TRAIL_ANCHOR',a,s.count(a))
 s=s.replace(a,b)
edit(' int cp07FallbackEntries;', ''' int cp07FallbackEntries;
 readonly bool cp07Trail=Environment.GetEnvironmentVariable("RESEARCH_V7_CP07_TRAIL")=="1";
 readonly Dictionary<long,double> cp07RiskDistance=new();
 int cp07TrailTightens;''')
edit('  if(Active&&at>=deadline)', '''  if(cp07Trail&&Active){
   foreach(var pos in host.Positions.Where(p=>p.Label.StartsWith("RZSEED|")).ToArray()){
    if(!cp07RiskDistance.TryGetValue(pos.Id,out double risk)||risk<=0||pos.StopLoss==null||pos.TakeProfit==null)throw new Exception("CP07_TRAIL_STATE");
    var sym=host.Symbols.GetSymbol(pos.SymbolName);
    int sign=pos.TradeType==TradeType.Buy?1:-1;double quote=sign>0?sym.Bid:sym.Ask;
    double achieved=sign*(quote-pos.EntryPrice)/risk;
    double locked=achieved>=5?3:achieved>=3?1.5:achieved>=1.5?.35:double.NaN;
    if(!double.IsFinite(locked))continue;
    double stop=pos.EntryPrice+sign*locked*risk;
    if(sign*(stop-pos.StopLoss.Value)>sym.PipSize*.01&&sign*(quote-stop)>sym.PipSize&&sign*(pos.TakeProfit.Value-stop)>sym.PipSize){
     if(!host.Protect(pos,stop,pos.TakeProfit.Value,ProtectionType.Absolute).IsSuccessful)throw new Exception("CP07_TRAIL_PROTECT");
     cp07TrailTightens++;
    }
   }
  }
  if(Active&&at>=deadline)''')
edit('recorded.Add(h.PositionId);record(h);','recorded.Add(h.PositionId);cp07RiskDistance.Remove(h.PositionId);record(h);')
edit('if(!host.Protect(pos,stop,target,ProtectionType.Absolute).IsSuccessful)throw new Exception("SEED_PROTECTION_FAILED");','''if(!host.Protect(pos,stop,target,ProtectionType.Absolute).IsSuccessful)throw new Exception("SEED_PROTECTION_FAILED");
   if(cp07Trail){double r=Math.Abs(pos.EntryPrice-stop);if(!double.IsFinite(r)||r<=0)throw new Exception("CP07_TRAIL_RISK");cp07RiskDistance.Add(pos.Id,r);}''')
edit('CP07FallbackEntries=cp07FallbackEntries,','CP07FallbackEntries=cp07FallbackEntries,CP07Trail=cp07Trail,CP07TrailTightens=cp07TrailTightens,')
p.write_text(s)
print("CP07_PROFIT_RETENTION_APPLIED_DEFAULT_OFF")
