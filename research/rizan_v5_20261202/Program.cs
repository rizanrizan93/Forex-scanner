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


int authBefore=checks;
var auth=new OrderAuthority(cfg);
var aa=A(p:1);
var vv=new BrokerView(1,aa,new[]{"old"});
var symbol=new SymbolCapacity(1,100,1,100,0,0,new LeverageTier[]{new(null,200)});
OrderProposal P(string id)=>new(id,symbol,new CapacityRequest(20,10,500,500,9));
Check(!auth.Reserve(P("x"),t).Allowed,"no view");
Check(auth.Observe(vv,t),"initial view");
Check(!auth.Observe(vv,t),"repeated revision");
Check(!auth.Observe(new BrokerView(2,A(p:2),new[]{"old","old"}),t),"duplicate broker positions");
var concurrent=new AdmissionResult[128];
System.Threading.Tasks.Parallel.For(0,128,i=>concurrent[i]=auth.Reserve(P("parallel"+i),t));
Check(concurrent.Count(x=>x.Allowed)==1,"atomic reservation single winner");
var winner=auth.Journal.Single();
Check(winner.Units==16,"risk scaled and normalized exactly");
Check(auth.MarkSubmitted(winner.Id,t),"submit");
Check(!auth.MarkSubmitted(winner.Id,t),"duplicate submission");
Check(auth.MarkUnknown(winner.Id),"unknown timeout");
Check(!auth.ConfirmRejected(winner.Id,false),"unknown cannot release on timeout");
Check(!auth.Reserve(P("new"),t).Allowed,"unresolved exposure blocks");
Check(auth.Observe(new BrokerView(2,A(p:1,seconds:1),new[]{"old"}),t.AddSeconds(1)),"post submit view");
Check(!auth.ConfirmVisibleFill(winner.Id,"old",2),"old position not proof");
Check(!auth.ConfirmVisibleFill(winner.Id,"not-visible",2),"missing position not proof");
Check(auth.Observe(new BrokerView(3,A(p:2,risk:160,m:8,seconds:2),new[]{"old","newpos"}),t.AddSeconds(2)),"visible fill view");
Check(!auth.ConfirmVisibleFill(winner.Id,"newpos",2),"wrong revision");
Check(auth.ConfirmVisibleFill(winner.Id,"newpos",3),"confirmed fill");
Check(!auth.Reserve(P(winner.Id),t.AddSeconds(2)).Allowed,"duplicate client id");
var second=auth.Reserve(P("second"),t.AddSeconds(2));Check(second.Allowed,"release after reconciliation");
Check(auth.Observe(new BrokerView(4,A(p:2,seconds:3,feed:false),new[]{"old","newpos"}),t.AddSeconds(3)),"unhealthy view observed");
Check(!auth.MarkSubmitted("second",t.AddSeconds(3)),"new revision invalidates reservation");
Check(auth.ConfirmRejected("second",false),"cancel never submitted");
Check(!auth.Reserve(P("third"),t.AddSeconds(3)).Allowed,"unhealthy feed denied");
Check(auth.Observe(new BrokerView(5,A(p:2,seconds:4),new[]{"old","newpos"}),t.AddSeconds(4)),"fresh reconciled view");
Check(!auth.Reserve(P("stale"),t.AddSeconds(10)).Allowed,"stale view denied");
Check(auth.Reserve(P("definite"),t.AddSeconds(4)).Allowed&&auth.MarkSubmitted("definite",t.AddSeconds(4)),"second submit");
Check(auth.ConfirmRejected("definite",true),"definitive reject releases");
Check(auth.Observe(new BrokerView(6,A(e:4900,p:2,seconds:5),new[]{"old","newpos"}),t.AddSeconds(5)),"drawdown observed independent of order");
Check(auth.RiskState.Halted&&!auth.Reserve(P("halted"),t.AddSeconds(5)).Allowed,"latched halt");
Console.WriteLine($"PASS authority assertions={checks-authBefore} concurrent_contenders=128 accepted_reservations=1");


var freeAuth=new OrderAuthority(cfg);
Check(freeAuth.Observe(new BrokerView(1,A(m:3000),Array.Empty<string>()),t),"free margin regression snapshot");
var freeDecision=freeAuth.Reserve(new OrderProposal("margin-regression",symbol,new CapacityRequest(10,1,100,100,1)),t);
Check(freeDecision.Allowed,"30% existing margin should not violate 20% minimum free margin");
Console.WriteLine("PASS free-margin regression (existing margin 30%, free-margin floor 20%)");


int growthBefore=checks;
var gc=new GrowthSlotConfig();
var gs=new RiskState(10000,0,false,t);
var gi=new GrowthCapacityInput("XAUUSD",100,1,100,1,10,.2,.5,0,0);
Check(GrowthEnvelope.Size(gc,A(),gs,gi)==16,"initial growth risk capacity");
var gq=GrowthEnvelope.Size(gc,A(e:7900),gs,gi);
Check(gq==9,"soft DD scales budget");
Check(GrowthEnvelope.Size(gc,A(e:7900),gs,gi with{DesiredUnits=gq})==gq,"idempotent growth recheck");
Check(GrowthEnvelope.Size(gc,A(p:4),gs,gi with{SymbolPositions=4})==0,"per symbol slot quota");
Check(GrowthEnvelope.Size(gc,A(p:10),gs,gi)==0,"total slot quota");
Check(GrowthEnvelope.Size(gc,A(e:5400),gs,gi)==0,"freeze");
var gg=G();gg.Evaluate(A(),R(),t);var ddInput=A(e:7900,seconds:1);
Check(gg.Evaluate(ddInput,new RiskRequest(50,100,1,true),t.AddSeconds(1)).Scale==1,"idempotent risk envelope");
var grng=new Random(20261204);int geAllowed=0,geDenied=0;
for(int i=0;i<20000;i++){
 var sy=new[]{"XAUUSD","EURUSD","BTCUSD"}[grng.Next(3)];
 double e=10000*(.45+.6*grng.NextDouble()),m=grng.Next(0,5000),risk=grng.Next(0,600),sr=risk*grng.NextDouble();int pos=grng.Next(0,11),sp=grng.Next(0,pos+1);
 var ga=A(e,m,risk,p:pos);var req=new GrowthCapacityInput(sy,grng.Next(1,151),1,100,1,grng.Next(1,20),.1+grng.NextDouble(),.1+grng.NextDouble()*3,sr,sp);
 var actual=GrowthEnvelope.Size(gc,ga,gs,req);double dd=Math.Max(0,1-e/10000),scale=GrowthEnvelope.Scale(dd),best=0;
 if(dd<.45&&pos<10&&sp<gc.Slots(sy))for(int u=1;u<=Math.Min(req.DesiredUnits,req.MaxUnits);u++){
  double c=Math.Min(ga.Balance,ga.Equity-u*req.EntryCostPerUnit);
  if(c>0&&(sr+u*req.RiskPerUnit)*gc.Stress<=c*gc.SymbolStressCap*scale+1e-10&&(risk+u*req.RiskPerUnit)*gc.Stress<=c*gc.PortfolioStressCap*scale+1e-10&&m+u*req.MarginPerUnit<=c*gc.MarginCap*scale+1e-10)best=u;
 }
 Check(actual==best,"growth brute force parity");
 if(actual>0){geAllowed++;Check(GrowthEnvelope.Size(gc,ga,gs,req with{DesiredUnits=actual})==actual,"growth recheck invariant");}
 else geDenied++;
}
Check(geAllowed>0&&geDenied>0,"nontrivial growth test");
Console.WriteLine($"PASS growth envelope assertions={checks-growthBefore} cases=20000 allowed={geAllowed} denied={geDenied}");


int ledgerBefore=checks;
var vl=new VirtualBasketLedger(new[]{q0 with{SignalId="v1",Units=2},q0 with{SignalId="v2",Units=3}},1);
Check(vl.ConfirmFill("f1","p1",3,2000,3),"partial fill");
Check(!vl.ConfirmFill("f1","p1",3,2000,3),"duplicate fill rejected");
Check(!vl.ConfirmFill("f2","p2",3,2001,3),"overfill rejected");
Check(vl.ConfirmFill("f2","p2",2,2001,2),"remaining fill");
Check(vl.ConfirmClose("c1","p1",1,1990,1,-.1m),"partial close");
Check(!vl.ConfirmClose("c1","p1",1,1990,1,-.1m),"duplicate close");
Check(!vl.ConfirmClose("invalid","p2",3,1990,1),"overclose");
Check(vl.ConfirmClose("c2","p1",2,1992,2,-.2m)&&vl.ConfirmClose("c3","p2",2,1995,2,-.3m),"terminal closes");
var vs=vl.Snapshot();Check(vs.Remaining==0&&vs.Filled==5&&vs.Closed==5&&vs.EntryFees==5&&vs.AllocatedEntryFees==5&&vs.ExitFees==5,"volume and fee conservation");
Check(vs.Gross==38&&vs.RealizedNet==27.4m&&vs.Children.Sum(x=>x.Realized)==vs.RealizedNet,"realized accounting");
Reject(()=>new VirtualBasketLedger(new[]{q0,q0 with{SignalId="v2",TargetPrice=1970}},1),"incompatible exit ledger");
var lrng=new Random(20261205);
for(int i=0;i<5000;i++){
 int a1=lrng.Next(1,20),a2=lrng.Next(1,20),a3=lrng.Next(1,20),total=a1+a2+a3,n1=lrng.Next(1,total),n2=total-n1;
 var l=new VirtualBasketLedger(new[]{q0 with{SignalId="a",Units=a1},q0 with{SignalId="b",Units=a2},q0 with{SignalId="c",Units=a3}},1);
 decimal fee1=lrng.Next(1,100)/100m,fee2=lrng.Next(1,100)/100m;
 Check(l.ConfirmFill("1","x",n1,2000,fee1)&&l.ConfirmFill("2","y",n2,2010,fee2),"random fill allocation");
 decimal xfee=.31m,yfee=.37m,sw=-.13m;int q1=lrng.Next(1,n1+1);
 Check(l.ConfirmClose("3","x",q1,1990,xfee,sw),"random partial close");
 if(n1>q1)Check(l.ConfirmClose("4","x",n1-q1,1980,.23m),"residual close");
 Check(l.ConfirmClose("5","y",n2,2005,yfee),"second position close");
 var z=l.Snapshot();decimal expectedGross=q1*10+(n1-q1)*20+n2*5,expectedNet=expectedGross-fee1-fee2-xfee-yfee-(n1>q1?.23m:0)+sw;
 Check(z.Filled==total&&z.Closed==total&&z.Remaining==0&&z.Fragments.Length==0,"random volume conserved");
 Check(Math.Abs(z.AllocatedEntryFees-z.EntryFees)<.00000000000000000001m,"random entry fee conserved");
 Check(z.Gross==expectedGross&&Math.Abs(z.RealizedNet-expectedNet)<.00000000000000000001m,"independent physical PnL oracle");
 Check(Math.Abs(z.Children.Sum(x=>x.Realized)-z.RealizedNet)<.00000000000000000001m&&z.Children.All(x=>x.Requested==x.Filled&&x.Filled==x.Closed),"child reconciliation");
}
Console.WriteLine($"PASS virtual ledger assertions={checks-ledgerBefore} cases=5000");


var uncappedCfg=cfg with{MaxPositions=null};
var ug=new PortfolioRiskGovernor(uncappedCfg);
Check(ug.Evaluate(A(p:100),R(),t).Allowed,"uncapped governor accepts over ten positions within budget");
Check(!ug.Evaluate(A(p:100,m:5000),R(),t).Allowed,"uncapped governor retains margin budget");
Check(!ug.Evaluate(A(p:100,risk:1000),R(),t).Allowed,"uncapped governor retains aggregate risk budget");
var ua=new OrderAuthority(uncappedCfg);
Check(ua.Observe(new BrokerView(1,A(p:100),Enumerable.Range(0,100).Select(x=>"p"+x).ToArray()),t),"uncapped account view");
Check(ua.Reserve(new OrderProposal("uncapped-order",symbol,new CapacityRequest(10,1,100,100,1)),t).Allowed,"uncapped final authority");
var uc=gc with{UncappedPositions=true};
Check(uc.PositionLimit==null,"no synthetic position limit");
Check(GrowthEnvelope.Size(uc,A(p:100),gs,gi with{SymbolPositions=100})>0,"growth without symbol slot quota");
Check(GrowthEnvelope.Size(uc with{BrokerMaxPositions=100},A(p:100),gs,gi with{SymbolPositions=100})==0,"explicit broker cap enforced");
Check(GrowthEnvelope.Size(uc with{BrokerMaxPositions=101},A(p:100),gs,gi with{SymbolPositions=100})>0,"explicit broker cap allows next slot");
Check(GrowthEnvelope.Size(uc,A(p:100,m:5000),gs,gi with{SymbolPositions=100})==0,"uncapped growth retains margin budget");
Check(GrowthEnvelope.Size(uc,A(p:100),gs,gi with{Symbol="UNKNOWN",SymbolPositions=100})==0,"uncapped unknown symbol fails closed");
Check(GrowthEnvelope.Size(uc,A(p:100,e:5400),gs,gi with{SymbolPositions=100})==0,"uncapped drawdown freeze retained");
Console.WriteLine("PASS uncapped position regression: 12 assertions including 100 open positions, explicit broker cap, unchanged risk/margin/DD");


int causalBefore=checks;
var ct=t.UtcDateTime;
var crng=new Random(20261206);
var cdays=new List<CompletedDay>();double causalPrice=2000;
for(int i=0;i<1000;i++){
 double delta=i<250?-.006:i<500?.007:i<750?0:-.003;
 double p=causalPrice*Math.Exp(delta+(crng.NextDouble()-.5)*.006);
 cdays.Add(new(ct.Date.AddDays(i),causalPrice,Math.Max(p,causalPrice)*1.002,Math.Min(p,causalPrice)*.998,p,1440));causalPrice=p;
}
var regimeFull=CausalRegime.Build(cdays);
Check(regimeFull.Any(x=>x.Regime==MarketRegime.Bear)&&regimeFull.Any(x=>x.Regime==MarketRegime.Bull)&&regimeFull.Any(x=>x.Regime==MarketRegime.Recovery),"regime reachability");
Check(regimeFull[0].Regime==MarketRegime.Unknown&&CausalRegime.At(regimeFull,cdays[0].Day)==null,"daily availability and warmup");
Check(CausalRegime.At(regimeFull,cdays[^1].Day.AddDays(6))==null,"stale regime rejected");
for(int cut=80;cut<=1000;cut+=10){
 var prefix=CausalRegime.Build(cdays.Take(cut));
 Check(prefix.SequenceEqual(regimeFull.Take(cut)),"physical daily prefix parity");
 var altered=cdays.Select((x,i)=>i<cut?x:x with{Open=x.Open*3,High=x.High*3,Low=x.Low*3,Close=x.Close*3}).ToArray();
 Check(CausalRegime.Build(altered).Take(cut).SequenceEqual(prefix),"future price mutation invariant");
}
var fdef=CausalFamilyRegistry.Get("XAUUSD","V5_XAU_H2_RANGE_SWEEP")!;
var fm=new RegimePoint(ct.AddDays(-1),MarketRegime.Range,false,0,.01,200);
var fe=Enumerable.Range(1,30).Select(i=>new FamilyEvidence(fdef.Id,MarketRegime.Range,1,ct.AddDays(-i-1),ct.AddDays(-i),.5,.4)).ToList();
var fs=CausalFamilySelector.Score(fdef,fm,1,ct,fe);
Check(fs.Eligible&&fs.Samples==30,"positive paired score");
Check(!CausalFamilySelector.Score(fdef,fm,-1,ct,fe).Eligible,"opposite side evidence excluded");
Check(!CausalFamilySelector.Score(fdef,fm with{Stress=true},1,ct,fe).Eligible,"stress veto");
Check(!CausalFamilySelector.Score(fdef,fm with{Regime=MarketRegime.Bear},1,ct,fe).Eligible,"regime mismatch");
Check(!CausalFamilySelector.Score(fdef,fm with{Available=ct.AddMinutes(1)},1,ct,fe).Eligible,"future regime veto");
Check(!CausalFamilySelector.Score(fdef,fm,1,ct,fe.Take(7)).Eligible,"minimum evidence");
Check(!CausalFamilySelector.Score(fdef,fm,1,ct,fe.Select(x=>x with{StressR=-.8})).Eligible,"stress edge loss veto");
for(int i=0;i<10000;i++){
 var x=new FamilyEvidence(fdef.Id,MarketRegime.Range,1,ct.AddDays(-1),ct.AddMinutes(i),crng.NextDouble()*1000,-crng.NextDouble()*1000);
 Check(CausalFamilySelector.Score(fdef,fm,1,ct,fe.Append(x))==fs,"unmatured paired outcome invariant");
}
Check(CausalFamilyRegistry.Definitions.Select(x=>x.Id).Distinct().Count()==10,"unique registry");
Console.WriteLine($"PASS CP23-26 causal fixtures assertions={checks-causalBefore} future_mutations=10000 daily_prefix_cases=93 registry=10");


int phaseBefore=checks;
var phasePolicy=new CausalPhasePolicy(5000);
var pd0=ct.AddDays(100);
PhaseObservation PO(int day,double eq=6000,double peak=6000,int positions=0,int pending=0,bool ready=true,bool reconciled=true,int evidenceOffset=-1)=>new(pd0.AddDays(day),eq,eq,peak,positions,pending,reconciled,ready,pd0.AddDays(day+evidenceOffset));
Check(phasePolicy.Step(PO(0,evidenceOffset:0)).Phase==CapitalPhase.Seed,"future maturity not counted");
Check(phasePolicy.Step(PO(1)).QualifiedEvidence==1,"first distinct mature evidence");
Check(phasePolicy.Step(PO(2,evidenceOffset:-2)).QualifiedEvidence==1,"duplicate evidence not counted");
Check(phasePolicy.Step(PO(3)).QualifiedEvidence==2,"second maturity");
Check(phasePolicy.Step(PO(4,positions:1)).Phase==CapitalPhase.Seed,"no handoff while exposed");
Check(phasePolicy.Step(PO(4)).Phase==CapitalPhase.Growth,"flat handoff after 3 mature observations");
var drain=phasePolicy.Step(PO(5,eq:4000,positions:2));
Check(drain.Drain&&!drain.AllowNewRisk&&drain.Phase==CapitalPhase.Growth,"drain before phase switch");
Check(phasePolicy.Step(PO(5,eq:4000)).Phase==CapitalPhase.Recovery,"recovery after flat");
Check(phasePolicy.Step(PO(6,eq:2900)).Phase==CapitalPhase.Halted,"hard halt");
Check(!phasePolicy.Step(PO(7)).AllowNewRisk,"halt absorbing");
var ae=new AllocationEvidence(ct.Date,ct.AddDays(-1),40,.2,.1,false,1,1);
Check(AdaptiveCapitalBudget.Cap(.04,ct,ae)==.04,"healthy cap neutral");
Check(AdaptiveCapitalBudget.Cap(.04,ct,ae with{Decay=true})==.02,"decay cap halves");
Check(AdaptiveCapitalBudget.Cap(.04,ct,ae with{Regime=3})==.03,"stress cap");
Check(AdaptiveCapitalBudget.Cap(.04,ct,ae with{LastClosed=ct.AddMinutes(1),Decay=true})==.04,"future outcome cannot affect cap");
var phaseRng=new Random(20261207);
for(int i=0;i<20000;i++){
 var e=ae with{Samples=phaseRng.Next(0,100),Long=phaseRng.NextDouble()*2-1,Short=phaseRng.NextDouble()*2-1,Decay=phaseRng.Next(2)==1,Regime=phaseRng.Next(4),Novelty=phaseRng.NextDouble()*10};
 double cap=AdaptiveCapitalBudget.Cap(.04,ct,e);
 Check(cap>=.02&&cap<=.04,"bounded capital allocation");
}
Console.WriteLine($"PASS CP29-30 phase/capital assertions={checks-phaseBefore} allocations=20000");


int stressBefore=checks,totalFutureDays=0,totalFuturePrefixes=0;
var futureRegimes=new HashSet<MarketRegime>();int futureStressDays=0;
for(int scenario=0;scenario<12;scenario++){
 var rngF=new Random(20271201+scenario);var daysF=new List<CompletedDay>();double pF=2000;
 var startF=new DateTime(2027,1,1,0,0,0,DateTimeKind.Utc);var endF=new DateTime(2038,1,1,0,0,0,DateTimeKind.Utc);
 for(var dayF=startF;dayF<endF;dayF=dayF.AddDays(1)){
  int ix=(int)(dayF-startF).TotalDays,block=(ix/(120+scenario*11))%6;
  double drift=block==0?.003:block==1?-.004:block==2?0:block==3?.004:block==4?-.001:0;
  double vol=block==4?.055:block==5?.025:.012;
  double shock=ix%317==0?-.10:ix%241==0?.08:0;
  double close=pF*Math.Exp(drift+vol*(rngF.NextDouble()-.5)+shock);
  double spread=(.002+vol*.25)*pF;
  daysF.Add(new(dayF,pF,Math.Max(pF,close)+spread,Math.Max(.01,Math.Min(pF,close)-spread),close,1440));pF=close;
 }
 var z=CausalRegime.Build(daysF);
 totalFutureDays+=z.Count;futureStressDays+=z.Count(x=>x.Stress);
 foreach(var x in z)futureRegimes.Add(x.Regime);
 for(int yr=2028;yr<=2037;yr++){
  var boundary=new DateTime(yr,1,1,0,0,0,DateTimeKind.Utc);
  var pref=CausalRegime.Build(daysF.Where(x=>x.Day<boundary));
  Check(pref.SequenceEqual(z.Where(x=>x.Available<=boundary)),"future regime scenario prefix parity");totalFuturePrefixes++;
 }
 var shifted=CausalRegime.Build(daysF.Select(x=>x with{Day=x.Day.AddDays(-5479)}));
 Check(shifted.Select(x=>x with{Available=x.Available.AddDays(5479)}).SequenceEqual(z),"calendar-independent regime classifier");
}
Check(futureRegimes.Contains(MarketRegime.Bull)&&futureRegimes.Contains(MarketRegime.Bear)&&futureRegimes.Contains(MarketRegime.Range)&&futureRegimes.Contains(MarketRegime.Recovery)&&futureStressDays>0,"future scenario reachability");
Console.WriteLine($"PASS CP32 synthetic daily scenario fixtures assertions={checks-stressBefore} paths=12 daily_records={totalFutureDays} annual_prefixes={totalFuturePrefixes} stress_days={futureStressDays} regime_count={futureRegimes.Count}; no financial simulation");
