using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using Rizan.Research;

// Research-only input adapter. It consumes timestamped market and counterfactual shadow
// outcomes in availability order. Generating authentic shadow fills is a separate task.
// Never use this input to transmit retrospective winning strategies or future outcomes.
sealed record RouterInput(RouterConfig Config, MarketObservation[] Markets, ShadowOutcome[] Shadows);
sealed class ReversibleReplayAdapter {
 readonly ReversibleRegimeRouter router;
 readonly MarketObservation[] markets;
 readonly ShadowOutcome[] shadows;
 int mi,si,steps;
 readonly List<object> transitions=new();
 EngineMode? lastOwner,lastRequested;
 bool? lastPaused;
 DateTime last=DateTime.MinValue;
 public RouterDecision? Decision{get;private set;}
 public bool GrowthAllowed=>Decision is {AllowGrowthEntry:true,RiskScale:>=1};
 public bool RecoveryAllowed=>Decision is {AllowRecoveryEntry:true,RiskScale:>0};
 public double RecoveryScale=>RecoveryAllowed?Decision!.RiskScale:0;
 public ReversibleReplayAdapter(string path,double equity){
  var input=JsonSerializer.Deserialize<RouterInput>(File.ReadAllText(path))??throw new Exception("EMPTY_ROUTER_INPUT");
  if(input.Config==null||input.Markets==null||input.Shadows==null||input.Markets.Length==0||input.Shadows.Length==0)
   throw new Exception("MISSING_ROUTER_INPUT");
  markets=input.Markets;shadows=input.Shadows;
  for(int i=0;i<markets.Length;i++){
   var m=markets[i];
   if(m.ClosedUtc.Kind!=DateTimeKind.Utc||m.AvailableUtc.Kind!=DateTimeKind.Utc||m.ClosedUtc>m.AvailableUtc||
      (i>0&&(m.ClosedUtc<=markets[i-1].ClosedUtc||m.AvailableUtc<markets[i-1].AvailableUtc)))
    throw new Exception("INVALID_ROUTER_MARKET_ORDER");
  }
  var ids=new HashSet<string>();
  for(int i=0;i<shadows.Length;i++){
   var s=shadows[i];
   if(s.ClosedUtc.Kind!=DateTimeKind.Utc||s.AvailableUtc.Kind!=DateTimeKind.Utc||s.ClosedUtc>s.AvailableUtc||
      (i>0&&s.AvailableUtc<shadows[i-1].AvailableUtc)||!ids.Add(s.Id))
    throw new Exception("INVALID_ROUTER_SHADOW_ORDER");
  }
  router=new(input.Config,equity);
 }
 public void Step(DateTime now,AccountObservation a){
  if(now<last)throw new Exception("REPLAY_ROUTER_CLOCK_REWIND");last=now;
  while(si<shadows.Length&&shadows[si].AvailableUtc<now)router.ObserveShadow(now,shadows[si++]);
  MarketObservation? latest=null;
  while(mi<markets.Length&&markets[mi].AvailableUtc<now)latest=markets[mi++];
  // Only the latest available completed bar is evaluated at this actual replay decision.
  // Skipped idle bars cannot artificially accumulate confirmations at the same timestamp.
  Decision=router.Step(now,latest,a);steps++;
  if(lastOwner!=Decision.Owner||lastRequested!=Decision.Requested||lastPaused!=Decision.HardPaused){
   transitions.Add(new{At=now,Decision.Owner,Decision.Requested,Decision.HardPaused,Decision.Reason,Decision.Drawdown});
   lastOwner=Decision.Owner;lastRequested=Decision.Requested;lastPaused=Decision.HardPaused;
  }
 }
 public object Audit()=>new{Mode="RESEARCH_REVERSIBLE_SHADOW_INPUT",Steps=steps,MarketConsumed=mi,ShadowConsumed=si,
   ShadowAuthenticityCertified=false,SoftGrowthPolicy="BLOCK_NEW_GROWTH_WHEN_SOFT_GUARD_ACTIVE",Transitions=transitions,Last=Decision};
}
