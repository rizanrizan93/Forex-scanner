"""Read-only replay diagnostics. Apply after the pinned V4 execution overlay."""
from pathlib import Path
import sys

def apply(root):
    p=Path(root)/'source/PortfolioHost.cs'
    s=p.read_text()
    def replace(old,new):
        nonlocal s
        if s.count(old)!=1:
            raise RuntimeError(('BURST_PATCH_ANCHOR',old,s.count(old)))
        s=s.replace(old,new)
    replace('    void ResearchCapacityActivity(){','''    enum ResearchOperation { Send, Protect, Close }
    sealed class ResearchOperationWindow {
        readonly System.Collections.Generic.Queue<DateTime> w1=new(),w15=new();
        long total;
        int m1,m15;
        DateTime? last,at1,at15;
        internal void Record(DateTime now) {
            if(last.HasValue&&now<last.Value)throw new InvalidOperationException("CAPACITY_BURST_CLOCK_REWIND");
            last=now;total++;
            while(w1.Count>0&&now-w1.Peek()>=TimeSpan.FromMinutes(1))w1.Dequeue();
            while(w15.Count>0&&now-w15.Peek()>=TimeSpan.FromMinutes(15))w15.Dequeue();
            w1.Enqueue(now);w15.Enqueue(now);
            if(w1.Count>m1){m1=w1.Count;at1=now;}
            if(w15.Count>m15){m15=w15.Count;at15=now;}
        }
        internal object Snapshot()=>new{Count=total,MaxRolling1m=m1,Peak1mUtc=at1,MaxRolling15m=m15,Peak15mUtc=at15};
    }
    readonly ResearchOperationWindow burstSends=new(),burstProtects=new(),burstCloses=new();
    void ResearchCapacityActivity(ResearchOperation op){''')
    replace('       var now=Server.TimeInUtc;\n       while(capacityActions.Count', '''       var now=Server.TimeInUtc;
       (op switch {ResearchOperation.Send=>burstSends,ResearchOperation.Protect=>burstProtects,
           ResearchOperation.Close=>burstCloses,_=>throw new InvalidOperationException("INVALID_RESEARCH_OPERATION")}).Record(now);
       while(capacityActions.Count''')
    evt='        ResearchCapacityActivity();'
    if s.count(evt)!=3:
        raise RuntimeError(('EXPECTED_EXACTLY_THREE_WRAPPERS',s.count(evt)))
    for original,op in [('return ExecuteMarketOrder(side,symbol,units,label,sl,tp,comment);','Send'),
                        ('return ModifyPosition(p,sl,tp,type);','Protect'),('return ClosePosition(p);','Close')]:
        replace(evt+'\n#endif\n        '+original,
                f'        ResearchCapacityActivity(ResearchOperation.{op});\n#endif\n        '+original)
    replace('ActivityScope="send/protect/close wrapper calls; not broker-confirmed movements"', '''ActivityScope="send/protect/close wrapper calls; not broker-confirmed movements",
       OperationBursts=new{Window="(t-duration,t]",Sends=burstSends.Snapshot(),Protects=burstProtects.Snapshot(),
          Closes=burstCloses.Snapshot(),PendingCancel="NOT_INSTRUMENTED",PendingAmend="NOT_INSTRUMENTED"}''')
    p.write_text(s)
    p=Path(root)/'native_replay/CapacityV4ExecutionSelfTest.cs'
    c=p.read_text()
    anchor='  string? a=Environment.GetEnvironmentVariable("RESEARCH_CAPACITY_AUDIT")'
    if c.count(anchor)!=1:raise RuntimeError('V4_TEST_ANCHOR')
    c=c.replace(anchor,'''  BurstWindows();
'''+anchor)
    anchor=' public static void Run(){'
    c=c.replace(anchor,''' static void BurstWindows(){
  var h=new Host();
  var host=typeof(Host).BaseType!;
  var op=host.GetNestedType("ResearchOperation",System.Reflection.BindingFlags.NonPublic)!;
  var record=host.GetMethod("ResearchCapacityActivity",System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.NonPublic)!;
  var now=new DateTime(2020,1,1,0,0,0,DateTimeKind.Utc);
  string? a=Environment.GetEnvironmentVariable("RESEARCH_CAPACITY_AUDIT");
  try{
   Environment.SetEnvironmentVariable("RESEARCH_CAPACITY_AUDIT","1");
   void Event(int seconds,string key){
    h.Server.TimeInUtc=now.AddSeconds(seconds);
    record.Invoke(h,new object[]{Enum.Parse(op,key)});
   }
   Event(0,"Send");Event(0,"Send");Event(0,"Protect");Event(0,"Close");
   Event(59,"Send");Event(59,"Protect");Event(60,"Send");Event(60,"Protect");
   Event(900,"Protect");Event(900,"Close");Event(900,"Close");
   using var doc=JsonDocument.Parse(JsonSerializer.Serialize(h.ResearchCapacityV4Audit()));
   var q=doc.RootElement;var burst=q.GetProperty("OperationBursts");
   void Check(string name,int total,int peak1,int peak15,int end1,int end15){
    var b=burst.GetProperty(name);
    if(b.GetProperty("Count").GetInt64()!=total||b.GetProperty("MaxRolling1m").GetInt32()!=peak1||
       b.GetProperty("MaxRolling15m").GetInt32()!=peak15||b.GetProperty("Peak1mUtc").GetDateTime()!=now.AddSeconds(end1)||
       b.GetProperty("Peak15mUtc").GetDateTime()!=now.AddSeconds(end15))throw new Exception("BURST_"+name);
   }
   Check("Sends",4,3,4,59,60);Check("Protects",4,2,3,59,60);Check("Closes",3,2,2,900,900);
   if(q.GetProperty("ActionCount").GetInt64()!=11||q.GetProperty("MaxActionsRolling24h").GetInt32()!=11)throw new Exception("BURST_LEGACY_COUNT");
   Console.WriteLine("PASS V4 burst telemetry: per-operation, equal timestamps, 60s/900s edges, legacy count");
  }finally{Environment.SetEnvironmentVariable("RESEARCH_CAPACITY_AUDIT",a);}
 }
'''+anchor)
    p.write_text(c)
    print('V4_BURST_TELEMETRY_APPLIED')

if __name__=='__main__':
    apply(sys.argv[1])
