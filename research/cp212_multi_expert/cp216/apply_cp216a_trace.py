#!/usr/bin/env python3
"""CP216A: read-only native execution provenance, applied only to frozen CP214A.
No admission/sizing/risk changes. No LIVE source edits."""
import pathlib,sys
root=pathlib.Path(sys.argv[1])/"native_replay"
def edit(file,changes):
 p=root/file;s=p.read_text()
 for a,b in changes:
  if s.count(a)!=1: raise ValueError((file,a,s.count(a)))
  s=s.replace(a,b)
 p.write_text(s)
p=root/"Cp216Trace.cs"
if p.exists(): raise ValueError("already patched")
p.write_text('''using System.Text.Json;
using System.Security.Cryptography;
static class Cp216Trace {
 static StreamWriter? writer;
 static long seq;
 public static bool Enabled=>writer!=null;
 sealed class Scope:IDisposable {public void Dispose(){writer?.Dispose();writer=null;}}
 public static IDisposable Open(string profile,int count,string way,double cost){
  var path=Environment.GetEnvironmentVariable("CP216_TRACE_FILE");
  if(string.IsNullOrEmpty(path))return new Scope();
  if(count!=1||way.Length!=1)throw new Exception("CP216_SINGLE_PROFILE_REQUIRED");
  writer=new StreamWriter(new FileStream(path,FileMode.CreateNew,FileAccess.Write,FileShare.Read));
  seq=0;
  Emit("header",new{Schema="CP216A",ProfileSha256=Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(profile))).ToLowerInvariant(),Cost=cost,Path=way});
  return new Scope();
 }
 public static void Emit<T>(string kind,T data){
  if(writer==null)return;
  writer.WriteLine(JsonSerializer.Serialize(new{Seq=++seq,Kind=kind,Data=data}));
 }
}
''')
edit("Replay.cs",[
 ('var reports=new List<object>();','using var cp216Trace= Cp216Trace.Open(Environment.GetEnvironmentVariable("RESEARCH_CONFIGS")!,profiles.Length,path,cost);\\nvar reports=new List<object>();'.replace('\\n','\n')),
 ('l.EntryBalance=host.Account.Balance;l.Call("PrepareBasket",point.Signal,phaseTime);','''l.EntryBalance=host.Account.Balance;
      if(Cp216Trace.Enabled)Cp216Trace.Emit("growth_intent",new{At=at,Symbol=l.Symbol,Side=l.IsXau?((X.Signal)point!.Signal).Side:((E.Signal)point!.Signal).Side,Contract=l.IsXau?((X.Signal)point!.Signal).Origin:((E.Signal)point!.Signal).AsiaExtra?"ASIA":"CORE",Balance=host.Account.Balance,Equity=host.Account.Equity,Margin=host.Account.Margin,Signal=point!.Signal});
      l.Call("PrepareBasket",point.Signal,phaseTime);'''),
 ('var result=engine.Run();AdaptiveGrowthBrain.Finish();','var result=engine.Run();AdaptiveGrowthBrain.Finish();if(Cp216Trace.Enabled)Cp216Trace.Emit("terminal",new{Profile=profile.Id,Summary=engine.Summary});')
])
edit("SeedController.cs",[
 ('   var result=host.Send(sign>0?TradeType.Buy:TradeType.Sell,sym.Name,units,$"RZSEED|{at.Ticks}|0|{requests}",','''   if(Cp216Trace.Enabled)Cp216Trace.Emit("seed_intent",new{At=at,Symbol=sym.Name,Side=sign,Module=p.Trend>>8,Sl=sl,Tp=tp,Hold=hold,RiskIndex=riskIndex,Risk=risk,Reference=reference,Equity=host.Account.Equity,Margin=host.Account.Margin,Units=units,Entry=entry,Stop=stop,Target=target,Label=$"RZSEED|{at.Ticks}|0|{requests}"});
   var result=host.Send(sign>0?TradeType.Buy:TradeType.Sell,sym.Name,units,$"RZSEED|{at.Ticks}|0|{requests}",''')
])
edit("ApiStubs.cs",[
 ('  Positions.Add(pos);Account.Balance-=actualVolume*feeUnit;Mark();return new(){Position=pos};','''  if(global::Cp216Trace.Enabled)global::Cp216Trace.Emit("fill",new{PositionId=pos.Id,At=pos.EntryTime,Symbol=symbol,Side=sign,Label=label,Requested=volume,Volume=actualVolume,Entry=entry,Stop=pos.StopLoss,Target=pos.TakeProfit,Balance=Account.Balance,Equity=Account.Equity,Margin=Account.Margin,Fee=actualVolume*feeUnit});
  Positions.Add(pos);Account.Balance-=actualVolume*feeUnit;Mark();return new(){Position=pos};'''),
 ('p.StopLoss=sl;p.TakeProfit=tp;return new(){Position=p};','p.StopLoss=sl;p.TakeProfit=tp;if(global::Cp216Trace.Enabled)global::Cp216Trace.Emit("protect",new{PositionId=p.Id,At=Server.TimeInUtc,Stop=sl,Target=tp});return new(){Position=p};'),
 ('Swap=p.Swap});Mark();return new(){Position=p};','Swap=p.Swap});Mark();if(global::Cp216Trace.Enabled)global::Cp216Trace.Emit("settle",new{PositionId=p.Id,At=Server.TimeInUtc,Symbol=p.SymbolName,Label=p.Label,Exit=exit,NetProfit=pnl+p.Commissions+p.Swap,Balance=Account.Balance,Equity=Account.Equity,Margin=Account.Margin});return new(){Position=p};')
])
print("CP216A provenance-only exact anchors applied")
