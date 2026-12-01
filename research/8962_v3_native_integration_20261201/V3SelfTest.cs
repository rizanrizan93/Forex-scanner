using System;
using System.Linq;
using System.Collections.Generic;
using Rizan.Research.V3;

static class V3SelfTest{
 static void Check(bool ok,string name){if(!ok)throw new Exception("V3_TEST_FAIL "+name);}
 public static void Run(){
    var features=Enumerable.Range(0,120).Select(i=>i<40?new[]{0d,.1,0}:i<80?new[]{4d,3,4}:new[]{-4d,-3,-4}).ToArray();
    RegimeMark[] Replay(int n){var m=new OnlineRegime();return features.Take(n).Select((x,i)=>m.Observe(i,x)).ToArray();}
    var all=Replay(120);
    foreach(int n in new[]{1,20,40,41,79,80,81,100})Check(Replay(n).SequenceEqual(all.Take(n)),"regime prefix");
    Check(all[40].Regime=="UNKNOWN"&&all[80].Regime=="UNKNOWN"&&all[39].Regime!=all[79].Regime,"novelty");
    var b=new ShadowBook(new[]{"A","B"},2);
    for(int i=0;i<2;i++){b.Open(new(i.ToString(),"A","R0",i*3+1));b.Settle(i.ToString(),i*3+2,i*3+3,1,.5);}
    for(int i=2;i<6;i++)b.Open(new(i.ToString(),"A","R0",7));
    for(int i=2;i<6;i++)b.Settle(i.ToString(),8,9,5,4);
    Check(b.AsOf(9)["A"].Select(x=>x.Id).SequenceEqual(new[]{"0","1"}),"same-time window");
    Check(b.AsOf(10)["A"].Select(x=>x.Id).SequenceEqual(new[]{"4","5"}),"mature window");
    var histories=new Dictionary<string,ShadowResult[]>();
    foreach(var arm in new[]{"A","B"})histories[arm]=Enumerable.Range(0,24).Select(i=>new ShadowResult(arm+i,arm,"R0",i-2,i-1,i,.4,arm=="A"?.3:.1)).ToArray();
    histories["B"]=histories["B"].Append(new("future","B","R0",28,29,30,1000,1000)).ToArray();
    var families=new Dictionary<string,string>{{"A","trend"},{"B","range"}};
    var scores=Selector.Score(30,"R0",histories,families);
    Check(scores[0].Arm=="A"&&Selector.Score(30,"UNKNOWN",histories,families).Length==0,"strategy selection");
    var g=new ConfigurationGate("A",confirmations:2);
    var onlyB=new[]{new ArmScore("B","range",40,.3,.2)};
    Check(!g.Evaluate(1,onlyB,true,true,1).Changed,"first confirmation");
    Check(!g.Evaluate(2,onlyB,false,true,2).Changed,"open basket");
    Check(!g.Evaluate(3,onlyB,true,false,2).Changed,"pending order");
    Check(g.Evaluate(4,onlyB,true,true,2).Changed,"flat recovery switch");
    var decay=new EdgeDecay(.2,recoveryWindow:10);long t=0;
    for(int i=0;i<25;i++)Check(decay.Settle(++t,.25)==EdgeState.Active,"stable edge");
    for(int i=0;i<5;i++)decay.Settle(++t,-1);
    Check(decay.State==EdgeState.Decay,"edge decay");
    for(int i=0;i<10;i++)decay.Settle(++t,.4);
    Check(decay.State==EdgeState.RecoveryCandidate&&!decay.Approve(t+1,false)&&decay.Approve(++t,true),"recovery certification");
    var cand=new[]{new Candidate("XAU","USD",3,true,20,.001),new Candidate("EUR","USD",2,true,20,.001)};
    var caps=new Dictionary<string,double>{{"USD",.007}};var used=new Dictionary<string,double>{{"USD",.004}};var empty=new Dictionary<string,double>();
    var alloc=Allocator.Allocate(cand,.015,.006,caps,.004,used,empty,8,1,.35);
    Check(alloc.Length==1&&alloc[0].Id=="XAU"&&Math.Abs(alloc[0].Risk-.003)<1e-12,"risk budget");
    Check(Allocator.Allocate(cand,.015,.006,caps,0,empty,empty,10,0,0).Length==0,"cap10");
    var c=new CrisisRecovery(recoveryDays:3);long day=0;
    CrisisDecision Obs(double e)=>c.Observe(++day,e,true,false,.02,true,true,true);
    Check(Obs(100).Mode==CrisisMode.Normal&&Obs(65).Mode==CrisisMode.Paused,"crisis");
    Obs(65);Obs(65);Check(Obs(65).Mode==CrisisMode.Reduced&&Obs(65).Mode==CrisisMode.Reduced,"flat recovery");
    Check(Obs(61).Mode==CrisisMode.Paused&&Obs(49).Mode==CrisisMode.HardStop&&Obs(100).Mode==CrisisMode.HardStop,"probation and hard stop");
    var o=new ControlledOptimizer(0,30);
    for(int i=0;i<30;i++)o.Record(new(i,i+1,i+1,.025,.01,.02,.005));
    bool blocked=false;try{o.Record(new(30,31,31,.025,.01,.02,.005));}catch(ArgumentException){blocked=true;}
    Check(blocked&&o.FinalizeReview(31,true,true,false,false).Status=="HOLD_RESEARCH"&&o.FinalizeReview(31,true,true,true,true).Status=="ELIGIBLE_FOR_REVIEW","fixed horizon review");
    Console.WriteLine("PASS V3 eight-kernel C# deterministic fixture (not financial replay)");
 }
}
