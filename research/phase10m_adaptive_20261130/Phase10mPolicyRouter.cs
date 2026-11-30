using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;

// Research-only streaming admission. No prices or future outcomes are available to Select.
// External synthetic shadow fills and features must be independently generated and audited.
// Original tape signals are the incumbent candidate set; no year-based switching.
sealed class Phase10mPolicyRouter {
 readonly bool pooled=Environment.GetEnvironmentVariable("PHASE10M_POLICY_V2")=="9600";
 int Window=>pooled?128:64;const int Minimum=16;double Hysteresis=>pooled?.001:.0005;double Cap=>pooled?.05:.04;
 int pooledActive=0;
 readonly StreamReader signal,settled;
 readonly StreamWriter trace;
 string? nextSignal,nextSettled;
 long last=long.MinValue,lastSignal=long.MinValue;
 int ordinal=0,consumed=0;
 readonly Dictionary<int,Queue<double>> moduleHistory=new();
 readonly Dictionary<(int sym,int mod,int trend,int vol,int efficiency),Queue<double[]>> history=new();
 readonly Queue<double[]> global=new();
 readonly Dictionary<(int,int,int,int,int),int> active=new();
 readonly Dictionary<int,(int mod,(int,int,int,int,int) key,double[] risk)> pending=new();
 readonly Dictionary<(long,int,int,int),int> decisions=new();
 static readonly int[] Base={0,5,3,4,5,0,2,3,2,2};
 static long L(string s)=>long.Parse(s,CultureInfo.InvariantCulture);
 static int I(string s)=>int.Parse(s,CultureInfo.InvariantCulture);
 static double D(string s)=>double.Parse(s,CultureInfo.InvariantCulture);
 static long At(string s)=>L(s.Split('\t')[0]);
 static long Epoch(DateTime d)=>new DateTimeOffset(DateTime.SpecifyKind(d,DateTimeKind.Utc)).ToUnixTimeSeconds();
 static int Trend(double x)=>x>.7?1:x<-.7?-1:0;
 static int Vol(double x)=>x>1.25?1:x<.8?-1:0;
 static void Append<T>(Queue<T> q,T x,int cap){q.Enqueue(x);while(q.Count>cap)q.Dequeue();}
 static Queue<T> QueueFor<K,T>(Dictionary<K,Queue<T>> m,K k) where K:notnull {
   if(!m.TryGetValue(k,out var q)){q=new Queue<T>();m.Add(k,q);}return q;
 }
 public Phase10mPolicyRouter(string root,string tracePath) {
   signal=new StreamReader(Path.Combine(root,"signals.tsv"));
   settled=new StreamReader(Path.Combine(root,"settled.tsv"));
   trace=new StreamWriter(tracePath){AutoFlush=true};
   nextSignal=signal.ReadLine();nextSettled=settled.ReadLine();
 }
 // Policy 9300/9301: exact frozen per-module gates and shadow windows.
 double Rule(int m,double[] f,int align,int vol,bool er,int window,int minobs,double threshold,int mode){
   bool allow=(align==0||align==1&&f[0]>-1||align==2&&(f[0]>.35||f[1]>.35)||align==3&&Math.Abs(f[0])<1.2)
    &&(vol==0||vol==1&&f[3]<1.6||vol==2&&f[3]>.85)&&(!er||f[2]<.45);
   if(!allow)return 0;
   double r=Base[m]/100d;
   var h=QueueFor(moduleHistory,m);var z=h.TakeLast(window).ToArray();
   if(z.Length<minobs)return r;
   double mean=z.Average();
   if(mean<threshold)return mode==0?0:.02;
   if(mode==1&&mean>=threshold+.15)return Math.Min(.05,r+.01);
   return r;
 }
 double[] Risks(int m,double[] f){
   double b=Base[m]/100d;
   double r0=m switch {1=>Rule(m,f,1,0,true,128,8,0,0),2=>.02,3=>.04,4=>b,6=>Rule(m,f,1,2,false,16,16,.15,0),7=>.05,8=>.03,9=>.04,_=>throw new Exception("INVALID_MODULE")};
   double r1=m switch {1=>Rule(m,f,1,0,true,128,8,0,1),2=>b,3=>.05,4=>.04,6=>.02,7=>b,8=>Rule(m,f,2,2,false,128,16,.15,1),9=>Rule(m,f,3,2,false,16,16,.15,0),_=>throw new Exception("INVALID_MODULE")};
   return pooled?new[]{b,r0,r1,Math.Min(r1,.04),0d}:new[]{b,r0,r1,Math.Min(r1,Cap)};
 }
 void ObserveBefore(long now){
   while(nextSettled!=null&&At(nextSettled)<now){
     var z=nextSettled.Split('\t');long exit=L(z[0]);int i=I(z[1]);
     if(!pending.Remove(i,out var p))throw new Exception("SHADOW_RELEASE_WITHOUT_PRIOR_SIGNAL");
     var ret=z.Skip(2).Select(D).ToArray();
     if(ret.Length!=4||ret.Any(x=>!double.IsFinite(x)))throw new Exception("BAD_SHADOW");
     Append(QueueFor(moduleHistory,p.mod),ret.Average(),128);
     var rewards=p.risk.Select(r=>ret.Select(x=>Math.Log(1+Math.Clamp(Math.Min(r,Cap)*x,-.5,.5))).Average()).ToArray();
     Append(QueueFor(history,p.key),rewards,Window);Append(global,rewards,Window);
     consumed++;nextSettled=settled.ReadLine();
   }
 }
 void Decide(string line){
   var z=line.Split('\t');long t=L(z[0]);if(t<lastSignal)throw new Exception("SIGNAL_CLOCK_REWIND");
   lastSignal=t;ObserveBefore(t);
   int s=I(z[1]),side=I(z[2]),m=I(z[3]);var f=z.Skip(4).Select(D).ToArray();
   if(f.Length!=5||f.Any(x=>!double.IsFinite(x))||m<1||m>9||Base[m]==0)throw new Exception("INVALID_SIGNAL_FEATURES");
   var k=(s,m,Trend(f[0]),Vol(f[3]),f[2]>.35?1:0);var risk=Risks(m,f);int prev=active.TryGetValue(k,out int v)?v:3,sel=prev;
   var h=QueueFor(history,k);
   if(pooled){
     sel=pooledActive;
     if(global.Count>=Minimum){double[] score=new double[5];for(int i=0;i<5;i++)score[i]=global.Average(x=>x[i])+(i==0?Hysteresis*.25:0);int best=0;for(int i=1;i<5;i++)if(score[i]>score[best])best=i;if(score[best]>score[sel]+Hysteresis)sel=best;}
     pooledActive=sel;
   }else if(h.Count>=Minimum){
     var score=new double[4];
     for(int p=0;p<4;p++)score[p]=(h.Sum(x=>x[p])+Minimum*(global.Count==0?0:global.Average(x=>x[p])))/(h.Count+Minimum);
     int best=0;for(int p=1;p<4;p++)if(score[p]>score[best])best=p;
     if(score[best]>score[prev]+Hysteresis)sel=best;
   }
   active[k]=sel;int code=(int)Math.Round(Math.Min(Cap,risk[sel])*100);
   if(!decisions.TryAdd((t,s,side,m),code))throw new Exception("DUPLICATE_SIGNAL");
   pending.Add(ordinal++,(m,k,risk));
   trace.WriteLine(string.Join("\t",t,s,side,m,sel,code));
 }
 public void Advance(DateTime at){
   long now=Epoch(at);if(now<last)throw new Exception("ROUTER_CLOCK_REWIND");last=now;
   // No decision is generated for a future signal. Shadow outcomes are only consumed
   // immediately before a decision with a strictly later timestamp.
   while(nextSignal!=null&&At(nextSignal)<=now){Decide(nextSignal);nextSignal=signal.ReadLine();}
 }
 public int RiskPercent(DateTime at,int s,int side,int m){
   if(!decisions.TryGetValue((Epoch(at),s,side,m),out int risk))throw new Exception("MISSING_CAUSAL_DECISION");
   return risk;
 }
 public object Audit()=>new{Signals=ordinal,Settled=consumed,Pending=pending.Count,Mode=pooled?"IN_PROCESS_POOLED_9600_EXTERNAL_SYNTHETIC_SHADOW":"IN_PROCESS_CAUSAL_ADMISSION_EXTERNAL_SYNTHETIC_SHADOW"};
}
