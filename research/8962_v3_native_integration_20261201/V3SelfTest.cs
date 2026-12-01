using System;
using System.Linq;
using System.Collections.Generic;
using System.IO;
using System.Text.Json;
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
    Check(Allocator.Allocate(cand,.015,.006,caps,0,empty,empty,10,0,0,maxPositions:10).Length==0,"explicit broker cap fixture");
    Check(Allocator.Allocate(cand,.015,.006,caps,0,empty,empty,2069,0,0).Length>0,"no artificial position cap");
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
    AuditFixture();
    BrokerCapacity.SelfTest();
 }
 static void AuditFixture(){
    string dir=Path.Combine(Path.GetTempPath(),"rizan-v3-fixture-"+Guid.NewGuid().ToString("N"));
    Directory.CreateDirectory(dir);
    string? old=Environment.GetEnvironmentVariable("RESEARCH_V3_SHADOW_AUDIT");
    var start=new DateTime(2012,1,1,0,0,0,DateTimeKind.Utc);
    var market=Enumerable.Range(0,180).Select(i=>new V3NativeAudit.MarketPoint(start.AddDays(i),i<60?0:i<120?4:-4,-6,0)).ToArray();
    var outcomes=new List<V3NativeAudit.EvidencePoint>();
    for(int i=0;i<180;i++)foreach(var arm in new[]{"BASE","TARGET_UP","STOP_DOWN"}){
        var entry=start.AddDays(i).AddHours(1);
        var close=entry.AddDays(2).AddHours(1);
        double stress=arm=="TARGET_UP"?.6:arm=="BASE"?.2:.12;
        outcomes.Add(new(arm,entry,close,stress+.04,stress));
    }
    // This pre-cut entry remains unsettled at earlier cutoffs; exclude from truncated feeds.
    outcomes.Add(new("BASE",start.AddDays(22).AddHours(5),start.AddDays(170),100,100));
    string[] ReadRows(string path,DateTime stop){
        using var doc=JsonDocument.Parse(File.ReadAllText(path));
        return doc.RootElement.EnumerateArray().Where(x=>x.GetProperty("Day").GetDateTime()<=stop).Select(x=>x.GetRawText()).ToArray();
    }
    try {
        Environment.SetEnvironmentVariable("RESEARCH_V3_SHADOW_AUDIT","1");
        string file=Path.Combine(dir,"v3_shadow_decisions.json");
        V3NativeAudit.Reset(Path.Combine(dir,"receipt.json"));
        V3NativeAudit.Build("XAUUSD",market,outcomes,start.AddDays(179));
        V3NativeAudit.Observe(start,100);
        V3NativeAudit.Observe(start.AddHours(3),120);
        V3NativeAudit.Observe(start.AddDays(1),80);
        V3NativeAudit.Finish();
        string[] full=ReadRows(file,start.AddDays(179));
        Check(full.Length==180&&full.Any(x=>{using var q=JsonDocument.Parse(x);return q.RootElement.GetProperty("ActiveShadow").GetString()=="TARGET_UP";}),"native audit emits and switches shadow");
        using(var eq=JsonDocument.Parse(File.ReadAllText(Path.Combine(dir,"v3_equity_audit.json")))){
            var row=eq.RootElement[1];
            Check(Math.Abs(row.GetProperty("ObservedDD").GetDouble()-1d/3)<1e-12&&row.GetProperty("HypotheticalState").GetString()=="Paused","observed peak aligns crisis audit");
        }
        foreach(int cut in new[]{25,60,89,120,150}){
            DateTime stop=start.AddDays(cut);
            V3NativeAudit.Reset(Path.Combine(dir,"receipt.json"));
            V3NativeAudit.Build("XAUUSD",market.Where(x=>x.Available<=stop),outcomes.Where(x=>x.Closed<stop.AddDays(1)),stop);
            V3NativeAudit.Finish();
            Check(ReadRows(file,stop).SequenceEqual(full.Take(cut+1)),"native audit physically truncated fixture prefix "+cut);
        }
        File.Delete(file);File.Delete(Path.Combine(dir,"v3_equity_audit.json"));
        Environment.SetEnvironmentVariable("RESEARCH_V3_SHADOW_AUDIT","0");
        V3NativeAudit.Reset(Path.Combine(dir,"receipt.json"));V3NativeAudit.Build("XAUUSD",market,outcomes,start.AddDays(179));V3NativeAudit.Finish();
        Check(!File.Exists(file),"disabled audit writes no artifact");
        Console.WriteLine("PASS native V3 audit integration: five physical fixture prefixes, shadow config switch, equity peak, disabled mode (not historical replay)");
    } finally {Environment.SetEnvironmentVariable("RESEARCH_V3_SHADOW_AUDIT",old);Directory.Delete(dir,true);}
 }

}
