// CP134B: research-only selector for immutable CP130A/CP131A native groups.
// Archived mark observations, not concurrent shadow wallets or a prospective certification.
// Only this admission preference is adaptive; existing native order logic is untouched.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
sealed class MatchedShadowSelector {
 record Mark(DateTime Available,double Equity); // Fixed-grid observations with a shared availability clock.
 readonly Mark[] seed,growth;
 DateTime nextDay;
 bool preferGrowth;
 bool? challenger;
 int confirmations,days;
 DateTime lastSeed,lastGrowth;
 readonly List<object> changes=new();
 static Mark[] Load(string path){
  var rows=File.ReadLines(path).Select(l=>{
   var p=l.Split(',');
   if(p.Length!=2)throw new Exception("CAAE_MARK_FORMAT");
   return new Mark(new DateTime(long.Parse(p[0],CultureInfo.InvariantCulture),DateTimeKind.Utc),double.Parse(p[1],CultureInfo.InvariantCulture));
  }).ToArray();
  if(rows.Length==0||rows.Any(r=>!double.IsFinite(r.Equity)||r.Equity<=0))throw new Exception("CAAE_BAD_SHADOW");
  for(int i=1;i<rows.Length;i++)if(rows[i].Available<=rows[i-1].Available)throw new Exception("CAAE_MARK_ORDER");
  return rows;
 }
 public MatchedShadowSelector(string root,DateTime start){seed=Load(Path.Combine(root,"seed_marks.csv"));growth=Load(Path.Combine(root,"growth_marks.csv"));nextDay=start.Date;}
 static int Prior(Mark[] rows,DateTime at){
  int lo=0,hi=rows.Length;
  while(lo<hi){int mid=lo+(hi-lo)/2;if(rows[mid].Available<at)lo=mid+1;else hi=mid;}
  return lo-1;
 }
 static (double Long,double Short,DateTime Stamp,DateTime LongFrom,DateTime ShortFrom)? Score(Mark[] rows,DateTime day){
  int e=Prior(rows,day),a=Prior(rows,day.AddDays(-365)),b=Prior(rows,day.AddDays(-90));
  if(e<0||a<0||b<0||rows[e].Available<day.AddDays(-7)||
     rows[a].Available<day.AddDays(-372)||rows[b].Available<day.AddDays(-97))return null;
  if(rows[e].Available>=day)throw new Exception("CAAE_FUTURE_MARK");
  return (Math.Log(rows[e].Equity/rows[a].Equity),Math.Log(rows[e].Equity/rows[b].Equity),rows[e].Available,rows[a].Available,rows[b].Available);
 }
 public bool Advance(DateTime at){
  while(nextDay<=at.Date){
   DateTime day=nextDay;nextDay=nextDay.AddDays(1);days++;
   var a=Score(seed,day);var b=Score(growth,day);bool? win=null;
   if(a.HasValue&&b.HasValue){
    var s=a.Value;var g=b.Value;
    bool matched=s.Stamp==g.Stamp&&s.LongFrom==g.LongFrom&&s.ShortFrom==g.ShortFrom;
    if(matched&&g.Long>Math.Max(s.Long,0)&&g.Short>Math.Max(s.Short,0))win=true;
    else if(matched&&s.Long>Math.Max(g.Long,0)&&s.Short>Math.Max(g.Short,0))win=false;
    if(win.HasValue&&win.Value!=preferGrowth){
     if(challenger!=win){challenger=win;confirmations=1;lastSeed=s.Stamp;lastGrowth=g.Stamp;}
     else if(s.Stamp!=lastSeed&&g.Stamp!=lastGrowth){confirmations++;lastSeed=s.Stamp;lastGrowth=g.Stamp;}
     if(confirmations>=4){preferGrowth=win.Value;changes.Add(new{At=day,Growth=preferGrowth,SeedLong=s.Long,GrowthLong=g.Long,SeedShort=s.Short,GrowthShort=g.Short,LastSeed=s.Stamp,LastGrowth=g.Stamp});challenger=null;confirmations=0;}
    }else{challenger=null;confirmations=0;}
   }else{challenger=null;confirmations=0;}
  }
  return preferGrowth;
 }
 public object Audit()=>new{Days=days,Changes=changes,PreferredGrowth=preferGrowth};
}
