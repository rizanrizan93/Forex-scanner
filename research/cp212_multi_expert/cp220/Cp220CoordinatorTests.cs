using System;
using System.Linq;
using System.Collections.Generic;
using Rizan.Unified;
static class Cp220CoordinatorTests {
 sealed class Fake : IExpertAdapter{
  public Contract Identity{get;}
  public List<Intent> Intents=new();
  public int Awards,Settlements;public bool ThrowOnAward;
  public Fake(Contract c){Identity=c;}
  public IReadOnlyList<Intent> Collect(DateTime at,Wallet wallet)=>Intents.ToArray();
  public void OnAward(Award a){Awards++;Intents.RemoveAll(i=>i.Id==a.Intent.Id);if(ThrowOnAward)throw new Exception("unknown order ack");}
  public void OnSettlement(string id,DateTime known,double pnl){Settlements++;}
 }
 public static void Run(){
  int n=0;void Check(bool ok,string name){if(!ok)throw new Exception("CP220B_FAIL "+name);n++;Console.WriteLine("PASS "+name);}
  var at=new DateTime(2024,1,1,0,0,0,DateTimeKind.Utc);
  var a=new Contract("CP136A","native","XAUUSD",1,true);
  var b=new Contract("CP200","recovered","XAUUSD",1,true);
  var c=new Contract("M5","experimental","BTCUSD",1,false);
  var d=new Contract("CP136A","native","EURUSD",1,true);
  Intent I(string id,Contract c,bool incumbent=false,double size=10)=>new(id,c,at,size,1,1,1,.01,.5,incumbent);
  Wallet W(long v,double margin=0,double loss=0)=>new(v,at,100,100,100,margin,loss,true);
  var good=new EvidenceBook(Enumerable.Range(1,12).Select(i=>new Outcome(b,at.AddDays(-i-1),at.AddDays(-i),100,100,.03,.02,"fixture:"+i,true)));
  var fa=new Fake(a);var fb=new Fake(b);var fc=new Fake(c);var fd=new Fake(d);
  fa.Intents.Add(I("a",a,true));fb.Intents.Add(I("b",b));fc.Intents.Add(I("c",c));
  var risk=new Authority();var co=new Coordinator(new[]{fa,fb,fc,fd},risk,good);co.Observe(W(1),Array.Empty<string>());
  var first=co.Decide();Check(first?.Reservation.Id=="b"&&fb.Awards==1&&fa.Awards==0&&fc.Awards==0,"qualified adapter only awarded");
  Check(risk.PendingCount==1&&co.Active().Length==1,"award reserved before callback");
  Check(co.Decide()==null,"competing symbol blocked while reserved");
  co.Observe(W(2,10,5),new[]{"b"});Check(co.Active().Single().State=="BROKER_RECONCILED"&&risk.PendingCount==0,"ack reconciles reservation");
  Check(co.Decide()==null,"owner remains through active basket");
  fd.Intents.Add(I("d",d,true));Check(co.Decide()?.Reservation.Id=="d","different instrument allowed without arbitrary position cap");
  co.Reject("d");Check(co.Active().Length==1&&risk.PendingCount==0,"definitive rejected award released");
  co.Observe(W(3) with{At=at.AddMinutes(1)},Array.Empty<string>());co.Settle("b",at.AddMinutes(1),2);Check(fb.Settlements==1&&co.Active().Length==0,"settlement releases ownership");
  fa.Intents[0]=fa.Intents[0] with{At=at.AddMinutes(1)};co.Observe(W(4) with{At=at.AddMinutes(1)},Array.Empty<string>());Check(co.Decide()?.Reservation.Id=="a","incumbent reeligible after settlement");
  co.Ambiguous();Check(co.Decide()==null&&risk.PendingCount==1,"ambiguous retains reservation and blocks new orders");
  var ex=new Fake(b){ThrowOnAward=true};ex.Intents.Add(I("throw",b));var r2=new Authority();var q=new Coordinator(new[]{ex},r2,good);q.Observe(W(1),Array.Empty<string>());
  bool threw=false;try{q.Decide();}catch(Exception){threw=true;}Check(threw&&r2.Faulted&&r2.PendingCount==1&&q.Decide()==null,"callback error fail closed");
  var r3=new Authority();var q3=new Coordinator(new[]{new Fake(b)},r3,good);q3.Observe(W(1),Array.Empty<string>());threw=false;try{q3.Observe(W(2),new[]{"foreign"});}catch(InvalidOperationException){threw=true;}Check(threw&&r3.Faulted,"foreign acknowledgement rejected");
  var ff=new Fake(b);ff.Intents.Add(I("future",b));var r4=new Authority();var q4=new Coordinator(new[]{ff},r4,good);q4.Observe(W(1),Array.Empty<string>());q4.Decide();q4.Observe(W(2,10,5),new[]{"future"});threw=false;try{q4.Settle("future",at.AddMinutes(1),1);}catch(InvalidOperationException){threw=true;}Check(threw&&r4.Faulted&&ff.Settlements==0,"future settlement rejected");
  Console.WriteLine("CP220B PASS "+n+" fixtures");
 }
}
