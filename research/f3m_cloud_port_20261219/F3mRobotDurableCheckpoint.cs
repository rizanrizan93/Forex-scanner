using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Rizan.F3m;
using V=Rizan.Virtual.API;

namespace Rizan.CTrader;

public sealed partial class RizanF3Medium
{
    // Schema is pinned to these state adapters, not the SDK module GUID. A
    // change to serialized semantics requires a new schema and migration.
    static readonly string CheckpointSchema=Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(
        "F3M110-RC2:observed-primary:coordinator-v2:composite-v1:funding-v1:journal-v4:nan-sentinel"))).ToLowerInvariant();
    JournalHeader? checkpointHeader;
    F3mCheckpointWire? durableWire;
    F3mCheckpointWire.UploadState? pendingCheckpoint;
    DateTime lastCheckpointLogical,lastCheckpointAttempt;
    sealed record DurableState(int Version,JournalHeader Header,F3mCheckpointWire.Certificate Certificate,
        BrokerNativeEngine.CompositeCheckpoint Native,F3mBrokerRecoveryAnchor.State? Broker,FundingCheckpoint Funding,
        double Peak,double MaximumDrawdown);

    BrokerNativeEngine.IsolatedRuntime CheckpointRuntime(){
        Func<Host,F3mPrimaryRecoveryBinding>? connect=Order==OrderSwitch.Yes?host=>new F3mPrimaryRecoveryBinding(host,
            ()=>{if(cached!=null)Sync(host,cached);},
            (side,symbol,volume,label,sl,tp,comment)=>BrokerOpen(host,side,symbol,volume,label,sl,tp,comment),
            (position,sl,tp)=>BrokerModify(host,position,sl,tp),
            position=>BrokerClose(host,position)):null;
        return new(contracts,leverage,PaperFill,connect);
    }
    F3mBrokerRecoveryAnchor.Prefix Prefix(F3mCheckpointWire.Certificate c)=>new(accountNumber,
        ((CloudBrokerJournal)journal!).Stream,c.Sequence,c.Digest,c.Boundary,c.Observed);
    static void RequireCheckpoint(bool pass,string reason){if(!pass)throw new InvalidDataException(reason);}

    bool TryRestoreDurable(){
        // Read metadata before attempting the full legacy restore. An absent
        // checkpoint is not a valid fast start. Incompatible or corrupt state
        // faults closed; never silently reset equity, source state or journal.
        SetStartupStage("checkpoint_metadata");
        var manifest=durableWire!.Latest(CheckpointSchema,worker!.Cancel).GetAwaiter().GetResult();
        if(manifest==null)return false;
        restoring=true;
        SetStartupStage("checkpoint_payload");
        var state=durableWire.Load<DurableState>(manifest,worker.Cancel).GetAwaiter().GetResult();
        var header=state.Header;var c=manifest.Prefix;
        RequireCheckpoint(state.Version==1&&state.Certificate==c&&header!=null&&header.Version==4&&header.Account==accountNumber&&
            header.Key==InstanceKey&&header.Order==Order.ToString()&&header.Symbols.SequenceEqual(mapped)&&
            QuoteGuardJournalCompatibility.CanRestore(header.Build,typeof(RizanF3Medium).Module.ModuleVersionId.ToString(),InstanceKey)&&
            state.Native.Coordinator.Birth==header.Birth&&state.Native.LogicalBoundary==c.Boundary&&
            state.Native.ObservedThrough==c.Observed&&double.IsFinite(state.Peak)&&state.Peak>=0&&
            double.IsFinite(state.MaximumDrawdown)&&state.MaximumDrawdown>=0,"CHECKPOINT_ROBOT_IDENTITY");
        birth=header.Birth;contracts=header.Contracts;checkpointHeader=header;
        // Construct only the frozen source scope; never replay the historical
        // bootstrap again. Native signal state comes from the validated payload.
        bootstrap=new(birth){Pulse=Pulse};
        funding=FundingLifecycle.ImportCheckpoint(state.Funding);
        knownFunding.Clear();booked.Clear();deliveredClosed.Clear();
        foreach(long id in state.Funding.BaselineIds.Concat(state.Funding.Seen.Select(x=>x.Id)))knownFunding.TryAdd(id,0);
        var expected=Order==OrderSwitch.Yes?Prefix(c):null;
        if(Order==OrderSwitch.Yes){
            RequireCheckpoint(state.Broker!=null&&JsonSerializer.Serialize(state.Broker.Funding)==JsonSerializer.Serialize(state.Funding)&&
                state.Peak>=state.Broker.Peak&&state.MaximumDrawdown>=state.Broker.MaximumDrawdown,"CHECKPOINT_BROKER_FUNDING");
            _=F3mBrokerRecoveryAnchor.Validate(state.Broker!,expected!);
            cached=state.Broker!.Broker;foreign=cached.Foreign;
            foreach(long id in state.Broker.Booked)booked.Add(id);
            foreach(long id in state.Broker.Delivered)deliveredClosed.TryAdd(id,0);
        }else RequireCheckpoint(state.Broker==null,"CHECKPOINT_PAPER_BROKER_STATE");
        var restored=BrokerNativeEngine.ImportIsolatedComposite(state.Native,c.Boundary,c.Observed,CheckpointRuntime(),
            state.Broker,expected,birth.AddYears(-2).Year);
        engine=restored.Engine;signals=restored.Signals;daily=signals.CheckpointDaily;logical=c.Boundary;
        opened=false;openSymbols=new bool[3];observedBars=new Row?[3];
        main!.Invoke(()=>{historyCount=-1;actualDrawdown.Restore(state.Peak,state.MaximumDrawdown);});
        SetStartupStage("checkpoint_suffix");
        double peak=state.Peak,dd=state.MaximumDrawdown;long events=0;
        using var rows=((CloudBrokerJournal)journal!).ReadFrom(c.Sequence,manifest.Head).GetEnumerator();
        bool has=rows.MoveNext();
        while(has){
            var row=rows.Current;
            RequireCheckpoint(row.Kind=="Event","CHECKPOINT_SUFFIX_EVENT");
            var item=row.Data.Deserialize<MarketEvent>()??throw new InvalidDataException("CHECKPOINT_SUFFIX_EVENT");
            peak=Math.Max(peak,item.EquityPeak);dd=Math.Max(dd,item.MaximumDrawdown);
            if(item.State is {} s){peak=Math.Max(peak,s.EquityPeak);dd=Math.Max(dd,s.MaximumDrawdown);}
            int claims=0;has=rows.MoveNext();
            while(has&&rows.Current.Kind!="Event"){
                var receipt=rows.Current;
                if(receipt.Kind=="Claim")claims++;
                else if(receipt.Kind=="Result")replayResults.Enqueue(receipt.Data.Deserialize<BrokerResult>()!);
                else if(receipt.Kind=="PaperReceipt")replayPaper.Enqueue(receipt.Data.Deserialize<PaperReceipt>()!);
                else throw new InvalidDataException("CHECKPOINT_SUFFIX_TRANSACTION");
                has=rows.MoveNext();
            }
            RequireCheckpoint(claims==replayResults.Count,"BROKER_RESULT_UNCERTAIN_RECONCILIATION_REQUIRED");
            Apply(item);Pulse();
            RequireCheckpoint(replayResults.Count==0&&replayPaper.Count==0,"JOURNAL_UNUSED_RECEIPT");
            events++;
        }
        main.Invoke(()=>actualDrawdown.Restore(peak,dd));
        if(Order==OrderSwitch.Yes){
            // Reconcile actual current account before enabling the timer or
            // any new order. This event is an observation only, not a trade.
            SetStartupStage("checkpoint_broker_reconcile");
            var observation=main.Invoke(ObserveMarket);
            var current=observation.State??throw new InvalidDataException("CHECKPOINT_RECONCILE_BROKER_MISSING");
            F3mCheckpointBrokerReconcile.Validate(cached!,current,engine.PrimaryClock,booked);
            currentObservation=observation;
            // Record uses Apply(FundingObservation) without any native trade
            // decision. Restore's transaction gate remains on until complete.
            Record(new("FundingObservation",logical,current.Observed));journal.Flush();
        }
        lastCheckpointLogical=c.Boundary;restoring=false;
        BeginInvokeOnMainThread(()=>Print("F3M_CHECKPOINT_RESTORED checkpoint_seq={0} head={1} suffix_events={2} logical={3:O} wallets={4}",
            c.Sequence,manifest.Head,events,logical,engine.ActiveShadowWallets));
        return true;
    }

    void TryStageDurableCheckpoint(MarketEvent close){
        if(restoring||pendingCheckpoint!=null||durableWire==null||checkpointHeader==null||engine?.PrimaryFunded!=true||
           opened||funding==null||lastCheckpointAttempt==logical||
           lastCheckpointLogical!=default&&logical-lastCheckpointLogical<TimeSpan.FromMinutes(30)||
           Order==OrderSwitch.Yes&&(cached==null||cached.Foreign))return;
        lastCheckpointAttempt=logical;
        // Hash progress is persisted server-side in short bounded pages. Do not
        // scan the entire legacy journal on the order path.
        journal!.Flush();
        var cloud=(CloudBrokerJournal)journal;
        var c=durableWire.Certify(cloud.CommittedSequence,1,worker!.Cancel).GetAwaiter().GetResult();
        if(c==null)return;
        RequireCheckpoint(c.Boundary==logical&&c.Observed==close.Observed,"CHECKPOINT_CLOSE_CERTIFICATE");
        // Avoid snapshot allocations in an already memory-heavy cBot. This is
        // a checkpoint resource budget only; never modifies strategy decisions.
        if(GC.GetTotalMemory(false)>192L*1024*1024){
            BeginInvokeOnMainThread(()=>Print("F3M_CHECKPOINT_DEFERRED reason=memory_budget"));return;
        }
        byte[] encoded;
        try{
            double peak=close.EquityPeak,dd=close.MaximumDrawdown;
            F3mBrokerRecoveryAnchor.State? anchor=null;
            var prefix=Order==OrderSwitch.Yes?Prefix(c):null;
            if(prefix!=null){
                var b=cached!;
                peak=Math.Max(peak,b.EquityPeak);dd=Math.Max(dd,b.MaximumDrawdown);
                engine.Primary.Scope.Run(()=>anchor=F3mBrokerRecoveryAnchor.Capture(prefix,b,engine.PrimaryHost.History.ToArray(),
                    booked,deliveredClosed.Keys,knownFunding.Keys,funding,peak,dd));
            }
            var state=engine.ExportIsolatedComposite(signals!,c.Boundary,c.Observed,anchor,prefix);
            encoded=F3mCheckpointWire.Encode(new DurableState(1,checkpointHeader,c,state,anchor,funding.ExportCheckpoint(),peak,dd));
        }catch(Exception e) when(e is InvalidDataException or System.Text.Json.JsonException or ArgumentException){
            // Not every completed minute is a quiescent native checkpoint cut.
            // Do not manufacture a compatible state or alter the journal.
            BeginInvokeOnMainThread(()=>Print("F3M_CHECKPOINT_DEFERRED reason={0}",e is InvalidDataException?e.Message:e.GetType().Name));return;
        }
        pendingCheckpoint=durableWire.BeginUpload(c,CheckpointSchema,encoded,worker.Cancel).GetAwaiter().GetResult();
        BeginInvokeOnMainThread(()=>Print("F3M_CHECKPOINT_STAGED seq={0} bytes={1}",c.Sequence,encoded.Length));
    }
    void PumpDurableCheckpoint(){
        if(pendingCheckpoint==null||durableWire==null||restoring)return;
        var stage=pendingCheckpoint;
        if(!durableWire.Pump(stage,worker!.Cancel).GetAwaiter().GetResult())return;
        lastCheckpointLogical=stage.Prefix.Boundary;pendingCheckpoint=null;
        BeginInvokeOnMainThread(()=>Print("F3M_CHECKPOINT_PUBLISHED seq={0} logical={1:O}",stage.Prefix.Sequence,stage.Prefix.Boundary));
    }
}
