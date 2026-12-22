using System.Diagnostics;
using System.Security.Cryptography;
using System.Text.Json;
using System.Text.Json.Serialization;

internal static class RecoveryCpuFixture
{
    static readonly JsonSerializerOptions JsonOptions=new(){NumberHandling=JsonNumberHandling.AllowNamedFloatingPointLiterals,IncludeFields=true};
    static string Hash(object v)=>Convert.ToHexString(SHA256.HashData(JsonSerializer.SerializeToUtf8Bytes(v,JsonOptions)));
    static PackedRows Prices(DateTime start,DateTime end,int sid)
    {
        var rows=new PackedRows();var buf=new List<Row>(2048);
        var rng=new Random(930+sid);
        var basePrice=new[]{1.10,2050d,41000d}[sid];
        var spread=new[]{.00010,.26,25d}[sid];
        double sigma=new[]{.00032,.00058,.00085}[sid],price=basePrice;
        int i=0;
        for(var t=start;t<end;t=t.AddMinutes(1),i++)
        {
            if(sid<2&&(t.DayOfWeek is DayOfWeek.Saturday or DayOfWeek.Sunday||t.Hour==23))continue;
            if((i+17*sid)%997==0)continue; // deterministic physical quote gaps
            double target=basePrice*(1+.13*Math.Sin(i/53011d)+.045*Math.Sin(i/2731d));
            double impulse=(rng.NextDouble()-.5)*sigma;
            double o=price,c=o*(1+impulse+(target/o-1)*.00015);
            double h=Math.Max(o,c)*(1+rng.NextDouble()*sigma*.35);
            double l=Math.Min(o,c)*(1-rng.NextDouble()*sigma*.35);
            buf.Add(new(t,o,h,l,c,spread,0,sid==1,sid==1));
            price=c;
            if(buf.Count==2048){rows.Add(buf.ToArray());buf.Clear();}
        }
        if(buf.Count!=0)rows.Add(buf.ToArray());return rows;
    }
    static object Signals(NativeBootstrapFactory b)
    {
        var s=b.MarketSnapshot();
        static object TapeState(Tape t)=>new{signals=t.Signals.OrderBy(p=>p.Key).ToArray(),confirmations=t.Confirmations.OrderBy(p=>p.Key).ToArray()};
        return new {hash=Hash(new{XPrimary=TapeState(s.XPrimary),XExtra=TapeState(s.XExtra),Eur=TapeState(s.Eur),Btc=s.Btc.OrderBy(p=>p.Key).ToArray(),Seeds=s.Seeds.ToArray()}),
            counts=new[]{s.XPrimary.Signals.Count,s.XExtra.Signals.Count,s.Eur.Signals.Count,s.Btc.Count,s.Seeds.Count,s.XPrimary.Confirmations.Count}};
    }
    static object Wallets(NativeBootstrapFactory b,bool promoted)
    {
        var evidence=new List<object>();
        foreach(var arm in b.Recovery.Older)arm.Scope.Run(()=>{
            var hash=arm.Wallet.RecoveryFingerprint();
            if(promoted)
            {
                var s=arm.Wallet.BrokerWalletSnapshot();
                evidence.Add(new{arm.Address,hash,s.Balance,s.Equity,s.Orders,s.Closed});
            }
            else evidence.Add(new{arm.Address,hash});
        });
        if(evidence.Count!=24)throw new Exception("FIXTURE_WALLET_COUNT");
        return new{count=evidence.Count,hash=Hash(evidence),wallets=evidence};
    }
    internal static void Run(string output)
    {
        // Entire 2023->Dec 2026 source feature range, synthetic prices only.
        // This is disconnected bootstrap parity, not market backtest or live parity.
        var birth=new DateTime(2026,12,20,0,0,0,DateTimeKind.Utc);
        var start=new DateTime(2023,1,1,0,0,0,DateTimeKind.Utc);var through=birth.AddDays(1);
        var rows=Enumerable.Range(0,3).Select(i=>Prices(start,through,i)).ToArray();
        var tail=Enumerable.Range(0,3).Select(i=>Prices(through,through.AddDays(2),i)).ToArray();
        var counts=rows.Select(r=>r.Length).ToArray();
        if(counts.Sum()<4500000)throw new Exception("FIXTURE_SCALE_INCOMPLETE");
        using var b=new NativeBootstrapFactory(birth);
        var clock=Stopwatch.StartNew();long peak=0;double lastReport=0;
        b.Pulse=()=>{
            peak=Math.Max(peak,GC.GetTotalMemory(false));
            if(clock.Elapsed.TotalSeconds-lastReport<25)return;
            lastReport=clock.Elapsed.TotalSeconds;
            Console.WriteLine($"F3M_CPU_PULSE elapsed_s={lastReport:F2} managed_mib={GC.GetTotalMemory(false)/1048576d:F1}");
        };
        GC.Collect();GC.WaitForPendingFinalizers();GC.Collect();
        var allocated=GC.GetTotalAllocatedBytes(true);
        b.Supply(rows[0],rows[1],rows[2],through);
        double signalSeconds=clock.Elapsed.TotalSeconds;var first=Signals(b);
        Console.WriteLine("F3M_CPU_SIGNALS "+JsonSerializer.Serialize(new{seconds=signalSeconds,first}));
        long signalAllocated=GC.GetTotalAllocatedBytes(true)-allocated;
        b.Replay();double walletSeconds=clock.Elapsed.TotalSeconds-signalSeconds;
        var firstWallets=Wallets(b,false);
        Console.WriteLine($"F3M_CPU_WALLETS seconds={walletSeconds:F3}");
        b.Supply(tail[0],tail[1],tail[2],through.AddDays(2));
        b.Replay();b.Complete();var final=Signals(b);var finalWallets=Wallets(b,true);
        var result=new{synthetic=true,rows=counts,first,final,firstWallets,finalWallets,signalSeconds,walletSeconds,
            signalAllocated,peakManagedBytes=peak,peakRssBytes=Process.GetCurrentProcess().PeakWorkingSet64,elapsedSeconds=clock.Elapsed.TotalSeconds};
        File.WriteAllText(output,JsonSerializer.Serialize(result,JsonOptions));
        Console.WriteLine("F3M_CPU_COMPLETE "+JsonSerializer.Serialize(new{result.signalSeconds,result.walletSeconds,result.elapsedSeconds,result.peakRssBytes,result.signalAllocated,first,final}));
    }
}
