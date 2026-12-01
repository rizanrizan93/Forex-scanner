"""Apply after BTC H4, capacity and XAU swing patches; research only."""
from pathlib import Path
import sys,shutil
d=Path(sys.argv[1]);src=Path(__file__).resolve().parent
def rep(p,a,b,n=1):
 s=p.read_text();assert s.count(a)==n,(p,a,s.count(a));p.write_text(s.replace(a,b))
shutil.copy2(src/'ResearchShadowRouter.cs',d/'native_replay/ResearchShadowRouter.cs')
p=d/'source/EntryFamilies.cs'
rep(p,'XauH4Sweep16="XAU_H4_SWEEP16_D1";','XauH4Sweep16="XAU_H4_SWEEP16_D1", XauH4Trend24="XAU_H4_TREND24_D1";')
rep(p,'origin==XauDisplacement||origin==XauH2Compress32||origin==XauH4Sweep16;','origin==XauDisplacement||origin==XauH2Compress32||origin==XauH4Sweep16||origin==XauH4Trend24;')
rep(p,'origin==XauH4Sweep16 ? c with','origin==XauH4Trend24 ? c with{RiskFraction=Math.Min(c.RiskFraction,.025),MarginFraction=Math.Min(c.MarginFraction,.25),TargetR=4,StopAtrMultiplier=1.5,HoldMinutes=4320,Stages=1,Depths=new[]{0d,-1d,-2d},InitialFraction=1} :\n        origin==XauH4Sweep16 ? c with')
p=d/'native_replay/ResearchXau.cs'
rep(p,'if(h2||h4){','''bool htrend=Environment.GetEnvironmentVariable("RESEARCH_XAU_H4_TREND24")=="1";
  if(h2||h4||htrend){
   var candidates=new List<ResearchShadowRouter.Candidate>();''')
rep(p,'if(sig.TryAdd(at,new(new X.Signal(at,1,0,atr,b.Close,origin))))addedCount++;','candidates.Add(new(at,origin,1,atr,sweep?2:1.5,sweep?6:4,sweep?2880:1440));addedCount++;')
rep(p,'if(h4)Add(240,16,true,EntryFamilies.XauH4Sweep16);','''if(h4)Add(240,16,true,EntryFamilies.XauH4Sweep16);
   if(htrend){
    var bars=BtcCore.Aggregate(raw,240);double atr=0,f12=0,s48=0;int j=-1,n=0;
    for(int i=0;i<bars.Count;i++){
     var b=bars[i];double pc=i>0?bars[i-1].Close:b.Open;double tr=Math.Max(b.High-b.Low,Math.Max(Math.Abs(b.High-pc),Math.Abs(b.Low-pc)));
     atr=i==0?tr:atr+(tr-atr)*2/15;f12=i==0?b.Close:f12+(b.Close-f12)*2/13;s48=i==0?b.Close:s48+(b.Close-s48)*2/49;
     var at=b.At.AddHours(4);while(j+1<days.Count&&days[j+1].At.AddDays(1)<=at)j++;
     if(i<48||j<79||trends[j]<=0||f12<=s48||b.Count<180||at.Year<2019||at.DayOfWeek is DayOfWeek.Saturday or DayOfWeek.Sunday||(at.DayOfWeek==DayOfWeek.Friday&&at.Hour>=20))continue;
     double hi=double.NegativeInfinity;for(int k=i-24;k<i;k++)hi=Math.Max(hi,bars[k].High);
     if(atr>0&&b.Close>hi+.025*atr&&b.Close>b.Open){candidates.Add(new(at,EntryFamilies.XauH4Trend24,1,atr,1.5,4,4320));n++;}
    }
    Console.WriteLine("XAU_H4_TREND24_D1 RAW="+n);
   }
   var selected=ResearchShadowRouter.Select(data,candidates,false);int added=0;
   foreach(var z in selected){
    int i=data.Lower(z.At);if(i>=data.Rows.Length||data.Rows[i].At!=z.At)continue;
    double reference=data.Rows[i-1].Close;
    if(sig.TryAdd(z.At,new(new X.Signal(z.At,z.Side,0,z.Atr,reference,z.Origin))))added++;
   }
   Console.WriteLine("XAU_SWING_NATIVE_NONCOLLIDING="+added);''')
# Prior XAU modules derive reference from last completed bar's final close. Exact entry bar
# requirement and previous row close preserve chronological signal availability.
p=d/'native_replay/ResearchBtc.cs'
rep(p,'Console.WriteLine("NATIVE_SOURCE_BTC_TAPE primary="+before+" total="+primary.Count);','''if(ResearchShadowRouter.Enabled){
   var added=primary.Values.Where(s=>s.Origin==EntryFamilies.BtcH4Compress32).ToList();
   var cs=added.Select(s=>new ResearchShadowRouter.Candidate(s.At,s.Origin,s.Side,s.Atr,2,8,4320)).ToList();
   var selected=ResearchShadowRouter.Select(data,cs,true).Select(s=>s.At).ToHashSet();
   foreach(var a in added)if(!selected.Contains(a.At))primary.Remove(a.At);
  }
  Console.WriteLine("NATIVE_SOURCE_BTC_TAPE primary="+before+" total="+primary.Count);''')
p=d/'native_replay/Replay.cs';s=p.read_text()
i=s.index('var etape=TapeCache.LoadOrBuild');j=s.index('GC.Collect();',i)+len('GC.Collect();')
s=s[:j]+'if(Environment.GetEnvironmentVariable("RESEARCH_ROUTER_EXPORT_ONLY")=="1")return;'+s[j:];p.write_text(s)
print("RESEARCH_SHADOW_ROUTER_PATCH_APPLIED")
