#!/usr/bin/env python3
"""CP214A opt-in symmetric causal proxy and native ownership diagnostic.
Apply to original CP198C source, not CP213B or LIVE. No exact donor parity claim.
"""
import pathlib,sys
root=pathlib.Path(sys.argv[1])/"native_replay"
def edit(file,changes):
 p=root/file;s=p.read_text()
 for a,b in changes:
  if s.count(a)!=1: raise ValueError((file,a,s.count(a)))
  s=s.replace(a,b)
 p.write_text(s)
edit("AdaptiveGrowthBrain.cs",[
 (" public static bool DonorAllow(string symbol,DateTime at,int side,string donor){",''' public static bool CP214Enabled=>Environment.GetEnvironmentVariable("RESEARCH_CP214_SYMMETRIC")=="1";
 static readonly Dictionary<(string,DateTime,int,string),int> cp214Votes=new();
 static readonly Dictionary<string,int> cp214Counts=new();
 static int CP214Vote(DonorRow[] history,int side,int regime,DateTime at){
  var parent=history.Where(x=>x.Side==side&&x.Known<at&&x.Known>=at.AddDays(-730)).OrderBy(x=>x.Known).TakeLast(64).ToArray();
  var local=parent.Where(x=>x.Regime==regime).ToArray();
  var a=local.Length>=16?local:parent;
  if(a.Length<(local.Length>=16?16:32))return 0;
  (double Mean,double Se) Stats(bool stress){
   var v=a.Select(x=>Math.Log(Math.Max(.01,1+.02*(stress?x.S:x.N)))).ToArray();
   var mean=v.Average();return(mean,Math.Sqrt(v.Sum(x=>(x-mean)*(x-mean))/(v.Length-1)/v.Length));
  }
  var n=Stats(false);var z=Stats(true);
  if(n.Mean+n.Se<0&&z.Mean+z.Se<0)return -1;
  if(n.Mean-n.Se>0&&z.Mean-z.Se>0)return 1;
  return 0;
 }
 public static bool CP214Permit(string symbol,DateTime at,int side,string donor){
  if(!CP214Enabled)return false;
  int vote=cp214Votes.GetValueOrDefault((symbol,at,side,donor));
  string k=symbol+"_"+donor+"_"+(vote<0?"NEGATIVE":vote>0?"POSITIVE":"UNKNOWN");
  cp214Counts[k]=cp214Counts.GetValueOrDefault(k)+1;
  // Neutral retains native opportunity, not positive proof. Negative both-cost confidence vetoes only its own contract.
  return vote>=0;
 }
 public static object CP214Audit()=>new{Enabled=CP214Enabled,Decisions=cp214Counts,Policy="symmetric paired proxy veto; native risk; early growth before seed on flat portfolio"};
 public static void CP214SelfTest(){
  var t=DateTime.UnixEpoch.AddDays(10000);
  var r=Enumerable.Range(1,16).Select(i=>new DonorRow("G",1,1,t.AddDays(-i-1),t.AddDays(-i),1,.5)).ToArray();
  void Eq(int v,int expected,string name){if(v!=expected)throw new Exception("CP214_"+name);}
  Eq(CP214Vote(r,1,1,t),1,"positive");
  Eq(CP214Vote(r.Select(x=>x with{N=-1,S=-1}).ToArray(),1,1,t),-1,"negative");
  Eq(CP214Vote(r.Select(x=>x with{S=-1}).ToArray(),1,1,t),0,"cost_conflict");
  Eq(CP214Vote(r.Take(15).ToArray(),1,1,t),0,"sparse");
  Eq(CP214Vote(r,-1,1,t),0,"side");
  Eq(CP214Vote(r,1,-1,t),0,"regime_sparse");
  Eq(CP214Vote(r.Append(new DonorRow("G",1,1,t,t,-100,-100)).ToArray(),1,1,t),1,"same_time");
  Eq(CP214Vote(r.Append(new DonorRow("G",1,1,t,t.AddDays(1),-100,-100)).ToArray(),1,1,t),1,"future");
  Console.WriteLine("CP214 PASS 8 symmetric paired proxy tests");
 }
 public static bool DonorAllow(string symbol,DateTime at,int side,string donor){
  if(CP214Enabled)return CP214Permit(symbol,at,side,donor);'''),
 ("  donorScores[(symbol,at,side,donor)]=DonorScore(past.Where(x=>x.Donor==donor).ToArray(),side,regime);",'''  var own=past.Where(x=>x.Donor==donor).ToArray();
  donorScores[(symbol,at,side,donor)]=DonorScore(own,side,regime);
  if(CP214Enabled)cp214Votes[(symbol,at,side,donor)]=CP214Vote(own,side,regime,at);'''),
 ("  hybridChecks=hybridPermits=0;LoadNativePairs(e);",'''  cp214Votes.Clear();cp214Counts.Clear();
  if(CP214Enabled&&(!DonorEnabled||ReferenceEnabled||HybridEnabled||Environment.GetEnvironmentVariable("RESEARCH_CP180_JOINT")=="1"||Environment.GetEnvironmentVariable("RESEARCH_CAAE_SHADOW")==null||SeedSettings.Current==null))
   throw new Exception("CP214_REQUIRES_CAAE_SEED_AND_PAIRED_PROXY_ONLY");
  hybridChecks=hybridPermits=0;LoadNativePairs(e);''')
])
edit("Replay.cs",[
 ('if(args.Length==1&&args[0]=="--cp198-selftest")','if(args.Length==1&&args[0]=="--cp214-selftest"){AdaptiveGrowthBrain.CP214SelfTest();return;}\nif(args.Length==1&&args[0]=="--cp198-selftest")'),
 (' bool EarlyAllows(string symbol)=>',''' bool CP214Idle()=>host.Positions.Count==0&&legs.All(k=>!k.Active&&k.Basket==null&&k.Acks.Count==0)&&!addon.Active&&host.Btc?.ResearchBatchQueued!=true&&host.Btc?.ResearchExitPending!=true&&host.Btc?.ResearchFaulted!=true&&host.PortfolioReady&&host.NoForeignExposure();
 bool EarlyAllows(string symbol)=>'''),
 ('if((seed.GrowthEnabled||(AdaptiveGrowthBrain.HybridEnabled&&hasSignal','if((seed.GrowthEnabled||(AdaptiveGrowthBrain.CP214Enabled&&hasSignal&&CP214Idle())||(AdaptiveGrowthBrain.HybridEnabled&&hasSignal'),
 ('seed.Manage(host.Server.TimeInUtc);if((!AdaptiveGrowthBrain.HybridEnabled&&Environment.GetEnvironmentVariable("RESEARCH_CP180_JOINT")!="1")||','''seed.Manage(host.Server.TimeInUtc);
   // In diagnostic mode BTC has its own early opportunity before seed ownership.
   if(AdaptiveGrowthBrain.CP214Enabled&&!seed.GrowthEnabled&&CP214Idle()&&EarlyAllows("BTCUSD")&&hb&&cfg.Btc&&bt.TryGetValue(at,out var earlyBs)&&BtcResearchFilter.Allow(earlyBs)&&AdaptiveGrowthBrain.DonorAllow("BTCUSD",at,earlyBs.Side,"G")&&AdaptiveGrowthBrain.Allow("BTCUSD",host.Server.TimeInUtc))host.Btc?.Enter(earlyBs,host.Server.TimeInUtc);
   if((!AdaptiveGrowthBrain.CP214Enabled&&!AdaptiveGrowthBrain.HybridEnabled&&Environment.GetEnvironmentVariable("RESEARCH_CP180_JOINT")!="1")||'''),
 ('&&host.Btc?.ResearchExitPending!=true))seed.Enter(at);','&&host.Btc?.ResearchExitPending!=true&&(!AdaptiveGrowthBrain.CP214Enabled||CP214Idle())))seed.Enter(at);'),
 ('HybridAudit=AdaptiveGrowthBrain.HybridAudit(),SeedAudit=','HybridAudit=AdaptiveGrowthBrain.HybridAudit(),CP214Audit=AdaptiveGrowthBrain.CP214Audit(),SeedAudit=')
])
print("CP214A exact source anchors applied")
