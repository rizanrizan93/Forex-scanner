using System;
using System.Collections.Generic;
using System.Linq;

// Research-only evidence transport. No order execution or simulated fills.
internal sealed class F3mShadowBook {
 internal readonly record struct Pair(DateTime At,string Mode,double Normal,double Stress);
 sealed class Arm {
  internal double Cash;
  internal int Open;
  internal double Equity;
  internal DateTime EquityAt,ChangeAt;
  internal readonly SortedDictionary<DateTime,double> Marks=new();
  internal int Rejected;
  internal Arm(double capital){Cash=capital;}
 }
 internal static readonly string[] Modes={"I","X","M"};
 readonly Dictionary<string,Arm> arms=new();
 internal string Id{get;}
 internal DateTime Birth{get;}
 internal double Capital{get;}
 internal DateTime Watermark{get;private set;}
 internal long Events{get;private set;}
 DateTime next,last;
 internal F3mShadowBook(string id,DateTime birth,double capital){
  Utc(birth);
  if(string.IsNullOrWhiteSpace(id)||birth.TimeOfDay!=TimeSpan.Zero||!Positive(capital))throw new ArgumentException("A3_BOOK_CONFIGURATION");
  Id=id;Birth=birth;Capital=capital;Watermark=birth;next=birth.AddDays(1);
  foreach(var m in Modes)foreach(var c in new[]{1,2})arms.Add(m+"/"+c,new Arm(capital));
 }
 static bool Positive(double v)=>double.IsFinite(v)&&v>0;
 static void Utc(DateTime t){if(t.Kind!=DateTimeKind.Utc)throw new ArgumentException("A3_UTC_REQUIRED");}
 internal void Advance(DateTime certifiedExclusive){
  Utc(certifiedExclusive);
  if(certifiedExclusive<Watermark||certifiedExclusive<last)throw new InvalidOperationException("A3_WATERMARK_REGRESSION");
  while(next<=certifiedExclusive){
   foreach(var a in arms.Values){
    double v=a.Cash;
    if(a.Open>0){
     if(a.EquityAt==default||next-a.EquityAt>TimeSpan.FromHours(1)||a.ChangeAt>=a.EquityAt){a.Rejected++;continue;}
     v=a.Equity;
    }
    if(!Positive(v)){a.Rejected++;continue;}
    a.Marks.Add(next,v);
   }
   next=next.AddDays(1);
  }
  Watermark=certifiedExclusive;
 }
 internal void Ingest(DateTime at,string mode,int cost,string kind,double value=0){
  Utc(at);
  if(at<Watermark||at<last)throw new InvalidOperationException("A3_LATE_EVENT");
  if(!arms.TryGetValue(mode+"/"+cost,out var a)||!double.IsFinite(value)||kind is not ("entry" or "close" or "cash" or "equity"))throw new ArgumentException("A3_BAD_EVENT");
  if(kind=="close"&&a.Open<=0)throw new InvalidOperationException("A3_NEGATIVE_POSITION_COUNT");
  Advance(at); // all boundary marks are strictly before events at the same instant
  switch(kind){
   case "entry":a.Open=checked(a.Open+1);a.ChangeAt=at;break;
   case "close":a.Open--;a.ChangeAt=at;break;
   case "cash":a.Cash=value;a.ChangeAt=at;break;
   case "equity":a.Equity=value;a.EquityAt=at;break;
  }
  last=at;Events++;
 }
 internal Pair[] Prior(DateTime decision){
  Utc(decision);
  if(decision>Watermark)throw new InvalidOperationException("A3_UNCERTIFIED_DECISION");
  var rows=new List<Pair>();
  foreach(var m in Modes){
   var n=arms[m+"/1"].Marks;var s=arms[m+"/2"].Marks;
   foreach(var p in n)if(p.Key<decision&&s.TryGetValue(p.Key,out double stress))rows.Add(new(p.Key,m,p.Value,stress));
  }
  return rows.ToArray();
 }
 internal int Rejections(string mode,int cost)=>arms[mode+"/"+cost].Rejected;
}
