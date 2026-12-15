using System;
using System.Linq;
using System.Collections.Generic;
using System.Threading.Tasks;
using Rizan.Unified;
static class Cp220Tests {
 public static void Run(){
  int tests=0;void Check(bool pass,string name){if(!pass)throw new Exception("CP220_FAIL "+name);tests++;Console.WriteLine("PASS "+name);}
  var at=new DateTime(2024,1,1,0,0,0,DateTimeKind.Utc);
  var a=new Contract("CP136A","original","EURUSD",1,true);
  var b=new Contract("CP200","recovered","XAUUSD",1,true);
  var u=b with{ParityVerified=false};
  Wallet W(long v=1,double equity=100,double margin=0,double loss=0)=>new(v,at,100,equity,100,margin,loss,true);
  Intent I(string id,Contract c,bool incumbent=false)=>new(id,c,at,100,1,1,1,.01,.5,incumbent);
  Outcome O(Contract c,int n,double normal=.03,double stress=.02,bool independent=true)=>new(c,at.AddDays(-n-1),at.AddDays(-n),100,100,normal,stress,"fixture:"+n,independent);
  var pos=Enumerable.Range(1,12).Select(n=>O(b,n)).ToArray();
  var book=new EvidenceBook(pos);
  var auth=new Authority();auth.Observe(W(),Array.Empty<string>());
  Check(book.Evaluate(I("b",b),100).State=="QUALIFIED","paired positive");
  Check(book.Evaluate(I("a",a),100).State=="UNKNOWN","expert isolation");
  Check(book.Evaluate(I("x",b with{Configuration="other"}),100).State=="UNKNOWN","configuration isolation");
  Check(book.Evaluate(I("x",b with{Side=-1}),100).State=="UNKNOWN","side isolation");
  Check(book.Evaluate(I("x",u),100).State=="UNVERIFIED","unverified blocked");
  Check(book.Evaluate(I("b",b),1000).State=="UNKNOWN","wallet band");
  var dependent=new EvidenceBook(pos.Select(x=>x with{Independent=false}));
  Check(dependent.Evaluate(I("b",b),100).State=="UNKNOWN","dependent history excluded");
  var bad=new EvidenceBook(pos.Select(x=>x with{ReturnStress=-.05}));
  Check(bad.Evaluate(I("b",b),100).State=="UNCERTAIN","cost disagreement");
  var future=new EvidenceBook(pos.Select(x=>x with{Known=at}));
  Check(future.Evaluate(I("b",b),100).State=="UNKNOWN","same-time maturity rejected");
  Check(new EvidenceBook(pos.Select(x=>x with{Known=at.AddDays(1)})).Evaluate(I("b",b),100).State=="UNKNOWN","future rejected");
  bool threw=false;try{_ =new EvidenceBook(pos.Append(pos[0]));}catch(ArgumentException){threw=true;}Check(threw,"duplicate rejected");
  Check(new Selector(book,auth).Choose(new[]{I("a",a,true),I("b",b)},W())?.Intent.Contract==b,"qualified beats incumbent");
  Check(new Selector(dependent,auth).Choose(new[]{I("a",a,true),I("b",b)},W())?.Intent.Contract==a,"unknown retains incumbent");
  Check(new Selector(dependent,auth).Choose(new[]{I("b",b)},W())==null,"no unsupported challenger");
  Check(auth.Capacity(I("b",b))==49,"cost-adjusted margin");
  Check(auth.Capacity(I("lot",b) with{MinUnits=50})==0,"minimum lot");
  Check(auth.TryReserve(I("stale",b),40,0)==null,"stale version");
  var r=auth.TryReserve(I("b",b),30,1);Check(r?.Units==30,"reserve");
  Check(auth.TryReserve(I("b",b),10,1)==null,"duplicate intent");
  Check(auth.Capacity(I("a",a))==19,"reserved margin deducted");
  auth.Reject("b");Check(auth.PendingCount==0&&auth.Capacity(I("a",a))==49,"definitive rejection releases");
  var z=auth.TryReserve(I("z",b),20,1);auth.Observe(W(2,100,20,10),new[]{"z"});Check(z!=null&&auth.PendingCount==0&&auth.Capacity(I("q",a))==29,"reconcile into actual exposure");
  auth.Observe(W(3,45,0,0),Array.Empty<string>());Check(auth.Capacity(I("dd",b))==9,"stress drawdown floor");
  auth.Observe(W(4,40,0,0),Array.Empty<string>());Check(auth.Capacity(I("dd",b))==0,"drawdown at threshold blocked");
  auth.Fault();Check(auth.Capacity(I("fault",b))==0,"ambiguous execution fails closed");
  var race=new Authority();race.Observe(W(),Array.Empty<string>());var reservations=Enumerable.Range(0,16).AsParallel().Select(n=>race.TryReserve(I("r"+n,b),10,1)).Where(r=>r!=null).ToArray();Check(reservations.Sum(r=>r!.Margin)<=49&&reservations.Length>1,"concurrent reservations share budget");
  Console.WriteLine("CP220 PASS "+tests+" fixtures");
 }
}
