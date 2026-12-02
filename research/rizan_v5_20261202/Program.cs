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
