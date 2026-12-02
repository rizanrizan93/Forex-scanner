using System;
using Rizan.V5;
var cfg=new RiskConfig();var t=new DateTimeOffset(2026,1,1,0,0,0,TimeSpan.Zero);int checks=0;
void Check(bool b,string name){if(!b)throw new Exception(name);checks++;}
void Reject(Action a,string name){bool ok=false;try{a();}catch(ArgumentException){ok=true;}Check(ok,name);}
AccountSnapshot A(double e=10000,double m=0,double risk=0,double rm=0,double rr=0,int p=0,int rp=0,bool sync=true,bool feed=true,bool protectedAll=true,int seconds=0)=>new(t.AddSeconds(seconds),10000,e,m,risk,rm,rr,p,rp,sync,feed,protectedAll);
RiskRequest R(double risk=100,double margin=200,int positions=1)=>new(risk,margin,positions);
PortfolioRiskGovernor G()=>new(cfg);
var g=G();Check(g.Evaluate(A(),R(),t).Allowed,"healthy");
Check(g.Evaluate(A(),R(500),t).Scale==1d/3,"single basket budget");
Check(g.Evaluate(A(m:4700,rm:200),R(),t).Scale==.5,"reserved margin");
Check(!g.Evaluate(A(m:4800,rm:300),R(),t).Allowed,"no margin room");
Check(!g.Evaluate(A(risk:600,rr:100),R(),t).Allowed,"risk exhausted");
Check(!g.Evaluate(A(p:8,rp:2),R(),t).Allowed,"position reserved cap");
Check(!g.Evaluate(A(sync:false),R(),t).Allowed,"reconciliation");
Check(!g.Evaluate(A(feed:false),R(),t).Allowed,"feed");
Check(!g.Evaluate(A(protectedAll:false),R(),t).Allowed,"protection");
Check(!g.Evaluate(A(),R(double.NaN),t).Allowed,"invalid proposal");
Check(!g.Evaluate(A(e:double.PositiveInfinity),R(),t).Allowed,"invalid equity");
Check(!g.Evaluate(A(seconds:1),R(),t).Allowed,"future");
Check(!g.Evaluate(A(seconds:-6),R(),t).Allowed,"stale");
Check(g.Evaluate(A(e:7900,seconds:1),R(),t.AddSeconds(1)).Scale==.75,"soft dd");
Check(g.Evaluate(A(e:6900,seconds:2),R(),t.AddSeconds(2)).Scale==.35,"defensive dd");
Check(!g.Evaluate(A(e:5400,seconds:3),R(),t.AddSeconds(3)).Allowed&&!g.State.Halted,"freeze");
Check(!g.Evaluate(A(e:4900,seconds:4),R(),t.AddSeconds(4)).Allowed&&g.State.Halted,"halt");
Check(!g.Evaluate(A(seconds:5),R(),t.AddSeconds(5)).Allowed,"absorbing halt");
Check(!g.Evaluate(A(seconds:4),R(),t.AddSeconds(5)).Allowed,"out of order");
var saved=g.Save("DEMO");var restart=G();restart.Restore(saved,"DEMO",t.AddSeconds(5));Check(restart.State==g.State,"restart parity");
Check(!restart.Evaluate(A(seconds:6),R(),t.AddSeconds(6)).Allowed,"restart preserves halt");
Reject(()=>G().Restore(saved,"OTHER",t.AddSeconds(6)),"wrong account");
Reject(()=>G().Restore(saved,"DEMO",t),"future restore");
Reject(()=>new PortfolioRiskGovernor(cfg with{MaxPositions=0}),"invalid config");
Reject(()=>new PortfolioRiskGovernor(cfg with{MarginLimit=.6}),"invalid margin cap");
Reject(()=>new PortfolioRiskGovernor(cfg with{StressFactor=double.NaN}),"invalid stress");
Reject(()=>g.Restore(G().Save("DEMO"),"DEMO",t.AddSeconds(6)),"reject rollback");
var rng=new Random(20261202);int allowed=0,denied=0;
for(int i=0;i<50000;i++){
 var z=G();z.Evaluate(A(),R(),t);
 double e=10000*(.40+.8*rng.NextDouble()),m=5000*rng.NextDouble(),rm=500*rng.NextDouble(),
 risk=700*rng.NextDouble(),rr=100*rng.NextDouble();int p=rng.Next(0,12),rp=rng.Next(0,3);
 var a=A(e,m,risk,rm,rr,p,rp,seconds:1);var r=R(1+1000*rng.NextDouble(),1+3000*rng.NextDouble(),rng.Next(1,4));
 var q=z.Evaluate(a,r,t.AddSeconds(1));
 if(q.Allowed){
  allowed++;double c=Math.Min(a.Balance,a.Equity);
  Check(q.Scale>0&&q.Scale<=1&&double.IsFinite(q.Scale),"bounded scale");
  Check((a.OpenRisk+a.ReservedRisk+r.RequestedRisk*q.Scale)*cfg.StressFactor<=c*cfg.OpenRiskLimit+1e-8,"aggregate risk");
  Check(r.RequestedRisk*q.Scale*cfg.StressFactor<=c*cfg.SingleBasketLimit+1e-8,"basket risk");
  Check(a.Margin+a.ReservedMargin+r.RequestedMargin*q.Scale<=c*cfg.MarginLimit+1e-8,"aggregate margin");
  Check(a.Equity-a.Margin-a.ReservedMargin-r.RequestedMargin*q.Scale>=a.Equity*cfg.MinimumFreeMarginFraction-1e-8,"free margin");
  Check(a.Positions+a.ReservedPositions+r.AdditionalPositions<=cfg.MaxPositions,"position cap");
  Check(q.State.Drawdown<cfg.FreezeDD&&!q.State.Halted,"dd protection");
 }else {denied++;Check(q.Scale==0,"deny zero");}
}
Check(allowed>0&&denied>0,"nontrivial fixture");
Console.WriteLine($"PASS deterministic assertions={checks} randomized_account_states=50000 allowed={allowed} denied={denied}");


var tiers=new LeverageTier[]{new(1000,200),new(2000,100),new(null,50)};
var spec=new SymbolCapacity(2,10,1,100,900,4.5m,tiers);
Check(BrokerCapacityPlanner.EstimateIncrementalMargin(spec,2)==6.5m,"tier repricing conservative");
var cp=BrokerCapacityPlanner.Plan(spec,new CapacityRequest(25,1,25,100,2));
Check(cp.Allowed&&cp.TotalUnits==20&&cp.OrderUnits.Count==2,"max child capacity");
var gap=BrokerCapacityPlanner.Plan(spec with{MinUnits=8},new CapacityRequest(15,1,15,100,2));
Check(gap.TotalUnits==10&&gap.OrderUnits.Count==1,"discontinuous feasible volume");
Check(!BrokerCapacityPlanner.Plan(spec,new CapacityRequest(1,1,10,100,2)).Allowed,"below min");
Check(!BrokerCapacityPlanner.Plan(spec with{Tiers=Array.Empty<LeverageTier>()},new CapacityRequest(10,1,10,100,2)).Allowed,"unknown tier rejected");
Check(!BrokerCapacityPlanner.Plan(spec with{Tiers=new LeverageTier[]{new(1000,50),new(null,100)}},new CapacityRequest(10,1,10,100,2)).Allowed,"invalid increasing leverage");
var q0=new OrderIntent("a","XAUUSD","SELL","MARKET",t,2000,2010,1980,"exit","lifecycle",1);
var grouped=BasketConsolidation.Group(new[]{q0,q0 with{SignalId="b",Units=2},q0 with{SignalId="c",TargetPrice=1970},q0 with{SignalId="d",DecisionAt=t.AddSeconds(1)},q0 with{SignalId="e",LifecyclePolicyHash="other"}});
Check(grouped.Count==4&&grouped[0].Units==3&&grouped[0].SourceIds.Count==2,"exact compatible consolidation");
Reject(()=>BasketConsolidation.Group(new[]{q0,q0}),"duplicate order");
Reject(()=>BasketConsolidation.Group(new[]{q0 with{StopPrice=1990}}),"invalid protection");
var rng2=new Random(20261203);int pc=0,pd=0;int before=checks;
for(int i=0;i<20000;i++){
 decimal step=rng2.Next(1,4),min=rng2.Next(1,9)*step,max=min+rng2.Next(0,12)*step,price=rng2.Next(1,30);
 decimal ex=rng2.Next(0,3000),observed=ex/200;
 var s=new SymbolCapacity(min,max,step,price,ex,observed,tiers);
 var v=new CapacityRequest(rng2.Next(1,121)*step+step/2,rng2.Next(1,10),rng2.Next(1,1000),rng2.Next(1,250),rng2.Next(1,11));
 var plan=BrokerCapacityPlanner.Plan(s,v);
 decimal best=0;int count=0;
 for(decimal u=step;u<=v.DesiredUnits;u+=step){
  for(int n=1;n<=v.FreePositionSlots;n++){
   if(u<min*n||u>max*n||u*v.RiskPerUnit>v.RiskBudget||BrokerCapacityPlanner.EstimateIncrementalMargin(s,u)>v.MarginBudget)continue;
   if(u>best){best=u;count=n;}break;
  }
 }
 Check(plan.TotalUnits==best,"brute force volume parity");
 if(plan.Allowed){
  pc++;Check(plan.OrderUnits.Count==count&&plan.OrderUnits.Count<=v.FreePositionSlots,"minimal child count");
  Check(plan.OrderUnits.All(x=>x>=min&&x<=max&&x%step==0),"volume normalization");
  Check(plan.OrderUnits.Sum()==plan.TotalUnits&&plan.TotalUnits<=v.DesiredUnits,"volume conservation");
  Check(plan.Risk<=v.RiskBudget&&plan.IncrementalMargin<=v.MarginBudget,"capacity budgets");
 }else{pd++;Check(best==0,"deny parity");}
}
Check(pc>0&&pd>0,"nontrivial capacity fixture");
Console.WriteLine($"PASS capacity assertions={checks-before} exhaustive_fixture_cases=20000 allowed={pc} denied={pd}");
