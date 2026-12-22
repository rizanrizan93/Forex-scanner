internal static class RegimeOracleFixture
{
    internal static void Run()
    {
        var cursor=new ResearchShadowRouter.ClosedDayRegimeCursor();
        var rows=new List<Row>();
        var t=new DateTime(2023,1,1,0,0,0,DateTimeKind.Utc);
        var rng=new Random(112);var regimes=new HashSet<int>();int checks=0;
        for(int i=0;i<430;i++,t=t.AddDays(i%17==0?3:1))
        {
            void Check(DateTime at)
            {
                int actual=cursor.Advance(rows,at),oracle=ResearchShadowRouter.ClosedDayRegimeOracle(rows,at);
                if(actual!=oracle)throw new Exception("REGIME_CURSOR_ORACLE_MISMATCH "+at.ToString("O"));
                regimes.Add(actual);checks++;
            }
            Check(t); // current day not yet ingested
            double p=1000+100*Math.Sin(i/28d);double h=p+1+(i%13==0?80:10)*rng.NextDouble();
            rows.Add(new(t,p,h,p-3,p,0,0,true,true));
            Check(t.AddHours(8)); // current day cannot affect regime
            rows[^1]=rows[^1] with{High=h+7,Low=p-5,Close=p+2};
            Check(t.AddHours(23)); // intraday revision remains unavailable
        }
        var last=rows[^1].At.AddDays(1);
        if(cursor.Advance(rows,last)!=ResearchShadowRouter.ClosedDayRegimeOracle(rows,last)||cursor.CompletedDays!=rows.Count)
            throw new Exception("REGIME_CURSOR_FINAL_MISMATCH");
        if(regimes.Count<3)throw new Exception("REGIME_FIXTURE_INSUFFICIENT_DIVERSITY");
        Console.WriteLine($"F3M_REGIME_ORACLE_PASS checks={checks+1} days={rows.Count} regimes={string.Join(",",regimes.OrderBy(v=>v))}");
    }
}
