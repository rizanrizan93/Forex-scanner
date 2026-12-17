#!/usr/bin/env python3
"""F3M-A2 candidate: scope verified mutable declarations; research only."""
import re, sys, json
from pathlib import Path
root=Path(sys.argv[1])
# These declaration groups are exact anchors from protected CP205C.
groups={
"source/ResearchParams.cs":[(" public static ResearchCase C=new();","public ResearchCase C=new();")],
"source/MacroDirection.cs":[(' static MacroDaily[] rows=Array.Empty<MacroDaily>();static string mode="unconfigured";','MacroDaily[] rows=Array.Empty<MacroDaily>();string mode="unconfigured";'),(" static bool scopeOn=true;static readonly List<object> transitions=new();","bool scopeOn=true;readonly List<object> transitions=new();"),(" static readonly Dictionary<string,int> counts=new();static readonly List<object> samples=new();","readonly Dictionary<string,int> counts=new();readonly List<object> samples=new();")],
"native_replay/BtcResearchFilter.cs":[(" static Dictionary<DateTime,EntryFamilies.Feature> h=new(),q=new();","Dictionary<DateTime,EntryFamilies.Feature> h=new();Dictionary<DateTime,EntryFamilies.Feature> q=new();"),(" internal static double RsiMax=100,EfficiencyMin=.2,SellRsiMin=30;","internal double RsiMax=100;internal double EfficiencyMin=.2;internal double SellRsiMin=30;"),(" internal static int BuyRejected,SellRejected;","internal int BuyRejected;internal int SellRejected;")],
"native_replay/ResearchXau.cs":[(" static HashSet<DateTime> added=new(), original=new();","HashSet<DateTime> added=new();HashSet<DateTime> original=new();"),(" static Dictionary<DateTime,int> directions=new();","Dictionary<DateTime,int> directions=new();"),(" static Dictionary<DateTime,string> origins=new();","Dictionary<DateTime,string> origins=new();")],
"native_replay/ReplaySizing.cs":[(' static double balance,peak,lastDd; static string symbol="";static DateTime at;','double balance;double peak;double lastDd;string symbol="";DateTime at;'),(" static readonly List<object> decisions=new();static int settlements;","readonly List<object> decisions=new();int settlements;")],
"native_replay/EarlyRiskPolicy.cs":[(" static readonly Dictionary<string,List<(DateTime At,double Pnl)>> history=new();","readonly Dictionary<string,List<(DateTime At,double Pnl)>> history=new();"),(" static int mask,look;static double threshold,factor,limit;","int mask;int look;double threshold;double factor;double limit;")],
"native_replay/AdaptiveGrowthBrain.cs":[(" static readonly Dictionary<(string,DateTime),Decision> daily=new();","readonly Dictionary<(string,DateTime),Decision> daily=new();"),(" static long hybridChecks,hybridPermits;","long hybridChecks;long hybridPermits;"),(" static NativePair[] nativePairs=Array.Empty<NativePair>();","NativePair[] nativePairs=Array.Empty<NativePair>();"),(" static List<Market> nativeMarket=new(),xauMarket=new();","List<Market> nativeMarket=new();List<Market> xauMarket=new();"),(" static NativePair[] xauPairs=Array.Empty<NativePair>();","NativePair[] xauPairs=Array.Empty<NativePair>();"),(" static long xauChecks,xauPermits;","long xauChecks;long xauPermits;"),(" static readonly Dictionary<(string,DateTime,int,string),double?> donorScores=new();","readonly Dictionary<(string,DateTime,int,string),double?> donorScores=new();"),(" static readonly Dictionary<(string,DateTime,int,string),int> refVotes=new();","readonly Dictionary<(string,DateTime,int,string),int> refVotes=new();"),(" static RefBasket[] reference=Array.Empty<RefBasket>();","RefBasket[] reference=Array.Empty<RefBasket>();"),(" static readonly Dictionary<string,State> states=new();","readonly Dictionary<string,State> states=new();"),(" static readonly List<Admission> admissions=new();","readonly List<Admission> admissions=new();"),(" static double peak=100,dd;static bool halted;static string? folder;static DateTime observedDay=DateTime.MinValue;","double peak=100;double dd;bool halted;string? folder;DateTime observedDay=DateTime.MinValue;")],
"native_replay/V3NativeAudit.cs":[(" static readonly List<DayDecision> decisions=new();","readonly List<DayDecision> decisions=new();"),(" static readonly List<EquityMark> marks=new();","readonly List<EquityMark> marks=new();"),(" static string? folder;","string? folder;"),(" static double peak=100;","double peak=100;"),(" static DateTime lastDay=DateTime.MinValue;","DateTime lastDay=DateTime.MinValue;"),(" static CrisisRecovery crisis=new();","CrisisRecovery crisis=new();")],
"native_replay/SeedController.cs":[("public static SeedConfig? Current;public static int LastYear;","public SeedConfig? Current;public int LastYear;")],
"native_replay/XauAddonController.cs":[("public static SeedConfig? Current;","public SeedConfig? Current;")],
}
def transform(s, specs):
    fields=[]; replacement=[]
    for old, decl in specs:
        if s.count(old)!=1: raise ValueError("missing/ambiguous exact anchor: "+old)
        props=[]
        for item in decl.split(";"):
            if not item: continue
            a=re.fullmatch(r"(?:(public|internal|readonly) )?(.+) (\w+)(?:=(.*))?",item)
            if not a: raise ValueError(item)
            access,typ,name,val=a.groups()
            fields.append(" public "+typ+" "+name+("="+val if val is not None else "")+";")
            prop=(access+" " if access in ("public","internal") else "")+"static "+typ+" "+name+" {get=>A2."+name+";"+("" if access=="readonly" else "set=>A2."+name+"=value;")+"}"
            props.append(prop)
        replacement.append((old,"\n".join(props)))
    for i,(old,new) in enumerate(replacement):
        s=s.replace(old, ("\n sealed class A2State {\n"+"\n".join(fields)+"\n }\n static A2State A2=>global::NativeArmContext.State(()=>new A2State());\n" if i==0 else "")+new+"\n",1)
    return s,len(fields)
staged={}; counts={}
for path,g in groups.items():
    s,n=transform((root/path).read_text(),g); staged[path]=s;counts[path]=n
p="native_replay/Replay.cs";s=(root/p).read_text();n=0
for old,new in [("public static int Mask=7;public static double Threshold=1000;","public int Mask=7;public double Threshold=1000;"),("public static int StartYear=2012;","public int StartYear=2012;"),("public static int CloseHour=22;","public int CloseHour=22;")]:
    s,k=transform(s,[(old,new)]);n+=k
old='static readonly bool Fast=Environment.GetEnvironmentVariable("RIZAN_REPLAY_SLOW")!="1";'
assert s.count(old)==1
s=s.replace(old,'static bool Fast=>Environment.GetEnvironmentVariable("RIZAN_REPLAY_SLOW")!="1";')
old='if(args.Length==1&&args[0]=="--filter-selftest")'
assert s.count(old)==1
s=s.replace(old,'if(args.Length==1&&args[0]=="--f3m-a2-selftest"){A2SelfTest.Run();return;}\n'+old)
staged[p]=s;counts[p]=n
assert sum(counts.values())==63
reads=writes=0
for d in ("source","native_replay"):
    for p in (root/d).rglob("*.cs"):
        rel=str(p.relative_to(root));s=staged.get(rel,p.read_text())
        a=s.count("Environment.GetEnvironmentVariable(");b=s.count("Environment.SetEnvironmentVariable(")
        if a or b:
            staged[rel]=s.replace("Environment.GetEnvironmentVariable(","global::NativeArmContext.GetSetting(").replace("Environment.SetEnvironmentVariable(","global::NativeArmContext.SetSetting(");reads+=a;writes+=b
staged["native_replay/NativeArmContext.cs"] = r'''
using System;
using System.Collections.Generic;
using System.Threading;
internal sealed class NativeArmContext {
 [ThreadStatic] static NativeArmContext? active;
 static readonly NativeArmContext legacy=new("legacy",new Dictionary<string,string?>());
 readonly Dictionary<Type,object> states=new();
 readonly Dictionary<string,string?> settings;
 int busy; static int strict;
 internal static void RequireExplicitScope()=>Interlocked.Exchange(ref strict,1);
 static NativeArmContext Current=>active??(Volatile.Read(ref strict)!=0?throw new InvalidOperationException("A2_SCOPE_REQUIRED"):legacy);
 internal string Id {get;}
 internal NativeArmContext(string id,IReadOnlyDictionary<string,string?> config) {
  if(string.IsNullOrWhiteSpace(id))throw new ArgumentException(nameof(id));
  Id=id;settings=new();foreach(var p in config)settings.Add(p.Key,p.Value);
 }
 internal static T State<T>(Func<T> create) where T:class {
  var c=Current;if(!c.states.TryGetValue(typeof(T),out var v))c.states.Add(typeof(T),v=create());return (T)v;
 }
 internal static string? GetSetting(string key){var c=Current;return ReferenceEquals(c,legacy)?Environment.GetEnvironmentVariable(key):c.settings.GetValueOrDefault(key);}
 internal static void SetSetting(string key,string? value){var c=Current;if(ReferenceEquals(c,legacy))Environment.SetEnvironmentVariable(key,value);else c.settings[key]=value;}
 internal void Run(Action action){
  if(active!=null)throw new InvalidOperationException("A2_NESTED_SCOPE");
  if(Interlocked.Exchange(ref busy,1)!=0)throw new InvalidOperationException("A2_CONCURRENT_SCOPE");
  active=this;try{action();}finally{active=null;Volatile.Write(ref busy,0);}
 }
}
'''
staged["native_replay/A2SelfTest.cs"] = r'''
using System;
using System.Collections.Generic;
using System.Text.Json;
using Rizan.Portfolio;
internal static class A2SelfTest {
 internal static void Run(){
  var arms=new List<NativeArmContext>();var t=new DateTime(2023,1,1,0,0,0,DateTimeKind.Utc);
  void Check(bool b,string why){if(!b)throw new Exception("A2_"+why);}
  NativeArmContext.RequireExplicitScope();
  for(int i=0;i<18;i++){
   int j=i;int cap=new[]{100,500,2500}[j/6];
   var arm=new NativeArmContext("arm-"+j,new Dictionary<string,string?>{{"ADAPTIVE_GUARD",j%2==0?"1":"0"},{"CP220F4_REFERENCE_ONLY","1"},{"CP220F4_SHADOW_CAPITAL",cap.ToString(System.Globalization.CultureInfo.InvariantCulture)}});arms.Add(arm);
   arm.Run(()=>{RP.C=new ResearchCase{Id="arm-"+j,XauRisk=1+j/100d};ReplaySizing.Reset();ReplaySizing.Settle(j+1);EarlyRiskPolicy.Configure(7,4,.5,.25,1000);for(int k=0;k<4;k++)EarlyRiskPolicy.Record("XAUUSD",t.AddMinutes(k),j%2==0?-1:1);BtcResearchFilter.Configure(100,.2,30);BtcResearchFilter.BuyRejected=j;NativeArmContext.SetSetting("ARM_MARK",j.ToString());});
  }
  for(int r=0;r<4;r++)for(int i=17;i>=0;i--){int j=i;int cap=new[]{100,500,2500}[j/6];arms[i].Run(()=>{
   Check(RP.C.Id=="arm-"+j,"PROFILE");Check(BtcResearchFilter.BuyRejected==j,"COUNTER");Check(NativeArmContext.GetSetting("ARM_MARK")==j.ToString(),"SETTING");
   Check(ReplaySizing.Factor("XAUUSD",t)==(j%2==0?1.05:1),"CONFIG");
   using var d=JsonDocument.Parse(JsonSerializer.Serialize(ReplaySizing.Audit()));Check(d.RootElement.GetProperty("SettledBalance").GetDouble()==cap+1+j+r,"BALANCE");
   Check(EarlyRiskPolicy.Factor("XAUUSD",t.AddMinutes(4),200)==(j%2==0?.25:1),"RISK_HISTORY");ReplaySizing.Settle(1);
  });}
  bool nested=false;arms[0].Run(()=>{try{arms[1].Run(()=>{});}catch(InvalidOperationException){nested=true;}});Check(nested,"NESTED_SCOPE");
  try{arms[0].Run(()=>throw new Exception("fixture"));}catch(Exception e){Check(e.Message=="fixture","EXCEPTION");}arms[1].Run(()=>Check(RP.C.Id=="arm-1","RECOVERY"));
  bool unscoped=false;try{_ = RP.C;}catch(InvalidOperationException){unscoped=true;}Check(unscoped,"UNSCOPED_ACCESS");
  Console.WriteLine("F3M-A2 PASS 18-arm synthetic state interleaving at 100/500/2500; not donor trading parity");
 }
}
'''
for p,s in staged.items(): (root/p).write_text(s)
print(json.dumps({"fields":counts,"total_fields":sum(counts.values()),"environment_reads":reads,"environment_writes":writes,"files":len(staged)},indent=2))
