using System;
using System.Collections.Generic;
using System.Linq;

namespace Rizan.V5;
// Research-only: risk budget based on actual, already observed basket settlement.
// Not a forecast, not a Kelly optimum, and not an independent out-of-sample result.
public sealed class CP51Allocator
{
    private sealed record Observation(DateTime Available, double LogContribution);
    private readonly Dictionary<string,List<Observation>> history = new();
    private long calls, accelerated, rejected;
    private static bool Known(string symbol) => symbol is "EURUSD" or "XAUUSD" or "BTCUSD";
    public void Observe(DateTime available, string symbol, double pnl, double balanceAfter)
    {
        double before = balanceAfter-pnl;
        if(!Known(symbol)||!double.IsFinite(pnl)||!double.IsFinite(balanceAfter)||!double.IsFinite(before)||before<=0||balanceAfter<=0){rejected++;return;}
        double r=Math.Log(balanceAfter/before);
        if(!double.IsFinite(r)){rejected++;return;}
        if(!history.TryGetValue(symbol,out var h))history[symbol]=h=new();
        if(h.Count>0&&available<h[^1].Available)throw new InvalidOperationException("CP51_NONMONOTONIC_EVIDENCE");
        h.Add(new(available,Math.Clamp(r,-.25,.25)));
    }
    public double Cap(string symbol, DateTime at, double equity, double peak, double authorityDd)
    {
        calls++;
        if(!Known(symbol)||!double.IsFinite(equity)||equity<=0||!double.IsFinite(peak)||peak<=0||!double.IsFinite(authorityDd)||authorityDd<0||authorityDd>1)return 0;
        if(equity<1000||!history.TryGetValue(symbol,out var h))return .04;
        var v=h.Where(x=>x.Available<at).TakeLast(32).Select(x=>x.LogContribution).ToArray();
        if(v.Length<24)return .04;
        double mean=v.Average(),se=Math.Sqrt(v.Sum(x=>(x-mean)*(x-mean))/(v.Length-1)/v.Length),recent=v.TakeLast(8).Average();
        if(mean-se<=0||recent<=0)return .04;
        double dd=Math.Max(authorityDd,Math.Max(0,1-equity/peak));
        double target=recent>=mean-1e-12?.08:.06;
        double cap=.04+(target-.04)*Math.Clamp(1-dd/.20,0,1);
        if(cap>.040000000001)accelerated++;
        return cap;
    }
    public object Audit()=>new {Calls=calls,Accelerated=accelerated,Rejected=rejected,Settlements=history.ToDictionary(x=>x.Key,x=>x.Value.Count)};
    public static void SelfTest()
    {
        static void C(bool ok,string name){if(!ok)throw new Exception("CP51_"+name);}
        var t=new DateTime(2020,1,1,0,0,0,DateTimeKind.Utc);
        var x=new CP51Allocator();
        C(x.Cap("XAUUSD",t,2000,2000,0)==.04,"COLD");
        for(int i=32;i>=1;i--)x.Observe(t.AddDays(-i),"XAUUSD",1,101);
        double a=x.Cap("XAUUSD",t,2000,2000,0);
        C(Math.Abs(a-.08)<1e-12,"POSITIVE");
        C(x.Cap("XAUUSD",t,999,999,0)==.04,"LOW_CAPITAL");
        C(x.Cap("EURUSD",t,2000,2000,0)==.04,"SYMBOL_INDEPENDENCE");
        x.Observe(t,"XAUUSD",-90,10);
        x.Observe(t.AddDays(1),"XAUUSD",-90,10);
        C(x.Cap("XAUUSD",t,2000,2000,0)==a,"STRICT_MATURITY");
        for(int i=0;i<=1000;i++){
            double d=i/1000d,e=2000*(1-d);
            if(e<1000)break;
            double cap=x.Cap("XAUUSD",t,e,2000,d);
            C(cap>=.04&&cap<=.08+1e-12,"BOUNDS");
            if(d>=.20)C(Math.Abs(cap-.04)<1e-12,"DD_FLOOR");
        }
        for(int i=2;i<34;i++)x.Observe(t.AddDays(i),"XAUUSD",-1,99);
        C(x.Cap("XAUUSD",t.AddDays(35),2000,2000,0)==.04,"NEGATIVE_EDGE");
        C(x.Cap("XAUUSD",t,double.NaN,2000,0)==0,"INVALID");
        Console.WriteLine("PASS CP51 settled-evidence allocator strict maturity, independence, cold-start, bounds, negative-edge");
    }
}
