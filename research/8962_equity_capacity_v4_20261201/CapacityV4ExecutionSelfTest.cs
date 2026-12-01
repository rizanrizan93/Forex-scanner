using System;
using cAlgo.API;
using System.Text.Json;
static class CapacityV4ExecutionSelfTest {
 public static void Run(){
  string? a=Environment.GetEnvironmentVariable("RESEARCH_CAPACITY_AUDIT"),e=Environment.GetEnvironmentVariable("RESEARCH_CAPACITY_ENFORCE");
  try{
   var h=new Host();h.Account.Balance=h.Account.Equity=10000;h.Account.Margin=0;h.EnableTrading=true;
   var x=h.Symbols.GetSymbol("XAUUSD");x.Bid=2500;x.Ask=2500.26;
   Environment.SetEnvironmentVariable("RESEARCH_CAPACITY_AUDIT","0");Environment.SetEnvironmentVariable("RESEARCH_CAPACITY_ENFORCE","0");
   if(!h.ResearchCapacityPreflight(TradeType.Buy,"XAUUSD",x.VolumeInUnitsMax+1,100))throw new Exception("DEFAULT_MODE_CHANGED");
   Environment.SetEnvironmentVariable("RESEARCH_CAPACITY_AUDIT","1");
   if(!h.ResearchCapacityPreflight(TradeType.Buy,"XAUUSD",x.VolumeInUnitsMax+1,100))throw new Exception("AUDIT_MODE_BLOCKED");
   Environment.SetEnvironmentVariable("RESEARCH_CAPACITY_ENFORCE","1");
   int before=h.Requests;
   var rejected=h.Send(TradeType.Buy,"XAUUSD",x.VolumeInUnitsMax+1,"FIXTURE",100,100,"fixture");
   if(rejected.IsSuccessful||h.Requests!=before)throw new Exception("ENFORCE_SENT_INVALID_REQUEST");
   if(!h.ResearchCapacityPreflight(TradeType.Buy,"XAUUSD",x.VolumeInUnitsMin,100))throw new Exception("VALID_MIN_ORDER_BLOCKED");
   using var doc=JsonDocument.Parse(JsonSerializer.Serialize(h.ResearchCapacityV4Audit()));var q=doc.RootElement;
   if(q.GetProperty("Checks").GetInt64()!=3||q.GetProperty("WouldReject").GetInt64()!=2||q.GetProperty("ActualBlocked").GetInt64()!=1)throw new Exception("AUDIT_COUNTERS");
   Console.WriteLine("PASS V4 native order preflight integration: default neutral, audit observes, enforcement blocks invalid volume before request, valid minimum order allowed");
  }finally{Environment.SetEnvironmentVariable("RESEARCH_CAPACITY_AUDIT",a);Environment.SetEnvironmentVariable("RESEARCH_CAPACITY_ENFORCE",e);}
 }
}
