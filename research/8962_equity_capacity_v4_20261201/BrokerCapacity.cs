using System;
namespace Rizan.Research.V3;
// Pure pre-trade admission. No API calls; caller must supply a verified, fresh broker snapshot.
// An absent numerical limit is distinct from an unknown account contract.
public sealed record BrokerContract(bool Verified,double MinUnits,double MaxUnits,double StepUnits,
    double? MaxAggregateUnits,int? MaxPositions,int? MaxActivities24h);
public sealed record BrokerSnapshot(DateTime AtUtc,double Equity,double Balance,double Margin,double FreeMargin,
    double ReservedMargin,double ReservedRisk,double OpenRisk,double GrossUnits,int OpenPositions,int PendingPositions,
    int Activities24h,int ReservedActivities);
public sealed record CapacityDecision(bool Allowed,double Units,string Reason);
public static class BrokerCapacity {
    public static CapacityDecision Admit(DateTime now,BrokerContract c,BrokerSnapshot s,
        double requestedUnits,double riskPerUnit,double costPerUnit,
        double riskBudgetFraction,double marginLimitFraction,int newActivities,int exitReserve,
        Func<double,double> estimateMargin,TimeSpan maxAge) {
        CapacityDecision No(string why)=>new(false,0,why);
        bool Valid(double x)=>double.IsFinite(x)&&x>=0;
        if(!c.Verified)return No("BROKER_CONTRACT_UNKNOWN");
        if(now.Kind!=DateTimeKind.Utc||s.AtUtc.Kind!=DateTimeKind.Utc||s.AtUtc>now||now-s.AtUtc>maxAge||maxAge<=TimeSpan.Zero)return No("STALE_SNAPSHOT");
        if(!Valid(c.MinUnits)||!Valid(c.MaxUnits)||!Valid(c.StepUnits)||c.MinUnits<=0||c.StepUnits<=0||c.MaxUnits<c.MinUnits||
            (c.MaxAggregateUnits.HasValue&&(!Valid(c.MaxAggregateUnits.Value)||c.MaxAggregateUnits.Value<c.MinUnits))||
            (c.MaxPositions.HasValue&&c.MaxPositions.Value<1)||(c.MaxActivities24h.HasValue&&c.MaxActivities24h.Value<1))return No("INVALID_CONTRACT");
        if(!Valid(s.Equity)||!Valid(s.Balance)||!Valid(s.Margin)||!Valid(s.FreeMargin)||!Valid(s.ReservedMargin)||
           !Valid(s.ReservedRisk)||!Valid(s.OpenRisk)||!Valid(s.GrossUnits)||s.Equity<=0||s.Balance<=0||
           s.OpenPositions<0||s.PendingPositions<0||s.Activities24h<0||s.ReservedActivities<0||
           !Valid(requestedUnits)||!Valid(riskPerUnit)||riskPerUnit<=0||!Valid(costPerUnit)||
           !Valid(riskBudgetFraction)||riskBudgetFraction<=0||riskBudgetFraction>1||
           !Valid(marginLimitFraction)||marginLimitFraction<=0||marginLimitFraction>.5||
           newActivities<1||exitReserve<0)return No("INVALID_INPUT");
        if(c.MaxPositions.HasValue&&(long)s.OpenPositions+s.PendingPositions>=c.MaxPositions.Value)return No("BROKER_POSITION_CAP");
        if(c.MaxActivities24h.HasValue&&(long)s.Activities24h+s.ReservedActivities+newActivities+exitReserve>c.MaxActivities24h.Value)return No("BROKER_ACTIVITY_RESERVE");
        // Balance is not increased by unrealised profit. Equity and costs can only lower the sizing reference.
        double reference=Math.Min(s.Balance,s.Equity);
        double riskAvailable=reference*riskBudgetFraction-s.OpenRisk-s.ReservedRisk;
        double marginAvailable=Math.Min(s.FreeMargin-s.ReservedMargin,s.Equity*marginLimitFraction-s.Margin-s.ReservedMargin);
        if(riskAvailable<=0||marginAvailable<=0)return No("NO_RISK_OR_MARGIN");
        double upper=Math.Min(requestedUnits,Math.Min(c.MaxUnits,riskAvailable/riskPerUnit));
        if(c.MaxAggregateUnits.HasValue)upper=Math.Min(upper,c.MaxAggregateUnits.Value-s.GrossUnits);
        double upperSteps=Math.Floor(upper/c.StepUnits);
        double lowerSteps=Math.Ceiling(c.MinUnits/c.StepUnits);
        if(!double.IsFinite(upperSteps)||upperSteps<lowerSteps||upperSteps>1e12)return No("BELOW_MIN_VOLUME");
        // Monotonic estimate assumed only for the proposed same-side incremental order;
        // re-check after fill and after all broker metadata changes.
        long lo=0,hi=(long)upperSteps;
        bool Fits(long q){
            double u=q*c.StepUnits,cost=u*costPerUnit,m=estimateMargin(u);
            double post=Math.Min(s.Balance,s.Equity-cost);
            return Valid(m)&&post>0&&
                s.OpenRisk+s.ReservedRisk+u*riskPerUnit<=post*riskBudgetFraction&&
                s.Margin+s.ReservedMargin+m<=(s.Equity-cost)*marginLimitFraction&&
                m+cost<=s.FreeMargin-s.ReservedMargin;
        }
        while(lo<hi){long m=lo+(hi-lo+1)/2;if(Fits(m))lo=m;else hi=m-1;}
        if(lo<lowerSteps||!Fits(lo))return No("BELOW_MIN_AFFORDABLE");
        return new(true,lo*c.StepUnits,"ADMITTED");
    }
    public static void SelfTest(){
        var now=new DateTime(2026,12,1,0,0,0,DateTimeKind.Utc);
        var c=new BrokerContract(true,1,100000,1,null,null,null);
        var s=new BrokerSnapshot(now,1000,1000,100,900,50,0,0,0,2069,0,0,0);
        CapacityDecision Run(BrokerContract cc,BrokerSnapshot ss,double requested=100000,Func<double,double>? margin=null)=>Admit(now,cc,ss,requested,.1,.01,.2,.5,1,20,margin??(u=>u*.2),TimeSpan.FromSeconds(5));
        void Check(bool x,string name){if(!x)throw new Exception("BROKER_CAPACITY_TEST "+name);}
        var a=Run(c,s);Check(a.Allowed&&a.Units>0&&a.Units<2000,"no ten-position cap and risk");
        Check(!Run(c with{Verified=false},s).Allowed,"unknown contract");
        Check(!Run(c with{MaxPositions=2069},s).Allowed,"explicit cap");
        Check(!Run(c with{MaxActivities24h=5000},s with{Activities24h=4980}).Allowed,"activity reserve");
        Check(!Run(c,s with{AtUtc=now.AddSeconds(-6)}).Allowed,"stale");
        Check(!Run(c,s with{FreeMargin=50}).Allowed,"reserved free margin");
        Check(Run(c with{MaxAggregateUnits=100},s with{GrossUnits=90}).Units==10,"aggregate cap");
        Check(Run(c with{MaxUnits=100},s).Units==100,"symbol max");
        Check(!Run(c,s,1000,u=>double.NaN).Allowed,"invalid margin");
        Check(Run(c,s with{Equity=2000,Balance=2000,FreeMargin=1900}).Units>a.Units,"equity compounding");
        Check(Run(c,s,100000,u=>u<=100?u*.2:20+(u-100)*2).Units<a.Units,"tiered margin");
        Console.WriteLine("PASS V4 broker capacity: uncapped research, explicit account caps, free margin, costs, aggregate exposure, stale data, activity reserve, compounding and tiered margin");
    }
}
