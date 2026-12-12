using System;
using System.Collections.Generic;
using System.Linq;

namespace Rizan.Cp181B;

// Research proposal kernel only. No order submission or sizing mutations.
public enum Pair { XAUUSD, EURUSD, BTCUSD }
public enum Side { BUY, SELL }
public enum Regime { Bullish, Bearish, Sideways }
public readonly record struct Slot(Pair Pair, Side Side, Regime Regime);
public sealed record Contract(string Id, string Hash, Pair Pair, Side Side, int Priority);
public sealed record Evidence(string Id, string ContractId, string ContractHash, Slot Slot,
    DateTimeOffset Entered, DateTimeOffset Closed, DateTimeOffset KnownAt, double Normal, double Stress);
public sealed record Intent(string Id, Contract Contract, Slot Slot, DateTimeOffset KnownAt,
    double Quantity, double Margin, double StressLoss);
public sealed record Selection(Intent Intent, double? Score, int Samples);
public static class Selector
{
    public static Slot[] Slots() => (from p in Enum.GetValues<Pair>() from s in Enum.GetValues<Side>()
        from r in Enum.GetValues<Regime>() select new Slot(p,s,r)).ToArray();

    // Only an authenticated native intent is eligible. Regime is observed at entry, never at exit.
    // Missing paired evidence preserves pinned priority, and cannot force a trade.
    public static Selection[] Rank(DateTimeOffset at, IReadOnlyDictionary<string,Contract> pins,
        IEnumerable<Intent> intents, IEnumerable<Evidence> evidence, int minSamples=16)
    {
        if (minSamples<16) throw new ArgumentOutOfRangeException(nameof(minSamples));
        var candidates=intents.ToArray();
        if(candidates.Select(i=>i.Id).Distinct(StringComparer.Ordinal).Count()!=candidates.Length)
            throw new InvalidOperationException("DUPLICATE_INTENT");
        var rows=evidence.ToArray();
        var output=new List<Selection>();
        foreach(var i in candidates)
        {
            if(!pins.TryGetValue(i.Contract.Id,out var pin)||pin!=i.Contract ||
               pin.Pair!=i.Slot.Pair||pin.Side!=i.Slot.Side||!Slots().Contains(i.Slot)||
               i.KnownAt>at||!FinitePositive(i.Quantity)||!FinitePositive(i.Margin)||
               !double.IsFinite(i.StressLoss)||i.StressLoss<0) continue;
            var eligible=rows.Where(e=>e.ContractId==pin.Id&&e.ContractHash==pin.Hash&&e.Slot==i.Slot&&
                e.Entered<=e.Closed&&e.Closed<=e.KnownAt&&e.KnownAt<at&&e.KnownAt>=at.AddDays(-365)&&
                double.IsFinite(e.Normal)&&e.Normal> -1&&double.IsFinite(e.Stress)&&e.Stress> -1).ToArray();
            var groups=eligible.GroupBy(e=>e.Id,StringComparer.Ordinal).ToArray();
            bool conflict=groups.Any(g=>string.IsNullOrWhiteSpace(g.Key)||g.Distinct().Count()!=1);
            var unique=groups.Select(g=>g.First()).ToArray();
            double? score=!conflict&&unique.Length>=minSamples?
                Math.Min(Utility(unique.Select(e=>e.Normal)),Utility(unique.Select(e=>e.Stress))):null;
            output.Add(new Selection(i,score,unique.Length));
        }
        // Missing evidence in one donor must not erase evidence for another.
        // Unknown contracts retain original ordering; negative evidence ranks last.
        // Ranking is advisory only: no forced order, risk budget or position mutation.
        return output.OrderByDescending(v=>v.Score is double score ? (score>0?2:0):1)
            .ThenByDescending(v=>v.Score??0)
            .ThenBy(v=>v.Intent.Contract.Priority).ThenBy(v=>v.Intent.Id,StringComparer.Ordinal).ToArray();
    }
    static bool FinitePositive(double x)=>double.IsFinite(x)&&x>0;
    static double Utility(IEnumerable<double> source)
    {
        var v=source.Select(x=>Math.Log(1+x)).OrderBy(x=>x).ToArray();
        var es=v.Take((int)Math.Ceiling(.1*v.Length)).Average();
        return v.Average()+Math.Min(0,es);
    }
}

public static class Program
{
    static void Check(bool x,string name){if(!x)throw new Exception(name);Console.WriteLine("PASS "+name);}
    public static void Main()
    {
        var at=DateTimeOffset.Parse("2026-01-01T00:00:00Z");
        var a=new Contract("A","hashA",Pair.XAUUSD,Side.BUY,0);
        var b=new Contract("B","hashB",Pair.XAUUSD,Side.BUY,1);
        var pins=new Dictionary<string,Contract>{{a.Id,a},{b.Id,b}};
        var slot=new Slot(Pair.XAUUSD,Side.BUY,Regime.Bullish);
        var ia=new Intent("IA",a,slot,at,1,10,2);
        var ib=new Intent("IB",b,slot,at,2,20,4);
        Evidence E(Contract c,int n,double normal,double stress,Slot? sl=null,DateTimeOffset? t=null)
        {var end=t??at.AddDays(-n-1);return new(c.Id+n,c.Id,c.Hash,sl??slot,end.AddHours(-1),end,end,normal,stress);}
        var e=Enumerable.Range(0,20).SelectMany(n=>new[]{E(a,n,.03,-.02),E(b,n,.02,.015)}).ToArray();
        Selection[] Rank(IEnumerable<Evidence> r,params Intent[] i)=>Selector.Rank(at,pins,i,r);
        Check(Selector.Slots().Length==18&&Selector.Slots().Distinct().Count()==18,"18 unique pair-side-regime slots");
        Check(Rank(e,ia,ib)[0].Intent==ib,"paired cost robust ranking");
        Check(Rank(e,ia,ib)[0].Intent.Quantity==2,"native quantity unchanged");
        var future=e.Append(E(a,99,100,100,t:at.AddMinutes(1)));
        Check(Rank(future,ia,ib).SequenceEqual(Rank(e,ia,ib)),"future perturbation invariant");
        Check(Rank(e.Append(E(a,99,100,100,t:at)),ia,ib).SequenceEqual(Rank(e,ia,ib)),"same time exclusion");
        Check(Rank(e.Append(E(a,99,100,100,sl:slot with{Regime=Regime.Bearish})),ia,ib).SequenceEqual(Rank(e,ia,ib)),"regime isolation");
        Check(Rank(e.Append(e[0]),ia,ib).SequenceEqual(Rank(e,ia,ib)),"duplicate idempotence");
        Check(Rank(e.Append(e[0] with{Stress=1}),ia,ib)[0].Intent==ib,"conflict isolated to affected donor");
        Check(Rank(e.Where(x=>x.ContractId=="B"),ia,ib)[0].Intent==ib,"positive evidence survives sparse competitor");
        Check(Rank(e,ia with{KnownAt=at.AddSeconds(1)},ib).Length==1,"future intent rejected");
        Check(Rank(e,ia with{Contract=a with{Hash="changed"}},ib).Length==1,"contract mutation rejected");
        Check(Rank(e,ia with{Slot=slot with{Side=Side.SELL}},ib).Length==1,"side mutation rejected");
        Check(Rank(e,ia with{Margin=double.NaN},ib).Length==1,"nonfinite margin rejected");
        Check(Rank(e).Length==0,"no forced trades");
        Check(Rank(Array.Empty<Evidence>(),ia,ib)[0].Intent==ia,"all unknown retain original priority");
        Check(Rank(e.Where(x=>x.ContractId=="A"),ia,ib)[0].Intent==ib,"unknown ranks above mature negative");
        Check(Rank(e,ia,ib).SequenceEqual(Rank(e.Reverse(),ib,ia)),"order permutation invariant");
        var c=new Contract("C","hashC",Pair.BTCUSD,Side.SELL,2);
        var ic=new Intent("IC",c,new Slot(Pair.BTCUSD,Side.SELL,Regime.Bearish),at,1,10,2);
        pins.Add(c.Id,c);
        Check(Rank(e,ia,ib,ic)[0].Intent==ib,"unobserved pair-side-regime cannot erase known edge");
        Check(Rank(e,ia,ib,ic).Select(x=>x.Intent).ToHashSet().SetEquals(new[]{ia,ib,ic}),"all eligible native intents retained without mutating contracts");
        Console.WriteLine("CP181B_DONOR_RANKING_FIXTURES_PASS_NOT_NATIVE_INTEGRATION");
    }
}