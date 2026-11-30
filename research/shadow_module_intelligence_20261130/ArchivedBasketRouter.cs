using System;
using System.Collections.Generic;
using System.Linq;
using System.IO;
using System.Text.Json;
using System.Threading.Tasks;

sealed record Event(string Module,int Cost,long Entry,long Exit,double Return,string Symbol);
sealed record Input(Event[] Events,JsonElement SourceProof);
sealed record Policy(int Look,int MinSamples,double Penalty,double Threshold,int Top,int WarmDays,int WarmMode,
 double Guard,double GuardScale,double Risk);
sealed record Outcome(double Ending,double ClosedDD,int Filled,int Switches,int HardPaused,
 int Pending,long LastExit,Dictionary<int,double>? Annual=null,double[]? SettledReturns=null,string[]? Trace=null);
sealed record Candidate(Policy Policy,Outcome[] Train,double Score,double DD);
sealed class History {
 public readonly long[] Time;
 readonly double[] Sum,Down,Gain,Loss;
 public History(Event[] e){
  var a=e.OrderBy(x=>x.Exit).ToArray();Time=a.Select(x=>x.Exit).ToArray();
  Sum=new double[a.Length+1];Down=new double[a.Length+1];Gain=new double[a.Length+1];Loss=new double[a.Length+1];
  for(int i=0;i<a.Length;i++){double z=Math.Log(1+a[i].Return);Sum[i+1]=Sum[i]+z;Down[i+1]=Down[i]+Math.Min(0,z)*Math.Min(0,z);Gain[i+1]=Gain[i]+Math.Max(0,z);Loss[i+1]=Loss[i]+Math.Max(0,-z);}
 }
 int Lower(long t){int a=0,b=Time.Length;while(a<b){int m=(a+b)/2;if(Time[m]<t)a=m+1;else b=m;}return a;}
 public (int n,double mu,double downside,double pf) Get(long t,int days){
  int a=Lower(t-86400L*days),b=Lower(t);double n=b-a+8;
  return(b-a,(Sum[b]-Sum[a])/n,Math.Sqrt(Math.Max(0,(Down[b]-Down[a])/n)),(Gain[b]-Gain[a]+.01)/(Loss[b]-Loss[a]+.01));
 }
}
static class Program {
 static readonly long Start=new DateTimeOffset(2012,1,1,0,0,0,TimeSpan.Zero).ToUnixTimeSeconds();
 static readonly long Split=new DateTimeOffset(2016,1,1,0,0,0,TimeSpan.Zero).ToUnixTimeSeconds();
 static readonly long End=new DateTimeOffset(2019,1,1,0,0,0,TimeSpan.Zero).ToUnixTimeSeconds();
 static readonly string[] Names={"7200","7201","7202","7300","G25F35"};
 static readonly int[] Looks={30,60,90,180,360},Mins={4,8,16},Tops={1,2,3,5},Warms={60,120},WarmModes={0,1};
 static readonly double[] Pens={0,.1,.25,.5},Thresholds={0,.001},Guards={.2,.3,.4},Factors={.35,.7},Risks={.5,.75,1};
 sealed record Row(Event E,int Module,int TimeIndex);
 sealed class Data{
  public readonly Row[][] Rows;public readonly long[] Times;
  public readonly (int n,double mu,double downside,double pf)[,,,] Stats;
  public Data(Event[] events){
   Times=events.Select(x=>x.Entry).Distinct().OrderBy(x=>x).ToArray();
   var timeMap=Times.Select((t,i)=>(t,i)).ToDictionary(x=>x.t,x=>x.i);
   Rows=Enumerable.Range(1,2).Select(c=>events.Where(x=>x.Cost==c).OrderBy(x=>x.Entry).ThenBy(x=>x.Module,StringComparer.Ordinal).Select(x=>new Row(x,Array.IndexOf(Names,x.Module),timeMap[x.Entry])).ToArray()).ToArray();
   Stats=new (int,double,double,double)[Looks.Length,Times.Length,Names.Length,2];
   for(int m=0;m<Names.Length;m++)for(int c=0;c<2;c++){
    var h=new History(events.Where(e=>e.Module==Names[m]&&e.Cost==c+1).ToArray());
    for(int l=0;l<Looks.Length;l++)for(int t=0;t<Times.Length;t++)Stats[l,t,m,c]=h.Get(Times[t],Looks[l]);
   }
  }
 }
 // Compute candidate admission rankings once per common signal time. Only outcomes exited strictly before that time.
 static int[,] Ranking(Data d,int look,int min,double pen,double threshold){
  var r=new int[d.Times.Length,Names.Length];
  for(int t=0;t<d.Times.Length;t++){
   var a=new (int m,double score)[Names.Length];int k=0;
   for(int m=0;m<Names.Length;m++){
    var x=d.Stats[look,t,m,0];var y=d.Stats[look,t,m,1];
    var score=Math.Min(x.mu-pen*x.downside,y.mu-pen*y.downside);
    if(x.n>=min&&y.n>=min&&score>threshold&&Math.Min(x.pf,y.pf)>=1)a[k++]=(m,score);
    r[t,m]=-1;
   }
   Array.Sort(a,0,k,Comparer<(int m,double score)>.Create((x,y)=>{int cmp=y.score.CompareTo(x.score);return cmp!=0?cmp:x.m.CompareTo(y.m);}));
   for(int i=0;i<k;i++)r[t,a[i].m]=i;
  }return r;
 }
 static Outcome Run(Data d,int c,Policy p,int[,]? ranks,long end,bool detailed=false,int fixedModule=-1,double fee=.0002,bool hard=true){
  var rows=d.Rows[c];double b=100,pk=100,dd=0,scale=0;int n=0,sw=0,last=-1,paused=0;
  Row? active=null;long lastExit=Start-1;var annual=detailed?new Dictionary<int,double>():null;
  var returns=detailed?new List<double>():null;var trace=detailed?new List<string>():null;int year=2012;
  void AdvanceYear(long t){if(!detailed)return;int y=DateTimeOffset.FromUnixTimeSeconds(t).Year;while(year<y&&year<2019){annual![year]=b;year++;}}
  void Settle(){var a=active!;AdvanceYear(a.E.Exit);double rr=a.E.Return*scale;b*=1+rr;pk=Math.Max(pk,b);dd=Math.Max(dd,1-b/pk);returns?.Add(rr);lastExit=a.E.Exit;
   trace?.Add("C:"+a.E.Module+":"+a.E.Exit+":"+b.ToString("R",System.Globalization.CultureInfo.InvariantCulture));active=null;
   if(hard&&dd>=.55)paused=1;
  }
  for(int i=0;i<rows.Length;){
   int j=i+1;long t=rows[i].E.Entry;while(j<rows.Length&&rows[j].E.Entry==t)j++;
   if(t>=end)break;
   if(active!=null&&active.E.Exit<=t)Settle();
   AdvanceYear(t);
   if(active!=null||paused!=0){i=j;continue;}
   int chosen=-1,bestRank=int.MaxValue;
   for(int k=i;k<j;k++){
    int m=rows[k].Module;
    if(fixedModule>=0){if(m==fixedModule){chosen=k;break;}continue;}
    bool warm=t<Start+86400L*p.WarmDays;
    int rank=warm?(p.WarmMode==0?(m==1?0:-1):m):ranks![rows[k].TimeIndex,m];
    if(rank<0||(!warm&&rank>=p.Top))continue;
    if(rank<bestRank){chosen=k;bestRank=rank;}
   }
   if(chosen>=0){
    var q=rows[chosen];
    scale=p.Risk*(1-b/pk>=p.Guard?p.GuardScale:1);
    if(last>=0&&last!=q.Module){sw++;double f=fee*scale;b*=1-f;returns?.Add(-f);dd=Math.Max(dd,1-b/pk);}
    last=q.Module;
    if(hard&&dd>=.55){paused=1;i=j;continue;}
    active=q;n++;trace?.Add("E:"+q.E.Module+":"+t+":"+scale.ToString("R",System.Globalization.CultureInfo.InvariantCulture));
   }
   i=j;
  }
  if(active!=null&&active.E.Exit<end)Settle();
  AdvanceYear(end);
  return new(b,dd,n,sw,paused,active==null?0:1,lastExit,annual,returns?.ToArray(),trace?.ToArray());
 }
 static object Compact(Outcome x)=>new{x.Ending,x.ClosedDD,x.Filled,x.Switches,x.HardPaused,x.Pending,x.LastExit,x.Annual};
 static object Stress(Outcome[] outcome){
  var all=new List<object>();foreach(int block in new[]{10,30,60})for(int c=0;c<2;c++){
   var a=outcome[c].SettledReturns!;var rng=new Random(20261130+block+c*100);double[] ends=new double[1000],dds=new double[1000];
   for(int k=0;k<1000;k++){double b=100,pk=100,dd=0;int j=0;while(j<a.Length){int p=rng.Next(a.Length);for(int n=0;n<block&&j<a.Length;n++,j++){b*=1+a[(p+n)%a.Length];pk=Math.Max(pk,b);dd=Math.Max(dd,1-b/pk);}}ends[k]=b;dds[k]=dd;}
   double exceed=dds.Count(x=>x>=.6)/1000d;Array.Sort(ends);Array.Sort(dds);
   all.Add(new{Cost=c+1,BlockSettlements=block,Paths=1000,EndP05=ends[49],EndMedian=ends[499],DDP95=dds[949],DDGe60=exceed});
  }return all;
 }
 public static void Main(string[] args){
  var input=JsonSerializer.Deserialize<Input>(File.ReadAllText(args[0]))!;
  var ev=input.Events;var d=new Data(ev);
  var neutral=new Policy(0,0,0,0,5,0,0,2,1,1);
  var bench=new Dictionary<string,object>();
  for(int m=0;m<Names.Length;m++){
   var o=new[]{Run(d,0,neutral,null,End,true,m,0,false),Run(d,1,neutral,null,End,true,m,0,false)};
   for(int c=0;c<2;c++){var z=ev.Where(e=>e.Module==Names[m]&&e.Cost==c+1).Aggregate(100d,(b,e)=>b*(1+e.Return));if(Math.Abs(z-o[c].Ending)>1e-7||o[c].Pending!=0)throw new Exception("FIXED_MODULE_PARITY");}
   bench[Names[m]]=o.Select(Compact).ToArray();
  }
  var candidates=new List<Candidate>();
  for(int l=0;l<Looks.Length;l++)foreach(int min in Mins)foreach(double pen in Pens)foreach(double threshold in Thresholds){
   var ranks=Ranking(d,l,min,pen,threshold);
   foreach(int top in Tops)foreach(int warm in Warms)foreach(int mode in WarmModes)
   foreach(double guard in Guards)foreach(double factor in Factors)foreach(double risk in Risks){
    var p=new Policy(Looks[l],min,pen,threshold,top,warm,mode,guard,factor,risk);
    var tr=new[]{Run(d,0,p,ranks,Split),Run(d,1,p,ranks,Split)};
    candidates.Add(new(p,tr,tr.Min(x=>Math.Log(x.Ending/100)),tr.Max(x=>x.ClosedDD)));
   }
  }
  var eligible=candidates.Where(x=>x.DD<=.40&&x.Train.All(a=>a.Filled>=30&&a.HardPaused==0)).OrderByDescending(x=>x.Score).ThenBy(x=>x.DD).ToArray();
  if(eligible.Length==0)throw new Exception("NO_TRAIN_ELIGIBLE");
  var best=eligible[0];var pbest=best.Policy;int li=Array.IndexOf(Looks,pbest.Look);
  var rank=Ranking(d,li,pbest.MinSamples,pbest.Penalty,pbest.Threshold);
  var full=new[]{Run(d,0,pbest,rank,End,true),Run(d,1,pbest,rank,End,true)};
  var tr2=new[]{Run(d,0,pbest,rank,Split,true),Run(d,1,pbest,rank,Split,true)};
  // Physical truncation: exclude all entries not yet observed. Outcomes closing beyond the cutoff
  // may be present in the source but cannot contribute before their own exit.
  var truncated=new Data(ev.Where(x=>x.Entry<Split).ToArray());
  var trRank=Ranking(truncated,li,pbest.MinSamples,pbest.Penalty,pbest.Threshold);
  var tp=new[]{Run(truncated,0,pbest,trRank,Split,true),Run(truncated,1,pbest,trRank,Split,true)};
  for(int c=0;c<2;c++)if(!tp[c].Trace!.SequenceEqual(tr2[c].Trace!)||tp[c].Ending!=tr2[c].Ending)throw new Exception("PREFIX_AUDIT_FAILED");
  var report=new{Classification="CAUSAL_ARCHIVED_BASKET_EVENT_PROXY_NOT_PRICE_REPLAY",Events=ev.Length,
    Configurations=candidates.Count,Eligible=eligible.Length,Selection=best,Continuous=full.Select(Compact),
    TestGrowth=full.Select((x,i)=>x.Ending/tr2[i].Ending).ToArray(),FixedModuleParity=true,PrefixExact=true,
    StaticBaselines=bench,MonteCarlo=Stress(full),InputSourceProof=input.SourceProof,
    Limitations=new[]{"Already executed path-dependent fills; no shadow price simulation in this experiment.","Only B1/B2; no 7841 raw ledger in these inputs.","Only settled DD; no floating marks.","Scaling normalized historical return is a proxy, not real volume or margin.","Historical strategy pool reused; training split does not establish independent OOS."}};
  var opts=new JsonSerializerOptions{WriteIndented=true};File.WriteAllText("BASKET_ROUTER_ACTUAL.json",JsonSerializer.Serialize(new{Report=report,AllTraining=candidates},opts));
  Console.WriteLine("BASKET_ROUTER_ACTUAL_SUMMARY "+JsonSerializer.Serialize(report));
 }
}
