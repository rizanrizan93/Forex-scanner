using System;
using System.Globalization;
using System.IO;
using System.Linq;
internal static class F3mA4Tests {
 internal static void Run(){
  int passed=0;
  void T(bool x,string n){if(!x)throw new Exception("A4_FAIL "+n);passed++;Console.WriteLine("PASS "+n);}
  bool Reject(Action a){try{a();return false;}catch(ArgumentException){return true;}catch(InvalidOperationException){return true;}}
  var start=new DateTime(2012,1,1,0,0,0,DateTimeKind.Utc);
  var feed=new F3mDailyFeed(start);
  feed.Ingest(start,101,100,start.AddMinutes(1));
  T(feed.Bars.Count==0,"unfinished UTC day unavailable");
  feed.Ingest(start.AddHours(23).AddMinutes(59),105,104,start.AddDays(1));
  T(feed.Bars.Count==1&&feed.Bars[0].High==105&&feed.Bars[0].Close==104,"closed-day high and final close");
  feed.Advance(start.AddDays(4));
  T(feed.Bars.Count==1,"no synthetic gap days");
  T(Reject(()=>feed.Ingest(start.AddDays(1),108,107,start.AddDays(4))),"late M1 rejected");
  var live=new F3mDailyFeed(start);
  var path=Path.Combine(Path.GetTempPath(),"f3m-a4-"+Guid.NewGuid().ToString("N"));
  Directory.CreateDirectory(path);
  try{
   var days=Enumerable.Range(0,1120).Select(i=>start.AddDays(i)).Where(d=>d.DayOfWeek is not (DayOfWeek.Saturday or DayOfWeek.Sunday)).ToArray();
   double Price(DateTime d)=>100+(d-start).TotalDays*.15;
   File.WriteAllLines(Path.Combine(path,"market_daily.csv"),days.Select(d=>string.Join(",",d.Ticks.ToString(CultureInfo.InvariantCulture),(Price(d)+1).ToString("R",CultureInfo.InvariantCulture),(Price(d)+.5).ToString("R",CultureInfo.InvariantCulture))));
   var old=new CaaeShadowSelector(path,start);
   var online=new CaaeShadowSelector(live,start);
   T(Reject(()=>online.Advance(start.AddDays(1),100,false,100)),"uncertified feed cannot drive CAAE");
   bool identical=true,switched=false,applied=false;
   foreach(var d in days){
    live.Advance(d);
    var v=Price(d);
    live.Ingest(d,v+.25,v,d.AddMinutes(1));
    bool a=old.Advance(d.AddMinutes(1),1000,applied,100);
    bool b=online.Advance(d.AddMinutes(1),1000,applied,100);
    identical&=a==b;applied=a;switched|=a;
    var m=d.AddHours(23).AddMinutes(59);
    live.Ingest(m,v+1,v+.5,d.AddDays(1));
    a=old.Advance(d.AddDays(1),1000,applied,100);
    b=online.Advance(d.AddDays(1),1000,applied,100);
    identical&=a==b;applied=a;switched|=a;
   }
   T(identical&&switched,"incremental D1 versus original file CAAE decision parity including switch");
   T(live.Bars.Count==days.Length,"completed observation count parity");
  }finally{Directory.Delete(path,true);}
  var risk=new F3mSeedRisk();
  var first=risk.Decide(start,0,2,3);
  T(first.Value.Risk==3&&first.Value.EncodedId==1023&&first.Value.Keep,"cold seed retains original risk and encoding");
  risk.Settle(first.Trial,start.AddMinutes(1),-1,-1);
  var same=risk.Decide(start.AddMinutes(1),0,2,3);
  T(same.Value.Matured==0,"same-clock settlement excluded");
  T(risk.Decide(start.AddMinutes(2),0,2,3).Value.Matured==1,"strictly prior settlement matures");
  T(Reject(()=>risk.Settle(first.Trial,start.AddMinutes(3),1,1)),"duplicate settlement rejected");
  var loss=new F3mSeedRisk();
  for(int i=0;i<32;i++){var t=start.AddHours(i*2);var a=loss.Decide(t,0,2,3);loss.Settle(a.Trial,t.AddMinutes(1),-1,-1);}
  var last=start.AddHours(64);
  var rejected=loss.Decide(last,0,2,3).Value;
  T(rejected.Matured==32&&rejected.Risk==0&&!rejected.Keep,"CP103 mature negative edge veto");
  T(loss.Decide(last,1,2,3).Value.Matured==0&&loss.Decide(last,0,3,3).Value.Matured==0,"symbol and family history isolation");
  var win=new F3mSeedRisk();
  for(int i=0;i<16;i++){var t=start.AddHours(i*2);var a=win.Decide(t,0,2,3);win.Settle(a.Trial,t.AddMinutes(1),1,.8);}
  var chosen=win.Decide(start.AddHours(32),0,2,3).Value;
  T(chosen.Matured==16&&chosen.Risk==3&&chosen.Keep,"paired positive growth chooses original risk ceiling");
  Console.WriteLine("F3M-A4 PASS "+passed+" synthetic input and seed policy fixtures; not raw signal or financial parity");
 }
}
