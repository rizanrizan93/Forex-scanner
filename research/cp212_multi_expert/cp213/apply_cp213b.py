#!/usr/bin/env python3
"""CP213B: per-signal growth admission independent of seed graduation.
Research only; original CP198C source. CP182 paired single-position proxy is
not a full native shadow or CP187 exact reference. Never enable LIVE."""
import pathlib,sys
root=pathlib.Path(sys.argv[1])/"native_replay"
def edit(file,changes):
 p=root/file;s=p.read_text()
 for a,b in changes:
  assert s.count(a)==1,(file,a,s.count(a))
  s=s.replace(a,b)
 p.write_text(s)
edit("AdaptiveGrowthBrain.cs",[
 (" public static bool DonorAllow(string symbol,DateTime at,int side,string donor){",''' public static bool CP213Enabled=>Environment.GetEnvironmentVariable("RESEARCH_CP213_EARLY")=="1";
 static readonly Dictionary<string,int> cp213Checks=new(),cp213Permits=new();
 public static bool CP213Permit(string symbol,DateTime at,int side){
  if(!CP213Enabled)return false;
  cp213Checks[symbol]=cp213Checks.GetValueOrDefault(symbol)+1;
  double? g=donorScores.GetValueOrDefault((symbol,at,side,"G"));
  double? s=donorScores.GetValueOrDefault((symbol,at,side,"S"));
  // Evidence is strictly closed before this signal; unknown does not equal positive.
  bool pass=g.HasValue&&g.Value>0&&(!s.HasValue||g.Value>s.Value);
  if(pass)cp213Permits[symbol]=cp213Permits.GetValueOrDefault(symbol)+1;
  return pass;
 }
 public static object CP213Audit()=>new{Enabled=CP213Enabled,Checks=cp213Checks,Permits=cp213Permits,Policy="positive matured paired proxy edge relative to seed; no global seed graduation"};
 public static bool DonorAllow(string symbol,DateTime at,int side,string donor){
  if(CP213Enabled)return true;'''),
 ("  hybridChecks=hybridPermits=0;LoadNativePairs(e);",'''  cp213Checks.Clear();cp213Permits.Clear();
  if(CP213Enabled&&(!DonorEnabled||ReferenceEnabled||HybridEnabled||Environment.GetEnvironmentVariable("RESEARCH_CP180_JOINT")=="1"||Environment.GetEnvironmentVariable("RESEARCH_CAAE_SHADOW")==null||SeedSettings.Current==null))
   throw new Exception("CP213_REQUIRES_CAAE_SEED_AND_PAIRED_PROXY_ONLY");
  hybridChecks=hybridPermits=0;LoadNativePairs(e);''')
])
edit("Replay.cs",[
 (' bool EarlyAllows(string symbol)=>',''' bool CP213Idle()=>host.Positions.Count==0&&legs.All(k=>!k.Active&&k.Basket==null&&k.Acks.Count==0)&&!addon.Active&&host.Btc?.ResearchBatchQueued!=true&&host.Btc?.ResearchExitPending!=true&&host.Btc?.ResearchFaulted!=true&&host.PortfolioReady&&host.NoForeignExposure();
 bool EarlyAllows(string symbol)=>'''),
 ('if((seed.GrowthEnabled||(AdaptiveGrowthBrain.HybridEnabled&&hasSignal', 'if((seed.GrowthEnabled||(AdaptiveGrowthBrain.CP213Enabled&&hasSignal&&CP213Idle()&&AdaptiveGrowthBrain.CP213Permit(l.Symbol,at,l.IsXau?((X.Signal)point!.Signal).Side:((E.Signal)point!.Signal).Side))||(AdaptiveGrowthBrain.HybridEnabled&&hasSignal'),
 ('if((!AdaptiveGrowthBrain.HybridEnabled&&Environment.GetEnvironmentVariable("RESEARCH_CP180_JOINT")!="1")||','if((!AdaptiveGrowthBrain.CP213Enabled&&!AdaptiveGrowthBrain.HybridEnabled&&Environment.GetEnvironmentVariable("RESEARCH_CP180_JOINT")!="1")||'),
 ('if(seed.GrowthEnabled&&!seed.Active&&EarlyAllows("BTCUSD")&&hb&&cfg.Btc&&bt.TryGetValue(at,out var bs)&&BtcResearchFilter.Allow(bs)', 'if(!seed.Active&&EarlyAllows("BTCUSD")&&hb&&cfg.Btc&&bt.TryGetValue(at,out var bs)&&(seed.GrowthEnabled||(AdaptiveGrowthBrain.CP213Enabled&&CP213Idle()&&AdaptiveGrowthBrain.CP213Permit("BTCUSD",at,bs.Side)))&&BtcResearchFilter.Allow(bs)'),
 ('HybridAudit=AdaptiveGrowthBrain.HybridAudit(),SeedAudit=', 'HybridAudit=AdaptiveGrowthBrain.HybridAudit(),CP213Audit=AdaptiveGrowthBrain.CP213Audit(),SeedAudit=')
])
print("CP213B exact source anchors applied")
