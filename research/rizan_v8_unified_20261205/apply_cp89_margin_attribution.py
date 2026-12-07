"""Replay-only attribution: record >50% observed-margin crossings without touching simulated orders."""
from pathlib import Path
import sys
p=Path(sys.argv[1])/"native_replay/Replay.cs"
s=p.read_text()
entry=" void Observe(){"
anchor="if(host.Account.Equity>0){maxMargin=Math.Max(maxMargin,100*host.Account.Margin/host.Account.Equity);"
assert s.count(entry)==s.count(anchor)==1
fragment=r'''
 bool mAttribution => Environment.GetEnvironmentVariable("RESEARCH_CP89_MARGIN_TRACE")=="1";
 bool mInit;
 double mPrevPct,mPrevEquity,mPrevMargin,mPeak=-1;
 int mHi,mPrevLive,mPrevClosed;
 readonly Dictionary<string,int> mCrossings=new();
 void LogMarginAttribution(){
  var acc=host.Account;
  if(acc.Equity<=0)return;
  double pct=100*acc.Margin/acc.Equity;
  int live=host.Positions.Count, closed=host.History.Count;
  if(mInit && pct>50){
   int opened=live-mPrevLive+closed-mPrevClosed, exited=closed-mPrevClosed;
   string change=opened<0||exited<0?"counter-reset":
     opened>0&&exited>0?"opened-and-closed":
     opened>0?"opened-only":exited>0?"closed-only":
     acc.Equity<mPrevEquity && acc.Margin>mPrevMargin?"unchanged-inventory-equity-down-and-margin-up":
     acc.Equity<mPrevEquity?"unchanged-inventory-equity-down":
     acc.Margin>mPrevMargin?"unchanged-inventory-margin-up":"unchanged-inventory-other";
   bool crossing=mPrevPct<=50;
   if(crossing){mHi++; mCrossings[change]=1+mCrossings.GetValueOrDefault(change);}
   if((crossing&&mHi<=128)||pct>mPeak){
    bool peak=pct>mPeak;
    if(peak)mPeak=pct;
    Console.WriteLine("CP89_MARGIN_ATTR "+JsonSerializer.Serialize(new{
      utc=host.Server.TimeInUtc,pct,prevPct=mPrevPct,equity=acc.Equity,prevEquity=mPrevEquity,
      margin=acc.Margin,prevMargin=mPrevMargin,live,prevLive=mPrevLive,opened,exited,
      crossing,peak,change,crossingCount=mHi,crossingsByKind=mCrossings
    }));
   }
  }
  mInit=true;mPrevEquity=acc.Equity;mPrevMargin=acc.Margin;mPrevPct=pct;mPrevLive=live;mPrevClosed=closed;
 }
'''
# Cache the flag once per replay: reading environment variables at every market mark is unnecessary.
fragment=fragment.replace("bool mAttribution =>","readonly bool mAttribution =")
s=s.replace(entry,fragment+entry)
s=s.replace(anchor,anchor+"if(mAttribution)LogMarginAttribution();")
candidates=[line for line in s.splitlines() if line.lstrip().startswith("return new{") and "AddonAudit=addon.Audit()" in line]
assert len(candidates)==1
line=candidates[0]
tail='  if(mAttribution) Console.WriteLine("CP89_MARGIN_SUMMARY "+JsonSerializer.Serialize(new{peak=mPeak,crossingCount=mHi,crossingsByKind=mCrossings}));'
s=s.replace(line,tail+"\n"+line)
p.write_text(s)
