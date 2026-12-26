using Rizan.CTrader;
using System.Collections.Concurrent;
using System.Text.Json;
using System.Text.Json.Serialization;

internal static class F3M109AutonomousStreamFixture
{
    static readonly JsonSerializerOptions Options=new(){NumberHandling=JsonNumberHandling.AllowNamedFloatingPointLiterals};
    static readonly DateTime Start=new(2025,1,6,0,0,0,DateTimeKind.Utc);
    static string Json<T>(T x)=>JsonSerializer.Serialize(x,Options);
    static T Round<T>(T x)=>JsonSerializer.Deserialize<T>(Json(x),Options)!;
    static void Check(bool ok,string name){if(!ok)throw new Exception(name);Console.WriteLine("PASS "+name);}
    sealed record Bar(Row E,Row X,Row B);
    static Bar[] Generate(int n){
        var rng=new Random(1551);var btcRng=new Random(991);double a=1.1,b=2600,c=50000;
        var bars=new Bar[n];
        for(int i=0;i<n;i++){
            var t=Start.AddMinutes(i);
            double d=(rng.NextDouble()-.5)*.0005,aa=a+d,bb=b+1000*d+(rng.NextDouble()-.5)*.15,cc=c+(btcRng.NextDouble()-.5)*125;
            bars[i]=new(new(t,a,Math.Max(a,aa)+.00005,Math.Min(a,aa)-.00005,aa,.00001,0,true,true),
                new(t,b,Math.Max(b,bb)+.1,Math.Min(b,bb)-.1,bb,.26,0,true,true),
                new(t,c,Math.Max(c,cc)+10,Math.Min(c,cc)-10,cc,12,0,true,true));
            a=aa;b=bb;c=cc;
        }
        return bars;
    }
    static (Row? E,Row? X,Row? B) Input(Bar b,int i)=>
        (i%211==0?null:b.E,i%503==0?null:b.X,i%307==0?null:b.B);
    static bool Complete(int i)=>i%211!=0&&i%503!=0&&i%307!=0;
    static void Warm(BrokerNativeSignals s,Bar b,int i){var q=Input(b,i);s.Warm(b.E.At,q.E,q.X,q.B);}
    static int FindNaturalSeed(Bar[] bars){
        var d=new F3mDailyFeed(Start);var s=new BrokerNativeSignals(d);
        int total=0,eur=0,xau=0,eligible=0;
        var modules=BrokerProfiles.Read("MediumProfile").Seed!.Modules!.ToDictionary(x=>x.Id);
        bool Feasible(SeedPoint p,Bar bar){
            var row=p.Symbol==0?bar.E:bar.X;
            if(!modules.TryGetValue(p.Trend>>8,out var module)||p.Symbol is not(0 or 1)||(p.Trend&1)==0||
               p.Side*(row.Open-p.Anchor)<=0)return false;
            var distance=Math.Max(Math.Max(new[]{.35,.75,1.25}[module.Sl]*p.Atr,Math.Abs(row.Open-p.Anchor)),p.Symbol==0?.00005:.5);
            var min=p.Symbol==0?1000d:1d;
            return min*(distance+(p.Symbol==0?.00025:.8))<500*new[]{.02,.03,.04,.05}[module.Risk]*.8;
        }
        for(int i=0;i<bars.Length-6;i++){
            var b=bars[i];var q=Input(b,i);var decisions=s.Open(b.E.At,q.E,q.X,q.B);s.Close(b.E.At,q.E,q.X,q.B);
            total+=decisions.Seeds.Length;eur+=decisions.Seeds.Count(p=>p.Symbol==0);xau+=decisions.Seeds.Count(p=>p.Symbol==1);
            bool candidate=decisions.Seeds.Any(p=>Feasible(p,b));if(candidate)eligible++;
            if(i>1440&&b.E.At.Hour<20&&b.E.At.DayOfWeek is not(DayOfWeek.Saturday or DayOfWeek.Sunday)&&
               Enumerable.Range(i-1,5).All(Complete)&&candidate){
                Console.WriteLine($"F3M_AUTONOMOUS_SCAN seeds={total} eur={eur} xau={xau} feasibleFixture={eligible} selected={i}");
                return i;
            }
        }
        Console.WriteLine($"F3M_AUTONOMOUS_SCAN seeds={total} eur={eur} xau={xau} feasibleFixture={eligible}");
        throw new Exception("NATURAL_SEED_WINDOW_MISSING");
    }
    static BrokerQuote[] Quotes(Bar bar,DateTime at,int kind){
        double P(Row r)=>kind==1?r.High:kind==2?r.Low:kind==3?r.Close:r.Open;
        return new[]{new BrokerQuote("EURUSD",at,P(bar.E),P(bar.E)+bar.E.Spread),
            new BrokerQuote("XAUUSD",at,P(bar.X),P(bar.X)+bar.X.Spread),
            new BrokerQuote("BTCUSD",at,P(bar.B),P(bar.B)+bar.B.Spread)};
    }
    static void Open(BrokerNativeEngine engine,BrokerNativeSignals signals,Bar b,DateTime at){
        var q=signals.Open(b.E.At,b.E,b.X,b.B);
        engine.LatestBtc(signals.PreviousBtc);
        engine.Open(new(b.E.At,at,new(at,b.X.Open,b.X.Open+b.X.Spread),new(at,b.E.Open,b.E.Open+b.E.Spread),
            new(at,b.B.Open,b.B.Open+b.B.Spread),signals.PreviousXau,XauSignal:q.Xau,EurSignal:q.Eur,
            BtcSignal:q.Btc,XauConfirmation:q.Confirmation),q.Seeds);
    }
    static void Close(BrokerNativeEngine e,BrokerNativeSignals s,Bar b){e.Close(b.E.At.AddMinutes(1));s.Close(b.E.At,b.E,b.X,b.B);}
    static void Prior(BrokerNativeEngine e,BrokerNativeSignals s,Bar b){
        Open(e,s,b,b.E.At);
        foreach(var q in Quotes(b,b.E.At.AddSeconds(59),3))e.Tick(q.Symbol,q.At,q.Bid,q.Ask);
        Close(e,s,b);
    }
    static BrokerNativeEngine.IsolatedRuntime Runtime(Func<string,DateTime,DateTime,PaperMarketFrame[]> receive)=>new(
        new BrokerContract[]{new(.0001,.0001,.00001,1000,2e6,1000,.005,.005,200),
        new(.01,.01,.01,1,2000,1,.005,.005,200),new(.01,.01,.01,.01,100,.01,.02,.02,200)},200,receive);
    sealed record FeedItem(int Index,int Kind,PaperMarketFrame Frame);
    static (int Claims,int Filled,int ReceiptCalls,int Frames,int AdvancedWhileWaiting,double Balance) RunAt(Bar[] bars,int index,double cash){
        var tape=new ObservedQuoteTape();using var cancel=new CancellationTokenSource(TimeSpan.FromSeconds(45));
        var d=new F3mDailyFeed(Start);var s=new BrokerNativeSignals(d);
        for(int i=0;i<index-1;i++)Warm(s,bars[i],i);
        var birth=bars[index-1].E.At.Date;
        // First minute initializes a real native portfolio, source checkpoint and
        // observed latency binding. No direct call to order or forced SeedPoint.
        // The prior fixture's receipt source is also causal and same-price.
        var prior=bars[index-1];
        var source=Runtime((id,a,due)=>new[]{new PaperMarketFrame(due,Quotes(prior,due,0))});
        var e=BrokerNativeEngine.CreateIsolatedWithRuntime(birth,d,cash,source);
        Prior(e,s,prior);
        var cut=bars[index].E.At;
        var snap=e.ExportIsolatedComposite(s,cut,cut);
        int calls=0,frames=0,advanced=0;
        var runtime=Runtime((id,after,due)=>{
            Interlocked.Increment(ref calls);
            int before=Volatile.Read(ref frames);
            var result=tape.Until(after,due,cancel.Token);
            if(Volatile.Read(ref frames)>before)Interlocked.Increment(ref advanced);
            return result;
        });
        var restored=BrokerNativeEngine.ImportIsolatedComposite(Round(snap),cut,cut,runtime);
        Check(calls==0,"autonomous-restore-no-order-"+cash);
        int baseRequests=restored.Engine.PrimaryHost.Requests;
        int baseFilled=restored.Engine.PrimaryHost.Positions.Count+restored.Engine.PrimaryHost.History.Count;
        using var queue=new BlockingCollection<FeedItem>();
        // Producer has no dependency on worker, receipt result or order count.
        // The clock proceeds at a fixed pace even if the engine is waiting.
        var producer=Task.Run(()=>{
            try{
                for(int i=index;i<index+4;i++){
                    var b=bars[i];
                    foreach(var (seconds,kind) in new[]{(0,0),(1,0),(2,0),(3,0),(10,1),(30,2),(58,3),(60,4)}){
                        cancel.Token.ThrowIfCancellationRequested();
                        var at=b.E.At.AddSeconds(seconds);
                        var f=new PaperMarketFrame(at,Quotes(b,at,kind==4?3:kind));
                        tape.Add(f);Interlocked.Increment(ref frames);
                        queue.Add(new(i,kind==4?2:seconds==0?0:1,f),cancel.Token);
                        // Independent paced chart clock; never waits for order.
                        Thread.Sleep(seconds is 0 or 1 ? 100 : 25);
                    }
                }
            }finally{queue.CompleteAdding();}
        },cancel.Token);
        foreach(var item in queue.GetConsumingEnumerable(cancel.Token)){
            var b=bars[item.Index];var at=item.Frame.Observed;
            if(item.Kind==0)Open(restored.Engine,restored.Signals,b,at);
            else if(item.Kind==2)Close(restored.Engine,restored.Signals,b);
            else foreach(var q in item.Frame.Quotes)restored.Engine.Tick(q.Symbol,at,q.Bid,q.Ask);
        }
        producer.GetAwaiter().GetResult();
        var h=restored.Engine.PrimaryHost;
        int claims=h.Requests-baseRequests,filled=h.Positions.Count+h.History.Count-baseFilled;
        Check(frames==32,"autonomous-unpaused-feed-complete-"+cash);
        Console.WriteLine($"F3M_AUTONOMOUS_STREAM_RESULT cash={cash} claims={claims} fills={filled} receiptCalls={calls} frames={frames} observedWhileWaiting={advanced} balance={h.Account.Balance:R} mode={restored.Engine.Mode} virtualOnly=true");
        return(claims,filled,calls,frames,advanced,h.Account.Balance);
    }
    internal static void Run(){
        var bars=Generate(160000);int index=FindNaturalSeed(bars);
        Console.WriteLine($"F3M_AUTONOMOUS_NATURAL_SIGNAL at={bars[index].E.At:O} source=native");
        var small=RunAt(bars,index,50);
        var larger=RunAt(bars,index,500);
        Check(larger.Claims>0&&larger.Filled>0,"autonomous-primary-native-order-and-fill");
        Check(larger.ReceiptCalls>0&&larger.AdvancedWhileWaiting>0,"autonomous-chart-advances-during-receipt");
        Console.WriteLine($"F3M_AUTONOMOUS_COMPARISON smallClaims={small.Claims} smallFills={small.Filled} largerClaims={larger.Claims} largerFills={larger.Filled} actualBroker=false liveQualified=false");
    }
}
