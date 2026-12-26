using Rizan.CTrader;
using Rizan.Portfolio;
using Rizan.Virtual.API;
using System.Text.Json;

internal static class F3M109ObservedPrimaryFixture
{
    static readonly DateTime At=new(2026,1,5,9,0,0,DateTimeKind.Utc);
    static string Json<T>(T c)=>JsonSerializer.Serialize(c);
    static T Round<T>(T c)=>JsonSerializer.Deserialize<T>(Json(c))!;
    static void Check(bool pass,string name){if(!pass)throw new Exception(name);Console.WriteLine("PASS "+name);}
    static void Reject(Action f,string name){try{f();}catch(InvalidDataException){Check(true,name);return;}throw new Exception("EXPECTED "+name);}
    internal sealed class ReceiptBroker
    {
        readonly Host host;
        internal int Opens,Closes,Modifies,Marks;
        internal int Calls=>Opens+Closes+Modifies+Marks;
        internal F3mPrimaryRecoveryBinding Binding{get;}
        internal ReceiptBroker(Host host){this.host=host;Binding=new(host,Mark,Open,Modify,Close);}
        void Mark(){
            Marks++;
            foreach(var p in host.Positions){
                var s=host.Symbols.GetSymbol(p.SymbolName);
                p.NetProfit=(p.TradeType==TradeType.Buy?1:-1)*p.VolumeInUnits*((p.TradeType==TradeType.Buy?s.Bid:s.Ask)-p.EntryPrice)+p.Commissions+p.Swap;
            }
            host.Account.Equity=host.Account.Balance+host.Positions.Sum(p=>p.NetProfit);
            // Synthetic external broker observations deliberately differ from
            // the virtual margin formula; restore must preserve these numbers.
            host.Account.Margin=host.Positions.Count*37.61;
        }
        TradeResult Open(TradeType side,string symbol,double units,string label,double sl,double tp,string comment){
            Opens++;var s=host.Symbols.GetSymbol(symbol);int sign=side==TradeType.Buy?1:-1;
            double price=side==TradeType.Buy?s.Ask:s.Bid;
            var p=new Position{Id=host.Positions.Select(x=>x.Id).Concat(host.History.Select(x=>(int)x.PositionId)).Append(7912345).Max()+1,EntryTime=host.Server.TimeInUtc,SymbolName=symbol,Label=label,Comment=comment,TradeType=side,
                EntryPrice=price,VolumeInUnits=units,StopLoss=price-sign*sl*s.PipSize,TakeProfit=price+sign*tp*s.PipSize,Commissions=-.21};
            host.Positions.Add(p);host.Account.Balance-=.21;Mark();return new(){IsSuccessful=true,Position=p};
        }
        TradeResult Modify(Position p,double sl,double tp){Modifies++;p.StopLoss=sl;p.TakeProfit=tp;return new(){IsSuccessful=true,Position=p};}
        TradeResult Close(Position p){
            Closes++;var s=host.Symbols.GetSymbol(p.SymbolName);
            double exit=p.TradeType==TradeType.Buy?s.Bid:s.Ask;
            double gross=(p.TradeType==TradeType.Buy?1:-1)*p.VolumeInUnits*(exit-p.EntryPrice);
            var h=new HistoricalTrade{PositionId=p.Id,SymbolName=p.SymbolName,Label=p.Label,Comment=p.Comment,EntryTime=p.EntryTime,
                ClosingTime=host.Server.TimeInUtc,TradeType=p.TradeType,EntryPrice=p.EntryPrice,ExitPrice=exit,VolumeInUnits=p.VolumeInUnits,
                GrossProfit=gross,Commissions=p.Commissions,ExitCommission=-.13,Swap=p.Swap,NetProfit=gross+p.Commissions-.13+p.Swap};
            host.Positions.Remove(p);host.History.Add(h);host.Account.Balance+=gross-.13+p.Swap;Mark();
            return new(){IsSuccessful=true,Position=p};
        }
        internal F3mBrokerRecoveryAnchor.State Anchor(F3mBrokerRecoveryAnchor.Prefix prefix){
            var h=host.History.ToArray();var observed=host.Server.TimeInUtc;
            var b=new BrokerState(host.Account.Balance,host.Account.Equity,host.Account.Margin,host.Positions.ToArray(),
                h,false,observed,Array.Empty<BrokerQuote>(),Math.Max(500,host.Account.Equity),.1,null,20);
            var funding=new FundingLifecycle(new FundingBaseline(500,500,Array.Empty<long>(),At.AddDays(-1)));
            funding.Observe(b.Equity,observed,Array.Empty<ExternalCashFlow>());
            return F3mBrokerRecoveryAnchor.Capture(prefix,b,h,h.Select(x=>x.PositionId),h.Select(x=>x.PositionId),
                Array.Empty<long>(),funding,b.EquityPeak,b.MaximumDrawdown);
        }
    }
    sealed record Arm(NativeArmContext Scope,Simulation Wallet,ReceiptBroker Broker);
    static Arm Create(){
        var scope=new NativeArmContext(Guid.NewGuid().ToString(),new Dictionary<string,string?>{
            ["CP220F4_REFERENCE_ONLY"]="1",["CP220F4_SHADOW_CAPITAL"]="500",
            ["RESEARCH_F3M_NATIVE_SEED"]="broker-fixture",["RESEARCH_BTC_LEVERAGE"]="50"});
        Simulation? w=null;ReceiptBroker? b=null;
        scope.Run(()=>{
            RP.C=new ResearchCase();Period.StartYear=At.Year;SeedSettings.LastYear=At.Year;
            ReplaySizing.Reset();Cp220Execution.Reset();MacroDirection.Configure("off","");
            EarlyRiskPolicy.Configure(0,4,.5,.25,1000);BtcResearchFilter.Configure(100,.2,30);
            SeedSettings.Current=new SeedConfig(40057,0,0,0,0,0,0,4,0,0,SeedOnly:true,HandoffEquity:5000,
                Modules:new[]{new SeedModule(1010,0,0,0,0)});
            var c=new Scenario("observed-primary-fixture",200,1,0,false,20.75,true,true,false,At.Year,true);
            w=new Simulation(c,new(),new(),new(new(),new()),new(new(),new()),new(),new());
            w.InitializeBrokerShadow(At.AddHours(2));
            foreach(var s in new[]{"EURUSD","XAUUSD","BTCUSD"}){
                var symbol=w.BrokerHost.Symbols.GetSymbol(s);double ratio=s=="BTCUSD"?.02:.005;
                symbol.BindCheckpointMargin(ratio,ratio);
            }
            b=new ReceiptBroker(w.BrokerHost);
        });
        return new(scope,w!,b!);
    }
    static void Minute(Arm arm,DateTime at,bool seed,bool stop){
        arm.Scope.Run(()=>{
            arm.Wallet.OpenBrokerMinute(new(at,at,new(at,2600,2600.2),new(at,1.1,1.1001),new(at,50000,50012)),
                seed?new[]{new SeedPoint(at,0,1,1+(1010<<8),.001,1.0995)}:Array.Empty<SeedPoint>());
            arm.Wallet.AdvanceBrokerQuote("EURUSD",new(at.AddSeconds(58),stop?1.095:1.1002,stop?1.0951:1.1003),at.AddSeconds(58));
            arm.Wallet.AdvanceBrokerQuote("XAUUSD",new(at.AddSeconds(59),2600,2600.2),at.AddSeconds(59));
            arm.Wallet.CloseBrokerMinute(at.AddMinutes(1));
        });
    }
    static F3mBrokerRecoveryAnchor.Prefix Prefix(DateTime boundary,long sequence)=>new(123456,"primary-fixture",sequence,new string('a',64),boundary);
    static (Simulation.PaperSimulationCheckpoint Native,F3mBrokerRecoveryAnchor.State Observation) Snapshot(Arm arm,F3mBrokerRecoveryAnchor.Prefix prefix){
        Simulation.PaperSimulationCheckpoint? state=null;F3mBrokerRecoveryAnchor.State? obs=null;
        arm.Scope.Run(()=>{obs=arm.Broker.Anchor(prefix);state=arm.Wallet.ExportObservedPrimary("primary",prefix.Boundary,obs,prefix,arm.Broker.Binding);});
        return(state!,obs!);
    }
    internal static void Run(){
        var full=Create();Minute(full,At,false,false);Minute(full,At.AddMinutes(1),true,false);
        var cap=At.AddMinutes(2);var prefix=Prefix(cap,100);int calls=full.Broker.Calls;
        var state=Snapshot(full,prefix);
        Check(full.Broker.Opens==1&&state.Native.Wallet.Open.Length==1&&state.Native.Wallet.Open[0].Id==7912346&&state.Native.Wallet.Margin==37.61,
            "observed-primary-active-broker-id-and-margin");
        Check(full.Broker.Calls==calls,"observed-primary-no-transport-on-checkpoint");
        var fresh=Create();
        fresh.Scope.Run(()=>fresh.Wallet.ImportObservedPrimary(Round(state.Native),"primary",cap,Round(state.Observation),prefix,fresh.Broker.Binding));
        Check(fresh.Broker.Calls==0,"observed-primary-no-transport-on-restore");
        Check(Json(state.Native)==Json(Snapshot(fresh,prefix).Native),"observed-primary-native-state-exact");
        var bad=Create();bad.Scope.Run(()=>Reject(()=>bad.Wallet.ImportObservedPrimary(state.Native,"primary",cap,state.Observation,prefix with{Sequence=101},bad.Broker.Binding),
            "observed-primary-prefix-mismatch"));
        var wrong=Create();wrong.Scope.Run(()=>Reject(()=>wrong.Wallet.ImportObservedPrimary(state.Native,"primary",cap,state.Observation with{
            Broker=state.Observation.Broker with{Equity=state.Observation.Broker.Equity+.01}},prefix,wrong.Broker.Binding),"observed-primary-broker-state-mismatch"));
        full.Scope.Run(()=>{
            bool blocked=false;try{full.Broker.Binding.Fenced(full.Wallet.BrokerHost,()=>{full.Wallet.BrokerHost.Mark();return true;});}
            catch(InvalidOperationException ex) when(ex.Message=="CHECKPOINT_TRANSPORT_FENCED"){blocked=true;}
            Check(blocked&&full.Wallet.BrokerHost.BrokerMark!=null,"observed-primary-fence-no-virtual-fallback");
        });
        Minute(full,cap,false,true);Minute(fresh,cap,false,true);
        var end=Prefix(cap.AddMinutes(1),101);
        var a=Snapshot(full,end);var b=Snapshot(fresh,end);
        Check(fresh.Broker.Opens==0&&fresh.Broker.Closes==1&&b.Native.Wallet.Open.Length==0&&b.Native.Wallet.Closed.Length==1,
            "observed-primary-no-reopen-and-one-close");
        Check(Json(a.Native)==Json(b.Native)&&Json(a.Observation)==Json(b.Observation),"observed-primary-exact-financial-suffix");
        Console.WriteLine($"F3M_OBSERVED_PRIMARY_RESULT brokerId=7912346 marginAtCut=37.61 opensAfterRestore={fresh.Broker.Opens} closesAfterRestore={fresh.Broker.Closes} balance={b.Native.Wallet.Balance:R} actualBroker=false liveQualified=false");
    }
}
