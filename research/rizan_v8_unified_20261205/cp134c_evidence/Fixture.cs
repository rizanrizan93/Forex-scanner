using System;
using System.IO;
using System.Linq;
using System.Globalization;
static class Fixture {
 static readonly DateTime D=new(2024,8,19,0,0,0,DateTimeKind.Utc);
 static string Row((int offset,int eq) r)=>D.AddDays(r.offset).Ticks.ToString(CultureInfo.InvariantCulture)+","+r.eq.ToString(CultureInfo.InvariantCulture);
 static readonly (int,int)[] Fixed={(-370,100),(-95,100),(-4,100),(-3,100),(-2,100),(-1,100)};
 static readonly (int,int)[] Winning={(-370,100),(-95,100),(-4,200),(-3,201),(-2,202),(-1,203)};
 static bool[] Run((int,int)[] s,(int,int)[] g){
  var root=Directory.CreateTempSubdirectory("caae-test-");
  try{
   File.WriteAllLines(Path.Combine(root.FullName,"seed_marks.csv"),s.Select(Row));
   File.WriteAllLines(Path.Combine(root.FullName,"growth_marks.csv"),g.Select(Row));
   var old=new CaaeShadowSelector(root.FullName,D.AddDays(-3));
   var fix=new MatchedShadowSelector(root.FullName,D.AddDays(-3));
   return new[]{old.Advance(D),fix.Advance(D)};
  }finally{root.Delete(true);}
 }
 static int count;
 static void Case(string n,(int,int)[] s,(int,int)[] g,bool a,bool b){
  var r=Run(s,g); if(r[0]!=a||r[1]!=b) throw new Exception(n+" baseline="+r[0]+" matched="+r[1]);
  Console.WriteLine(n+" baseline="+r[0]+" matched="+r[1]);count++;
 }
 static void Main(){
  Case("matched-positive-control",Fixed,Winning,true,true);
  Case("stale-long-anchor-for-both",Fixed.Select(r=>r.Item1==-370?(-430,r.Item2):r).ToArray(),Winning.Select(r=>r.Item1==-370?(-430,r.Item2):r).ToArray(),true,false);
  Case("stale-short-anchor-for-both",Fixed.Select(r=>r.Item1==-95?(-160,r.Item2):r).ToArray(),Winning.Select(r=>r.Item1==-95?(-160,r.Item2):r).ToArray(),true,false);
  Case("fresh-but-unequal-start-dates",Fixed,Winning.Select(r=>r.Item1==-370?(-371,r.Item2):r).ToArray(),true,false);
  Case("only-growth-refreshes",Fixed.Take(3).ToArray(),Winning,true,false);
  Case("repeated-shared-quote-not-confirmation",Fixed.Take(3).ToArray(),Winning.Take(3).ToArray(),false,false);
  Case("future-observations-unchanged",Fixed.Append((1,100000)).ToArray(),Winning.Append((1,1)).ToArray(),true,true);
  Case("same-day-observation-not-yet-visible",Fixed.Append((0,100000)).ToArray(),Winning.Append((0,1)).ToArray(),true,true);
  Case("physical-prefix-before-fourth-confirmation",Fixed.Take(5).ToArray(),Winning.Take(5).ToArray(),false,false);
  Console.WriteLine("CP134C_SELECTOR_CONTRACT_CASES="+count);
 }
}
