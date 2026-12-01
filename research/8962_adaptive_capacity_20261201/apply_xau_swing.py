"""Research-only XAU swing entries; apply after pinned base, BTC H4 and capacity guard.
Only the replay driver generates these new origins, opt-in per module.
"""
from pathlib import Path
import sys
d=Path(sys.argv[1])
def rep(p,a,b,n=1):
 s=p.read_text();assert s.count(a)==n,(p,a,s.count(a));p.write_text(s.replace(a,b))
p=d/'source/EntryFamilies.cs'
rep(p,'public static bool ValidOrigin(string origin)=>origin==Incumbent||origin==XauDisplacement;', '''public const string XauH2Compress32="XAU_H2_COMPRESS32", XauH4Sweep16="XAU_H4_SWEEP16_D1";
    public static bool IsAddedXau(string origin)=>origin==XauDisplacement||origin==XauH2Compress32||origin==XauH4Sweep16;
    public static bool ValidOrigin(string origin)=>origin==Incumbent||IsAddedXau(origin);''')
rep(p,'public static X.FrozenContract XauContract(X.FrozenContract c,string origin,int side=0)=>origin==XauDisplacement', '''public static X.FrozenContract XauContract(X.FrozenContract c,string origin,int side=0)=>
        origin==XauH2Compress32 ? c with{RiskFraction=Math.Min(c.RiskFraction,.025),MarginFraction=Math.Min(c.MarginFraction,.25),TargetR=4,StopAtrMultiplier=1.5,HoldMinutes=1440,Stages=1,Depths=new[]{0d,-1d,-2d},InitialFraction=1} :
        origin==XauH4Sweep16 ? c with{RiskFraction=Math.Min(c.RiskFraction,.025),MarginFraction=Math.Min(c.MarginFraction,.25),TargetR=6,StopAtrMultiplier=2,HoldMinutes=2880,Stages=1,Depths=new[]{0d,-1d,-2d},InitialFraction=1} :
        origin==XauDisplacement''')
p=d/'source/xau/RizanRobot.cs'
rep(p,'_state.Basket?.Origin==EntryFamilies.XauDisplacement','_state.Basket!=null && EntryFamilies.IsAddedXau(_state.Basket.Origin)')
rep(p,'_state.Basket.Origin!=EntryFamilies.XauDisplacement','!EntryFamilies.IsAddedXau(_state.Basket.Origin)')
p=d/'native_replay/ResearchXau.cs'
rep(p,'static Dictionary<DateTime,int> directions=new();','static Dictionary<DateTime,int> directions=new();\n static Dictionary<DateTime,string> origins=new();')
rep(p,'IsAdded(at)?EntryFamilies.XauDisplacement:EntryFamilies.Incumbent','origins.GetValueOrDefault(at,EntryFamilies.Incumbent)')
rep(p,'var s=((X.Signal)p.Value.Signal) with {Origin=EntryFamilies.XauDisplacement};','var s=(X.Signal)p.Value.Signal; if(!EntryFamilies.IsAddedXau(s.Origin))throw new Exception("INVALID_RESEARCH_XAU_ORIGIN");')
rep(p,'directions[p.Key]=s.Side;','directions[p.Key]=s.Side;origins[p.Key]=s.Origin;')
rep(p,'return new(sig,new());','''bool h2=Environment.GetEnvironmentVariable("RESEARCH_XAU_H2_COMPRESS32")=="1", h4=Environment.GetEnvironmentVariable("RESEARCH_XAU_H4_SWEEP16")=="1";
  if(h2||h4){
   var raw=data.Rows.Where(r=>r.At>=new DateTime(2018,1,1,0,0,0,DateTimeKind.Utc)).Select(r=>new BtcBar(r.At,r.Open,r.High,r.Low,r.Close)).ToList();
   var days=BtcCore.Aggregate(raw,1440);double e20=0,e80=0;var trends=new int[days.Count];
   for(int i=0;i<days.Count;i++){e20=i==0?days[i].Close:e20+(days[i].Close-e20)*2/21;e80=i==0?days[i].Close:e80+(days[i].Close-e80)*2/81;trends[i]=i>=79?Math.Sign(e20-e80):0;}
   void Add(int tf,int look,bool sweep,string origin){
    var bars=BtcCore.Aggregate(raw,tf);int j=-1,rawCount=0,addedCount=0;double atr=0;
    for(int i=0;i<bars.Count;i++){
     var b=bars[i];double pc=i>0?bars[i-1].Close:b.Open;double tr=Math.Max(b.High-b.Low,Math.Max(Math.Abs(b.High-pc),Math.Abs(b.Low-pc)));
     atr=i==0?tr:atr+(tr-atr)*2/15;var at=b.At.AddMinutes(tf);
     while(j+1<days.Count&&days[j+1].At.AddDays(1)<=at)j++;
     if(i<look||at.Year<2019||b.Count!=tf||!double.IsFinite(atr)||atr<=0||at.DayOfWeek is DayOfWeek.Saturday or DayOfWeek.Sunday||(at.DayOfWeek==DayOfWeek.Friday&&at.Hour>=20))continue;
     double hi=double.NegativeInfinity,lo=double.PositiveInfinity;
     for(int k=i-look;k<i;k++){hi=Math.Max(hi,bars[k].High);lo=Math.Min(lo,bars[k].Low);}
     bool ok=sweep?j>=0&&trends[j]>0&&b.Low<lo-.05*atr&&b.Close>lo+.05*atr&&b.Close>b.Open:(hi-lo)<4*atr&&b.Close>hi+.025*atr&&b.Close>b.Open;
     if(!ok)continue;rawCount++;
     if(sig.TryAdd(at,new(new X.Signal(at,1,0,atr,b.Close,origin))))addedCount++;
    }
    Console.WriteLine(origin+" RAW="+rawCount+" NONCOLLIDING_ADDED="+addedCount);
   }
   if(h2)Add(120,32,false,EntryFamilies.XauH2Compress32);
   if(h4)Add(240,16,true,EntryFamilies.XauH4Sweep16);
  }
  return new(sig,new());''')
print("RESEARCH_XAU_SWING_PATCH_APPLIED")
