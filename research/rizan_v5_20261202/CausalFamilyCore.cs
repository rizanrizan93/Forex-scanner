using System;
using System.Linq;
using System.Collections.Generic;
namespace Rizan.V5;

public enum MarketRegime { Unknown,Bull,Bear,Range,Recovery }
public sealed record CompletedDay(DateTime Day,double Open,double High,double Low,double Close,int Bars);
public sealed record RegimePoint(DateTime Available,MarketRegime Regime,bool Stress,double Trend,double RelativeAtr,int Observations);
public static class CausalRegime {
 public static List<RegimePoint> Build(IEnumerable<CompletedDay> input) {
  var result=new List<RegimePoint>();var vol=new List<double>();
  DateTime prior=DateTime.MinValue;double fast=0,slow=0,atr=0,pc=0,prevFast=0;int n=0,recovery=0;
  MarketRegime last=MarketRegime.Unknown;
  foreach(var d in input){
   if(d.Day!=d.Day.Date||d.Day<=prior)throw new ArgumentException("DAY_ORDER");
   prior=d.Day;
   if(d.Bars<600||d.Bars>1440||!new[]{d.Open,d.High,d.Low,d.Close}.All(x=>double.IsFinite(x)&&x>0)||d.Low>Math.Min(d.Open,d.Close)||d.High<Math.Max(d.Open,d.Close))continue;
   double tr=n==0?d.High-d.Low:Math.Max(d.High-d.Low,Math.Max(Math.Abs(d.High-pc),Math.Abs(d.Low-pc)));
   prevFast=fast;fast=n==0?d.Close:fast+(d.Close-fast)*2/21;slow=n==0?d.Close:slow+(d.Close-slow)*2/81;
   atr=n==0?tr:atr+(tr-atr)/14;pc=d.Close;n++;
   if(atr<=0)continue;
   double t=(fast-slow)/atr,v=atr/d.Close;
   var past=vol.TakeLast(120).OrderBy(x=>x).ToArray();
   bool stress=past.Length>=60&&v>past[(int)Math.Floor(.85*(past.Length-1))];
   var regime=MarketRegime.Unknown;
   if(n>=80){
    if(t<-.5&&d.Close<fast){regime=MarketRegime.Bear;recovery=0;}
    else if((last==MarketRegime.Bear||last==MarketRegime.Recovery)&&d.Close>=fast&&fast>=prevFast&&t<=.5&&recovery<20){regime=MarketRegime.Recovery;recovery++;}
    else {regime=t>.5?MarketRegime.Bull:t<-.5?MarketRegime.Bear:MarketRegime.Range;recovery=0;}
   }
   result.Add(new(d.Day.AddDays(1),regime,stress,t,v,n));vol.Add(v);last=regime;
  }
  return result;
 }
 public static RegimePoint? At(IReadOnlyList<RegimePoint> p,DateTime now){
  int l=0,r=p.Count;while(l<r){int m=l+(r-l)/2;if(p[m].Available<=now)l=m+1;else r=m;}
  return l==0||now-p[l-1].Available>TimeSpan.FromDays(4)?null:p[l-1];
 }
}
public sealed record FamilyDefinition(string Id,string Symbol,string Role,MarketRegime[] Regimes,int Side);
public static class CausalFamilyRegistry {
 public static readonly FamilyDefinition[] Definitions={
  new("XAU_H2_COMPRESS32","XAUUSD","bull/range compression",new[]{MarketRegime.Bull,MarketRegime.Range,MarketRegime.Recovery},1),
  new("XAU_H4_SWEEP16_D1","XAUUSD","bull sweep",new[]{MarketRegime.Bull,MarketRegime.Recovery},1),
  new("XAU_H4_TREND24_D1","XAUUSD","bull continuation",new[]{MarketRegime.Bull,MarketRegime.Recovery},1),
  new("BTC_H4_BULL_COMPRESS32","BTCUSD","bull compression",new[]{MarketRegime.Bull,MarketRegime.Range,MarketRegime.Recovery},1),
  new("V5_XAU_H4_BEAR24","XAUUSD","bear continuation",new[]{MarketRegime.Bear},-1),
  new("V5_XAU_H2_RANGE_SWEEP","XAUUSD","range sweep",new[]{MarketRegime.Range},0),
  new("V5_XAU_H4_RECOVERY","XAUUSD","recovery breakout",new[]{MarketRegime.Recovery},1),
  new("V5_EUR_H1_BULL20","EURUSD","trend breakout",new[]{MarketRegime.Bull,MarketRegime.Recovery},1),
  new("V5_EUR_H1_BEAR20","EURUSD","bear breakdown",new[]{MarketRegime.Bear},-1),
  new("V5_EUR_H1_RANGE_SWEEP","EURUSD","range sweep",new[]{MarketRegime.Range},0)
 };
 public static FamilyDefinition? Get(string symbol,string id)=>Definitions.SingleOrDefault(x=>x.Symbol==symbol&&x.Id==id);
}
public sealed record FamilyEvidence(string Id,MarketRegime Regime,int Side,DateTime Entry,DateTime Closed,double NormalR,double StressR);
public sealed record FamilyScore(int Samples,int SameRegimeSamples,DateTime LastClosed,double Score,bool Eligible,string Reason);
public static class CausalFamilySelector {
 // Prior evidence is closed strictly BEFORE the decision. Weighted effective
 // sample size and conservative paired-cost lower confidence bound.
 public static FamilyScore Score(FamilyDefinition? family,RegimePoint? market,int side,DateTime now,IEnumerable<FamilyEvidence> source){
  FamilyScore No(string s)=>new(0,0,DateTime.MinValue,0,false,s);
  if(family==null||market==null||market.Available>now||now-market.Available>TimeSpan.FromDays(4))return No("UNKNOWN_OR_STALE");
  if(side is not (1 or -1)||(family.Side!=0&&family.Side!=side)||!family.Regimes.Contains(market.Regime))return No("REGIME_MISMATCH");
  if(market.Stress)return No("VOLATILITY_STRESS");
  var h=source.Where(x=>x.Id==family.Id&&x.Side==side&&x.Entry<x.Closed&&x.Closed<now&&x.Closed>=now.AddDays(-730)&&double.IsFinite(x.NormalR)&&double.IsFinite(x.StressR))
    .OrderBy(x=>x.Closed).ThenBy(x=>x.Entry).TakeLast(64).ToArray();
  int n=h.Length,same=h.Count(x=>x.Regime==market.Regime);
  if(n<8||same<3)return new(n,same,n==0?DateTime.MinValue:h[^1].Closed,0,false,"INSUFFICIENT_EVIDENCE");
  double sw=0,sw2=0,sum=0,sq=0;
  foreach(var x in h){double w=x.Regime==market.Regime?2:1;double z=Math.Clamp(Math.Min(x.NormalR,x.StressR),-5,10);sw+=w;sw2+=w*w;sum+=w*z;sq+=w*z*z;}
  double mean=sum/sw,neff=sw*sw/sw2,sd=Math.Sqrt(Math.Max(0,sq/sw-mean*mean));
  double score=mean*sw/(sw+4)-.75*sd/Math.Sqrt(neff);
  bool ok=score>.025;
  return new(n,same,h[^1].Closed,score,ok,ok?"POSITIVE_PAIRED_EDGE":"EDGE_BELOW_THRESHOLD");
 }
}
