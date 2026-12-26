using System.Text.Json;
using Rizan.Research.V3;
internal static class F3M109CaaeCheckpointFixture
{
    static string Json<T>(T v)=>JsonSerializer.Serialize(v);
    static T Round<T>(T v)=>JsonSerializer.Deserialize<T>(Json(v))!;
    static void Check(bool c,string name){if(!c)throw new Exception(name);Console.WriteLine("PASS "+name);}
    static void Reject(Action a,string label){try{a();}catch(InvalidDataException){Check(true,label);return;}throw new Exception("EXPECTED_REJECT_"+label);}
    internal static void Run()
    {
        var start=new DateTime(2022,1,1,0,0,0,DateTimeKind.Utc);
        var feed=new F3mDailyFeed(start);
        var full=new CaaeShadowSelector(feed,start);
        F3mDailyFeed? restartFeed=null;CaaeShadowSelector? recovered=null;
        bool applied=false,recoveredApplied=false;int cut=-1,switches=0,checks=0;
        for(int i=0;i<900;i++){
            var day=start.AddDays(i);var boundary=day.AddDays(1);var bar=new DailyGateBar(day,1501+i*2,1500+i*2);
            feed.ImportClosedDay(bar,boundary);
            bool next=full.Advance(boundary,200+i*.01,applied,150);
            if(next!=applied)switches++;
            applied=next;
            if(recovered!=null){
                restartFeed!.ImportClosedDay(bar,boundary);
                recoveredApplied=recovered.Advance(boundary,200+i*.01,recoveredApplied,150);
                if(applied!=recoveredApplied||Json(full.ExportCheckpoint(boundary))!=Json(recovered.ExportCheckpoint(boundary)))
                    throw new Exception("CAAE_SUFFIX_DIVERGENCE_"+i);
                checks++;
            }else if(i>750){
                var cp=full.ExportCheckpoint(boundary);
                if(cp.Pending==true&&cp.Confirmations>0){
                    cut=i;restartFeed=F3mDailyFeed.ImportCheckpoint(Round(feed.ExportCheckpoint()));
                    recovered=new CaaeShadowSelector(restartFeed,start);recovered.ImportCheckpoint(Round(cp),boundary);recoveredApplied=applied;
                    Check(Json(cp)==Json(recovered.ExportCheckpoint(boundary)),"caae-pending-native-transition-exact");
                    Reject(()=>new CaaeShadowSelector(F3mDailyFeed.ImportCheckpoint(Round(feed.ExportCheckpoint())),start).ImportCheckpoint(cp with{DailyPrefixSha256="wrong"},boundary),"caae-prefix-binding-rejected");
                    Reject(()=>new CaaeShadowSelector(F3mDailyFeed.ImportCheckpoint(Round(feed.ExportCheckpoint())),start.AddDays(1)).ImportCheckpoint(cp,boundary),"caae-birth-identity-rejected");
                    Reject(()=>new CaaeShadowSelector(F3mDailyFeed.ImportCheckpoint(Round(feed.ExportCheckpoint())),start).ImportCheckpoint(cp with{Index=cp.Index-1},boundary),"caae-cursor-binding-rejected");
                }
            }
        }
        Check(cut>=0&&checks>100&&switches==1&&applied,"caae-actual-growth-transition-after-restore");
        var last=start.AddDays(900);
        var grown=full.ExportCheckpoint(last);
        var another=new CaaeShadowSelector(F3mDailyFeed.ImportCheckpoint(Round(feed.ExportCheckpoint())),start);
        another.ImportCheckpoint(Round(grown),last);
        Check(grown.ActualGrowth&&grown.PreferGrowth&&Json(grown)==Json(another.ExportCheckpoint(last)),"caae-nondefault-active-growth-state-restore");
        Console.WriteLine($"F3M_CAAE_CHECKPOINT_RESULT cutDay={cut} suffixDays={checks} actualSwitches={switches} exact=true liveQualified=false");
    }
}
