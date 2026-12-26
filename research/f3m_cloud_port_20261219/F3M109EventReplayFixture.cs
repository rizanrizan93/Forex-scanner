using System.Diagnostics;
using System.Text.Json;
using Rizan.CTrader;
using Rizan.Portfolio;

// Offline synthetic stage benchmark. No bridge, SDK broker callbacks,
// account credentials, real data, or order endpoint.
internal static class F3M109EventReplayFixture
{
    internal static void Run(string output)
    {
        var primary=new DateTime(2026,1,1,0,0,0,DateTimeKind.Utc);
        var start=primary.AddYears(-2);
        var xrows=Enumerable.Range(0,733).Select(i=>new Row(start.AddDays(i).AddHours(9),2000,2010,1990,2001,.26,0,true,true)).ToArray();
        var erows=xrows.Select(r=>new Row(r.At,1.1,1.101,1.09,1.1001,.00001,0,false,false)).ToArray();
        var brows=xrows.Select(r=>new Row(r.At,40000,40010,39990,40001,20,0,false,false)).ToArray();
        var xau=new Data{Rows=xrows};var eur=new Data{Rows=erows};var btc=new Data{Rows=brows};
        var at=new DateTime(2024,1,8,9,0,0,DateTimeKind.Utc);
        var seeds=new[]{new SeedPoint(at,0,1,1+(1010<<8),.001,1.0995)};
        var path=Path.GetTempFileName();
        try
        {
            File.WriteAllLines(path,new[]{"timestamp,open,high,low,close,spread,roll,buy_ok,sell_ok"}.Concat(xrows.Select(r=>FormattableString.Invariant($"{r.At:yyyy-MM-dd HH:mm:ss}+00:00,{r.Open},{r.High},{r.Low},{r.Close},{r.Spread},0,1,1"))));
            using var boot=new NativeRecoveryBootstrap(primary,primary.AddYears(2),xau,eur,btc,new(new(),new()),new(new(),new()),new(new(),new()),new(),seeds,path);
            boot.Replay(xau,eur,btc);boot.RequireComplete();
            var engine=new BrokerNativeEngine(primary,boot.Daily,100,_=>{},recovery:boot);
            if(engine.ActiveShadowWallets!=24)throw new Exception("EVENT_FIXTURE_REQUIRES_24_SHADOWS");
            var before=engine.EventReplayFingerprints();
            if(before.Length!=25)throw new Exception("EVENT_FIXTURE_REQUIRES_PRIMARY_AND_SHADOWS");
            const int minutes=240;
            int ticks=0;
            GC.Collect();GC.WaitForPendingFinalizers();GC.Collect();
            long allocatedBefore=GC.GetTotalAllocatedBytes(true);
            var clock=Stopwatch.StartNew();
            for(int i=0;i<minutes;i++){
                var minute=primary.AddMinutes(i);boot.Daily.Advance(minute);
                double e=1.1+Math.Sin(i/31d)*.003,x=2000+Math.Sin(i/37d)*15,b=40000+Math.Sin(i/47d)*150;
                engine.Open(new F3mBrokerWalletOpening(minute,minute,new F3mBrokerWalletQuote(minute,x,x+.26),new F3mBrokerWalletQuote(minute,e,e+.0001),new F3mBrokerWalletQuote(minute,b,b+20)),Array.Empty<SeedPoint>());
                for(int sec=1;sec<60;sec++){
                    DateTime observed=minute.AddSeconds(sec);
                    int sid=sec%3;
                    double wiggle=Math.Sin(sec/7d);
                    if(sid==0)engine.Tick("EURUSD",observed,e+wiggle*.0001,e+wiggle*.0001+.0001);
                    else if(sid==1)engine.Tick("XAUUSD",observed,x+wiggle*.2,x+wiggle*.2+.26);
                    else engine.Tick("BTCUSD",observed,b+wiggle*5,b+wiggle*5+20);
                    ticks++;
                }
                engine.Close(minute.AddMinutes(1));
            }
            clock.Stop();long allocated=GC.GetTotalAllocatedBytes(true)-allocatedBefore;
            var after=engine.EventReplayFingerprints();
            File.WriteAllText(output,JsonSerializer.Serialize(new{
                classification="SYNTHETIC_EVENT_STAGE_ONLY",walletCount=after.Length,ticks,minutes,
                elapsedSeconds=clock.Elapsed.TotalSeconds,allocatedBytes=allocated,
                peakRssBytes=Process.GetCurrentProcess().PeakWorkingSet64,before,after,mode=engine.Mode,
                liveBrokerTested=false,actualCloudRestartTested=false
            },new JsonSerializerOptions{WriteIndented=true}));
        }
        finally{File.Delete(path);}
    }
}
