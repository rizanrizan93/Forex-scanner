using System.Text.Json;

internal static class SelectorCheckpointFixture
{
    static readonly DateTime T=new(2026,1,1,0,0,0,DateTimeKind.Utc);
    static readonly Dictionary<string,string?> Configuration=new(){
        ["RESEARCH_CP220F4_PAIRWISE"]="1",["RESEARCH_CP220F4_COHORT"]="1",
        ["RESEARCH_CP220F_MATCH_ALL"]="1",["RESEARCH_CP220_F3_EPISODE_GUARD"]="1",
        ["RESEARCH_CP220_F3_EPISODE_MEDIUM_ANCHOR"]="1",["RESEARCH_CP220_F3_EPISODE_SCALE_SUPPORT"]="1",
        ["RESEARCH_F3M_WARM_START_RECOVERY"]="1"
    };
    static int passed;
    static string Json<TValue>(TValue value)=>JsonSerializer.Serialize(value);
    static TValue Round<TValue>(TValue value)=>JsonSerializer.Deserialize<TValue>(Json(value))!;
    static void Check(bool ok,string name){if(!ok)throw new Exception(name);passed++;Console.WriteLine("PASS "+name);}
    static void Reject(Action action,string name){
        try{action();}catch(InvalidDataException){Check(true,name);return;}
        throw new Exception("EXPECTED_REJECTION_"+name);
    }
    sealed class Arm
    {
        internal readonly F3mWalletEvidence Evidence;
        internal readonly NativeArmContext Scope;
        internal readonly Cp220GrowthSelector Selector;
        internal Arm(F3mWalletEvidence evidence,string id)
        {
            Evidence=evidence;Scope=new NativeArmContext(id,Configuration);
            Cp220GrowthSelector? selector=null;Scope.Run(()=>selector=evidence.NewMedium());Selector=selector!;
        }
        internal Cp220GrowthSelector.Checkpoint Export(){
            Cp220GrowthSelector.Checkpoint? c=null;Scope.Run(()=>c=Selector.ExportCheckpoint());return c!;
        }
        internal string Audit(){string s="";Scope.Run(()=>s=Json(Selector.Audit()));return s;}
        internal void Step(int day,bool idle=true,bool btc=true)
        {
            DateTime observed=T.AddDays(day),at=observed.AddMinutes(-1);
            foreach(int capital in F3mWalletEvidence.Capitals)
            foreach(var mode in F3mShadowBook.Modes)
            foreach(int cost in new[]{1,2}){
                double drift=mode=="M"?(cost==1?.015:.012):mode=="X"?(cost==1?.004:.003):0;
                Evidence.Receive(mode,capital,cost)(at,"cash",capital*Math.Exp(day*drift));
            }
            Evidence.Certify(observed);
            Scope.Run(()=>Selector.Advance(observed,100,idle,btc));
        }
        internal static Arm Restore(Arm original,DateTime boundary,string id)
        {
            var evidence=F3mWalletEvidence.ImportCheckpoint(Round(original.Evidence.ExportCheckpoint()));
            var arm=new Arm(evidence,id);
            var c=Round(original.Export());arm.Scope.Run(()=>arm.Selector.ImportCheckpoint(c,boundary));return arm;
        }
    }
    public static void Main()
    {
        var original=new Arm(new F3mWalletEvidence(T),"uninterrupted");
        int day=1;
        for(;day<=50;day++){
            original.Step(day);
            if(original.Export().Challenger!=null)break;
        }
        var before=original.Export();
        Check(day<=50&&before.Mode=="I"&&before.Challenger=="M","actual-native-challenger-before-checkpoint");
        var restored=Arm.Restore(original,T.AddDays(day),"restored-pending-challenger");
        Check(Json(original.Export())==Json(restored.Export())&&original.Audit()==restored.Audit(),"selector-pending-challenger-exact-round-trip");
        day++;original.Step(day);restored.Step(day);
        Check(original.Export().Mode=="M"&&restored.Export().Mode=="M","native-switch-continues-after-restart");
        Check(Json(original.Export())==Json(restored.Export())&&original.Audit()==restored.Audit(),"native-switch-audit-exact");
        var after=Arm.Restore(restored,T.AddDays(day),"restored-after-switch");
        Check(after.Export().Mode=="M"&&after.Export().LastSwitch==original.Export().LastSwitch,"non-default-donor-and-dwell-restored");
        Check(Json(after.Export())==Json(original.Export())&&after.Audit()==original.Audit(),"post-switch-round-trip");
        for(day++;day<=60;day++){
            original.Step(day,idle:day%3!=0,btc:day%5!=0);
            after.Step(day,idle:day%3!=0,btc:day%5!=0);
            if(Json(original.Export())!=Json(after.Export())||original.Audit()!=after.Audit())
                throw new Exception("SELECTOR_SUFFIX_DIVERGENCE_DAY_"+day);
        }
        Check(Json(original.Evidence.ExportCheckpoint())==Json(after.Evidence.ExportCheckpoint()),"selector-evidence-suffix-exact");
        Check(Json(original.Export())==Json(after.Export())&&after.Audit()==original.Audit(),"selector-suffix-exact-through-day60");
        var state=original.Export();
        void Invalid(Cp220GrowthSelector.Checkpoint c){
            var arm=new Arm(F3mWalletEvidence.ImportCheckpoint(Round(original.Evidence.ExportCheckpoint())),"tamper");
            arm.Scope.Run(()=>arm.Selector.ImportCheckpoint(c,T.AddDays(60)));
        }
        Reject(()=>Invalid(state with{Configuration=state.Configuration with{Dwell=8}}),"selector-config-tamper");
        Reject(()=>Invalid(state with{Mode="Z"}),"selector-donor-tamper");
        Reject(()=>Invalid(state with{CohortIds=state.CohortIds.Reverse().ToArray()}),"selector-cohort-order-tamper");
        Reject(()=>Invalid(state with{LastDay=T.AddDays(61)}),"selector-future-clock");
        Reject(()=>Invalid(state with{Switches=Array.Empty<JsonElement>()}),"selector-missing-switch-audit");
        var streams=state.Streams.ToArray();
        streams[0]=streams[0] with{Marks=streams[0].Marks.Append(new(state.LastDay,100,100)).ToArray()};
        Reject(()=>Invalid(state with{Streams=streams}),"selector-same-day-evidence-rejected");
        Console.WriteLine($"F3M_SELECTOR_FIXTURE_RESULT passed={passed} donorStateSerialized=true nativeWalletStateSerialized=false actualCloudRecoveryTested=false liveQualified=false");
    }
}
