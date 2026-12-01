"""Apply after pinned native V8 patch and seed-buffer overlay; research only."""
from pathlib import Path
import sys
d=Path(sys.argv[1])
def replace(p,old,new,n=1):
 s=p.read_text();assert s.count(old)==n,(str(p),old,s.count(old));p.write_text(s.replace(old,new))
p=d/'source/EntryFamilies.cs'
replace(p,'public const string BtcBullCompress="BTC_H1_BULL_COMPRESS16";','public const string BtcBullCompress="BTC_H1_BULL_COMPRESS16", BtcH4Compress32="BTC_H4_BULL_COMPRESS32";')
replace(p,'origin==Incumbent||origin==BtcBreak40||origin==BtcBullCompress;','origin==Incumbent||origin==BtcBreak40||origin==BtcBullCompress||origin==BtcH4Compress32;')
replace(p,'origin==XauDisplacement||origin==BtcBreak40||origin==BtcBullCompress;','origin==XauDisplacement||origin==BtcBreak40||origin==BtcBullCompress||origin==BtcH4Compress32;')
p=d/'native_replay/ResearchBtc.cs'
replace(p,'int before=primary.Count;EntryFamilies.MergeBtc(primary,q);','''int before=primary.Count;EntryFamilies.MergeBtc(primary,q);
  if(Environment.GetEnvironmentVariable("RESEARCH_BTC_H4_COMPRESS32")=="1"){
   int prior=primary.Count;double atr=0;
   for(int i=0;i<q.Count;i++){
    var b=q[i];double pc=i>0?q[i-1].Close:b.Open;
    double tr=Math.Max(b.High-b.Low,Math.Max(Math.Abs(b.High-pc),Math.Abs(b.Low-pc)));
    atr=i==0?tr:atr+(tr-atr)*(2d/15);
    if(i<32||b.Count!=240||!double.IsFinite(atr)||atr<=0)continue;
    DateTime at=b.At.AddHours(4);
    if(at.DayOfWeek is DayOfWeek.Saturday or DayOfWeek.Sunday||(at.DayOfWeek==DayOfWeek.Friday&&at.Hour>=22))continue;
    double hi=double.NegativeInfinity,lo=double.PositiveInfinity;
    for(int k=i-32;k<i;k++){hi=Math.Max(hi,q[k].High);lo=Math.Min(lo,q[k].Low);}
    if(hi-lo<4*atr&&b.Close>hi+.025*atr&&b.Close>b.Open)
      primary.TryAdd(at,new(at,1,atr,b.Close,EntryFamilies.BtcH4Compress32));
   }
   Console.WriteLine("BTC_H4_COMPRESS32_NONCOLLIDING="+(primary.Count-prior));
  }''')
p=d/'source/BtcEngine.cs'
replace(p,'dist*(side>0?RP.C.BtcBuyTarget:RP.C.BtcSellTarget)','dist*(state.EntryOrigin==EntryFamilies.BtcH4Compress32?8d:(side>0?RP.C.BtcBuyTarget:RP.C.BtcSellTarget))',2)
# New module inherits 2 ATR stop, 72-hour buy expiry, original admission filters,
# added-family margin/risk constraints, original batch engine, and incumbent priority.
print("PHASEB_BTC_H4_COMPRESS32_RESEARCH_PATCH_APPLIED")
