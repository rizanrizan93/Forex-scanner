using System;
using System.Collections.Generic;
using System.Linq;
namespace Rizan.Research.V3;
// Causal D1_756 gate: one observation per completed UTC day with data.
// Calendar gaps are NOT filled. Output applies only to the next UTC calendar day.
public sealed record DailyGateBar(DateTime DayUtc,double High,double Close);
public sealed record HandoffDecision(DateTime AvailableUtc,bool Allowed,bool Hit,int CompletedDays,double Ema60,double Ema200);
public sealed class D1HandoffGate {
    readonly int look;
    readonly Queue<double> highs=new(), ema200Lag=new();
    readonly Queue<bool> hits=new();
    int count;double fast,slow;DateTime? last;
    public D1HandoffGate(int look=756){if(look!=504&&look!=756)throw new ArgumentException("unregistered lookback");this.look=look;}
    public HandoffDecision Observe(DailyGateBar b,DateTime observedUtc){
        if(b.DayUtc.Kind!=DateTimeKind.Utc||b.DayUtc.TimeOfDay!=TimeSpan.Zero||observedUtc.Kind!=DateTimeKind.Utc||
           observedUtc<b.DayUtc.AddDays(1)||(last.HasValue&&b.DayUtc<=last.Value)||
           !double.IsFinite(b.High)||!double.IsFinite(b.Close)||b.High<b.Close||b.Close<=0)throw new ArgumentException("invalid or unfinished D1");
        count++;
        const double af=2d/61d,aslow=2d/201d;
        if(count==1){fast=slow=b.Close;}else{fast=(1-af)*fast+af*b.Close;slow=(1-aslow)*slow+aslow*b.Close;}
        bool hit=highs.Count==look&&count>=230&&ema200Lag.Count==30&&b.Close>=.99*highs.Max()&&fast>slow&&slow>ema200Lag.Peek();
        hits.Enqueue(hit);if(hits.Count>30)hits.Dequeue();
        bool allowed=count>=200&&hits.Any(x=>x)&&b.Close>slow&&fast>slow;
        highs.Enqueue(b.High);if(highs.Count>look)highs.Dequeue();
        ema200Lag.Enqueue(slow);if(ema200Lag.Count>30)ema200Lag.Dequeue();
        last=b.DayUtc;
        return new(b.DayUtc.AddDays(1),allowed,hit,count,fast,slow);
    }
}
