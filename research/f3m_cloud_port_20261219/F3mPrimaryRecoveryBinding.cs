using V=Rizan.Virtual.API;
namespace Rizan.CTrader;

// Runtime callback identity, never serialized. Only the known owner binding may
// fence a host; a fenced host cannot mark, open, modify, or close by fallback.
internal sealed class F3mPrimaryRecoveryBinding
{
    readonly Host host;
    readonly Action mark;
    readonly Func<V.TradeType,string,double,string,double,double,string,V.TradeResult> open;
    readonly Func<V.Position,double,double,V.TradeResult> modify;
    readonly Func<V.Position,V.TradeResult> close;
    internal F3mPrimaryRecoveryBinding(Host host,Action mark,
        Func<V.TradeType,string,double,string,double,double,string,V.TradeResult> open,
        Func<V.Position,double,double,V.TradeResult> modify,Func<V.Position,V.TradeResult> close){
        if(host.BrokerMark!=null||host.BrokerOpen!=null||host.BrokerModify!=null||host.BrokerClose!=null||
           host.BeforeMarketFill!=null||host.CheckpointTransportFenced)
            throw new InvalidDataException("PRIMARY_CALLBACK_ALREADY_BOUND");
        this.host=host;this.mark=mark;this.open=open;this.modify=modify;this.close=close;
        Attach();
    }
    void Attach(){host.BrokerMark=mark;host.BrokerOpen=open;host.BrokerModify=modify;host.BrokerClose=close;}
    internal T Fenced<T>(Host target,Func<T> capture){
        if(!ReferenceEquals(target,host)||host.CheckpointTransportFenced||host.BrokerMark!=mark||
           host.BrokerOpen!=open||host.BrokerModify!=modify||host.BrokerClose!=close||host.BeforeMarketFill!=null)
            throw new InvalidDataException("PRIMARY_CALLBACK_IDENTITY");
        host.CheckpointTransportFenced=true;
        host.BrokerMark=null;host.BrokerOpen=null;host.BrokerModify=null;host.BrokerClose=null;
        try{return capture();}
        finally{Attach();host.CheckpointTransportFenced=false;}
    }
}
