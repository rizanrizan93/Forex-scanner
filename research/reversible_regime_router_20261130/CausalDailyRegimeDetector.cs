using System;
using System.Collections.Generic;
using System.Linq;

namespace Rizan.Research;

public sealed record DetectorConfig(int Fast=60,int Slow=200,int SlopeBars=30,int Atr=14,
    int VolatilityWindow=252,double ShockMedianMultiplier=1.5,double ShockPercentile=.9,
    double TrendSeparation=.002);
public sealed record DailyBar(DateTime ClosedUtc,DateTime AvailableUtc,double Open,double High,double Low,double Close);
public sealed record Detection(MarketObservation Market,double FastEma,double SlowEma,double RelativeAtr,
    double PriorRelativeAtrMedian,double PriorRelativeAtrQuantile,int Observations);

// Streaming causal D1 classifier. No calendar-year rules. Never accepts unfinished/unpublished bars.
public sealed class CausalDailyRegimeDetector {
 readonly DetectorConfig cfg;
 readonly List<double> slowHistory=new();
 readonly List<double> relativeAtr=new();
 DateTime lastClosed=DateTime.MinValue,lastAvailable=DateTime.MinValue;
 double fast,slow,atr,previousClose;
 int count;
 public CausalDailyRegimeDetector(DetectorConfig cfg){
  this.cfg=cfg;
  if(cfg.Fast<2||cfg.Slow<=cfg.Fast||cfg.SlopeBars<1||cfg.Atr<2||cfg.VolatilityWindow<30||
     !double.IsFinite(cfg.ShockMedianMultiplier)||cfg.ShockMedianMultiplier<=1||
     !double.IsFinite(cfg.ShockPercentile)||cfg.ShockPercentile<=.5||cfg.ShockPercentile>=1||
     !double.IsFinite(cfg.TrendSeparation)||cfg.TrendSeparation<0)
    throw new ArgumentException("INVALID_DETECTOR_CONFIG");
 }
 public Detection Observe(DateTime now,DailyBar b){
  if(now.Kind!=DateTimeKind.Utc||b.ClosedUtc.Kind!=DateTimeKind.Utc||b.AvailableUtc.Kind!=DateTimeKind.Utc||
     b.ClosedUtc>=now||b.ClosedUtc>b.AvailableUtc||b.AvailableUtc>=now||b.ClosedUtc<=lastClosed||
     b.AvailableUtc<lastAvailable||!new[]{b.Open,b.High,b.Low,b.Close}.All(x=>double.IsFinite(x)&&x>0)||
     b.High<Math.Max(b.Open,b.Close)||b.Low>Math.Min(b.Open,b.Close)||b.High<b.Low)
    throw new ArgumentException("INVALID_OR_FUTURE_DAILY_BAR");
  double tr=count==0?b.High-b.Low:Math.Max(b.High-b.Low,Math.Max(Math.Abs(b.High-previousClose),Math.Abs(b.Low-previousClose)));
  fast=count==0?b.Close:fast+2d/(cfg.Fast+1)*(b.Close-fast);
  slow=count==0?b.Close:slow+2d/(cfg.Slow+1)*(b.Close-slow);
  atr=count==0?tr:atr+(tr-atr)/cfg.Atr;
  previousClose=b.Close;count++;
  double rel=atr/b.Close;
  double[] prior=relativeAtr.OrderBy(x=>x).ToArray();
  double q(double p)=>prior.Length==0?0:prior[(int)Math.Floor(p*(prior.Length-1))];
  double median=q(.5),quantile=q(cfg.ShockPercentile);
  MarketRegime regime=MarketRegime.Unknown;
  if(count>=cfg.Slow+cfg.SlopeBars&&prior.Length>=Math.Min(cfg.VolatilityWindow,cfg.Slow)){
   bool shock=median>0&&rel>=median*cfg.ShockMedianMultiplier&&rel>=quantile;
   double slope=slow-slowHistory[slowHistory.Count-cfg.SlopeBars];
   bool bull=fast>=slow*(1+cfg.TrendSeparation)&&b.Close>slow&&slope>0;
   bool bear=fast<=slow*(1-cfg.TrendSeparation)&&b.Close<slow&&slope<0;
   regime=shock?MarketRegime.VolatilityShock:bull?MarketRegime.Bull:bear?MarketRegime.Bear:MarketRegime.Range;
  }
  slowHistory.Add(slow);if(slowHistory.Count>cfg.SlopeBars)slowHistory.RemoveAt(0);
  relativeAtr.Add(rel);if(relativeAtr.Count>cfg.VolatilityWindow)relativeAtr.RemoveAt(0);
  lastClosed=b.ClosedUtc;lastAvailable=b.AvailableUtc;
  return new(new(b.ClosedUtc,b.AvailableUtc,regime),fast,slow,rel,median,quantile,count);
 }
}
