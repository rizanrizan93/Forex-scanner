using Rizan.MultiExpert;
const long D=86400000;const long T=1767225600000;
int passed=0;
void Check(bool x){if(!x)throw new Exception("assert");}
void Test(string name,Action f){f();passed++;Console.WriteLine("PASS "+name);}
void Reject(Action f){bool threw=false;try{f();}catch(InvalidOperationException){threw=true;}catch(ArgumentException){threw=true;}Check(threw);}
Expert E(string id,bool inc=false,double n=.02,double s=.01,bool verified=true,int count=16) {
 var e=new Expert(id,"frozen-"+id,verified,inc);
 for(int i=0;i<count;i++){long t=T-(i+1)*D;e.Learn(new("o"+i,id,e.Profile,t-D,t,t,t,"XAUUSD",1,"trend",n,s));}return e;
}
Intent I(Expert e,string id="i",string opp="p",double m=10,double l=5)=>new(id,e.Id,e.Profile,opp,T,"XAUUSD",1,"trend",m,l,true);
Snapshot S(long t=T,params Exposure[] open)=>new(t,100,0,0,20,open);
Test("independent expert state",()=>{var a=E("A",true);var b=E("B",false,-.03,-.04);Check(a.Score(T,"XAUUSD",1,"trend").Status=="positive"&&b.Score(T,"XAUUSD",1,"trend").Status=="negative");});
Test("strict receipt maturity and future exclusion",()=>{var a=E("A",true);var old=a.Score(T,"XAUUSD",1,"trend");a.Learn(new("future",a.Id,a.Profile,T-D,T-D,T,T+D,"XAUUSD",1,"trend",-.99,-.99));Check(a.Score(T,"XAUUSD",1,"trend")==old);});
Test("paired costs disagree",()=>Check(E("A",true,.1,-.1).Score(T,"XAUUSD",1,"trend").Status=="uncertain"));
Test("symbol and side isolation",()=>{var a=E("A",true);Check(a.Score(T,"EURUSD",1,"trend").Count==0&&a.Score(T,"XAUUSD",-1,"trend").Count==0);});
Test("cold-start fallback protected",()=>{var a=E("A",true,count:0);var b=E("B",count:0);Check(new SharedWallet(new[]{a,b}).Plan(S(),new[]{I(a),I(b,"j","q")}).Accepted.Single().Intent.Donor=="A");});
Test("unverified rejected",()=>{var a=E("A",true);var b=E("B",verified:false);Check(new SharedWallet(new[]{a,b}).Plan(S(),new[]{I(b)}).Accepted.Count==0);});
Test("positive donor wins same opportunity",()=>{var a=E("A",true);var b=E("B",n:.05,s:.04);Check(new SharedWallet(new[]{a,b}).Plan(S(),new[]{I(a),I(b,"j")}).Accepted.Single().Intent.Donor=="B");});
Test("independent opportunities coexist",()=>{var a=E("A",true);var b=E("B");Check(new SharedWallet(new[]{a,b}).Plan(S(),new[]{I(a),I(b,"j","q")}).Accepted.Count==2);});
Test("atomic margin budget",()=>{var a=E("A",true);var b=E("B");Check(new SharedWallet(new[]{a,b}).Plan(S(),new[]{I(a,m:30),I(b,"j","q",30)}).Accepted.Count==1);});
Test("aggregate stress budget",()=>{var a=E("A",true);Check(new SharedWallet(new[]{a}).Plan(S(),new[]{I(a,l:11),I(a,"j","q",10,11)}).Accepted.Count==1);});
Test("no arbitrary position count cap",()=>{var a=E("A",true);Check(new SharedWallet(new[]{a}).Plan(S(),Enumerable.Range(0,30).Select(i=>I(a,"i"+i,"p"+i,1,.1)).ToArray()).Accepted.Count==30);});
Test("pending reservation blocks next decision",()=>{var a=E("A",true);var w=new SharedWallet(new[]{a});w.Plan(S(),new[]{I(a)});Reject(()=>w.Plan(S(T+1),Array.Empty<Intent>()));Reject(()=>w.Reconcile(T,Array.Empty<Settlement>()));});
Test("unaffordable challenger does not block incumbent",()=>{var a=E("A",true);var b=E("B",n:.05,s:.04);Check(new SharedWallet(new[]{a,b}).Plan(S(),new[]{I(a),I(b,"j","p",99)}).Accepted.Single().Intent.Donor=="A");});
Test("ownership persists after fill",()=>{var a=E("A",true);var w=new SharedWallet(new[]{a});w.Plan(S(),new[]{I(a)});w.Reconcile(T,new[]{new Settlement("i","filled")});Reject(()=>w.Plan(S(T+1),Array.Empty<Intent>()));var o=new Exposure("i","A","XAUUSD",1,"p");Check(w.Plan(S(T+1,o),new[]{I(a,"j") with{At=T+1}}).Accepted.Count==0);Reject(()=>w.Closed(T+1,"i","B"));w.Closed(T+1,"i","A");Check(w.Plan(S(T+2),new[]{I(a,"j") with{At=T+2}}).Accepted.Count==1);});
Test("foreign exposure fails closed",()=>{var a=E("A",true);Reject(()=>new SharedWallet(new[]{a}).Plan(S(T,new Exposure("unknown","A","XAUUSD",1,"p")),Array.Empty<Intent>()));});
Test("negative incumbent abstains",()=>{var a=E("A",true,-.03,-.04);Check(new SharedWallet(new[]{a}).Plan(S(),new[]{I(a)}).Accepted.Count==0);});
Console.WriteLine("CP212C PASS "+passed+"/16");
if(passed!=16)throw new Exception("test count");
