using System;
using System.IO;
using System.Globalization;
using System.Linq;
using System.Collections.Generic;
using System.Text.Json;
using System.Text.Json.Serialization;
// Isolated native C# M1 short-only execution. No production dependencies.
// Python selector emits proposals from strictly prior settled paired shadow outcomes.
record Proposal(long At,int Sym,string Strategy,double Atr,double Anchor,double Stop,double Target,int Hold,int Trail=0);
record Bar(long At,double O,double H,double L,double C,double Spread);
record Trade(long At,long Exit,int Sym,string Strategy,double Units,double Entry,double ExitPrice,double Net,double R,string Reason);
sealed class Position {
 public Proposal P=null!; public double Entry,Stop,Target,Units,Fee,Reserved,Rate; public long Deadline;
}
sealed class Scenario {
 public readonly double Initial,Risk,Cost;
 public double Balance,Peak,MaxDD,MaxMargin,MinEquity;
 public long Rejected,Occupied,Entries,LastDay=long.MinValue;
 public int PeakPositions;
 public readonly Position?[] Open=new Position?[3];
 public readonly List<Trade> Trades=new();
 public readonly List<double[]> Curve=new();
 public Scenario(double initial,double risk,double cost){Initial=Balance=Peak=MinEquity=initial;Risk=risk;Cost=cost;}
 public static double Slip(int sym,double p)=>sym==0?.00001:sym==1?.05:p*.0001;
 public static double Fee(int sym,double p)=>sym==0?.00003:sym==1?.03:p*.0005;
 public static double MinVolume(int sym)=>sym==0?1000:sym==1?1:.01;
 public static double MaxVolume(int sym)=>sym==0?2000000:sym==1?2000:100;
 public static double Carry(Position p,long t)=>p.Entry*p.Units*p.Rate*Math.Max(0,t-p.P.At)/1440d;
 double Ask(Bar b,bool adverse)=> (adverse?b.H:b.C)+Cost*b.Spread;
 double Mark(long t,Bar?[] quotes,bool adverse=false) {
  double eq=Balance,margin=0;
  for(int s=0;s<3;s++)if(Open[s] is Position p&&quotes[s] is Bar b){
    var ask=Ask(b,adverse&&b.At==t);
    // Worst before exit; an adverse intraminute excursion cannot pass a filled
    // stop except a gap at open. Stale quotes use last close.
    if(adverse&&b.At==t)ask=Math.Min(ask,Math.Max(p.Stop,b.O+Cost*b.Spread));
    eq+=(p.Entry-ask-Cost*Slip(s,ask)-Cost*Fee(s,ask))*p.Units-Carry(p,t);
    margin+=ask*p.Units/200d;
  }
  Peak=Math.Max(Peak,eq);MinEquity=Math.Min(MinEquity,eq);MaxDD=Math.Max(MaxDD,(Peak-eq)/Peak);
  if(eq>0)MaxMargin=Math.Max(MaxMargin,margin/eq);else MaxMargin=double.PositiveInfinity;
  return eq;
 }
 public void Close(int sym,long t,double ask,string why){
  var p=Open[sym]??throw new Exception("missing position");
  double ex=ask+Slip(sym,ask)*Cost,fee=Fee(sym,ex)*Cost;
  double cash=(p.Entry-ex-fee)*p.Units-Carry(p,t);
  Balance+=cash;double pnl=cash-p.Fee*p.Units;
  Trades.Add(new(p.P.At,t,sym,p.P.Strategy,p.Units,p.Entry,ex,pnl,pnl/p.Reserved,why));Open[sym]=null;
 }
 public void OnMinute(long t,Bar?[] latest,List<Proposal>? signals,double[,] trails){
  // Only opening-price gap/deadline exits are known before new entry.
  // Intraminute high/low exits are processed after all open-time decisions.
  for(int s=0;s<3;s++)if(Open[s] is Position p&&latest[s] is Bar b&&b.At==t){
    double ask=b.O+Cost*b.Spread,hi=b.H+Cost*b.Spread,lo=b.L+Cost*b.Spread;
    Tighten(p,b,trails);
    long dow=(t/1440+3)%7;
    if(ask>=p.Stop)Close(s,t,ask,"gap_stop");
    else if(ask<=p.Target)Close(s,t,p.Target,"target");
    else if(t>=p.Deadline)Close(s,t,ask,"deadline");
    else if(s==2&&dow==4&&t%1440>=1260)Close(s,t,ask,"weekend");
    // Intraminute extrema not yet available at the open.
  }
  if(signals!=null)foreach(var sig in signals){
    int s=sig.Sym;
    if(Open[s]!=null){Occupied++;continue;}
    if(latest[s] is not Bar b||b.At!=t){Rejected++;continue;}
    // Mark at current open for candidate sizing, not the current minute close.
    double eq=Balance,oldMargin=0,reserved=0;
    for(int j=0;j<3;j++)if(Open[j] is Position q&&latest[j] is Bar qb){
      double ask=(qb.At==t?qb.O:qb.C)+Cost*qb.Spread;
      eq+=(q.Entry-ask-Cost*Slip(j,ask)-Cost*Fee(j,ask))*q.Units-Carry(q,t);
      oldMargin+=ask*q.Units/200d;reserved+=q.Reserved;
    }
    double refEq=Math.Min(eq,Balance),entry=b.O-Cost*Slip(s,b.O),fee=Cost*Fee(s,entry);
    double dist=Math.Max(sig.Atr*sig.Stop,sig.Anchor+Cost*b.Spread-entry),stop=entry+dist,target=sig.Trail>0?double.NegativeInfinity:entry-sig.Target*dist;
    double rate=(s==2?.0003:.0001)*Cost, perRisk=dist+2*fee+Cost*Slip(s,entry)+entry*rate*sig.Hold/1440d;
    double ask0=b.O+Cost*b.Spread, immediateCost=ask0-entry+fee+Cost*Slip(s,ask0)+Cost*Fee(s,ask0);
    double qty=Math.Min(MaxVolume(s),Math.Min(Math.Min(refEq*Risk,refEq*.04-reserved)/perRisk,
      (refEq*.42-oldMargin)/(ask0/200d+.42*immediateCost)));
    double step=MinVolume(s);qty=Math.Floor(qty/step)*step;
    if(!(qty>=step&&(sig.Trail>0||target>0)&&refEq>0&&double.IsFinite(qty))){Rejected++;continue;}
    Balance-=qty*fee;Open[s]=new Position{P=sig,Entry=entry,Stop=stop,Target=target,Units=qty,Fee=fee,Reserved=qty*perRisk,Rate=rate,Deadline=t+sig.Hold};Entries++;
    Tighten(Open[s]!,b,trails);
    PeakPositions=Math.Max(PeakPositions,Open.Count(x=>x!=null));
    // Do not use this minute's H/L in other symbols' open-time sizing.
  }
  Mark(t,latest,true);
  for(int s=0;s<3;s++)if(Open[s] is Position p&&latest[s] is Bar b&&b.At==t){
    double ask=b.O+Cost*b.Spread;
    if(ask>=p.Stop)Close(s,t,ask,"gap_stop");
    else if(b.H+Cost*b.Spread>=p.Stop)Close(s,t,p.Stop,"stop");
    else if(b.L+Cost*b.Spread<=p.Target)Close(s,t,p.Target,"target");
  }
  double e=Mark(t,latest);
  if(t/1440!=LastDay){Curve.Add(new[]{(double)t,e,Balance});LastDay=t/1440;}
 }
 void Tighten(Position p,Bar b,double[,] trails){
    if(p.P.Trail==0)return;
    if(p.P.Trail!=10&&p.P.Trail!=20)throw new Exception("unknown trailing channel");
    double level=trails[p.P.Sym,p.P.Trail==10?0:1];if(level>0&&double.IsFinite(level))p.Stop=Math.Min(p.Stop,level+b.Spread*Cost);
 }
 public object Finish(long t,Bar?[] quotes) {
  for(int s=0;s<3;s++)if(Open[s]!=null&&quotes[s] is Bar b)Close(s,b.At,b.C+Cost*b.Spread,"terminal");
  Mark(t,quotes);Curve.Add(new[]{(double)t,Balance,Balance});
  double grossWin=Trades.Where(x=>x.Net>0).Sum(x=>x.Net),grossLoss=-Trades.Where(x=>x.Net<0).Sum(x=>x.Net);
  return new{Initial,Risk,Cost,Balance,FloatingDDPct=MaxDD*100,MaxMarginPct=MaxMargin*100,MinEquity,Entries,Rejected,Occupied,PeakPositions,
   ProfitFactor=grossLoss>0?grossWin/grossLoss:(double?)null,LedgerResidual=Balance-Initial-Trades.Sum(x=>x.Net),TerminalOpen=Open.Count(x=>x!=null),
   Trades,Curve,Annual=Curve.GroupBy(x=>DateTimeOffset.FromUnixTimeSeconds((long)x[0]*60).Year).Select(g=>new{Year=g.Key,Balance=g.Last()[2],Equity=g.Last()[1]})};
 }
}
static class Program{
 static double Num(string x)=>double.Parse(x,CultureInfo.InvariantCulture);
 static Bar? Read(StreamReader r,int sym){
  string? line=r.ReadLine();if(line==null)return null;var v=line.Split(',');
  long t=DateTimeOffset.Parse(v[0],CultureInfo.InvariantCulture).ToUnixTimeSeconds()/60;
  double o=Num(v[1]),h=Num(v[2]),l=Num(v[3]),c=Num(v[4]);double sp=sym==0?.00001:sym==1?Math.Max(0,Num(v[5])):Math.Max(.01,o*.001);
  return new(t,o,h,l,c,sp);
 }
 static void Main(string[] args){
  if(args.Length==1&&args[0]=="--selftest"){
    var s=new Scenario(5000,.01,1);var p=new Proposal(1440,0,"fixture",.001,1.001,1.25,2,1440);
    var b=new Bar(1440,1,1.0001,.9999,1,.00001);
    s.OnMinute(1440,new Bar?[]{b,null,null},new(){p},new double[3,2]);
    if(s.Entries!=1)throw new Exception("entry");
    // Both stop and target touch: stop-first.
    s.OnMinute(1441,new Bar?[]{new(1441,1,1.01,.98,1,.00001),null,null},null,new double[3,2]);
    if(s.Trades.Count!=1||s.Trades[0].Reason!="stop"||s.Trades[0].Net>=0||Math.Abs(s.Balance-5000-s.Trades[0].Net)>1e-8)throw new Exception("stop/ledger");
    var tr=new Scenario(5000,.01,1);var tp=p with{Trail=10,Target=0};
    var levels=new double[3,2];levels[0,0]=1.0005;
    tr.OnMinute(1440,new Bar?[]{b,null,null},new(){tp},levels);
    if(tr.Open[0]==null||Math.Abs(tr.Open[0]!.Stop-1.00051)>1e-10)throw new Exception("trailing setup");
    levels[0,0]=1.0015;
    tr.OnMinute(1441,new Bar?[]{new(1441,1,1.0001,.9999,1,.00001),null,null},null,levels);
    if(tr.Open[0]==null||Math.Abs(tr.Open[0]!.Stop-1.00051)>1e-10)throw new Exception("trailing loosened");
    levels[0,0]=1.0002;
    tr.OnMinute(1442,new Bar?[]{new(1442,1,1.0005,.9999,1,.00001),null,null},null,levels);
    if(tr.Trades.Count!=1||tr.Trades[0].Reason!="stop")throw new Exception("trailing failed");
    Console.WriteLine("PASS short entry, dual-touch stop-first, ledger reconciliation, trailing stop only tightens");return;
  }
  string root=args[0],proposal=args[1],output=args[2];long end=DateTimeOffset.Parse(args[3],CultureInfo.InvariantCulture).ToUnixTimeSeconds()/60;
  long start=DateTimeOffset.Parse("2012-01-01T00:00:00Z").ToUnixTimeSeconds()/60;
  var signals=File.ReadLines(proposal).Skip(1).Select(line=>{var v=line.Split(',');return new Proposal(long.Parse(v[0]),int.Parse(v[1]),v[2],Num(v[3]),Num(v[4]),Num(v[5]),Num(v[6]),int.Parse(v[7]),v.Length>8?int.Parse(v[8]):0);}).Where(p=>p.At>=start&&p.At<end).GroupBy(p=>p.At).ToDictionary(g=>g.Key,g=>g.OrderBy(p=>p.Sym).ToList());
  var readers=new[]{"eur_2012_2026.csv","xau_2012_2026.csv","BTCUSD_M1.csv"}.Select(x=>new StreamReader(Path.Combine(root,x))).ToArray();
  foreach(var r in readers)r.ReadLine();Bar?[] cur=readers.Select((r,i)=>Read(r,i)).ToArray(),latest=new Bar?[3];
  var scenarios=(from initial in new[]{100d,5000d} from risk in new[]{.01,.02} from cost in new[]{1d,2d} select new Scenario(initial,risk,cost)).ToArray();
  var trailRows=args.Length>4?File.ReadLines(args[4]).Skip(1).Select(line=>{var v=line.Split(',');return (At:long.Parse(v[0]),Sym:int.Parse(v[1]),T10:Num(v[2]),T20:Num(v[3]));}).OrderBy(v=>v.At).ToArray():Array.Empty<(long At,int Sym,double T10,double T20)>();
  var trails=new double[3,2];int trailCursor=0;
  long rows=0,last=start;
  while(true){
   long t=long.MaxValue;for(int i=0;i<3;i++)if(cur[i]!=null)t=Math.Min(t,cur[i]!.At);
   if(t>=end)break;for(int i=0;i<3;i++)if(cur[i]?.At==t){latest[i]=cur[i];cur[i]=Read(readers[i],i);rows++;}
   while(trailCursor<trailRows.Length&&trailRows[trailCursor].At<=t){var a=trailRows[trailCursor++];trails[a.Sym,0]=a.T10;trails[a.Sym,1]=a.T20;}
   if(t<start)continue;last=t;signals.TryGetValue(t,out var sig);
   // All empty with no new signal: skip intraday marks except day boundary.
   if(sig==null&&scenarios.All(x=>x.Open.All(y=>y==null)&&x.LastDay==t/1440))continue;
   foreach(var s in scenarios)s.OnMinute(t,latest,sig,trails);
  }
  foreach(var r in readers)r.Dispose();
  var report=new{Classification="STANDALONE_BEAR_SHORT_ONLY_NATIVE_CSHARP_SYNTHETIC_M1",Rows=rows,ProposalCount=signals.Sum(x=>x.Value.Count),End=end,Results=scenarios.Select(s=>s.Finish(last,latest)).ToArray(),
   Limitations=new[]{"No V4 integration; one active short per instrument for strategy ownership; shared wallet, 4% reserved risk, 42% admission margin; no broker certification","Conservative M1 adverse mark, approximate financing; no real tick path or actual swap quotes","Proposals generated by causal monthly selector; historical data reused, no independent OOS"}};
  File.WriteAllText(output,JsonSerializer.Serialize(report,new JsonSerializerOptions{WriteIndented=true,NumberHandling=JsonNumberHandling.AllowNamedFloatingPointLiterals}));Console.WriteLine("TERMINAL rows="+rows+" proposals="+report.ProposalCount);
 }
}
