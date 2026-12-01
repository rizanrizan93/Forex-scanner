using System;
using System.Collections.Generic;
using System.Linq;

namespace Rizan.Research.V3;

// Research reference kernels. All risk units are equity fractions or normalized R.
// They have no order-execution authority.
public sealed record RegimeMark(long Time, string Regime, double? Distance);
public sealed class OnlineRegime {
    readonly int dimensions, maxClusters, warmup;
    readonly double novelty, alpha;
    readonly List<double[]> centers = new();
    long last = long.MinValue;
    int count;
    public OnlineRegime(int dimensions=3,int maxClusters=6,int warmup=20,double novelty=1.5,double alpha=.06) {
        if(dimensions<1||maxClusters<1||warmup<1||!double.IsFinite(novelty)||novelty<=0||!double.IsFinite(alpha)||alpha<=0||alpha>1) throw new ArgumentException();
        this.dimensions=dimensions;this.maxClusters=maxClusters;this.warmup=warmup;this.novelty=novelty;this.alpha=alpha;
    }
    public RegimeMark Observe(long time,double[] x) {
        if(time<=last||x.Length!=dimensions||x.Any(v=>!double.IsFinite(v)||Math.Abs(v)>10))throw new ArgumentException("feature/order");
        int closest=-1;double best=double.PositiveInfinity;
        for(int i=0;i<centers.Count;i++){
            double sum=0;for(int j=0;j<dimensions;j++)sum+=Math.Pow(x[j]-centers[i][j],2);
            double dist=Math.Sqrt(sum/dimensions);if(dist<best){best=dist;closest=i;}
        }
        bool isNovel=closest<0||best>novelty;
        var result=new RegimeMark(time,count<warmup||isNovel?"UNKNOWN":"R"+closest,closest<0?null:best);
        if(isNovel){if(centers.Count<maxClusters)centers.Add((double[])x.Clone());}
        else for(int j=0;j<dimensions;j++)centers[closest][j]+=alpha*(x[j]-centers[closest][j]);
        last=time;count++;return result;
    }
}
public sealed record ShadowEntry(string Id,string Arm,string Regime,long EntryTime);
public sealed record ShadowResult(string Id,string Arm,string Regime,long EntryTime,long ExitTime,long AvailableTime,double NetR,double StressR);
public sealed class ShadowBook {
    readonly HashSet<string> arms,seen=new();
    readonly Dictionary<string,ShadowEntry> pending=new();
    readonly Dictionary<string,List<ShadowResult>> closed=new();
    readonly int window; long watermark=long.MinValue;
    public ShadowBook(IEnumerable<string> armIds,int window=120){
        var a=armIds.ToArray();arms=new(a);if(a.Length==0||arms.Count!=a.Length||a.Any(string.IsNullOrWhiteSpace)||window<2)throw new ArgumentException();
        this.window=window;foreach(var id in arms)closed[id]=new();
    }
    public void Open(ShadowEntry e){
        if(string.IsNullOrWhiteSpace(e.Id)||string.IsNullOrWhiteSpace(e.Regime)||seen.Contains(e.Id)||!arms.Contains(e.Arm)||e.EntryTime<watermark)throw new ArgumentException("open");
        watermark=e.EntryTime;seen.Add(e.Id);pending.Add(e.Id,e);
    }
    public void Settle(string id,long exit,long available,double netR,double stressR){
        if(!pending.TryGetValue(id,out var e)||exit<=e.EntryTime||available<exit||available<watermark||!double.IsFinite(netR)||!double.IsFinite(stressR)||stressR>netR)throw new ArgumentException("settle");
        watermark=available;pending.Remove(id);var list=closed[e.Arm];list.Add(new(id,e.Arm,e.Regime,e.EntryTime,exit,available,netR,stressR));
        int first=list.FindIndex(x=>x.AvailableTime==available);if(first>window)list.RemoveRange(0,first-window);
    }
    public Dictionary<string,ShadowResult[]> AsOf(long time){
        if(time<watermark)throw new ArgumentException("past query");watermark=time;
        return closed.ToDictionary(k=>k.Key,k=>k.Value.Where(x=>x.AvailableTime<time).TakeLast(window).ToArray());
    }
}
public sealed record ArmScore(string Arm,string Family,int N,double Mean,double Score);
public static class Selector{
    public static ArmScore[] Score(long time,string regime,IReadOnlyDictionary<string,ShadowResult[]> book,IReadOnlyDictionary<string,string> families,int minimum=20,double z=1.64){
        if(minimum<2||!double.IsFinite(z)||z<0)throw new ArgumentException();
        if(regime=="UNKNOWN")return Array.Empty<ArmScore>();
        var result=new List<ArmScore>();
        foreach(var (arm,family) in families){
            var r=book[arm].Where(x=>x.AvailableTime<time&&x.Regime==regime).Select(x=>x.StressR).ToArray();
            if(r.Any(x=>!double.IsFinite(x)))throw new ArgumentException();
            if(r.Length<minimum)continue;
            double m=r.Average(),sd=Math.Sqrt(r.Sum(x=>Math.Pow(x-m,2))/(r.Length-1));
            result.Add(new(arm,family,r.Length,m,m-z*sd/Math.Sqrt(r.Length)));
        }
        return result.OrderByDescending(x=>x.Score).ThenBy(x=>x.Arm,StringComparer.Ordinal).ToArray();
    }
}
public sealed record ConfigDecision(string Active,bool Changed,bool Admit,string? Proposal,int Streak);
public sealed class ConfigurationGate{
    string active;string? proposal;int streak;long last=long.MinValue,lastSwitch=long.MinValue;long? version;
    readonly int minimum,confirmations;readonly long cooldown;readonly double improvement;
    public ConfigurationGate(string initial,int minimum=20,double improvement=.05,int confirmations=3,long cooldown=5){
        if(string.IsNullOrWhiteSpace(initial)||minimum<2||confirmations<1||cooldown<0||!double.IsFinite(improvement)||improvement<0)throw new ArgumentException();
        active=initial;this.minimum=minimum;this.improvement=improvement;this.confirmations=confirmations;this.cooldown=cooldown;
    }
    public ConfigDecision Evaluate(long time,ArmScore[] scores,bool flat,bool noPending,long evidenceVersion){
        if(time<=last||(version.HasValue&&evidenceVersion<version.Value)||scores.Any(x=>!double.IsFinite(x.Score)||x.N<0))throw new ArgumentException();
        last=time;bool fresh=version!=evidenceVersion;version=evidenceVersion;
        var inc=scores.FirstOrDefault(x=>x.Arm==active);
        var cand=scores.Where(x=>x.Arm!=active&&x.N>=minimum&&x.Score>0).OrderByDescending(x=>x.Score).ThenBy(x=>x.Arm,StringComparer.Ordinal).FirstOrDefault();
        if(cand==null||(inc!=null&&inc.N>=minimum&&inc.Score>0&&cand.Score-inc.Score<improvement)){proposal=null;streak=0;}
        else if(proposal!=cand.Arm){proposal=cand.Arm;streak=fresh?1:0;}else if(fresh)streak++;
        string old=active;
        if(flat&&noPending&&proposal!=null&&streak>=confirmations&&(lastSwitch==long.MinValue||time-lastSwitch>=cooldown)){active=proposal;lastSwitch=time;proposal=null;streak=0;}
        return new(active,active!=old,scores.Any(x=>x.Arm==active&&x.N>=minimum&&x.Score>0),proposal,streak);
    }
}
public enum EdgeState { Active, Decay, RecoveryCandidate }
public sealed class EdgeDecay {
    readonly double reference,slack,threshold,clip,recoveryMean;readonly int recoveryWindow;
    double loss;long last=long.MinValue;readonly Queue<double> recent=new();
    public EdgeState State{get;private set;}=EdgeState.Active;
    public EdgeDecay(double reference,double slack=.05,double threshold=3,int recoveryWindow=20,double recoveryMean=.1,double clip=3){
        if(new[]{reference,slack,threshold,recoveryMean,clip}.Any(x=>!double.IsFinite(x))||slack<0||threshold<=0||clip<=0||recoveryWindow<2)throw new ArgumentException();
        this.reference=reference;this.slack=slack;this.threshold=threshold;this.recoveryWindow=recoveryWindow;this.recoveryMean=recoveryMean;this.clip=clip;
    }
    public EdgeState Settle(long time,double stressR){
        // Equal timestamps allowed for distinct settlements in canonical order; caller must deduplicate.
        if(time<last||!double.IsFinite(stressR))throw new ArgumentException();last=time;
        var r=Math.Clamp(stressR,-clip,clip);
        if(State==EdgeState.Active){loss=Math.Max(0,loss+reference-r-slack);if(loss>=threshold){State=EdgeState.Decay;recent.Clear();}}
        else{recent.Enqueue(r);while(recent.Count>recoveryWindow)recent.Dequeue();State=recent.Count==recoveryWindow&&recent.Average()>=recoveryMean?EdgeState.RecoveryCandidate:EdgeState.Decay;}
        return State;
    }
    public bool Approve(long time,bool independentGate){
        if(time<=last)throw new ArgumentException();if(State!=EdgeState.RecoveryCandidate||!independentGate)return false;
        State=EdgeState.Active;last=time;loss=0;recent.Clear();return true;
    }
}
public sealed record Candidate(string Id,string Group,double Score,bool Eligible,double MarginPerRisk,double MinRisk);
public sealed record Allocation(string Id,string Group,double Risk,double EstimatedMargin);
public static class Allocator {
    public static Allocation[] Allocate(IEnumerable<Candidate> candidates,double totalRisk,double maxArm,IReadOnlyDictionary<string,double> groupCaps,double existingRisk,IReadOnlyDictionary<string,double> groupRisk,IReadOnlyDictionary<string,double> armRisk,int positions,int pending,double margin,double marginLimit=.45,int? maxPositions=null){
        var c=candidates.ToArray();
        if(c.Select(x=>x.Id).Distinct().Count()!=c.Length||c.Any(x=>string.IsNullOrWhiteSpace(x.Id)||string.IsNullOrWhiteSpace(x.Group)||!double.IsFinite(x.Score)||!double.IsFinite(x.MarginPerRisk)||x.MarginPerRisk<=0||!double.IsFinite(x.MinRisk)||x.MinRisk<=0))throw new ArgumentException();
        if(new[]{totalRisk,maxArm,existingRisk,margin,marginLimit}.Concat(groupCaps.Values).Concat(groupRisk.Values).Concat(armRisk.Values).Any(x=>!double.IsFinite(x)||x<0)||positions<0||pending<0||(maxPositions.HasValue&&maxPositions.Value<1))throw new ArgumentException();
        double risk=Math.Max(0,totalRisk-existingRisk),m=Math.Max(0,marginLimit-margin);long slots=maxPositions.HasValue?Math.Max(0L,(long)maxPositions.Value-positions-pending):long.MaxValue;
        var group=groupRisk.ToDictionary(x=>x.Key,x=>x.Value);var result=new List<Allocation>();
        foreach(var x in c.Where(x=>x.Eligible&&x.Score>0).OrderByDescending(x=>x.Score).ThenBy(x=>x.Id,StringComparer.Ordinal)){
            if(slots<=0)break;if(!groupCaps.TryGetValue(x.Group,out var cap))continue;
            var used=group.GetValueOrDefault(x.Group);double a=Math.Max(0,Math.Min(Math.Min(risk,maxArm-armRisk.GetValueOrDefault(x.Id)),Math.Min(cap-used,m/x.MarginPerRisk)));
            if(a<x.MinRisk)continue;result.Add(new(x.Id,x.Group,a,a*x.MarginPerRisk));risk-=a;m-=a*x.MarginPerRisk;group[x.Group]=used+a;slots--;
        }
        return result.ToArray();
    }
}
public enum CrisisMode{Normal,Reduced,Paused,HardStop}
public sealed record CrisisDecision(CrisisMode Mode,double Drawdown,int Good,double RiskScale);
public sealed class CrisisRecovery{
    readonly double reduce,pause,hard,scale,minRecovery,probationLoss;readonly int recoveryDays;
    double peak,dd;double? probationDD;int good;long last=long.MinValue;
    CrisisMode mode=CrisisMode.Normal;
    public CrisisRecovery(double reduce=.2,double pause=.32,double hard=.5,int recoveryDays=15,double minRecovery=.01,double scale=.25,double probationLoss=.03){
        if(!(reduce>0&&reduce<pause&&pause<hard&&hard<1)||recoveryDays<1||!double.IsFinite(minRecovery)||!(scale>0&&scale<1)||!(probationLoss>0&&probationLoss<hard-pause))throw new ArgumentException();
        this.reduce=reduce;this.pause=pause;this.hard=hard;this.recoveryDays=recoveryDays;this.minRecovery=minRecovery;this.scale=scale;this.probationLoss=probationLoss;
    }
    public void MarkPeak(double equity){
        if(!double.IsFinite(equity)||equity<0)throw new ArgumentException();
        peak=Math.Max(peak,equity);
    }
    public CrisisDecision Observe(long day,double equity,bool feedHealthy,bool novel,double shadowRecovery,bool flat,bool noPending,bool independentGate){
        if(day<=last||!double.IsFinite(equity)||equity<0||!double.IsFinite(shadowRecovery))throw new ArgumentException();
        bool consecutive=last!=long.MinValue&&day-last==1;last=day;peak=Math.Max(peak,equity);dd=peak>0?1-equity/peak:1;
        if(dd>=hard){mode=CrisisMode.HardStop;good=0;}
        else if(mode==CrisisMode.HardStop){}
        else if(!feedHealthy||novel){mode=CrisisMode.Paused;good=0;probationDD=null;}
        else if(mode==CrisisMode.Paused){good=shadowRecovery>=minRecovery?(consecutive?good+1:1):0;
            if(good>=recoveryDays&&flat&&noPending&&independentGate){mode=CrisisMode.Reduced;good=0;probationDD=dd;}}
        else if(probationDD.HasValue&&dd>=probationDD.Value+probationLoss){mode=CrisisMode.Paused;good=0;probationDD=null;}
        else if(dd>=pause&&!probationDD.HasValue){mode=CrisisMode.Paused;good=0;}
        else{mode=dd>=reduce||probationDD.HasValue?CrisisMode.Reduced:CrisisMode.Normal;good=0;if(dd<reduce){probationDD=null;mode=CrisisMode.Normal;}}
        return new(mode,dd,good,mode==CrisisMode.Normal?1:mode==CrisisMode.Reduced?scale:0);
    }
}
public sealed record ForwardBlock(long Start,long End,long Available,double Candidate,double Incumbent,double CandidateStress,double IncumbentStress);
public sealed record Review(string Status,int N,double Normal,double Stress,double NormalDD,double StressDD);
public sealed class ControlledOptimizer{
    readonly int horizon;readonly double improvement,z,maxDD,maxStressDD;
    readonly List<ForwardBlock> rows=new();long last;Review? verdict;
    public ControlledOptimizer(long registered,int horizon=30,double improvement=.001,double z=1.96,double maxDD=.45,double maxStressDD=.55){
        if(horizon<2||!double.IsFinite(improvement)||!double.IsFinite(z)||z<0||!(maxDD>0&&maxDD<1)||!(maxStressDD>0&&maxStressDD<1))throw new ArgumentException();
        last=registered;this.horizon=horizon;this.improvement=improvement;this.z=z;this.maxDD=maxDD;this.maxStressDD=maxStressDD;
    }
    public void Record(ForwardBlock b){
        if(verdict!=null||rows.Count>=horizon||b.Start<last||b.End<=b.Start||b.Available<b.End||new[]{b.Candidate,b.Incumbent,b.CandidateStress,b.IncumbentStress}.Any(v=>!double.IsFinite(v)||v<=-1)||b.CandidateStress>b.Candidate||b.IncumbentStress>b.Incumbent)throw new ArgumentException();
        last=b.Available;rows.Add(b);
    }
    double Score(Func<ForwardBlock,double> a,Func<ForwardBlock,double> b){var d=rows.Select(x=>Math.Log(1+a(x))-Math.Log(1+b(x))).ToArray();var m=d.Average();return m-z*Math.Sqrt(d.Sum(v=>Math.Pow(v-m,2))/(d.Length-1))/Math.Sqrt(d.Length);}
    double DD(Func<ForwardBlock,double> f){double log=0,peak=0,dd=0;foreach(var b in rows){log+=Math.Log(1+f(b));peak=Math.Max(log,peak);dd=Math.Max(dd,1-Math.Exp(log-peak));}return dd;}
    public Review FinalizeReview(long time,bool flat,bool noPending,bool independentOOS,bool capacityVerified){
        if(verdict!=null)return verdict;if(time<=last)throw new ArgumentException();
        if(rows.Count<horizon)return new("COLLECTING",rows.Count,0,0,0,0);
        double n=Score(x=>x.Candidate,x=>x.Incumbent),s=Score(x=>x.CandidateStress,x=>x.IncumbentStress),d=DD(x=>x.Candidate),e=DD(x=>x.CandidateStress);
        string status=n<=improvement||s<=improvement||d>=maxDD||e>=maxStressDD?"REJECTED":flat&&noPending&&independentOOS&&capacityVerified?"ELIGIBLE_FOR_REVIEW":"HOLD_RESEARCH";
        var r=new Review(status,rows.Count,n,s,d,e);if(status!="HOLD_RESEARCH")verdict=r;return r;
    }
}
