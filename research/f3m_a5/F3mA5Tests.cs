using System;
using System.Linq;
internal static class F3mA5Tests {
 internal static void Run(){
  int n=0;void T(bool x,string label){if(!x)throw new Exception("A5_FAIL "+label);n++;Console.WriteLine("PASS "+label);}
  bool Reject(Action a){try{a();return false;}catch(ArgumentException){return true;}catch(InvalidOperationException){return true;}}
  var t=new DateTime(2026,1,5,10,0,0,DateTimeKind.Utc);
  // Independent batch oracle, transcribed from original CP12A shadow.
  (DateTime At,double R)? Ref(F3mSeedTrial.Bar[] bars,int sid,int side,double atr,double anchor,int sl,int tp,int hold,int co){
   double slip=(sid==0?.00001:.05)*co,fee=(sid==0?.00003:.03)*co;
   var f=bars[0];double spread=f.Spread*co,entry=f.Open+(side>0?spread:0)+side*slip;
   double dist=Math.Max(Math.Max(new[]{.35,.75,1.25}[sl]*atr,side*(entry-anchor-(side<0?spread:0))),sid==0?.00005:.5);
   double stop=entry-side*dist,target=entry+side*new[]{1.5,2,3,4,5,8}[tp]*dist;
   var deadline=f.At.AddMinutes(new[]{30,60,120,240,480}[hold]);if(deadline>f.At.Date.AddHours(20))deadline=f.At.Date.AddHours(20);
   foreach(var b in bars){
    double spr=b.Spread*co,op=b.Open+(side<0?spr:0),bad=side>0?b.Low:b.High+spr,good=side>0?b.High:b.Low+spr,fill;
    if(side*(op-stop)<=0)fill=op-side*slip;
    else if(side*(op-target)>=0)fill=target-side*slip;
    else if(b.At>=deadline)fill=op-side*slip;
    else if(side*(bad-stop)<=0)fill=stop-side*slip;
    else if(side*(good-target)>=0)fill=target-side*slip;
    else continue;
    double roll=sid==1?entry*.00030*(b.At.Date-f.At.Date).Days*co:0;
    return(b.At.AddMinutes(1),(side*(fill-entry)-2*fee-roll)/(dist+2*fee+slip));
   }
   return null;
  }
  int comparisons=0;var rng=new Random(4057);
  foreach(int sid in new[]{0,1})foreach(int side in new[]{-1,1})foreach(int sl in new[]{0,1,2})foreach(int tp in new[]{0,1,2,3,4,5})foreach(int hold in new[]{0,1,2,3,4}){
   var start=t.AddHours(rng.Next(0,10));double px=sid==0?1.1:2400,step=sid==0?.0001:1,sp=sid==0?.00001:.26,atr=step*5,anchor=px-side*step*3;
   var bars=Enumerable.Range(0,540).Select(i=>{double o=px+(i==0?0:(rng.NextDouble()-.5)*step*30);return new F3mSeedTrial.Bar(start.AddMinutes(i+(i>90?120:0)),o,o+rng.NextDouble()*step*10,o-rng.NextDouble()*step*10,sp);}).ToArray();
   var trial=new F3mSeedTrial(start,sid,side,atr,anchor,px,sp,sl,tp,hold);
   F3mSeedTrial.Result? r=null;foreach(var b in bars){r=trial.Advance(b,b.At.AddMinutes(1));if(r.HasValue)break;}
   var a=Ref(bars,sid,side,atr,anchor,sl,tp,hold,1);var s=Ref(bars,sid,side,atr,anchor,sl,tp,hold,2);
   if(r.HasValue!=(a.HasValue&&s.HasValue)||r.HasValue&&(r.Value.Available!=(a!.Value.At>s!.Value.At?a.Value.At:s.Value.At)||r.Value.Normal!=a.Value.R||r.Value.Stress!=s.Value.R))throw new Exception("A5_BATCH_DIFF");
   comparisons++;
  }
  T(comparisons==360,"360 paired batch vs streaming synthetic comparisons");
  var b0=new F3mSeedTrial.Bar(t,2400,2450,2350,.26);
  var dual=new F3mSeedTrial(t,1,1,1,2399,2400,.26,0,0,0);
  T(Reject(()=>dual.Advance(b0,t)),"unfinished candle rejected");
  var rr=dual.Advance(b0,t.AddMinutes(1));
  T(rr.HasValue&&rr.Value.Normal<0&&rr.Value.Stress<0,"same-bar SL/TP ambiguity resolves adverse");
  var book=new F3mSeedTrialBook(1);
  T(Reject(()=>book.Candidate(1,3,1,1,2399,0,0,0)),"candidate requires open");
  for(int i=0;i<32;i++){var at=t.AddMinutes(i);book.Open(at,2400,.26);var d=book.Candidate(1,3,1,1,2399,0,0,0);if(d.Matured!=Math.Max(0,i-1))throw new Exception("A5_MATURITY_CLOCK");if(book.Close(new(at,2400,2450,2350,.26),at.AddMinutes(1))!=1)throw new Exception("A5_SETTLEMENT");}
  var next=t.AddMinutes(33);book.Open(next,2400,.26);var veto=book.Candidate(1,3,1,1,2399,0,0,0);
  T(veto.Matured==32&&veto.Risk==0&&!veto.Keep,"closed-bar trials feed CP103 negative edge veto");
  T(book.Pending==1,"vetoed signals still produce shadow trials");
  T(book.Candidate(2,3,1,1,2399,0,0,0).Matured==0,"family evidence independent");
  T(Reject(()=>book.Open(next,2400,.26)),"duplicate open rejected");
  T(Reject(()=>book.Close(new(next,2400,2450,2350,.26),next)),"unfinished close rejected");
  T(book.Close(new(next,2400,2450,2350,.26),next.AddMinutes(1))==2,"independent simultaneous trials settle");
  Console.WriteLine("F3M-A5 PASS "+n+" fixtures; 360 paired synthetic comparisons; not raw seed or donor financial parity");
 }
}
