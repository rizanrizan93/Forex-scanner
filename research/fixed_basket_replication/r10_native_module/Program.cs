using System.Globalization;
using System.Text.Json;

// Independent price-driven C# test of documented R10 V2 add-ons.
// Not the original fixed-basket core, not cTrader broker tick execution.
record Bar(DateTime At,double Open,double High,double Low,double Close);
record Spec(string Symbol,int Minutes,int Look,int Ema,bool Breakout,double Sl,double Tp,int Hold,double Fee,double Fund,double Step,double Cap,double Risk);
record Signal(int Side,double Atr);
record Position(int Side,double Entry,double Stop,double Target,double Qty,DateTime At,DateTime Expiry,double EntryFee);
record Trade(string Symbol,DateTime Entry,DateTime Exit,int Side,double Qty,double EntryPx,double ExitPx,double Net,string Reason);
sealed class Lane {
 public readonly Spec S;
 public readonly IEnumerator<Bar> Source;
 public Bar? Next;
 public DateTime Bucket=DateTime.MinValue;
 double hi,lo,close,ema,fast,atr,previous;
 int bars,minutes;
 bool contiguous;
 DateTime last=DateTime.MinValue;
 readonly Queue<double> highs=new();
 public double Mark;
 public Position? P;
 public long InputRows, MissingMinutes, Signals, Rejections;
 public DateTime First,Last;
 public Lane(Spec s,IEnumerable<Bar> source) {S=s;Source=source.GetEnumerator();Advance();}
 public void Advance(){Next=Source.MoveNext()?Source.Current:null;}
 public DateTime Floor(DateTime t)=>new(t.Ticks-t.Ticks%TimeSpan.FromMinutes(S.Minutes).Ticks,DateTimeKind.Utc);
 public Signal? AtOpen(Bar b) {
  if(InputRows==0) First=b.At;
  else {if(b.At<=Last)throw new Exception(S.Symbol+" nonmonotonic input"); MissingMinutes+=(long)(b.At-Last).TotalMinutes-1;}
  Last=b.At;InputRows++;
  var bucket=Floor(b.At);
  Signal? sig=null;
  if(Bucket!=DateTime.MinValue&&bucket!=Bucket){
   double tr=bars==0?hi-lo:Math.Max(hi-lo,Math.Max(Math.Abs(hi-previous),Math.Abs(lo-previous)));
   atr=bars==0?tr:atr+(tr-atr)/14;
   double oldFast=fast;
   ema=bars==0?close:ema+(close-ema)*2/(S.Ema+1);
   fast=bars==0?close:fast+(close-fast)*2/(Math.Max(3,S.Ema/4)+1);
   // Strict contiguous completed signal bucket: no future bar in feature.
   if(bars>=301&&highs.Count==S.Look&&minutes==S.Minutes&&contiguous&&b.At==Bucket.AddMinutes(S.Minutes)&&atr>0) {
    int side=S.Breakout?(close>highs.Max()&&close>ema?1:0):(close>fast&&previous<=oldFast&&close>ema?1:close<fast&&previous>=oldFast&&close<ema?-1:0);
    if(side!=0){sig=new(side,atr);Signals++;}
   }
   highs.Enqueue(hi);if(highs.Count>S.Look)highs.Dequeue();previous=close;bars++;
  }
  if(bucket!=Bucket){Bucket=bucket;minutes=0;contiguous=b.At==bucket;hi=b.High;lo=b.Low;}
  else if(b.At!=last.AddMinutes(1))contiguous=false;
  return sig;
 }
 public void Finish(Bar b){hi=Math.Max(hi,b.High);lo=Math.Min(lo,b.Low);close=b.Close;minutes++;last=b.At;}
}
sealed class Engine {
 readonly List<Lane> lanes;readonly double cost;readonly DateTime start,end;readonly List<Trade> ledger=new();
 readonly SortedDictionary<string,int> monthly=new();
 double cash=100,peak=100,closedPeak=100,dd,closedDD,minimumEquity=100,maxMargin,maxRisk;
 long stopouts,marks;bool insolvent;
 public Engine(List<Lane> l,double c,DateTime a,DateTime b){lanes=l;cost=c;start=a;end=b;}
 double Funding(Lane l,DateTime t)=>l.P is {} p?Math.Max(0,(t-p.At).TotalDays)*p.Entry*p.Qty*l.S.Fund*cost:0;
 double Equity(DateTime t)=>cash+lanes.Sum(l=>l.P is {} p?(l.Mark-p.Entry)*p.Side*p.Qty-l.Mark*p.Qty*l.S.Fee*cost-Funding(l,t):0);
 double Margin()=>lanes.Sum(l=>l.P is {} p?l.Mark*p.Qty/200:0);
 double PlannedRisk()=>lanes.Sum(l=>l.P is {} p?Math.Abs(p.Entry-p.Stop)*p.Qty+2*l.S.Fee*cost*p.Entry*p.Qty:0);
 void Mark(DateTime t,bool liquidate=true){
  double e=Equity(t),m=Margin();marks++;peak=Math.Max(peak,e);dd=Math.Max(dd,1-e/peak);minimumEquity=Math.Min(minimumEquity,e);
  if(e>0){maxMargin=Math.Max(maxMargin,m/e);maxRisk=Math.Max(maxRisk,PlannedRisk()/e);}
  if(liquidate&&m>0&&e<=0.5*m){stopouts++;foreach(var l in lanes.Where(l=>l.P!=null))Close(l,t,l.Mark,"model_stopout");Mark(t,false);}
  if(cash<=0&&lanes.All(l=>l.P==null))insolvent=true;
 }
 void Close(Lane l,DateTime t,double price,string why){
  var p=l.P!;double net=(price-p.Entry)*p.Side*p.Qty-p.EntryFee-price*p.Qty*l.S.Fee*cost-Funding(l,t);
  cash+=net+p.EntryFee;l.P=null;
  ledger.Add(new(l.S.Symbol,p.At,t,p.Side,p.Qty,p.Entry,price,net,why));
  string month=t.ToString("yyyy-MM",CultureInfo.InvariantCulture);monthly[month]=monthly.GetValueOrDefault(month)+1;
  closedPeak=Math.Max(closedPeak,cash);closedDD=Math.Max(closedDD,1-cash/closedPeak);
 }
 void Enter(Lane l,Bar b,Signal sig){
  if(l.P!=null||insolvent||l.S.Risk<=0)return;
  double e=Equity(b.At),risk=sig.Atr*l.S.Sl;
  if(e<=0||risk<=0||1-e/peak>=.3944){l.Rejections++;return;}
  double perUnit=risk+2*l.S.Fee*cost*b.Open;
  double q=Math.Min(l.S.Cap,Math.Min(e*l.S.Risk/perUnit,Math.Min(Math.Max(0,.05*e-PlannedRisk())/perUnit,Math.Min(.10*e*200/b.Open,Math.Max(0,.50*e-Margin())*200/b.Open))));
  q=Math.Floor(q/l.S.Step)*l.S.Step;
  if(q<l.S.Step){l.Rejections++;return;}
  double fee=q*b.Open*l.S.Fee*cost;
  cash-=fee;l.P=new(sig.Side,b.Open,b.Open-sig.Side*risk,b.Open+sig.Side*sig.Atr*l.S.Tp,q,b.At,b.At.AddMinutes(l.S.Minutes*l.S.Hold),fee);
 }
 public object Run(){
  DateTime final=start;
  while(lanes.Any(l=>l.Next!=null)){
   DateTime t=lanes.Where(l=>l.Next!=null).Min(l=>l.Next!.At);
   if(t>=end)break;
   var current=lanes.Where(l=>l.Next?.At==t).ToList();
   var entries=current.Select(l=>(L:l,B:l.Next!,Sig:l.AtOpen(l.Next!))).ToList();
   if(t>=start){
    final=t;
    foreach(var x in entries)x.L.Mark=x.B.Open;
    foreach(var x in entries)if(x.L.P is {} p){
     var b=x.B;
     if((p.Side==1&&b.Open<=p.Stop)||(p.Side==-1&&b.Open>=p.Stop))Close(x.L,t,b.Open,"gap_stop");
     else if((p.Side==1&&b.Open>=p.Target)||(p.Side==-1&&b.Open<=p.Target))Close(x.L,t,p.Target,"gap_target");
     else if(t>=p.Expiry)Close(x.L,t,b.Open,"timeout");
    }
    Mark(t);
    foreach(var x in entries)if(x.Sig!=null){Enter(x.L,x.B,x.Sig);Mark(t);}
    // Simultaneous adverse-first OHLC stress: cross-asset extreme alignment is modeled.
    foreach(var x in entries)if(x.L.P is {} p)x.L.Mark=p.Side==1?Math.Max(x.B.Low,p.Stop):Math.Min(x.B.High,p.Stop);
    Mark(t);
    foreach(var x in entries)if(x.L.P is {} p&&((p.Side==1&&x.B.Low<=p.Stop)||(p.Side==-1&&x.B.High>=p.Stop)))Close(x.L,t,p.Stop,"stop");
    Mark(t);
    foreach(var x in entries)if(x.L.P is {} p)x.L.Mark=p.Side==1?Math.Min(x.B.High,p.Target):Math.Max(x.B.Low,p.Target);
    Mark(t);
    foreach(var x in entries)if(x.L.P is {} p&&((p.Side==1&&x.B.High>=p.Target)||(p.Side==-1&&x.B.Low<=p.Target)))Close(x.L,t,p.Target,"target");
    foreach(var x in entries)x.L.Mark=x.B.Close;
    Mark(t);
   }
   foreach(var x in entries){x.L.Finish(x.B);x.L.Advance();}
  }
  foreach(var l in lanes.Where(l=>l.P!=null))Close(l,final,l.Mark,"end_of_data");
  Mark(final);
  double residual=cash-100-ledger.Sum(x=>x.Net);
  if(Math.Abs(residual)>Math.Max(.00001,Math.Abs(cash)*1e-10))throw new Exception("cash ledger mismatch");
  int months=(end.Year-start.Year)*12+end.Month-start.Month+(end.Day>1?1:0);
  return new {status="PRICE_DRIVEN_CSHARP_ADDON_ONLY_NOT_ORIGINAL_R10",initial=100,leverage=200,cost,start,end,final,balance=cash,floatingDdModelPct=dd*100,closedDdPct=closedDD*100,minimumEquity,maxMarginPct=maxMargin*100,maxPlannedRiskPct=maxRisk*100,stopouts,marks,ledgerResidual=residual,trades=ledger.Count,monthlyMean=ledger.Count/(double)Math.Max(1,months),monthly,coverage=lanes.Select(l=>new{l.S.Symbol,l.First,l.Last,l.InputRows,l.MissingMinutes,l.Signals,l.Rejections}),ledger,limitations="M1 OHLC adverse-first synthetic path, assumed costs and capacity, modeled 50% margin stopout. Not broker ticks; stale marks across missing intervals. No incumbent R10 core or BTC269 integrated."};
 }
}
static class Program{
 static readonly CultureInfo C=CultureInfo.InvariantCulture;
 static readonly Spec[] Specs={new("XAUUSD",60,10,50,true,1,6,36,.00012,.00005,1,100000,.01),new("EURUSD",240,10,300,false,2,4,72,.000055,.00002,1000,10000000,.005),new("BTCUSD",240,10,300,true,1.25,8,72,.0004,.0003,.01,3200,.03)};
 static DateTime Dt(string x)=>DateTime.Parse(x,C,DateTimeStyles.AssumeUniversal|DateTimeStyles.AdjustToUniversal);
 static IEnumerable<Bar> Read(string file){
  using var r=new StreamReader(file);
  var header=r.ReadLine()?.Trim().Split(',');if(header==null||header.Length<5||string.Join(",",header.Take(5))!="timestamp,open,high,low,close")throw new Exception("invalid CSV header "+file);
  string? s;while((s=r.ReadLine())!=null){
   string[] a=s.Split(',');if(a.Length!=header.Length)throw new Exception("bad row "+file);
   var b=new Bar(Dt(a[0]),double.Parse(a[1],C),double.Parse(a[2],C),double.Parse(a[3],C),double.Parse(a[4],C));
   if(b.At.Ticks%TimeSpan.TicksPerMinute!=0||new[]{b.Open,b.High,b.Low,b.Close}.Any(x=>!double.IsFinite(x)||x<=0)||b.High<Math.Max(b.Open,b.Close)||b.Low>Math.Min(b.Open,b.Close)||b.High<b.Low)throw new Exception("invalid OHLC "+file);
   yield return b;
  }
 }
 static IEnumerable<Bar> Fixture(DateTime a){for(int i=0;i<240*320;i++){double p=100+i*.001;yield return new(a.AddMinutes(i),p,p+.002,p-.001,p+.001);}}
 static int Main(string[] args){
  if(args.Length==1&&args[0]=="--selftest"){
   var a=Dt("2019-01-01");var e=new Engine(new(){new Lane(Specs[2],Fixture(a))},1,a,a.AddDays(54));var result=e.Run();using var d=JsonDocument.Parse(JsonSerializer.Serialize(result));if(d.RootElement.GetProperty("trades").GetInt32()<1)throw new Exception("fixture did not exercise orders");Console.WriteLine("SELFTEST_PASS");return 0;
  }
  if(args.Length!=6){Console.Error.WriteLine("Usage: R10ModuleReplay <restored CSV directory> <start UTC> <end exclusive UTC> <cost multiplier> <output JSON> <recon|v2>");return 2;}
  DateTime start=Dt(args[1]),end=Dt(args[2]);double cost=double.Parse(args[3],C);
  if(end<=start||!double.IsFinite(cost)||cost<=0)throw new Exception("invalid run parameters");
  var names=new Dictionary<string,string>{{"XAUUSD","xau_2012_2026.csv"},{"EURUSD","eur_2012_2026.csv"},{"BTCUSD","BTCUSD_M1.csv"}};
  var risks=args[5] switch {"recon"=>new[]{.01,0d,.03},"v2"=>new[]{.02,.005,.02},_=>throw new Exception("unknown profile")};
  var lanes=Specs.Select((s,i)=>new Lane(s with {Risk=risks[i]},Read(Path.Combine(args[0],names[s.Symbol])))).ToList();
  var report=new Engine(lanes,cost,start,end).Run();File.WriteAllText(args[4],JsonSerializer.Serialize(new {profile=args[5],result=report},new JsonSerializerOptions{WriteIndented=true}));return 0;
 }
}
