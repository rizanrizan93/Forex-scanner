using System;
using System.Collections.Generic;
using System.Linq;
internal static class F3mA3Tests {
 internal static void Run(){
  var birth=new DateTime(2026,1,1,0,0,0,DateTimeKind.Utc);
  int passed=0;
  void T(bool x,string n){if(!x)throw new Exception("A3_FAIL "+n);passed++;Console.WriteLine("PASS "+n);}
  bool Reject(Action a){try{a();return false;}catch(InvalidOperationException){return true;}}
  var b=new F3mShadowBook("freshness",birth,100);
  b.Ingest(birth.AddHours(1),"I",1,"entry");
  b.Ingest(birth.AddHours(23).AddMinutes(30),"I",1,"equity",105);
  b.Ingest(birth.AddDays(1),"I",1,"cash",999);
  b.Advance(birth.AddDays(2));
  T(b.Prior(birth.AddDays(2)).Single(p=>p.Mode=="I").Normal==105,"strict boundary and fresh mark");
  T(b.Rejections("I",1)==1,"stale open equity omitted");
  T(Reject(()=>b.Ingest(birth.AddDays(1),"I",1,"cash",100)),"late event rejected");
  T(Reject(()=>b.Prior(birth.AddDays(3))),"uncertified decision rejected");
  T(Reject(()=>b.Ingest(birth.AddDays(2),"X",2,"close")),"negative position count rejected");
  var scope=new NativeArmContext("a3-selector",new Dictionary<string,string?>{
    {"RESEARCH_CP220F4_PAIRWISE","1"},{"RESEARCH_CP220F4_COHORT","1"},{"RESEARCH_CP220_F3_EPISODE_GUARD","1"},
    {"RESEARCH_CP220_F3_EPISODE_SCALE_SUPPORT","1"},{"RESEARCH_CP220_F3_EPISODE_MEDIUM_ANCHOR","1"},{"RESEARCH_CP220F_MATCH_ALL","1"}
  });
  scope.Run(()=>{
   var primary=new F3mShadowBook("primary",birth,100);
   var extra=new F3mShadowBook("extra",birth,500);
   var sel=new Cp220GrowthSelector(primary,new[]{primary,extra});
   T(sel.Enabled&&sel.Mode=="I","cold constructor without CSV or hash");
   sel.Advance(birth.AddDays(1),100,true,true);
   T(sel.Mode=="I","missing evidence retains incumbent");
   void Day(F3mShadowBook book,int d){
    var at=birth.AddDays(d).AddHours(12);
    foreach(var mode in F3mShadowBook.Modes)foreach(int cost in new[]{1,2})
     book.Ingest(at,mode,cost,"cash",book.Capital*Math.Exp((mode=="X"?(cost==1?.01:.008):0)*d));
    book.Advance(birth.AddDays(d+1));
   }
   for(int d=0;d<40;d++){Day(primary,d);Day(extra,d);}
   T(primary.Events==240&&extra.Events==240,"independent paired books receive incremental events");
   var now=birth.AddDays(40);
   sel.Advance(now,100,true,true);
   T(sel.Mode=="I","first observation does not switch immediately");
   Day(primary,40);
   sel.Advance(now.AddDays(1),100,true,true);
   T(sel.Mode=="I","uncertified secondary cohort blocks switching");
   Day(extra,40);
   sel.Advance(now.AddDays(1),100,true,true);
   T(sel.Mode=="X","native Medium selects superior donor from prior in-memory evidence");
   var rows=primary.Prior(now.AddDays(1));
   T(rows.All(p=>p.At<now.AddDays(1))&&rows.Any(p=>p.Mode=="X"&&p.Normal>p.Stress),"paired costs and strict causality");
  });
  Console.WriteLine("F3M-A3 PASS "+passed+" synthetic evidence/selector fixtures; not donor execution or live broker parity");
 }
}
