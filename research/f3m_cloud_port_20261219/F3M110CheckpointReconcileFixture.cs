using Rizan.CTrader;
using V=Rizan.Virtual.API;

internal static class F3M110CheckpointReconcileFixture{
    static void Check(bool ok,string name){if(!ok)throw new Exception(name);Console.WriteLine("PASS "+name);}
    static void Reject(Action a,string name){try{a();}catch(InvalidDataException){Check(true,name);return;}throw new Exception("EXPECTED "+name);}
    static readonly DateTime T=new(2026,12,26,0,0,0,DateTimeKind.Utc);
    static V.Position P(int id=7912346,double units=1000)=>new(){Id=id,SymbolName="EURUSD",Label="fixture",Comment="fixture",TradeType=V.TradeType.Buy,
        EntryTime=T.AddMinutes(-1),EntryPrice=1.1,VolumeInUnits=units,StopLoss=1.095,TakeProfit=1.105};
    static V.HistoricalTrade H(int id=7912346,double units=1000)=>new(){PositionId=id,SymbolName="EURUSD",Label="fixture",TradeType=V.TradeType.Buy,
        EntryTime=T.AddMinutes(-1),ClosingTime=T.AddSeconds(10),VolumeInUnits=units,EntryPrice=1.1,ExitPrice=1.095,NetProfit=-5};
    static BrokerState S(V.Position[] pos,V.HistoricalTrade[] hist,double equity,DateTime t,bool foreign=false)=>
        new(equity,equity,pos.Length*5,pos,hist,foreign,t,Array.Empty<BrokerQuote>());
    internal static void Run(){
        var old=S(new[]{P()},Array.Empty<V.HistoricalTrade>(),50,T);
        var now=S(new[]{P()},Array.Empty<V.HistoricalTrade>(),55,T.AddSeconds(30));
        var booked=new HashSet<long>();
        F3mCheckpointBrokerReconcile.Validate(old,now,T,booked);
        Check(true,"checkpoint-reconcile-equity-drifts-without-position-change");
        var exited=S(Array.Empty<V.Position>(),new[]{H()},45,T.AddSeconds(30));
        F3mCheckpointBrokerReconcile.Validate(old,exited,T,booked);
        Check(true,"checkpoint-reconcile-real-protective-close");
        Reject(()=>F3mCheckpointBrokerReconcile.Validate(old,now with{Positions=new[]{P(999)}},T,booked),"checkpoint-reconcile-unexpected-position");
        Reject(()=>F3mCheckpointBrokerReconcile.Validate(old,now with{Positions=new[]{P(units:999)}},T,booked),"checkpoint-reconcile-partial-volume");
        Reject(()=>F3mCheckpointBrokerReconcile.Validate(old,exited with{Closed=Array.Empty<V.HistoricalTrade>()},T,booked),"checkpoint-reconcile-missing-close-receipt");
        Reject(()=>F3mCheckpointBrokerReconcile.Validate(old,now with{Foreign=true},T,booked),"checkpoint-reconcile-foreign-positions");
        Reject(()=>F3mCheckpointBrokerReconcile.Validate(old,now with{Observed=T.AddSeconds(-1)},T,booked),"checkpoint-reconcile-clock");
    }
}
