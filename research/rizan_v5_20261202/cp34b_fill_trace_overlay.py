"""Add observational CP34B per-fill stop/target/expiry trace. No sizing or execution changes."""
from pathlib import Path
import sys
root=Path(sys.argv[1])
def edit(p,a,b):
 s=p.read_text()
 if s.count(a)!=1:raise ValueError(("CP34B_TRACE_ANCHOR",p.name,a[:100],s.count(a)))
 p.write_text(s.replace(a,b))
p=root/'native_replay/CP34BExecution.cs'
edit(p,' internal static void SelfTest(){',''' internal static void Trace(string origin,DateTime signalAt,DateTime expiry,double stopDistance,cAlgo.API.Position p,int side){
  if(!IsRecovered(origin)||Environment.GetEnvironmentVariable("RESEARCH_CP34B_TRACE")!="1")return;
  var r=new{Origin=origin,SignalAt=signalAt,Expiry=expiry,OrderId=p.Id,p.EntryTime,p.Label,p.VolumeInUnits,p.EntryPrice,Side=side,PlannedStopDistance=stopDistance,PlannedTargetR=10d,p.StopLoss,p.TakeProfit};
  Console.WriteLine("CP34B_FILL_TRACE "+System.Text.Json.JsonSerializer.Serialize(r));
 }
 internal static void SelfTest(){''')
p=root/'source/BtcEngine.cs'
edit(p,'if(result.Position!=null){if(CP34BExecution.IsRecovered(s.Origin))cp34bWasOwned=true;var p=result.Position;','if(result.Position!=null){if(CP34BExecution.IsRecovered(s.Origin))cp34bWasOwned=true;var p=result.Position;CP34BExecution.Trace(state.EntryOrigin,state.EntryAt,state.Expiry,dist,p,side);')
edit(p,'var p=result.Position;if(!replay&&!NativeFillIdentityOk(p))','var p=result.Position;CP34BExecution.Trace(state.EntryOrigin,state.EntryAt,state.Expiry,dist,p,side);if(!replay&&!NativeFillIdentityOk(p))')
print("CP34B_OBSERVATIONAL_FILL_TRACE_APPLIED")
