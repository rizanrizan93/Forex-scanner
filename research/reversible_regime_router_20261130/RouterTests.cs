using System;
using Rizan.Research;
static class Tests {
 static DateTime T(int day,int hour=12)=>new DateTime(2024,1,1,0,0,0,DateTimeKind.Utc).AddDays(day).AddHours(hour);
 static void Check(bool ok,string label){if(!ok)throw new Exception(label);Console.WriteLine("PASS "+label);}
 static bool Reject(Action a){try{a();return false;}catch(ArgumentException){return true;}}
 static MarketObservation M(int i,MarketRegime r)=>new(T(i,0),T(i,1),r);
 static AccountObservation A(double x=10000,bool flat=true,bool queued=false,bool settled=true,bool healthy=true)=>new(x,x,flat,!queued,settled,healthy);
 static void Fill(ReversibleRegimeRouter r){for(int i=0;i<3;i++){r.ObserveShadow(T(0),new("r"+i,Sleeve.Recovery,T(-3-i),T(-2-i),.01,.008));r.ObserveShadow(T(0),new("g"+i,Sleeve.Growth,T(-3-i),T(-2-i),.04,.03));}}
 public static void Main(){
  var cfg=new RouterConfig(Goal:5000,MinimumSamples:3,ConfirmBars:2,StaleHours:96);
  var r=new ReversibleRegimeRouter(cfg,10000);Fill(r);
  Check(!r.Step(T(0),M(0,MarketRegime.Bull),A()).AllowGrowthEntry,"one_bar_does_not_confirm");
  Check(!r.Step(T(0,13),M(0,MarketRegime.Bull),A()).AllowGrowthEntry,"duplicate_bar_does_not_confirm");
  var a=r.Step(T(1),M(1,MarketRegime.Bull),A(10000,false,true,false));Check(a.Requested==EngineMode.Growth&&a.Owner==EngineMode.Cash&&a.DrainOnly,"growth_switch_waits_for_settlement");
  a=r.Step(T(1,13),null,A());Check(a.AllowGrowthEntry&&a.Owner==EngineMode.Growth,"flat_growth_admission");
  a=r.Step(T(2),M(2,MarketRegime.Bear),A(10000,false));Check(!a.AllowGrowthEntry&&a.Owner==EngineMode.Growth,"bear_blocks_new_growth_preserves_owner");
  a=r.Step(T(3),M(3,MarketRegime.Bear),A(10000,true,true));Check(a.Owner==EngineMode.Growth&&a.Requested==EngineMode.Recovery&&a.DrainOnly,"reverse_waits_for_queue");
  a=r.Step(T(3,13),null,A());Check(a.AllowRecoveryEntry&&a.Owner==EngineMode.Recovery,"reversible_recovery");
  a=r.Step(T(4),M(4,MarketRegime.Bull),A());Check(a.Owner==EngineMode.Recovery,"return_hysteresis");
  a=r.Step(T(5),M(5,MarketRegime.Bull),A(7400));Check(a.Owner==EngineMode.Growth&&a.AllowGrowthEntry&&a.RiskScale==cfg.SoftRiskScale,"reentry_growth_with_dd_guard");
  a=r.Step(T(6),M(6,MarketRegime.VolatilityShock),A(7400,false));Check(a.Requested==EngineMode.Cash&&a.Owner==EngineMode.Growth&&!a.AllowGrowthEntry,"shock_drain_no_forced_liquidation");
  a=r.Step(T(6,13),null,A(7400));Check(a.Owner==EngineMode.Cash&&!a.AllowRecoveryEntry,"cash_after_settlement");
  Check(Reject(()=>r.Step(T(7),M(8,MarketRegime.Bull),A())),"future_bar_rejected");
  Check(Reject(()=>r.ObserveShadow(T(7),new("future",Sleeve.Growth,T(8),T(9),.1,.1))),"future_shadow_rejected");
  Check(Reject(()=>r.ObserveShadow(T(7),new("r0",Sleeve.Recovery,T(0),T(1),.01,.01))),"duplicate_shadow_rejected");
  a=r.Step(T(11),null,A(7400));Check(!a.AllowGrowthEntry&&!a.AllowRecoveryEntry,"stale_fail_closed");
  a=r.Step(T(12),M(12,MarketRegime.Bull),A(4400));Check(a.HardPaused&&a.Requested==EngineMode.Cash,"hard_drawdown_latch");
  a=r.Step(T(13),M(13,MarketRegime.Bull),A(9500));Check(a.HardPaused&&!a.AllowGrowthEntry,"latch_not_reset_by_equity");
  Check(Reject(()=>r.Step(T(12),null,A())),"clock_rewind_rejected");
  var z=new ReversibleRegimeRouter(cfg,100);Check(!z.Step(T(0),M(0,MarketRegime.Bull),A(100)).AllowRecoveryEntry,"insufficient_shadow_no_entry");
  DetectorTests.Run();
  Console.WriteLine("ALL_ROUTER_TESTS_PASSED; NO FINANCIAL REPLAY");
 }
}
